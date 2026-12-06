"""Run: python -m tests.test_draw"""
import os
import tempfile

from utils.chats import Chats
from utils.draw import DRAW_RE

assert DRAW_RE.search("Аква, нарисуй кота")
assert DRAW_RE.search("Draw me a dragon")
assert not DRAW_RE.search("перерисуйка")  # whole word only
assert not DRAW_RE.search("привет")

chats = Chats(os.path.join(tempfile.mkdtemp(), "db.json"))
assert chats.take_draw(1, 2) and chats.take_draw(1, 2)
assert not chats.take_draw(1, 2)  # limit hit
assert chats.take_draw(2, 2)  # other chat has its own limit
chats._chat(1)["draws"]["date"] = "2000-01-01"
assert chats.take_draw(1, 2)  # new day resets
print("ok")
