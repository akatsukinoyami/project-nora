"""Read-only web view of the bots' memory files (data/*.json): lore, summary, history, reminders.

Run: python portal.py  → http://127.0.0.1:47613  (PORTAL_HOST / PORTAL_PORT / DATA_DIR to change)
No login: keep it on localhost and open it through an SSH tunnel.
"""
import datetime
import glob
import html
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse
from zoneinfo import ZoneInfo

DATA_DIR = os.environ.get("DATA_DIR", "data")
TIMEZONE = ZoneInfo(os.environ.get("TIMEZONE", "Europe/Kyiv"))  # same default as utils/config.py
e = html.escape

CSS = """
:root{color-scheme:light dark;--bg:#f6f5f2;--card:#fff;--fg:#1d1d1f;--mut:#6e6e73;--line:#e3e1dc;--acc:#7a5af8;--me:#efeaff}
@media(prefers-color-scheme:dark){:root{--bg:#141416;--card:#1e1e21;--fg:#ececf0;--mut:#9a9aa2;--line:#2e2e33;--acc:#a48bff;--me:#2a2340}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,sans-serif}
main{max-width:860px;margin:0 auto;padding:28px 18px 60px}a{color:var(--acc);text-decoration:none}a:hover{text-decoration:underline}
h1{font-size:24px;margin:0 0 4px}h2{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--mut);margin:28px 0 10px}
.sub{color:var(--mut);margin-bottom:18px}.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:10px}
.row{display:flex;justify-content:space-between;gap:12px;align-items:baseline}.tag{font-size:12px;color:var(--mut)}
.on{color:#2e9e5b}.off{color:var(--mut)}.who{font-weight:600}.pre{white-space:pre-wrap}
.msg{border-left:3px solid var(--line);padding:6px 12px;margin:6px 0;white-space:pre-wrap}.msg.me{border-color:var(--acc);background:var(--me);border-radius:0 8px 8px 0}
.empty{color:var(--mut);font-style:italic}
"""


def _files() -> dict[str, str]:
    """Bot name → path, only files that are chat memory (have "chats")."""
    out = {}
    for path in sorted(glob.glob(os.path.join(DATA_DIR, "*.json"))):
        try:
            with open(path, encoding="utf-8") as f:
                if "chats" in json.load(f):
                    out[os.path.splitext(os.path.basename(path))[0]] = path
        except (OSError, ValueError):
            pass
    return out


def _load(bot: str) -> dict | None:
    path = _files().get(bot)  # only known names: no path from the URL reaches open()
    if not path:
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _page(title: str, body: str) -> str:
    return f'<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title><style>{CSS}</style><main>{body}</main></html>'


def _index() -> str:
    parts = ["<h1>Память ботов</h1><div class='sub'>Только чтение</div>"]
    files = _files()
    if not files:
        parts.append(f"<div class='empty'>В {e(DATA_DIR)} нет файлов памяти.</div>")
    for bot in files:
        data = _load(bot) or {"chats": {}}
        parts.append(f"<h2>{e(bot)}</h2>")
        chats = sorted(data["chats"].items(), key=lambda kv: -len(kv[1].get("history", {})))
        for cid, c in chats:
            lore = c.get("lore") if isinstance(c.get("lore"), dict) else {}
            stats = f"лор: {len(lore.get('users', {}))} чел. · история: {len(c.get('history', {}))} · {'есть summary' if c.get('summary') else 'нет summary'}"
            state = "<span class='on'>● активен</span>" if c.get("is_active") else "<span class='off'>○ выключен</span>"
            parts.append(
                f"<a class='card row' href='/chat?bot={quote(bot)}&id={quote(cid)}'>"
                f"<span><span class='who'>{e(c.get('title') or cid)}</span><br><span class='tag'>{e(stats)}</span></span>"
                f"<span class='tag'>{state}<br>{e(c.get('persona') or 'персона по умолчанию')}</span></a>"
            )
    return _page("Память ботов", "".join(parts))


def _chat(bot: str, cid: str) -> str | None:
    data = _load(bot)
    c = data and data["chats"].get(cid)
    if c is None:
        return None
    users = data.get("users", {})
    lore = c.get("lore") if isinstance(c.get("lore"), dict) else {}
    empty = "<div class='empty'>пусто</div>"
    p = [f"<a href='/'>← все чаты</a><h1>{e(c.get('title') or cid)}</h1>",
         f"<div class='sub'>{e(bot)} · id {e(cid)} · {e(c.get('persona') or 'персона по умолчанию')}</div>"]

    p.append("<h2>Лор чата</h2>")
    p.append(f"<div class='card pre'>{e(lore['chat'])}</div>" if lore.get("chat") else empty)
    p.append("<h2>Лор людей</h2>")
    for uid, u in lore.get("users", {}).items():
        handle = users.get(uid, {}).get("username")
        p.append(f"<div class='card'><div class='row'><span class='who'>{e(u.get('name', uid))}</span>"
                 f"<span class='tag'>{'@' + e(handle) + ' · ' if handle else ''}{e(uid)}</span></div><div class='pre'>{e(u.get('lore', ''))}</div></div>")
    if not lore.get("users"):
        p.append(empty)

    p.append("<h2>Воспоминания (summary)</h2>")
    p.append(f"<div class='card pre'>{e(c['summary'])}</div>" if c.get("summary") else empty)

    p.append(f"<h2>История ({len(c.get('history', {}))})</h2>")
    for h in c.get("history", {}).values():
        me = h.get("role") == "assistant"
        p.append(f"<div class='msg{' me' if me else ''}'>{'<b>я:</b> ' if me else ''}{e(h.get('text', ''))}</div>")
    if not c.get("history"):
        p.append(empty)

    p.append("<h2>Напоминания</h2>")
    rem = sorted((r for r in data.get("reminders", []) if str(r.get("chat_id")) == cid), key=lambda r: r["at"])
    for r in rem:
        at = datetime.datetime.fromtimestamp(r["at"], TIMEZONE).strftime("%d.%m.%Y %H:%M")
        p.append(f"<div class='card row'><span>{e(r.get('what', ''))}</span><span class='tag'>{e(at)} · {e(r.get('who', ''))}</span></div>")
    if not rem:
        p.append(empty)
    return _page(c.get("title") or cid, "".join(p))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        body = _index() if url.path == "/" else _chat(q.get("bot", ""), q.get("id", "")) if url.path == "/chat" else None
        self.send_response(200 if body else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write((body or _page("Нет", "<a href='/'>← назад</a><h1>Не найдено</h1>")).encode())


if __name__ == "__main__":
    host, port = os.environ.get("PORTAL_HOST", "127.0.0.1"), int(os.environ.get("PORTAL_PORT", "47613"))
    print(f"portal: http://{host}:{port}")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
