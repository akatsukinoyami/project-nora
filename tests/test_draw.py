"""Run: python -m tests.test_draw"""
from utils.draw import DRAW_RE

assert DRAW_RE.search("Аква, нарисуй кота")
assert DRAW_RE.search("Draw me a dragon")
assert not DRAW_RE.search("перерисуйка")  # whole word only
assert not DRAW_RE.search("привет")

print("ok")
