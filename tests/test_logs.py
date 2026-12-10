import asyncio
import logging
import os
import sys
import tempfile

# app.py makes data/logs/ in the working folder: keep it out of the repo
sys.path.insert(0, os.getcwd())
os.environ["BOTS"] = '{"alpha": "t1", "beta": "t2"}'
os.environ.setdefault("API_ID", "1")
os.chdir(tempfile.mkdtemp())

import app  # noqa: E402

log = logging.getLogger("t")


async def say(name: str):
    log.warning("from %s", name)


async def bot(name: str):
    app.current_bot.set(name)
    await asyncio.create_task(say(name))  # a child task, like Pyrogram's workers, keeps the name


async def main():
    await asyncio.gather(bot("alpha"), bot("beta"))


log.warning("startup")
asyncio.run(main())
for h in logging.getLogger().handlers:
    h.flush()

read = lambda b: open(f"data/logs/{b}.log", encoding="utf-8").read()
assert "from alpha" in read("alpha") and "from beta" not in read("alpha")
assert "from beta" in read("beta") and "from alpha" not in read("beta")
assert "startup" in read("app") and "from" not in read("app")
