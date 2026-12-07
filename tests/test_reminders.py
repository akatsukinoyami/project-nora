"""Run: python -m tests.test_reminders"""
import os
import tempfile

from utils.chats import Chats
from utils.reminders import REMIND_RE

assert REMIND_RE.search("Аква, напомни через 5 часов полить цветы")
assert REMIND_RE.search("Remind me tomorrow")
assert not REMIND_RE.search("это напоминает мне")  # whole word only

c = Chats(os.path.join(tempfile.mkdtemp(), "c.json"))
c.add_reminder(1, 10, 100, "a")
c.add_reminder(1, 11, 200, "b")
assert c.pop_due_reminders(150) == [{"chat_id": 1, "msg_id": 10, "at": 100, "what": "a", "who": ""}]
assert c.pop_due_reminders(150) == []
assert Chats(c.path).pop_due_reminders(300)[0]["what"] == "b"  # survives a restart

print("ok")
