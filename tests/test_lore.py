"""Run: python -m tests.test_lore"""
import os
import tempfile

from utils.ai import _history_messages, _images_of, _promt, lore_text
from utils.chats import Chats

lore = {"chat": "чат про котов", "users": {"7": {"name": "Аня", "lore": "любит котов"}, "8": {"name": "Боря", "lore": "водит"}}}
assert lore_text(lore) == "Чат: чат про котов\nАня: любит котов\nБоря: водит"

# the prompt gets the lore of every user, even of those not in the recent history
chats = Chats(os.path.join(tempfile.mkdtemp(), "db.json"))
chats.merge_lore(1, lore["chat"], lore["users"])
chats.add_history(1, 1, "user", "привет", uid=8, name="Боря")
first = _history_messages(chats, 1)[0]["content"]
assert "Боря: водит" in first and "Аня: любит котов" in first
assert _images_of(_promt("t")) == [] and _images_of(_promt("t", ["QUJD"])) == ["QUJD"]
print("ok")
