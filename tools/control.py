"""Full computer control: mouse, keyboard, windows, files, commands and power.

Anything risky asks the user first through tools.ask_permission().
"""
import os
import platform
import shutil
import subprocess
import time
from pathlib import Path

import tools
from tools import tool
from tools import extras

IS_WINDOWS = platform.system() == "Windows"


def _gui():
    import pyautogui
    pyautogui.FAILSAFE = True       # slam the mouse into a screen corner to stop Jarvis
    pyautogui.PAUSE = 0.05
    return pyautogui


def _to_screen(x, y):
    """Convert coordinates from the (downscaled) screenshot to real screen pixels."""
    s = extras.LAST_SCALE
    return int(round(x * s)), int(round(y * s))


# ── Mouse & keyboard ─────────────────────────────────────────────────────────
@tool("Click on the screen. Coordinates are pixels in the most recent look_at_screen "
      "screenshot. Always look at the screen first, and look again afterwards to check.",
      x=("integer", "X position in the screenshot"),
      y=("integer", "Y position in the screenshot"),
      button=("string", "'left' (default), 'right' or 'middle'", False),
      double=("boolean", "Double-click (e.g. to open an item)", False))
def click(x, y, button="left", double=False):
    g = _gui()
    sx, sy = _to_screen(x, y)
    g.click(sx, sy, clicks=2 if double else 1, interval=0.08, button=button)
    time.sleep(0.4)
    return f"Clicked {button} at ({x}, {y})."


@tool("Type text into whatever has keyboard focus (works with any language).",
      text=("string", "The text to type"),
      press_enter=("boolean", "Press Enter afterwards", False))
def type_text(text, press_enter=False):
    import pyperclip
    g = _gui()
    old = None
    try:
        old = pyperclip.paste()
    except Exception:
        pass
    pyperclip.copy(text)
    g.hotkey("ctrl", "v")
    time.sleep(0.2)
    if press_enter:
        g.press("enter")
    if old is not None:
        time.sleep(0.2)
        pyperclip.copy(old)
    return "Typed the text."


@tool("Press a key or keyboard shortcut, e.g. 'enter', 'ctrl+s', 'alt+tab', 'win+d', "
      "'ctrl+shift+esc', 'f5'.",
      keys=("string", "Keys joined with +"),
      times=("integer", "How many times to press (default 1)", False))
def press_keys(keys, times=1):
    g = _gui()
    parts = [k.strip().lower() for k in keys.replace(" ", "").split("+") if k.strip()]
    alias = {"win": "winleft", "windows": "winleft", "control": "ctrl", "escape": "esc",
             "return": "enter", "del": "delete"}
    parts = [alias.get(p, p) for p in parts]
    for _ in range(max(1, int(times))):
        g.hotkey(*parts) if len(parts) > 1 else g.press(parts[0])
        time.sleep(0.1)
    return f"Pressed {keys}."


@tool("Scroll the mouse wheel where the mouse is (positive = up, negative = down).",
      amount=("integer", "Number of notches, e.g. -5 to scroll down"))
def scroll(amount):
    _gui().scroll(int(amount) * 120)
    return f"Scrolled {amount}."


# ── Windows ──────────────────────────────────────────────────────────────────
def _windows():
    import pygetwindow as gw
    return [w for w in gw.getAllWindows() if w.title.strip()]


def _find_window(title):
    matches = [w for w in _windows() if title.lower() in w.title.lower()]
    if not matches:
        raise ValueError(f"No open window matching '{title}'.")
    return matches[0]


@tool("List the titles of open windows.")
def list_windows():
    titles = sorted({w.title for w in _windows()})
    return titles or "No windows found."


@tool("Bring a window to the front, or minimize, maximize or restore it.",
      title=("string", "Words from the window's title, e.g. 'Excel' or 'Chrome'"),
      action=("string", "'focus' (default), 'minimize', 'maximize' or 'restore'", False))
def manage_window(title, action="focus"):
    w = _find_window(title)
    if action == "minimize":
        w.minimize()
    elif action == "maximize":
        w.maximize()
    elif action == "restore":
        w.restore()
    else:
        if w.isMinimized:
            w.restore()
        try:
            w.activate()
        except Exception:
            _gui().press("alt")   # Windows sometimes needs a key press before focus changes
            w.activate()
    return f"{action.capitalize()}d '{w.title}'."


@tool("Close an open window (the app may ask to save first).",
      title=("string", "Words from the window's title"))
def close_window(title):
    w = _find_window(title)
    if not tools.ask_permission(f"Close the window '{w.title}'?"):
        return "The user said no."
    w.close()
    return f"Closed '{w.title}'."


