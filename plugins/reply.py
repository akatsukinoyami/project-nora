import asyncio
import datetime
import io
import logging
import random
import re
import time

from pyrogram import Client, filters
from pyrogram.enums import ChatAction
from pyrogram.types import Message

from utils import state
from utils.ai import _sender_name, ask, ask_media_group, ask_text, history_text, image_prompt, parse_reminder, pick_reminders, summarize, update_lore
from utils.config import ALLOWED_USERS, FALLBACK, TIMEZONE, RANDOM_REPLY_CHANCE, RUNWARE_API_KEY
from utils.draw import DRAW_RE, draw
from utils.help import HELP_RE, help_text
from utils.reminders import CANCEL_RE, REMIND_RE, REMINDER_TALK_RE, reminder_line

logger = logging.getLogger(__name__)

_seen_groups: set[str] = set()


async def _summarize(client: Client, chat_id: int, dropped: list[dict]) -> None:
    # shortcut: two overlapping summaries for one chat would lose one chunk; cuts are 15 messages apart, so rare
    persona = state.get_system(client.chats.get_persona(chat_id) or client.default_persona)
    summary, lore = await asyncio.gather(
        summarize(client.chats.get_summary(chat_id), dropped, persona),
        update_lore(client.chats.get_lore(chat_id), dropped, persona),
    )
    if summary:
        client.chats.set_summary(chat_id, summary)
    chat_lore, users = lore
    if chat_lore or users:
        client.chats.merge_lore(chat_id, chat_lore, users)


def _remember(client: Client, chat_id: int, msg_id: int, role: str, text: str, author: Message | None = None) -> None:
    uid = author.from_user.id if author and author.from_user else None
    name = _sender_name(author) if uid else ""
    if dropped := client.chats.add_history(chat_id, msg_id, role, text, uid, name):
        asyncio.create_task(_summarize(client, chat_id, dropped))


def _is_admin_private(message: Message) -> bool:
    return (
        message.chat.type.value.startswith("private")
        and bool(message.from_user and message.from_user.id in ALLOWED_USERS)
    )


async def _keep_typing(client: Client, chat_id: int, stop: asyncio.Event):
    while not stop.is_set():
        try:
            await client.send_chat_action(chat_id, ChatAction.TYPING)
        except Exception:
            pass
        try:
            await asyncio.wait_for(asyncio.shield(stop.wait()), timeout=4.0)
        except asyncio.TimeoutError:
            pass


async def _send(message: Message, text: str) -> Message:
    try:
        return await message.reply(text)
    except Exception as e:
        if "MESSAGE_EMPTY" in str(e):
            return await message.reply("*нарочито молчит*")
        else:
            raise


reply_to_me = filters.create(
    lambda _, __, m: bool(
        m.reply_to_message
        and m.reply_to_message.from_user
        and m.reply_to_message.from_user.is_self
    )
)
name_called = filters.create(
    lambda _, client, m: bool(
        getattr(client, "bot_name", None)
        and m.text
        and re.search(rf"(?i)(?<!\w){re.escape(client.bot_name)},", m.text)
    )
)
chat_allowed = filters.create(
    lambda _, client, m: getattr(client, "chats", None) and client.chats.is_allowed(m.chat.id)
    or (m.from_user and m.from_user.id in ALLOWED_USERS)
)
random_nudge = filters.create(
    lambda _, __, m: not m.chat.type.value.startswith("private")
    and random.random() < RANDOM_REPLY_CHANCE
)

_trigger = filters.mentioned | reply_to_me | filters.private | name_called | random_nudge
_media = filters.text | filters.photo | filters.sticker | filters.animation | filters.video


# group -1 runs before the reply handlers: the trigger is stored before the answer, so the order stays right
@Client.on_message(_media & chat_allowed, group=-1)
async def on_history(client: Client, message: Message):
    if message.from_user and message.from_user.is_self:
        return
    try:
        text = await history_text(message)
    except Exception:
        text = message.text or message.caption or ""
    _remember(client, message.chat.id, message.id, "user", text, message)


@Client.on_message(_media & filters.media_group & _trigger & chat_allowed & ~filters.bot)
async def on_media_group(client: Client, message: Message):
    gid = message.media_group_id
    if gid in _seen_groups:
        return
    _seen_groups.add(gid)

    await client.send_chat_action(message.chat.id, ChatAction.TYPING)
    stop = asyncio.Event()
    asyncio.create_task(_keep_typing(client, message.chat.id, stop))

    client.chats.record_call(message)

    try:
        group_messages = await client.get_media_group(message.chat.id, message.id)
    except Exception:
        group_messages = [message]

    persona_key = client.chats.get_persona(message.chat.id) or client.default_persona
    system = state.get_system(persona_key)

    try:
        debug = client.debug_vision and _is_admin_private(message)
        text = await ask_media_group(
            system, group_messages, reply_to=message.reply_to_message, debug=debug, chats=client.chats
        )
    finally:
        stop.set()

    sent = await _send(message, text)
    _remember(client, message.chat.id, sent.id, "assistant", text)


