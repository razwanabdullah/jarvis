"""Tools that control the Windows PC: apps, websites, files, timers, volume."""
import ctypes
import difflib
import os
import platform
import subprocess
import threading
import time
import urllib.parse
import webbrowser
from datetime import datetime
from pathlib import Path

import psutil

from tools import tool

IS_WINDOWS = platform.system() == "Windows"

# Friendly names -> what to launch
KNOWN_APPS = {
    "notepad": "notepad", "calculator": "calc", "paint": "mspaint",
    "file explorer": "explorer", "explorer": "explorer", "files": "explorer",
    "command prompt": "cmd", "terminal": "wt", "task manager": "taskmgr",
    "settings": "ms-settings:", "control panel": "control",
    "chrome": "chrome", "google chrome": "chrome", "edge": "msedge",
    "word": "winword", "excel": "excel", "powerpoint": "powerpnt", "outlook": "outlook",
    "vs code": "code", "visual studio code": "code", "android studio": "studio64",
    "spotify": "spotify:", "whatsapp": "whatsapp:", "camera": "microsoft.windows.camera:",
    "clock": "ms-clock:", "calendar": "outlookcal:", "mail": "outlookmail:",
}

# Set by main.py so timers can speak when they ring.
announce = print


def _start(target):
    if IS_WINDOWS:
        subprocess.Popen(["cmd", "/c", "start", "", target], shell=False,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        subprocess.Popen(["xdg-open", target])


def _start_menu_shortcuts():
    roots = [Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
             Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs"]
    shortcuts = {}
    for root in roots:
        if root.exists():
            for p in root.rglob("*.lnk"):
                shortcuts[p.stem.lower()] = p
    return shortcuts


@tool("Open an application on the PC, e.g. 'notepad', 'chrome', 'excel', 'spotify'.",
      name=("string", "The app's name as the user said it"))
def open_app(name):
    key = name.lower().strip()
    if key in KNOWN_APPS:
        _start(KNOWN_APPS[key])
        return f"Opened {name}."
    shortcuts = _start_menu_shortcuts()
    match = difflib.get_close_matches(key, shortcuts.keys(), n=1, cutoff=0.55)
    if not match:  # try "contains" matching, e.g. "premiere" -> "adobe premiere pro"
        match = [k for k in shortcuts if key in k][:1]
    if match:
        os.startfile(shortcuts[match[0]]) if IS_WINDOWS else None
        return f"Opened {match[0]}."
    return f"I couldn't find an app called {name}."


@tool("Open a website, or search Google or YouTube.",
      target=("string", "A web address like 'bdjobs.com', or words to search for"),
      site=("string", "'google' (default) or 'youtube' when searching", False))
def open_website(target, site="google"):
    t = target.strip()
    if " " not in t and "." in t:
        url = t if t.startswith("http") else "https://" + t
    elif site == "youtube":
        url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(t)
    else:
        url = "https://www.google.com/search?q=" + urllib.parse.quote(t)
    webbrowser.open(url)
    return f"Opened {url}"


SEARCH_ROOTS = ["Desktop", "Documents", "Downloads", "OneDrive", "Pictures", "Videos", "Music"]


@tool("Search the user's Desktop, Documents, Downloads, OneDrive, Pictures, Videos and Music "
      "for files or folders whose names contain the given words.",
      query=("string", "Words from the file name, e.g. 'resume' or 'budget report'"))
def search_files(query, max_results=15):
    words = [w.lower() for w in query.split() if w]
    home = Path.home()
    results, scanned = [], 0
    for root in SEARCH_ROOTS:
        base = home / root
        if not base.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "node_modules"]
            for n in filenames + dirnames:
                scanned += 1
                if all(w in n.lower() for w in words):
                    results.append(str(Path(dirpath) / n))
                    if len(results) >= max_results:
                        return results
            if scanned > 60000:
                return results or "Search stopped early: too many files. Try more specific words."
    return results or f"No files found matching '{query}'."


@tool("Open a file or folder with its default program. Use a full path from search_files.",
      path=("string", "Full path to the file or folder"))
def open_file(path):
    p = Path(path)
    if not p.exists():
        return f"That file doesn't exist: {path}"
    if IS_WINDOWS:
        os.startfile(p)
    else:
        _start(str(p))
    return f"Opened {p.name}."


@tool("Set a countdown timer or reminder for later today.",
      minutes=("number", "How many minutes from now"),
      label=("string", "What the timer is for, e.g. 'tea' or 'call Hasan'", False))
def set_timer(minutes, label="your timer"):
    seconds = max(1, float(minutes) * 60)
    t = threading.Timer(seconds, lambda: announce(f"Sir, time's up: {label}."))
    t.daemon = True
    t.start()
    ring = datetime.fromtimestamp(time.time() + seconds).strftime("%I:%M %p")
    return f"Timer set for {minutes} minutes ({label}), ringing at {ring}."


# Windows media keys
_VK_VOLUME_MUTE, _VK_VOLUME_DOWN, _VK_VOLUME_UP = 0xAD, 0xAE, 0xAF


def _press(vk, times=1):
    for _ in range(times):
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)


@tool("Change the PC's sound volume.",
      action=("string", "'set', 'up', 'down' or 'mute' (mute toggles mute on and off)"),
      level=("integer", "Target volume 0-100 for 'set', or how much to change for up/down", False))
def set_volume(action, level=10):
    if not IS_WINDOWS:
        return "Volume control only works on Windows."
    action = action.lower()
    level = int(level)
    if action == "mute":
        _press(_VK_VOLUME_MUTE)
        return "Toggled mute."
    if action == "set":
        _press(_VK_VOLUME_DOWN, 50)          # each press is 2%
        _press(_VK_VOLUME_UP, max(0, min(100, level)) // 2)
        return f"Volume set to about {level}%."
    if action in ("up", "down"):
        _press(_VK_VOLUME_UP if action == "up" else _VK_VOLUME_DOWN, max(1, level // 2))
        return f"Volume {action} by about {level}%."
    return "Unknown volume action."


@tool("Get the time, date, battery level, CPU and memory use of the PC.")
def system_status():
    info = {"time": datetime.now().strftime("%I:%M %p"),
            "date": datetime.now().strftime("%A %d %B %Y"),
            "cpu_percent": psutil.cpu_percent(interval=0.3),
            "memory_percent": psutil.virtual_memory().percent}
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    if battery:
        info["battery_percent"] = round(battery.percent)
        info["charging"] = battery.power_plugged
    return info
