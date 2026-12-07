"""Run: python -m tests.test_reminders"""
import os
import tempfile

from utils.chats import Chats
from utils.reminders import CANCEL_RE, REMIND_RE, REMINDER_TALK_RE

assert REMIND_RE.search("Аква, напомни через 5 часов полить цветы")
assert REMIND_RE.search("Remind me tomorrow")
assert not REMIND_RE.search("это напоминает мне")  # whole word only

c = Chats(os.path.join(tempfile.mkdtemp(), "c.json"))
c.add_reminder(1, 10, 100, "a")
c.add_reminder(1, 11, 200, "b")
assert c.pop_due_reminders(150) == [{"chat_id": 1, "msg_id": 10, "at": 100, "what": "a", "who": ""}]
assert c.pop_due_reminders(150) == []
assert Chats(c.path).pop_due_reminders(300)[0]["what"] == "b"  # survives a restart

c = Chats(os.path.join(tempfile.mkdtemp(), "c.json"))
c.add_reminder(1, 12, 500, "late")
c.add_reminder(1, 13, 400, "early")
c.add_reminder(2, 14, 450, "other chat")
assert [r["what"] for r in c.chat_reminders(1)] == ["early", "late"]
assert c.delete_reminder(1, 3) is None and c.delete_reminder(1, 0) is None
assert c.delete_reminder(1, 2)["what"] == "late"
assert [r["what"] for r in c.chat_reminders(1)] == ["early"]
assert len(c.chat_reminders(2)) == 1

c.add_history(1, 1, "user", "hi")
c.set_summary(1, "s")
c.clear_history(1)
assert c.get_history(1) == [] and c.get_summary(1) is None
assert c.chat_reminders(1)  # clearing history keeps reminders

assert REMINDER_TALK_RE.search("Ладно, отмени напоминание про инвертор")
assert CANCEL_RE.search("Ладно, отмени напоминание про инвертор")
assert not REMIND_RE.search("Ладно, отмени напоминание про инвертор")  # goes to cancel, not set
assert not REMINDER_TALK_RE.search("привет, как дела")
assert REMINDER_TALK_RE.search("что у нас запланировано?")
assert REMINDER_TALK_RE.search("покажи таймеры")

print("ok")
