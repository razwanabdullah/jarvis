"""Jarvis's ears and voice.

Listening: your microphone (sounddevice) -> Google's free speech recognition -> text.
Speaking:  text -> Microsoft neural voice (edge-tts) -> your speakers.
           Falls back to the built-in Windows voice if there's no internet.
"""
import array
import asyncio
import math
import os
import re
import tempfile
import threading

import config

_speak_lock = threading.Lock()


# ── Listening ────────────────────────────────────────────────────────────────
RATE = 16000
BLOCK = 1600                     # 0.1 s of audio per read


def _rms(chunk):
    samples = array.array("h")
    samples.frombytes(bytes(chunk))  # sounddevice returns a raw buffer, not bytes
    if not samples:
        return 0.0
    return math.sqrt(sum(x * x for x in samples) / len(samples))


def listen():
    """Record one phrase from the microphone and return it as text (or None)."""
    import sounddevice as sd
    import speech_recognition as sr

    frames, preroll = [], []
    with sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK) as mic:
        noise = sum(_rms(bytes(mic.read(BLOCK)[0])) for _ in range(4)) / 4      # 0.4 s calibration
        threshold = max(noise * 2.5, 350)
        started, silent, waited = False, 0, 0.0
        while True:
            chunk = bytes(mic.read(BLOCK)[0])
            loud = _rms(chunk) > threshold
            if not started:
                preroll = (preroll + [chunk])[-3:]
                waited += 0.1
                if loud:
                    started, frames = True, preroll[:]
                elif waited > 7:
                    return None                                # nobody spoke
            else:
                frames.append(chunk)
                silent = 0 if loud else silent + 1
                if silent >= 9 or len(frames) > 220:           # 0.9 s pause or 22 s max
                    break
    audio = sr.AudioData(b"".join(frames), RATE, 2)
    try:
        return sr.Recognizer().recognize_google(audio, language=config.SPEECH_LANGUAGE)
    except sr.UnknownValueError:
        return None
    except sr.RequestError as exc:
        raise RuntimeError(f"Speech service unavailable: {exc}")


# ── Speaking ─────────────────────────────────────────────────────────────────
def _clean(text):
    text = re.sub(r"[*_#`>|]", "", text)            # drop markdown symbols
    text = re.sub(r"https?://\S+", "the link", text)  # don't read URLs aloud
    return text.strip()


async def _synthesise(text, path):
    import edge_tts
    await edge_tts.Communicate(text, config.VOICE, rate=config.VOICE_RATE).save(path)


def _play(path):
    """Play an mp3 with Windows' built-in media player (no extra installs)."""
    import ctypes
    mci = ctypes.windll.winmm.mciSendStringW
    alias = "jarvis_voice"
    if mci(f'open "{path}" type mpegvideo alias {alias}', None, 0, None) != 0:
        raise RuntimeError("could not open audio")
    try:
        mci(f"play {alias} wait", None, 0, None)
    finally:
        mci(f"close {alias}", None, 0, None)


def _fallback_speak(text):
    import pyttsx3
    engine = pyttsx3.init()
    engine.say(text)
    engine.runAndWait()


def speak(text):
    if not config.SPEAK_REPLIES:
        return
    text = _clean(text)
    if not text:
        return
    with _speak_lock:
        fd, path = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)
        try:
            asyncio.run(_synthesise(text, path))
            _play(path)
        except Exception:
            try:
                _fallback_speak(text)
            except Exception:
                pass  # no voice available; the text is still printed
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
