import re

from utils.config import LLM_WEB_TOOLS, RUNWARE_API_KEY

# "что ты умеешь", "какие команды", "помощь" — the persona then gets the real list below
HELP_RE = re.compile(r"(?i)что ты умеешь|что умеешь|какие (у тебя )?команды|список команд|(?<!\w)помощь(?!\w)|(?<!\w)help(?!\w)")


def help_text(bot_name: str | None) -> str:
    """What the bot can do, built from what is turned on. /help shows it; the persona retells it."""
    name = bot_name or "бот"
    lines = [
        "Как позвать:",
        f"• «{name}, ...» — по имени с запятой",
        "• ответить на моё сообщение или упомянуть меня",
        "• в личке — просто писать",
        "• в группе иногда отвечаю сама, без зова",
        "",
        "Что умею:",
        "• понимаю фото, стикеры, GIF и короткие видео",
    ]
    if LLM_WEB_TOOLS:
        lines.append("• ищу в интернете и читаю ссылки — просто спроси или кинь ссылку")
    if RUNWARE_API_KEY:
        lines.append("• «нарисуй ...» — рисую картинку")
    lines += [
        "• «напомни через 5 часов полить цветы» — напоминание",
        "• «покажи напоминания», «отмени напоминание про ...»",
        "",
        "Команды:",
        "/help — эта справка",
        "/ping — проверить, живая ли я",
        "/persona — кто я сейчас, /personas — все персоны",
        "/timer set <когда и что>, /timer list, /timer del <номер> — напоминания",
        "/clear — забыть историю этого чата (в группе — админ)",
        "/lore — что я помню о чате и людях, /lore clear — стереть (в группе — админ)",
        "/id — id чата и пользователя",
        "Админам: /allow, /deny, /persona_set <имя>",
    ]
    return "\n".join(lines)
