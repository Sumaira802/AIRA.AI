"""Task-Manager style list: every running app / background program with its CPU, memory and disk use."""
import ctypes
import struct
import sys
import time

import psutil
from fastapi import APIRouter

router = APIRouter()

NCPU = psutil.cpu_count() or 1
_cache: dict[int, dict] = {}          # pid -> {"proc", "name", "io", "t"}  (kept so CPU % can be measured between calls)


FRIENDLY = {                                   # names that are nicer than the file description
    "explorer.exe": "File Explorer", "aira_app.exe": "AIRA.AI (this app)", "msedge.exe": "Microsoft Edge",
    "code.exe": "Visual Studio Code", "chrome.exe": "Google Chrome", "whatsapp.exe": "WhatsApp",
    "whatsapp.root.exe": "WhatsApp", "wps.exe": "WPS Writer", "et.exe": "WPS Spreadsheets", "wpp.exe": "WPS Presentation",
    "winword.exe": "Microsoft Word", "excel.exe": "Microsoft Excel", "powerpnt.exe": "Microsoft PowerPoint",
    "notepad.exe": "Notepad", "taskmgr.exe": "Task Manager", "python.exe": "Python", "pythonw.exe": "Python",
    "svchost.exe": "Windows Services (svchost)", "dwm.exe": "Desktop Window Manager", "searchhost.exe": "Windows Search",
    "applicationframehost.exe": "Windows App Frame", "runtimebroker.exe": "Runtime Broker", "system": "Windows System",
}
_names: dict[str, str] = {}


def _file_description(path: str) -> str | None:
    """The 'File description' you see in a program's Properties window (for example 'Microsoft Edge')."""
    if sys.platform != "win32" or not path:
        return None
    ver = ctypes.windll.version
    size = ver.GetFileVersionInfoSizeW(path, None)
    if not size:
        return None
    buf = ctypes.create_string_buffer(size)
    if not ver.GetFileVersionInfoW(path, 0, size, buf):
        return None
    ptr, length = ctypes.c_void_p(), ctypes.c_uint()
    tries = ["040904B0", "040904E4", "04090000"]
    if ver.VerQueryValueW(buf, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(length)) and length.value >= 4:
        lang, code = struct.unpack("<HH", ctypes.string_at(ptr.value, 4))
        tries.insert(0, f"{lang:04X}{code:04X}")
    for sub in tries:
        if ver.VerQueryValueW(buf, f"\\StringFileInfo\\{sub}\\FileDescription", ctypes.byref(ptr), ctypes.byref(length)) and length.value > 1:
            return ctypes.wstring_at(ptr.value, length.value - 1).strip() or None
    return None


def _display_name(exe_name: str, proc) -> str:
    key = exe_name.lower()
    if key in _names:
        return _names[key]
    name = FRIENDLY.get(key)
    if not name:
        try:
            name = _file_description(proc.exe())
        except Exception:
            name = None
    if not name:
        name = exe_name[:-4] if key.endswith(".exe") else exe_name
    _names[key] = name
    return name


def _visible_app_pids() -> set[int]:
    """Programs that have a window you can see (this is what Task Manager calls 'Apps').
    Store apps (Calculator, Photos, Settings) hide inside 'ApplicationFrameHost': we look inside it for the real program."""
    if sys.platform != "win32":
        return set()
    user32, dwm = ctypes.windll.user32, ctypes.windll.dwmapi
    pids: set[int] = set()
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def pid_of(hwnd) -> int:
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def callback(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.GetWindowTextLengthW(hwnd) == 0:
                return True
            if user32.GetWindowLongW(hwnd, -20) & 0x80:              # tool windows (tooltips, popups)
                return True
            cloaked = ctypes.c_int(0)
            dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            if cloaked.value:                                        # hidden "suspended" Store apps
                return True
            pid = pid_of(hwnd)
            entry = _cache.get(pid)
            host = (entry["name"].lower() if entry else "") == "applicationframehost.exe"
            if host:
                inner: set[int] = set()

                def child_cb(child, _l):
                    cp = pid_of(child)
                    if cp != pid:
                        inner.add(cp)
                    return True

                user32.EnumChildWindows(hwnd, enum_proc(child_cb), 0)
                pids.update(inner)
            else:
                pids.add(pid)
        except Exception:
            pass
        return True

    user32.EnumWindows(enum_proc(callback), 0)
    return pids


@router.get("/processes")
def processes():
    now = time.time()
    try:
        visible = _visible_app_pids()
    except Exception:
        visible = set()
    groups: dict[str, dict] = {}
    alive: set[int] = set()

    for pid in psutil.pids():
        if pid == 0:
            continue                                             # "System Idle Process"
        alive.add(pid)
        entry = _cache.get(pid)
        first_time = entry is None
        if first_time:
            try:
                proc = psutil.Process(pid)
                entry = {"proc": proc, "name": proc.name(), "io": None, "t": now}
            except Exception:
                continue
            _cache[pid] = entry
        proc = entry["proc"]
        try:
            cpu = proc.cpu_percent(None) / NCPU
            if first_time:
                cpu = 0.0
        except Exception:
            cpu = 0.0
        try:
            info = proc.memory_info()
            mem = getattr(info, "private", None) or info.rss
        except Exception:
            mem = 0
        disk = 0.0
        try:
            io = proc.io_counters()
            total = io.read_bytes + io.write_bytes
            if entry["io"] is not None and now > entry["t"]:
                disk = max(0.0, (total - entry["io"]) / (now - entry["t"]) / (1024 * 1024))
            entry["io"], entry["t"] = total, now
        except Exception:
            pass
        try:
            threads = proc.num_threads()
        except Exception:
            threads = 0

        key = entry["name"].lower()
        g = groups.setdefault(key, {"name": _display_name(entry["name"], proc), "exe": entry["name"], "count": 0,
                                    "cpu": 0.0, "mem": 0, "disk": 0.0, "threads": 0, "app": False})
        g["count"] += 1
        g["cpu"] += cpu
        g["mem"] += mem
        g["disk"] += disk
        g["threads"] += threads
        g["app"] = g["app"] or pid in visible

    for pid in list(_cache):                                      # forget programs that closed
        if pid not in alive:
            del _cache[pid]

    return [
        {"name": g["name"], "exe": g["exe"], "count": g["count"], "cpu": round(g["cpu"], 1), "mem_mb": round(g["mem"] / (1024 * 1024)),
         "disk_mbps": round(g["disk"], 2), "threads": g["threads"], "is_app": g["app"]}
        for g in groups.values()
    ]
