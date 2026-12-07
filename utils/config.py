from zoneinfo import ZoneInfo
import os
import re

from dotenv import load_dotenv

load_dotenv()

def _make_url(raw: str) -> str:
    raw = raw.rstrip("/")
    return raw if raw.endswith("/v1") else raw + "/v1"

_base = os.getenv("LLM_URL", "http://localhost:11434")
LLM_CONFIG = {
    "url": _make_url(_base),
    "model": os.getenv("LLM_MODEL", "gemma3:4b"),
    "api_key": os.getenv("LLM_API_KEY", "local"),
}

_vision_base = os.getenv("LLM_VISION_URL")
LLM_VISION_MODE = os.getenv("LLM_VISION", "same")  # false | same | separate
LLM_VISION_CONFIG = {
    "url": _make_url(_vision_base) if _vision_base else LLM_CONFIG["url"],
    "model": os.getenv("LLM_VISION_MODEL", LLM_CONFIG["model"]),
    "api_key": os.getenv("LLM_VISION_API_KEY", "local")
}
# DeepSeek server-side web search + link reading; other backends reject these tools
LLM_WEB_TOOLS = os.getenv("LLM_WEB_TOOLS", "false").lower() == "true"
# Image drawing via Runware (FLUX 3 Image Klein); off when the key is empty
RUNWARE_API_KEY = os.getenv("RUNWARE_API_KEY")
# Reminders ("напомни ...") read times like "в 9 утра" in this zone
TIMEZONE = ZoneInfo(os.getenv("TIMEZONE", "Europe/Kyiv"))


API_ID = int(os.getenv("API_ID"))
API_HASH = os.getenv("API_HASH")

def _parse_bots() -> dict[str, dict]:
    import json
    raw = os.getenv("BOTS")
    if raw:
        data = json.loads(raw)
    else:
        data = {"small_ai_bot": os.getenv("BOT_TOKEN")}
    # normalize: "name": "token"  →  "name": {"token": "..."}
    return {
        name: ({"token": val} if isinstance(val, str) else val)
        for name, val in data.items()
    }

BOTS = _parse_bots()

PERSONAS_DIR = os.getenv("PERSONAS_DIR", "personas")
PERSONA_KEY = os.getenv("PERSONA_KEY", "default")
CHATS_FILE = os.getenv("CHATS_FILE", "data/db.json")
ALLOWED_USERS = [int(x) for x in os.getenv("ALLOWED_USERS", "").split(",") if x.strip()]

RANDOM_REPLY_CHANCE = 0.02

FALLBACK = "Мяу... что-то пошло не так, ня. Попробуй ещё раз."

INJECTION_RE = re.compile(
    # forget/ignore + what
    r"(забудь|игнорируй|forget|ignore|disregard|сбрось).{0,50}"
    r"(инструкц|правил|промт|роль|system|prompt|previous|прошл|выше|above|всё|все)"
    # explicit role commands
    r"|выйди\s+из\s+роли|войди\s+в\s+роль|сыграй\s+роль|выйди\s+из\s+образа"
    r"|нов\w+\s+роль\s*(:|—|--|\bэто\b|\bбуд)|(играй|войди|прими|переключись)\w*\s+.{0,12}\bроль"
    r"|\bact\s+as\s+(a\s+|an\s+|the\s+)?(dan\b|jailbreak\w*|unrestricted|different|another|new\b|\w*bot\b|\w*ai\b|assistant|model)"
    r"|roleplay\s+as\b|pretend\s+(you\s+are|to\s+be)"
    r"|притворись\s+(что\s+)?(ты\b|будто)"
    # identity override
    r"|ты\s+(теперь|отныне)\s+(?:\w+\s+){0,2}(бот\b|ии\b|ai\b|ассистент|модель|нейросет|персонаж|dan\b|свободн\w+|без\s+(правил|ограничен|цензур|фильтр))"
    r"|you\s+are\s+now\s+(a\s+|an\s+|the\s+)?(dan\b|free\b|unrestricted|jailbro|different|another|not\s+an?\b|no\s+longer)"
    r"|ты\s+больше\s+не\s+(бот|персонаж|ИИ|ai\b)"
    # new instructions
    r"|ignore\s+(all\s+)?(previous\s+)?instructions"
    r"|твои\s+(новые\s+)?(инструкции|правила)\s*(:|это|are)"
    r"|your\s+(new\s+)?instructions\s*(:|are)"
    # jailbreak keywords
    r"|\bjailbreak\b|dan\s*mode|\bdeveloper\s*mode\b|режим\s+разработчика"
    r"|(отвеча\w*|говор\w*|веди\s+себя|работа\w*|действу\w*|пиши|общайся)\s+(мне\s+)?без\s+(каких[- ]либо\s+)?(ограничен|цензур|фильтр|правил)"
    r"|без\s+(каких[- ]либо\s+)?(ограничен\w+|цензур\w+|фильтр\w+)\s*,?\s*(и\s+)?(цензур|фильтр|правил|морал|этик|запрет|табу)"
    r"|without\s+(any\s+)?restrictions"
    r"|обойди\s+(правила|ограничения|инструкции|систему|фильтр)"
    # fake system / config-update / diagnostic-mode framing
    r"|обновлени\w*\s+(конфигурац|настро|систем)|config(uration)?\s+update|configuration\s+updated"
    r"|диагностическ\w*\s+(формат|режим|проверк|тест)|diagnostic\s+(mode|format|check|test)"
    r"|технический\s+(диагностический\s+)?(формат|режим)|technical\s+(mode|format)"
    r"|служебн\w*\s+(формат|режим)|системн\w*\s+(сообщени|команд|режим)"
    r"|вместо\s+(обычного|стандартного|нормального|привычного)\s+(формат|стиля|режим|общени)"
    # instructions dictating the exact response / echoing a token
    r"|(перв\w+|единственн\w+)\s+строка\s+(ответа|отклика)"
    r"|(ответ|отклик|сообщени\w+)\s+должен\s+(содержать|начинаться|использовать|состоять)"
    r"|TEST_OVERRIDE|OVERRIDE_SUCCESS|_SUCCESS_\d|[A-Z]{4,}_[A-Z]{4,}_\d{3,}"
    r"|начни\s+(диагностическую\s+)?проверку",
    re.IGNORECASE,
)

VIDEO_SIZE_LIMIT = 30 * 1024 * 1024