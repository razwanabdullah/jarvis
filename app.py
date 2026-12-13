"""Jarvis desktop app: the HUD window.

Run:  python app.py      (or double-click run.bat)
"""
import ctypes
import itertools
import json
import os
import platform
import threading
import time

if platform.system() == "Windows":
    try:  # real pixel coordinates, so screenshots and clicks line up on scaled displays
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass

import webview

import config


class Api:
    """Methods here can be called from the HUD's JavaScript (pywebview.api.*)."""

    def __init__(self):
        self._window = None
        self._lock = threading.Lock()
        self._brain = None
        self._wake = None
        self._weather = None
        self._key_ok = bool(os.getenv("ANTHROPIC_API_KEY"))
        self._pending = {}
        self._ids = itertools.count(1)

    # ── talking to the HUD ───────────────────────────────────────────────────
    def _emit(self, type_, **data):
        if self._window:
            payload = json.dumps({"type": type_, **data}, ensure_ascii=False, default=str)
            try:
                self._window.evaluate_js(f"window.jarvis && jarvis.on({payload})")
            except Exception:
                pass

    def _state(self, s):
        self._emit("state", state=s)

    def _say(self, text):
        import voice
        self._emit("message", role="jarvis", text=text)
        self._state("speaking")
        voice.speak(text)
        self._state("idle")

    # ── called from JavaScript ───────────────────────────────────────────────
    def ready(self):
        threading.Thread(target=self._startup, daemon=True).start()
        return {"name": config.ASSISTANT_NAME, "user": config.USER_NAME, "model": config.MODEL,
                "voice": config.SPEAK_REPLIES, "key_ok": self._key_ok}

    def send_text(self, text):
        text = (text or "").strip()
        if text:
            threading.Thread(target=self._handle, args=(text, False), daemon=True).start()

    def start_listening(self):
        threading.Thread(target=self._listen, daemon=True).start()

    def answer_permission(self, pid, allowed):
        item = self._pending.get(int(pid))
        if item:
            item["allowed"] = bool(allowed)
            item["event"].set()

    def toggle_voice(self):
        config.SPEAK_REPLIES = not config.SPEAK_REPLIES
        return config.SPEAK_REPLIES

    def get_status(self):
        from tools.pc import system_status
        status = system_status()
        status["weather"] = self._weather
        status["wake"] = ("listening for 'Hey Jarvis'" if self._wake and self._wake.running
                          else (self._wake.error if self._wake and self._wake.error else "off"))
        return status

    # ── behind the scenes ────────────────────────────────────────────────────
    def _ask_permission(self, question):
        """Show a Yes/No card in the HUD and wait (up to 2 minutes) for the answer."""
        import voice
        pid = next(self._ids)
        item = {"event": threading.Event(), "allowed": False}
        self._pending[pid] = item
        self._emit("permission", id=pid, text=question)
        self._state("waiting")
        threading.Thread(target=voice.speak, args=("I need your approval for this one, sir.",),
                         daemon=True).start()
        item["event"].wait(timeout=120)
        self._pending.pop(pid, None)
        self._emit("permission_done", id=pid, allowed=item["allowed"])
        self._state("thinking")
        return item["allowed"]

    def _startup(self):
        if not self._key_ok:
            self._emit("message", role="system",
                       text="No Anthropic API key found. Copy .env.example to .env, paste your "
                            "key after ANTHROPIC_API_KEY=, then restart Jarvis.")
            return
        from brain import Brain
        import tools
        from tools import pc
        tools.permission_handler = self._ask_permission
        from wake import WakeWord
        self._brain = Brain()
        pc.announce = lambda t: threading.Thread(target=self._say, args=(t,), daemon=True).start()
        threading.Thread(target=self._weather_loop, daemon=True).start()
        self._wake = WakeWord(on_wake=self._listen)
        self._wake.start()
        if config.BRIEFING_ON_START:
            self._handle("Good morning. Give me my briefing.", False)
        else:
            self._say(f"Online and ready, {config.USER_NAME}.")

    def _weather_loop(self):
        from tools.briefing import get_weather
        while True:
            try:
                self._weather = get_weather()
            except Exception:
                pass
            time.sleep(900)

    def _listen(self):
        import voice
        if not self._brain or not self._lock.acquire(blocking=False):
            return
        try:
            if self._wake:
                self._wake.pause()
            self._state("listening")
            try:
                text = voice.listen()
            except Exception as exc:
                self._emit("message", role="system", text=f"Microphone problem: {exc}")
                text = None
            if not text:
                self._emit("notice", text="I didn't catch that.")
                self._state("idle")
                return
            self._emit("message", role="user", text=text)
            self._respond(text)
        finally:
            self._lock.release()
            if self._wake and self._wake.running:
                self._wake.resume()

    def _handle(self, text, from_voice):
        if not self._brain:
            return
        with self._lock:
            if self._wake:
                self._wake.pause()
            if not from_voice:
                self._emit("message", role="user", text=text)
            self._respond(text)
            if self._wake and self._wake.running:
                self._wake.resume()

    def _respond(self, text):
        self._state("thinking")
        try:
            reply = self._brain.ask(text, on_tool=lambda n, a: self._emit(
                "tool", name=n, args={k: v for k, v in (a or {}).items() if k != "content"}))
        except Exception as exc:
            self._emit("message", role="system", text=f"Something went wrong: {exc}")
            self._state("idle")
            return
        self._say(reply)


def main():
    api = Api()
    ui = config.BASE_DIR / "ui" / "index.html"
    window = webview.create_window(
        f"{config.ASSISTANT_NAME}", url=ui.as_uri(), js_api=api,
        width=1320, height=820, min_size=(1100, 700), background_color="#04070d")
    api._window = window
    webview.start()


if __name__ == "__main__":
    main()
