"""Run: python -m tests.test_format"""
from types import SimpleNamespace

from pyrogram import enums
from pyrogram.types import MessageEntity
from pyrogram.types.messages_and_media.message import Str

from utils.ai import _msg_text


def msg(text, entities):
    return SimpleNamespace(text=Str(text).init(entities), caption=None)


E = enums.MessageEntityType
text = 'Он сказал "привет" и жирно, а тут секрет'
ents = [
    MessageEntity(type=E.BOLD, offset=21, length=5),
    MessageEntity(type=E.SPOILER, offset=34, length=6),
]
assert _msg_text(msg(text, ents)) == 'Он сказал "привет" и <b>жирно</b>, а тут <spoiler>секрет</spoiler>', _msg_text(msg(text, ents))
assert _msg_text(msg("plain", None)) == "plain"
assert _msg_text(SimpleNamespace(text=None, caption=None)) == ""
print("ok")