@Client.on_message(_media & ~filters.media_group & _trigger & chat_allowed & ~filters.bot)
async def on_reply(client: Client, message: Message):
    await client.send_chat_action(message.chat.id, ChatAction.TYPING)
    stop = asyncio.Event()
    asyncio.create_task(_keep_typing(client, message.chat.id, stop))

    client.chats.record_call(message)

    persona_key = client.chats.get_persona(message.chat.id) or client.default_persona
    system = state.get_system(persona_key)

    wants_drawing = bool(RUNWARE_API_KEY and DRAW_RE.search(message.text or message.caption or ""))
    try:
        system += await _reminder_hint(client, message)
        if HELP_RE.search(message.text or message.caption or ""):
            system += f"\n\nТебя спрашивают, что ты умеешь. Вот правда (не выдумывай другое), перескажи в своём стиле, сохрани команды и триггеры точно:\n{help_text(client.bot_name)}"
        if wants_drawing:
            system += "\n\nСейчас ты рисуешь картинку по этой просьбе — она отправится вместе с твоим ответом. Коротко прокомментируй рисунок в своём стиле."
        debug = client.debug_vision and _is_admin_private(message)
        text = await ask(
            system, message, reply_to=message.reply_to_message, debug=debug, chats=client.chats
        )
        if wants_drawing:
            sent = await _send_drawing(client, message, system, text)
            if sent:
                _remember(client, message.chat.id, sent.id, "assistant", text + " [отправила рисунок]")
                return
            text += "\n\n(рисунок не получился 😿)"
    finally:
        stop.set()

    sent = await _send(message, text)
    _remember(client, message.chat.id, sent.id, "assistant", text)


async def _send_drawing(client, message: Message, persona: str, caption: str) -> Message | None:
    """Draws what the message asks for and sends it with the persona's reply; None on failure."""
    try:
        history = client.chats.get_history(message.chat.id)[-6:]  # recent lines explain "it", "him", chat jokes
        prompt = await image_prompt(message.text or message.caption, persona, history)
        logger.warning("drawing prompt: %s", prompt)
        image = io.BytesIO(await draw(prompt))
        image.name = "drawing.jpg"
        return await message.reply_photo(image, caption=caption[:1024])  # Telegram caption limit
    except Exception as e:
        logger.error("drawing error: %s", e)
        return None


async def _reminder_hint(client: Client, message: Message) -> str:
    """Sets or cancels a reminder if the message asks to; returns a hint for the persona's reply with the real list."""
    raw = message.text or message.caption or ""
    if not REMINDER_TALK_RE.search(raw):
        return ""
    text = raw
    if (r := message.reply_to_message) and (r.text or r.caption):  # "напомни мне об этом" — "это" is the replied message
        text = f"[в ответ на: {r.text or r.caption}]\n{text}"
    hint = ""
    if REMIND_RE.search(raw):
        hint = await _set_reminder(client, message, text)
    elif CANCEL_RE.search(raw):
        hint = await _cancel_reminders(client, message, text)
    mine = client.chats.chat_reminders(message.chat.id)
    listing = "\n".join(reminder_line(n, r) for n, r in enumerate(mine, 1)) or "нет"
    return (
        f"{hint}\n\nНапоминания этого чата сейчас (это правда, не выдумывай другие):\n{listing}\n"
        "Если спрашивают, какие есть напоминания, — покажи все (они общие для чата), списком: дата, время, что, кто поставил."
    )


async def _cancel_reminders(client: Client, message: Message, text: str) -> str:
    chat_id = message.chat.id
    mine = client.chats.chat_reminders(chat_id)
    numbers = await pick_reminders(text, [reminder_line(n, r) for n, r in enumerate(mine, 1)]) if mine else []
    # delete from the highest number down, so the lower numbers stay valid
    removed = [r for n in sorted(set(numbers), reverse=True) if (r := client.chats.delete_reminder(chat_id, n))]
    if not removed:
        return "\n\nТебя просят отменить напоминание, но подходящего нет — ничего не удалено. Так и скажи, не притворяйся."
    return f"\n\nТы удалила напоминания: {', '.join('«' + r['what'] + '»' for r in removed)}. Коротко подтверди."


async def _set_reminder(client: Client, message: Message, text: str) -> str:
    """Saves the reminder the message asks for; returns a hint for the persona's reply."""
    parsed = await parse_reminder(text)
    if not parsed:
        return "\n\nТебя просят что-то напомнить, но время непонятно или уже прошло. Переспроси, когда напомнить."
    at, what = parsed
    client.chats.add_reminder(message.chat.id, message.id, int(at.timestamp()), what, _sender_name(message))
    now = datetime.datetime.now(TIMEZONE)
    when = f"в {at:%H:%M}" if at.date() == now.date() else f"{at:%d.%m} в {at:%H:%M}"
    # the model does not know the current time, so "через 5 минут" vs "в 20:00" confused it
    return (
        f"\n\nСейчас {now:%H:%M}. Ты только что поставила напоминание: «{what}», {when}. "
        "Ответь только на последнее сообщение: коротко подтверди в своём стиле, что напомнишь, и когда. "
        "Не продолжай прошлые темы чата."
    )


async def reminder_loop(client: Client) -> None:
    """Sends due reminders as a reply to the message that asked for them. Started from app.py."""
    while True:
        await asyncio.sleep(30)
        for r in client.chats.pop_due_reminders(int(time.time())):
            try:
                await _send_reminder(client, r)
            except Exception as e:
                logger.error("reminder error: %s", e)


async def _send_reminder(client: Client, r: dict) -> None:
    persona_key = client.chats.get_persona(r["chat_id"]) or client.default_persona
    who = r.get("who") or "собеседник"
    # this is a timer, not a message: without saying so the model answered it like someone spoke to it
    situation = (
        f"[Сработал твой таймер — это не сообщение от человека.] Раньше {who} попросил(а) тебя напомнить: «{r['what']}». "
        f"Напиши {who} это напоминание первой, коротко, в своём стиле."
    )
    text = await ask_text(situation, state.get_system(persona_key))
    if text == FALLBACK:
        text = f"⏰ {r['what']}"
    try:
        sent = await client.send_message(r["chat_id"], text, reply_to_message_id=r["msg_id"])
    except Exception:  # the asking message was deleted
        sent = await client.send_message(r["chat_id"], text)
    _remember(client, r["chat_id"], sent.id, "assistant", text)
