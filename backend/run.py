"""Start the backend.
    python run.py          only this laptop can connect (the desktop app)  - the default, unchanged
    python run.py --lan    a phone on the same Wi-Fi can connect too: it prints the address and a PIN"""
import os
import secrets
import socket
import sys

import uvicorn

from app.main import app


def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))            # no data is sent, it only tells which network card is used
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    lan = "--lan" in sys.argv or os.environ.get("AIRA_LAN") == "1"
    if lan:
        from app.database import get_setting, init_db, set_settings

        init_db()
        pin = str(get_setting("lan_pin") or "")
        if not pin:
            pin = f"{secrets.randbelow(10 ** 6):06d}"
            set_settings({"lan_pin": pin})
        print("\n" + "=" * 58)
        print("  AIRA phone connection is ON")
        print(f"  In the phone app, Settings > PC connection:")
        print(f"     PC address :  {lan_ip()}:8000")
        print(f"     PIN        :  {pin}")
        print("  (Windows Firewall must allow port 8000 on private networks.)")
        print("=" * 58 + "\n")
    # reload=False on purpose: the microphone thread must not be restarted by a file watcher.
    uvicorn.run(app, host="0.0.0.0" if lan else "127.0.0.1", port=8000)
