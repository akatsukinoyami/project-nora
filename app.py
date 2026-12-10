import asyncio
import contextvars
import logging
import logging.handlers
import os

from pyrogram import Client, idle

from utils import state, media_cache
from utils.chats import Chats
from utils.config import API_ID, API_HASH, BOTS, PERSONAS_DIR, PERSONA_KEY


# Bots share one process; each bot's tasks carry its name, so each bot gets its own log, like its own memory file
current_bot = contextvars.ContextVar("bot", default="")


class _BotFilter(logging.Filter):
    def __init__(self, bot: str | None = None):
        super().__init__()
        self.bot = bot  # None: every line

    def filter(self, record: logging.LogRecord) -> bool:
        record.bot = current_bot.get() or "app"
        return self.bot is None or record.bot == self.bot


def _handler(h: logging.Handler, bot: str | None) -> logging.Handler:
    h.addFilter(_BotFilter(bot))
    return h


# data/ is a volume: the files outlive the container, which push.sh recreates on every deploy
os.makedirs("data/logs", exist_ok=True)
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(bot)s] %(name)s %(levelname)s %(message)s",
    handlers=[_handler(logging.StreamHandler(), None)] + [
        _handler(logging.handlers.RotatingFileHandler(f"data/logs/{b}.log", maxBytes=5_000_000, backupCount=3, encoding="utf-8"), b)
        for b in ["app", *BOTS]
    ],
)


def _make_client(name: str, cfg: dict) -> Client:
    client = Client(
        name,
        api_id=API_ID,
        api_hash=API_HASH,
        bot_token=cfg["token"],
        workdir="data",
        plugins=dict(root="plugins"),
    )
    client.chats = Chats(f"data/{name}.json")
    client.default_persona = cfg.get("persona", PERSONA_KEY)
    client.bot_name = None
    client.debug_vision = False
    return client


async def _start(client: Client) -> None:
    current_bot.set(client.name)  # before start(): Pyrogram's worker tasks and reminder_loop copy this context
    await client.start()
    from plugins.reply import reminder_loop  # same module Pyrogram loaded as a plugin
    client.reminder_task = asyncio.create_task(reminder_loop(client))  # keep a reference, or the task can be garbage-collected
    me = await client.get_me()
    client.bot_name = me.first_name
    logging.warning("Bot started: name=%s session=%s", me.first_name, client.name)


async def _main():
    from utils.config import LLM_CONFIG, LLM_VISION_MODE, LLM_VISION_CONFIG
    logging.warning(
        "LLM: url=%s model=%s vision=%s",
        LLM_CONFIG["url"], LLM_CONFIG["model"], LLM_VISION_MODE,
    )
    if LLM_VISION_MODE == "separate":
        logging.warning("Vision: url=%s model=%s", LLM_VISION_CONFIG["url"], LLM_VISION_CONFIG["model"])

    state.load_personas(PERSONAS_DIR)
    logging.warning("Personas loaded: %s", [k for k, _ in state.list_personas()])
    media_cache.init()

    clients = [_make_client(name, cfg) for name, cfg in BOTS.items()]
    await asyncio.gather(*[_start(c) for c in clients])

    await idle()

    await asyncio.gather(*[c.stop() for c in clients])


if __name__ == "__main__":
    asyncio.get_event_loop().run_until_complete(_main())
