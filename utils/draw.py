import asyncio
import base64
import json
import re
import urllib.error
import urllib.request
import uuid

from utils.config import RUNWARE_API_KEY

DRAW_RE = re.compile(r"(?i)(?<!\w)(нарисуй|изобрази|draw)(?!\w)")

_URL = "https://api.runware.ai/v1"


def _request(prompt: str) -> bytes:
    task = {
        "taskType": "imageInference",
        "taskUUID": str(uuid.uuid4()),
        "model": "runware:100@1",  # FLUX.1 schnell, works on free credit; Klein ("bfl:flux@3-image-klein") needs a $20 top-up
        "positivePrompt": prompt,
        "width": 1024,
        "height": 1024,
        "steps": 4,
        "numberResults": 1,
        "outputType": "base64Data",
        "outputFormat": "JPG",
        "safety": {"blockContent": True},  # refuse NSFW prompts up front (not billed)
    }
    req = urllib.request.Request(
        _URL,
        data=json.dumps([task]).encode(),
        headers={"Authorization": f"Bearer {RUNWARE_API_KEY}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            body = json.load(resp)
    except urllib.error.HTTPError as e:
        body = json.loads(e.read() or b"{}")
    if body.get("errors"):
        err = body["errors"][0]
        raise RuntimeError(f"{err.get('code')}: {err.get('message')}")
    return base64.b64decode(body["data"][0]["imageBase64Data"])


async def draw(prompt: str) -> bytes:
    """Generates one 1024x1024 JPEG with FLUX.1 schnell on Runware."""
    return await asyncio.to_thread(_request, prompt)
