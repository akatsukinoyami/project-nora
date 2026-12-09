import functools
from pyrogram import Client, filters
from pyrogram.enums import ChatAction
from pyrogram.types import Message


def _file_unique_ids(msg: Message) -> list[str]:
    for attr in ("photo", "sticker", "animation", "video", "document", "audio", "voice", "video_note"):
        obj = getattr(msg, attr, None)
        if obj and (fuid := getattr(obj, "file_unique_id", None)):
            return [fuid]
    return []

from utils import state, media_cache
from utils.ai import _sender_name, ask_text, lore_text, parse_reminder
from utils.config import ALLOWED_USERS
from utils.help import help_text
from utils.reminders import reminder_line


def _is_admin(message: Message) -> bool:
    return bool(message.from_user and message.from_user.id in ALLOWED_USERS)


def _system(client: Client, chat_id: int) -> str:
    return state.get_system(client.chats.get_persona(chat_id) or client.default_persona)


def _persona_key(client: Client, chat_id: int) -> str:
    return client.chats.get_persona(chat_id) or client.default_persona


async def _reply_in_character(client: Client, message: Message, situation: str):
    await client.send_chat_action(message.chat.id, ChatAction.TYPING)
    text = await ask_text(situation, _system(client, message.chat.id))
    await message.reply(text)


def admin(func):
    @functools.wraps(func)
    async def wrapper(client: Client, message: Message):
        if not _is_admin(message):
            await _reply_in_character(
                client, message,
                "Кто-то без прав попытался использовать команду администратора. Откажи ему с юмором — что-то вроде 'ты даже не гражданин'. Коротко."
            )
            return
        return await func(client, message)
    return wrapper


@Client.on_message(filters.command("ping"))
async def on_ping(client: Client, message: Message):
    await _reply_in_character(client, message, "Пользователь проверяет, живой ли ты. Ответь очень коротко.")


@Client.on_message(filters.command("allow"))
@admin
async def on_allow(client: Client, message: Message):
    client.chats.allow(message.chat.id)
    await _reply_in_character(client, message, "Администратор только что добавил этот чат в разрешённые — теперь ты можешь здесь общаться. Отреагируй коротко.")


@Client.on_message(filters.command("deny"))
@admin
async def on_deny(client: Client, message: Message):
    client.chats.deny(message.chat.id)
    await _reply_in_character(client, message, "Администратор только что убрал этот чат из разрешённых — ты больше не будешь здесь отвечать. Попрощайся коротко.")


@Client.on_message(filters.command("persona"))
async def on_persona(client: Client, message: Message):
    key = _persona_key(client, message.chat.id)
    name = state.get_name(key)
    description = state.get_description(key)
    await _reply_in_character(
        client, message,
        f"Представься одной фразой: 'Я — {name}, {description}' — и добавь что-то от себя в своём стиле. Очень коротко."
    )


@Client.on_message(filters.command("personas"))
async def on_personas(_: Client, message: Message):
    lines = [f"• {state.get_name(k)}\n    {desc}" for k, desc in state.list_personas()]
    await message.reply("\n\n".join(lines))


@Client.on_message(filters.command("chats") & filters.private)
@admin
async def on_chats(client: Client, message: Message):
    await client.send_document(message.chat.id, client.chats.path, reply_to_message_id=message.id)


@Client.on_message(filters.command("debug_vision") & filters.private)
@admin
async def on_debug_vision(client: Client, message: Message):
    client.debug_vision = not client.debug_vision
    await message.reply(f"Vision debug: {'on' if client.debug_vision else 'off'}")