@tool("Force-quit a program by its process name, e.g. 'chrome', 'excel', 'spotify'. "
      "Unsaved work is lost, so prefer close_window.",
      name=("string", "Program name"))
def kill_app(name):
    exe = name.lower().replace(".exe", "") + ".exe"
    if not tools.ask_permission(f"Force-quit {exe}? Any unsaved work will be lost."):
        return "The user said no."
    r = subprocess.run(["taskkill", "/IM", exe, "/F"], capture_output=True, text=True)
    return (r.stdout or r.stderr).strip()


# ── Files ────────────────────────────────────────────────────────────────────
def _path(p):
    p = os.path.expandvars(os.path.expanduser(p))
    return Path(p)


@tool("Create, copy, move, rename or delete files and folders. Deleting sends to the Recycle "
      "Bin. Paths can start with ~ for the user's home folder, e.g. '~/Desktop/Reports'.",
      action=("string", "'create_folder', 'copy', 'move', 'rename' or 'delete'"),
      path=("string", "The file or folder to act on"),
      destination=("string", "Target path for copy/move, or the new name for rename", False))
def manage_files(action, path, destination=None):
    src = _path(path)
    if action == "create_folder":
        src.mkdir(parents=True, exist_ok=True)
        return f"Folder ready: {src}"
    if not src.exists():
        return f"Not found: {src}"
    if action == "delete":
        if not tools.ask_permission(f"Move '{src}' to the Recycle Bin?"):
            return "The user said no."
        from send2trash import send2trash
        send2trash(str(src))
        return f"Moved to the Recycle Bin: {src.name}"
    if not destination:
        return "I need a destination."
    if action == "rename":
        dst = src.with_name(destination)
    else:
        dst = _path(destination)
        if dst.is_dir():
            dst = dst / src.name
    if dst.exists():
        return f"Something already exists at {dst}; I didn't overwrite it."
    if action == "copy":
        shutil.copytree(src, dst) if src.is_dir() else shutil.copy2(src, dst)
        return f"Copied to {dst}"
    if action in ("move", "rename"):
        shutil.move(str(src), str(dst))
        return f"{'Renamed' if action == 'rename' else 'Moved'} to {dst}"
    return "Unknown file action."


# ── Commands, clipboard and power ────────────────────────────────────────────
@tool("Run a PowerShell command and return its output. Use for anything the other tools "
      "can't do (Wi-Fi info, installed programs, IP address, disk space...). The user is "
      "always asked to approve the exact command first.",
      command=("string", "The PowerShell command"),
      reason=("string", "One short sentence explaining what it does, shown to the user"))
def run_command(command, reason):
    if not tools.ask_permission(f"Run this command?\n{command}\n({reason})"):
        return "The user said no."
    shell = ["powershell", "-NoProfile", "-Command", command] if IS_WINDOWS else ["bash", "-c", command]
    try:
        r = subprocess.run(shell, capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        return "The command took too long and was stopped."
    out = (r.stdout + ("\n" + r.stderr if r.stderr else "")).strip()
    return out[:6000] or f"Done (exit code {r.returncode})."


@tool("Read or set the clipboard.",
      action=("string", "'read' or 'write'"),
      text=("string", "Text to put on the clipboard when writing", False))
def clipboard(action, text=""):
    import pyperclip
    if action == "write":
        pyperclip.copy(text)
        return "Copied to the clipboard."
    return pyperclip.paste()[:6000] or "The clipboard is empty."


@tool("Lock, sleep, restart or shut down the PC.",
      action=("string", "'lock', 'sleep', 'restart' or 'shutdown'"))
def power(action):
    if not IS_WINDOWS:
        return "Power controls only work on Windows."
    if action == "lock":
        import ctypes
        ctypes.windll.user32.LockWorkStation()
        return "Locked."
    if not tools.ask_permission(f"Really {action} the computer now?"):
        return "The user said no."
    cmds = {"sleep": "rundll32.exe powrprof.dll,SetSuspendState 0,1,0",
            "restart": "shutdown /r /t 5", "shutdown": "shutdown /s /t 5"}
    if action not in cmds:
        return "Unknown power action."
    subprocess.Popen(cmds[action], shell=True)
    return f"{action.capitalize()} in a few seconds."


@tool("Set the screen brightness (laptops and some monitors).",
      level=("integer", "0-100"))
def set_brightness(level):
    import screen_brightness_control as sbc
    sbc.set_brightness(max(0, min(100, int(level))))
    return f"Brightness set to {level}%."
