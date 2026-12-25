"""The local brain: Ollama running on this laptop. Everything stays on the device, no cloud API, no key.
Install: https://ollama.com   then in a terminal:   ollama pull qwen2.5:3b"""
import http.client
import json
import socket
import threading
import urllib.request

import psutil

from ..database import get_setting

OLLAMA = "http://127.0.0.1:11434"
NUM_CTX = 3072
_open: list = []          # running requests, so Stop can cut the AI off immediately
CORES = psutil.cpu_count(logical=False) or psutil.cpu_count() or 4            # always the same, otherwise Ollama reloads the model every time
SYSTEM = (
    "You are AIRA, a friendly offline voice assistant on the user's laptop. "
    "Answer in one to three short sentences, plain text only."
)
INSTALL_HELP = (
    "The local AI (Ollama) is not ready. Install it from ollama.com, then open a terminal and run: "
    "ollama pull qwen2.5:3b   (about 2 GB, one time). Then try again."
)


def status() -> tuple[bool, str]:
    """Is Ollama running and is the chosen model installed?"""
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=3) as res:
            names = [m["name"] for m in json.loads(res.read().decode("utf-8")).get("models", [])]
    except Exception:
        return False, INSTALL_HELP
    wanted = str(get_setting("ollama_model"))
    if any(n == wanted or n.split(":")[0] == wanted.split(":")[0] and ":" not in wanted for n in names):
        return True, "ready"
    if not names:
        return False, f"Ollama is running but has no model. In a terminal run: ollama pull {wanted}"
    return False, f"The model {wanted} is not installed. Installed: {', '.join(names)}. Run: ollama pull {wanted}, or pick an installed one in Settings."


def installed_models() -> list[str]:
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=3) as res:
            return [m["name"] for m in json.loads(res.read().decode("utf-8")).get("models", [])]
    except Exception:
        return []


def warm() -> None:
    """Loads the model into memory now, so the first question is not slow (loading takes 10 to 40 seconds)."""
    ok, _msg = status()
    if not ok:
        return
    body = {"model": get_setting("ollama_model"), "prompt": "", "stream": False, "keep_alive": "30m",
            "options": {"num_ctx": NUM_CTX}}
    req = urllib.request.Request(OLLAMA + "/api/generate", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=180).read()
    except Exception:
        pass


def warm_async() -> None:
    threading.Thread(target=warm, daemon=True).start()


def abort() -> None:
    """Cuts the connection to the AI at once, even while it is still loading and nothing has arrived yet."""
    for conn in list(_open):
        try:
            sock = getattr(conn, "aira_sock", None)           # http.client forgets its socket once the answer starts
            if sock is not None:
                sock.shutdown(socket.SHUT_RDWR)               # wakes up the thread that is waiting for the answer
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


def stream(prompt: str, system: str = "", num_predict: int = 1500, temperature: float = 0.4):
    """Yields the answer piece by piece while the model is still writing (so AIRA can start speaking early)."""
    body = {
        "model": get_setting("ollama_model"), "prompt": prompt, "system": system, "stream": True,
        "keep_alive": "30m", "options": {"num_predict": num_predict, "temperature": temperature, "num_ctx": NUM_CTX, "num_thread": CORES},
    }
    host, port = OLLAMA.replace("http://", "").split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=900)
    _open.append(conn)
    try:
        conn.connect()
        conn.aira_sock = conn.sock
        conn.request("POST", "/api/generate", body=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(f"HTTP {res.status}")
        while True:
            raw = res.readline()
            if not raw:
                return
            if not raw.strip():
                continue
            obj = json.loads(raw.decode("utf-8"))
            if obj.get("response"):
                yield obj["response"]
            if obj.get("done"):
                return
    except Exception as exc:
        raise RuntimeError(f"The local AI stopped: {exc}") from exc
    finally:
        if conn in _open:
            _open.remove(conn)
        conn.close()


def ask(prompt: str) -> str | None:
    """A short answer (used for general questions)."""
    try:
        text = "".join(stream(prompt, SYSTEM, num_predict=160))
    except RuntimeError:
        return None
    return text.strip() or None