@Client.on_message(filters.command("persona_set"))
@admin
async def on_persona_set(client: Client, message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.reply("Использование: /persona_set <ключ>")
        return

    key = state.resolve_key(args[1].strip())
    if key is None:
        available = [state.get_name(k) for k, _ in state.list_personas()]
        await message.reply(f"Персона не найдена.\nДоступные: {', '.join(available)}")
        return

    client.chats.set_persona(message.chat.id, key)
    new_system = state.get_system(key)
    await client.send_chat_action(message.chat.id, ChatAction.TYPING)
    text = await ask_text(f"Тебя только что переключили на персону {state.get_name(key)}. Представься коротко.", new_system)
    await message.reply(text)


@Client.on_message(filters.command("reload_cache") & filters.private)
@admin
async def on_reload_cache(_: Client, message: Message):
    media_cache.init()
    await message.reply(f"Cache reloaded: {len(media_cache._data)} entries")


@Client.on_message(filters.command("id"))
async def on_id(client: Client, message: Message):
    lines = [f"Chat: `{message.chat.id}`"]

    if message.from_user:
        lines.append(f"User: `{message.from_user.id}`")
    if message.reply_to_message and message.reply_to_message.from_user:
        reply_user = message.reply_to_message.from_user
        lines.append(f"Reply user: `{reply_user.id}`")

    # collect file_unique_ids — handle media group via reply or current message
    fuids: list[str] = []
    source = message.reply_to_message or message
    if source.media_group_id:
        try:
            group = await client.get_media_group(source.chat.id, source.id)
            for m in group:
                fuids.extend(_file_unique_ids(m))
        except Exception:
            fuids.extend(_file_unique_ids(source))
    else:
        fuids.extend(_file_unique_ids(source))

    if fuids:
        fuid_lines = []
        for f in fuids:
            entry = f"  - `{f}`"
            desc = media_cache.get(f)
            if desc:
                entry += f": {desc}"
            fuid_lines.append(entry)
        lines.append("File unique id(s):\n" + "\n".join(fuid_lines))

    await message.reply("\n".join(lines))


@Client.on_message(filters.command("clear"))
async def on_clear(client: Client, message: Message):
    # in groups only admins: one person should not wipe everyone's context
    if not (_is_admin(message) or message.chat.type.value.startswith("private")):
        await message.reply("В группе историю чистит только админ.")
        return
    client.chats.clear_history(message.chat.id)
    await _reply_in_character(client, message, "Тебе только что стёрли память об этом чате — ты не помнишь, о чём здесь говорили. Отреагируй коротко.")


@Client.on_message(filters.command("lore"))
async def on_lore(client: Client, message: Message):
    chat_id = message.chat.id
    if len(message.command) > 1 and message.command[1].lower() == "clear":
        if not (_is_admin(message) or message.chat.type.value.startswith("private")):
            await message.reply("В группе лор чистит только админ.")
            return
        client.chats.clear_lore(chat_id)
        await message.reply("Лор этого чата стёрт.")
        return
    await message.reply(lore_text(client.chats.get_lore(chat_id)) or "Лора пока нет. Он появится, когда наберётся история.")


_TIMER_USAGE = (
    "/timer set <когда и что> — поставить, например: /timer set через 2 часа полить цветы\n"
    "/timer list — список напоминаний этого чата\n"
    "/timer del <номер> — удалить напоминание по номеру из list"
)


@Client.on_message(filters.command("timer"))
async def on_timer(client: Client, message: Message):
    args = message.text.split(maxsplit=2)
    action = args[1].lower() if len(args) > 1 else ""
    rest = args[2] if len(args) > 2 else ""
    chat_id = message.chat.id

    if action == "set" and rest:
        parsed = await parse_reminder(rest)
        if not parsed:
            await message.reply("Не поняла, когда напомнить. Пример: /timer set завтра в 9 позвонить маме")
            return
        at, what = parsed
        client.chats.add_reminder(chat_id, message.id, int(at.timestamp()), what, _sender_name(message))
        await message.reply(f"⏰ Напомню {at:%d.%m в %H:%M}: {what}")
    elif action == "list":
        mine = client.chats.chat_reminders(chat_id)
        lines = [reminder_line(n, r) for n, r in enumerate(mine, 1)]
        await message.reply("\n".join(lines) if lines else "Напоминаний нет.")
    elif action == "del" and rest.strip().isdigit():
        r = client.chats.delete_reminder(chat_id, int(rest))
        await message.reply(f"Удалила: {r['what']}" if r else "Нет такого номера. Смотри /timer list")
    else:
        await message.reply(_TIMER_USAGE)


@Client.on_message(filters.command("help"))
async def on_help(client: Client, message: Message):
    await message.reply(help_text(client.bot_name))
