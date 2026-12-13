"""Extra skills: long-term memory, seeing the screen, media keys."""
import base64
import io
import json
import platform
from datetime import datetime

import config
from tools import tool

IS_WINDOWS = platform.system() == "Windows"
MEMORY_FILE = config.DATA_DIR / "memory.json"
LAST_SCALE = 1.0   # screenshot pixels -> real screen pixels, used by click()


# ── Long-term memory ─────────────────────────────────────────────────────────
def load_memory():
    if MEMORY_FILE.exists():
        try:
            return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
    return []


def _save_memory(items):
    MEMORY_FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


@tool("Remember a fact about the user for future conversations (preferences, people, "
      "plans). Only use when the user asks you to remember something or clearly wants it kept.",
      fact=("string", "The fact, written as a short sentence"))
def remember(fact):
    items = load_memory()
    items.append({"fact": fact, "saved": datetime.now().strftime("%Y-%m-%d")})
    _save_memory(items)
    return f"Remembered: {fact}"


@tool("Forget a remembered fact.", fact=("string", "Words from the fact to forget"))
def forget(fact):
    items = load_memory()
    keep = [i for i in items if fact.lower() not in i["fact"].lower()]
    _save_memory(keep)
    removed = len(items) - len(keep)
    return f"Forgot {removed} item(s)." if removed else "I had nothing matching that."


# ── Seeing the screen ────────────────────────────────────────────────────────
@tool("Take a screenshot of the user's screen and look at it. Use when the user asks "
      "about what's on their screen, an error message, a chart, or 'look at this'.")
def look_at_screen():
    from PIL import ImageGrab
    global LAST_SCALE
    img = ImageGrab.grab(all_screens=False).convert("RGB")
    full_width = img.width
    img.thumbnail((1366, 1366))
    LAST_SCALE = full_width / img.width
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return {"__image__": base64.b64encode(buf.getvalue()).decode(),
            "text": f"Screenshot taken at {datetime.now():%I:%M %p}. It is {img.width}x{img.height} "
                    "pixels; use these coordinates with click()."}


# ── Media keys ───────────────────────────────────────────────────────────────
_MEDIA = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "stop": 0xB2}


@tool("Control whatever music or video is playing (Spotify, YouTube, etc.).",
      action=("string", "'play_pause', 'next', 'previous' or 'stop'"))
def media_control(action):
    if not IS_WINDOWS:
        return "Media keys only work on Windows."
    vk = _MEDIA.get(action)
    if vk is None:
        return "Unknown media action."
    import ctypes
    ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
    return f"Sent {action.replace('_', '/')}."
