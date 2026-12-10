import json
import os

from pyrogram.types import Message

# History grows to MAX, then is cut to KEEP and the cut part is summarized.
# Cutting in chunks (not one-by-one) keeps the prompt prefix stable, so DeepSeek's prefix cache hits.
# Messages are mostly a word to a couple of sentences, so 200 is ~5-10k tokens.
HISTORY_MAX = 200
HISTORY_KEEP = 20


class Chats:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self._data = json.load(f)
        else:
            self._data = {}
        self._data.setdefault("chats", {})
        self._data.setdefault("users", {})

    def _save(self) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def _chat(self, chat_id: int) -> dict:
        return self._data["chats"].setdefault(str(chat_id), {})

    def is_allowed(self, chat_id: int) -> bool:
        return self._data["chats"].get(str(chat_id), {}).get("is_active", False)

    def allow(self, chat_id: int) -> None:
        self._chat(chat_id)["is_active"] = True
        self._save()

    def deny(self, chat_id: int) -> None:
        self._chat(chat_id)["is_active"] = False
        self._save()

    def get_persona(self, chat_id: int) -> str | None:
        return self._data["chats"].get(str(chat_id), {}).get("persona")

    def set_persona(self, chat_id: int, persona: str) -> None:
        self._chat(chat_id)["persona"] = persona
        self._save()

    def record_call(self, message: Message) -> None:
        if not message.from_user:
            return
        u = message.from_user
        chat = self._chat(message.chat.id)

        c = message.chat
        chat["title"] = c.title or f"{c.first_name or ''} {c.last_name or ''}".strip() or str(c.id)
        if c.username:
            chat["username"] = c.username
        if c.type.value.startswith("private"):
            chat.setdefault("is_active", True)

        uid = str(u.id)
        chat.setdefault("calls", {})[uid] = chat.get("calls", {}).get(uid, 0) + 1

        user = self._data["users"].setdefault(uid, {})
        if u.username:
            user["username"] = u.username
        user["name"] = f"{u.first_name or ''} {u.last_name or ''}".strip() or uid

        self._save()

    def add_history(
        self, chat_id: int, msg_id: int, role: str, text: str, uid: int | None = None, name: str = ""
    ) -> list[dict]:
        """Returns the messages cut from history (empty unless it overflowed). uid/name feed the lore."""
        history = self._chat(chat_id).setdefault("history", {})
        history[str(msg_id)] = {"role": role, "text": text}
        if uid:
            history[str(msg_id)].update(uid=str(uid), name=name)
        dropped = []
        if len(history) > HISTORY_MAX:
            while len(history) > HISTORY_KEEP:
                dropped.append(history.pop(next(iter(history))))
        self._save()
        return dropped

    def get_summary(self, chat_id: int) -> str | None:
        return self._data["chats"].get(str(chat_id), {}).get("summary")

    def set_summary(self, chat_id: int, summary: str) -> None:
        self._chat(chat_id)["summary"] = summary
        self._save()

    def get_lore(self, chat_id: int) -> dict:
        """{"chat": str, "users": {uid: {"name": str, "lore": str}}}; lore is per chat, never shared between chats."""
        lore = self._data["chats"].get(str(chat_id), {}).get("lore")
        return lore if isinstance(lore, dict) else {}  # old plain-text lore is dropped

    def merge_lore(self, chat_id: int, chat_lore: str | None, users: dict[str, dict]) -> None:
        """Sets the chat part (if given) and the given users; other users keep their lore."""
        lore = self._chat(chat_id)["lore"] = self.get_lore(chat_id)
        if chat_lore:
            lore["chat"] = chat_lore
        lore.setdefault("users", {}).update(users)
        self._save()

    def clear_lore(self, chat_id: int) -> None:
        self._chat(chat_id).pop("lore", None)
        self._save()

    def add_reminder(self, chat_id: int, msg_id: int, at: int, what: str, who: str = "") -> None:
        self._data.setdefault("reminders", []).append(
            {"chat_id": chat_id, "msg_id": msg_id, "at": at, "what": what, "who": who}
        )
        self._save()

    def chat_reminders(self, chat_id: int) -> list[dict]:
        """This chat's reminders, soonest first; /timer list numbers them in this order."""
        return sorted((r for r in self._data.get("reminders", []) if r["chat_id"] == chat_id), key=lambda r: r["at"])

    def delete_reminder(self, chat_id: int, number: int) -> dict | None:
        """Deletes reminder number `number` (from 1) of chat_reminders; None if there is no such number."""
        mine = self.chat_reminders(chat_id)
        if not 1 <= number <= len(mine):
            return None
        self._data["reminders"].remove(mine[number - 1])
        self._save()
        return mine[number - 1]

    def clear_history(self, chat_id: int) -> None:
        chat = self._chat(chat_id)
        chat.pop("history", None)
        chat.pop("summary", None)
        self._save()

    def pop_due_reminders(self, now: int) -> list[dict]:
        """Removes and returns reminders whose time has come (missed ones too, e.g. after a restart)."""
        all_ = self._data.get("reminders", [])
        due = [r for r in all_ if r["at"] <= now]
        if due:
            self._data["reminders"] = [r for r in all_ if r["at"] > now]
            self._save()
        return due

    def get_history(self, chat_id: int, skip: set[int] = frozenset()) -> list[dict]:
        history = self._data["chats"].get(str(chat_id), {}).get("history", {})
        return [h for k, h in history.items() if int(k) not in skip]
