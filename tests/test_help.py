"""Run: python -m tests.test_help"""
from utils.help import HELP_RE, help_text

assert HELP_RE.search("Аква, что ты умеешь?")
assert HELP_RE.search("какие у тебя команды")
assert not HELP_RE.search("я умею готовить")
assert "/timer" in help_text("Аква") and "«Аква, ...»" in help_text("Аква")

print("ok")
