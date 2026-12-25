"""Microphone capture with a simple energy-based voice activity detector (no extra packages)."""
import collections
import threading
import time

from ..config import SAMPLE_RATE
from ..database import get_setting
from ..state import state


class Listener:
    def __init__(self, on_audio, on_level, on_error):
        self.on_audio = on_audio
        self.on_level = on_level
        self.on_error = on_error
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=2)

    def _run(self):
        try:
            import numpy as np
            import sounddevice as sd

            block = int(SAMPLE_RATE * 0.03)            # 30 ms blocks
            pre = collections.deque(maxlen=10)         # 300 ms pre-roll so the first word is not cut
            buf: list = []
            in_speech = False
            voiced_run = silence_run = voiced_total = tick = 0
            noise = 0.004

            choice = str(get_setting("mic_device")).strip()
            device = int(choice) if choice.isdigit() else None
            with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=block,
                                device=device) as stream:
                while not self._stop.is_set():
                    data, _ = stream.read(block)
                    chunk = data[:, 0].copy()
                    rms = float(np.sqrt(np.mean(chunk * chunk)))

                    if state.speaking and time.time() - state.speaking_since > 25:
                        state.speaking = False         # a voice that got stuck must never keep me deaf
                    if state.speaking:                 # ignore our own voice
                        buf.clear()
                        pre.clear()
                        in_speech = False
                        voiced_run = silence_run = 0
                        continue

                    voiced = rms > max(0.005, noise * 2.6)
                    if not in_speech:
                        pre.append(chunk)
                        if voiced:
                            voiced_run += 1
                        else:
                            voiced_run = 0
                            noise = 0.97 * noise + 0.03 * rms
                        if voiced_run >= 3:            # ~90 ms of speech: start recording
                            in_speech = True
                            buf = list(pre)
                            silence_run = 0
                            voiced_total = voiced_run
                    else:
                        buf.append(chunk)
                        if voiced:
                            silence_run = 0
                            voiced_total += 1
                        else:
                            silence_run += 1
                        if silence_run >= 20 or len(buf) > 700:    # ~0.6 s of silence or 21 s max
                            if voiced_total >= 6:
                                keep = len(buf) - max(0, silence_run - 6)
                                self.on_audio(np.concatenate(buf[:keep]))
                            buf = []
                            pre.clear()
                            in_speech = False
                            voiced_run = silence_run = voiced_total = 0

                    tick += 1
                    if tick % 3 == 0:
                        self.on_level(max(0.0, min(1.0, (rms - noise) * 14)))
        except Exception as exc:  # no microphone, blocked by Windows privacy settings, etc.
            self.on_error(str(exc))
