"""'Hey Jarvis' wake word, running offline with openWakeWord.

Optional: if openwakeword isn't installed (or the mic can't open), Jarvis still
works with the mic button / Enter key.
"""
import threading
import time

THRESHOLD = 0.5
CHUNK = 1280            # 80 ms of 16 kHz audio, what openWakeWord expects


class WakeWord:
    def __init__(self, on_wake):
        self.on_wake = on_wake
        self.paused = threading.Event()
        self.running = False
        self.error = None

    def start(self):
        try:
            import numpy as np  # noqa: F401
            import openwakeword
            from openwakeword.model import Model
            try:
                openwakeword.utils.download_models(model_names=["hey_jarvis"])
            except Exception:
                pass  # models may already be present
            self.model = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
        except Exception as exc:
            self.error = f"wake word unavailable ({exc.__class__.__name__})"
            return False
        self.running = True
        threading.Thread(target=self._loop, daemon=True).start()
        return True

    def pause(self):
        self.paused.set()

    def resume(self):
        self.model.reset()
        self.paused.clear()

    def _loop(self):
        import numpy as np
        import sounddevice as sd
        stream = None
        while self.running:
            if self.paused.is_set():
                if stream is not None:       # release the mic while Jarvis listens/speaks
                    stream.stop()
                    stream.close()
                    stream = None
                time.sleep(0.1)
                continue
            if stream is None:
                try:
                    stream = sd.RawInputStream(samplerate=16000, channels=1, dtype="int16",
                                               blocksize=CHUNK)
                    stream.start()
                except Exception as exc:
                    self.error = f"mic error: {exc}"
                    stream = None
                    time.sleep(2)
                    continue
            data, _ = stream.read(CHUNK)
            audio = np.frombuffer(bytes(data), dtype=np.int16)
            scores = self.model.predict(audio)
            if scores and max(scores.values()) >= THRESHOLD:
                self.pause()
                threading.Thread(target=self.on_wake, daemon=True).start()
