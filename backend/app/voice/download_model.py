"""Download the speech model once, with a visible progress bar.
    python -m app.voice.download_model            (the model chosen in Settings)
    python -m app.voice.download_model fast       (or tiny / base / small / medium)
After this, AIRA works fully offline and starts listening in a few seconds."""
import sys

from ..config import MODELS_DIR
from . import stt


def main():
    from faster_whisper.utils import download_model

    if len(sys.argv) > 1:
        choice = sys.argv[1]
        name = "distil-small.en" if choice == "fast" else (choice + ".en" if choice in ("tiny", "base", "small", "medium") else choice)
    else:
        name = stt.model_name()
    print(f"\nDownloading the speech model '{name}' (about {stt.EXPECTED_MB.get(name, 500)} MB) into {MODELS_DIR}\n")
    download_model(name, cache_dir=str(MODELS_DIR))
    print("\nDone. Start the backend again: python run.py")


if __name__ == "__main__":
    main()
