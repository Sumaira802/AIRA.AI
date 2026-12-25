import os
import time

import psutil

GB = 1024 ** 3


def get_metrics() -> dict:
    mem = psutil.virtual_memory()
    try:
        disk = psutil.disk_usage(os.path.abspath(os.sep))
        disk_percent, disk_used, disk_total = disk.percent, disk.used / GB, disk.total / GB
    except Exception:
        disk_percent = disk_used = disk_total = 0.0

    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    secs = None
    if battery is not None and isinstance(battery.secsleft, int) and battery.secsleft > 0:
        secs = battery.secsleft

    return {
        "type": "metrics",
        "cpu_percent": psutil.cpu_percent(interval=None),
        "cores": psutil.cpu_count(logical=False) or psutil.cpu_count() or 0,
        "ram_used_gb": round(mem.used / GB, 1),
        "ram_total_gb": round(mem.total / GB, 1),
        "ram_percent": mem.percent,
        "battery_percent": None if battery is None else round(battery.percent),
        "battery_plugged": bool(battery.power_plugged) if battery is not None else False,
        "battery_minutes": None if secs is None else secs // 60,
        "disk_percent": disk_percent,
        "disk_used_gb": round(disk_used, 1),
        "disk_total_gb": round(disk_total, 1),
        "uptime_min": int((time.time() - psutil.boot_time()) // 60),
    }
