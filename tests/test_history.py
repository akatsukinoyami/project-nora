"""Run: python -m tests.test_history"""
import os
import tempfile

from utils.chats import HISTORY_KEEP, HISTORY_MAX, Chats

chats = Chats(os.path.join(tempfile.mkdtemp(), "db.json"))
for i in range(1, HISTORY_MAX + 1):
    assert chats.add_history(1, i, "user", f"m{i}") == []
dropped = chats.add_history(1, HISTORY_MAX + 1, "user", "last")
assert [d["text"] for d in dropped] == [f"m{i}" for i in range(1, HISTORY_MAX + 2 - HISTORY_KEEP)]
history = chats.get_history(1)
assert len(history) == HISTORY_KEEP and history[-1]["text"] == "last"
chats.set_summary(1, "s")
assert Chats(chats.path).get_summary(1) == "s"  # persisted
chats.merge_lore(1, "тестовый чат", {"7": {"name": "Аня", "lore": "любит котов"}})
chats.merge_lore(1, None, {"8": {"name": "Боря", "lore": "водит"}})
chats.clear_history(1)
lore = Chats(chats.path).get_lore(1)  # persisted, and /clear keeps lore
assert lore["chat"] == "тестовый чат" and set(lore["users"]) == {"7", "8"}
chats.add_history(1, 100, "user", "привет", uid=8, name="Боря")
assert chats.get_history(1)[-1]["uid"] == "8"
assert chats.get_history(1, skip={100}) == []  # the trigger goes into the target turn, not the history
chats.clear_lore(1)
assert chats.get_lore(1) == {}
print("ok")
