import datetime
import re

from utils.config import TIMEZONE

REMIND_RE = re.compile(r"(?i)(?<!\w)(напомни|напомнить|remind)(?!\w)")
# any talk about reminders: the persona gets the real list, so it does not make one up
REMINDER_TALK_RE = re.compile(r"(?i)напомин|напомн|таймер|заплан|расписан|remind|timer|schedul")
CANCEL_RE = re.compile(r"(?i)(?<!\w)(отмени\w*|удали\w*|убери|сотри|cancel\w*|delete|remove)(?!\w)")


def reminder_line(n: int, r: dict) -> str:
    at = datetime.datetime.fromtimestamp(r["at"], TIMEZONE)
    who = f" ({r['who']})" if r.get("who") else ""
    return f"{n}. {at:%d.%m %H:%M} — {r['what']}{who}"
