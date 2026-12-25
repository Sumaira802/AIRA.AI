"""Microphone check.  Run:   python -m app.voice.mic_test
Lists your microphones, records 6 seconds and shows how loud it was and what Whisper heard."""
import sys

import numpy as np
import sounddevice as sd

from ..config import SAMPLE_RATE
from . import stt


def main():
    print("\nMicrophones on this laptop (the number is what you put in Settings > Microphone):\n")
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            mark = "  <- default" if i == sd.default.device[0] else ""
            print(f"  {i:>2}  {d['name']}{mark}")
    choice = input("\nPress Enter to test the default microphone, or type a number: ").strip()
    device = int(choice) if choice.isdigit() else None
    print("\nSay: 'open notepad' (recording 6 seconds)...")
    audio = sd.rec(int(6 * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype="float32", device=device)
    sd.wait()
    audio = audio[:, 0]
    peak, rms = float(np.max(np.abs(audio))), float(np.sqrt(np.mean(audio ** 2)))
    print(f"\nLoudness: peak {peak:.3f}, average {rms:.4f}")
    if peak < 0.02:
        print("-> VERY QUIET. Wrong microphone, muted, or Windows privacy blocks it. Try another number.")
    elif peak < 0.1:
        print("-> Quiet but usable (AIRA boosts it).")
    else:
        print("-> Good level.")
    print("\nLoading the speech model (first time can take a minute)...")
    print("Whisper heard:", repr(stt.transcribe(audio)))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
