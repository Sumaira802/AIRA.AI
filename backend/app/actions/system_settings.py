import os
import subprocess
import sys

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

PAGES = {
    "wifi": "ms-settings:network-wifi", "wi-fi": "ms-settings:network-wifi", "network": "ms-settings:network",
    "bluetooth": "ms-settings:bluetooth", "display": "ms-settings:display", "sound": "ms-settings:sound",
    "battery": "ms-settings:batterysaver", "power": "ms-settings:powersleep", "apps": "ms-settings:appsfeatures",
    "update": "ms-settings:windowsupdate", "windows update": "ms-settings:windowsupdate",
    "privacy": "ms-settings:privacy", "personalization": "ms-settings:personalization",
    "personalisation": "ms-settings:personalization", "notifications": "ms-settings:notifications",
    "storage": "ms-settings:storagesense", "night light": "ms-settings:nightlight",
    "default apps": "ms-settings:defaultapps", "mouse": "ms-settings:mousetouchpad",
    "keyboard": "ms-settings:typing", "accounts": "ms-settings:yourinfo", "time": "ms-settings:dateandtime",
    "language": "ms-settings:regionlanguage",
}


def open_page(name: str) -> tuple[bool, str]:
    uri = PAGES.get(name.lower().strip())
    if not uri:
        return False, f"I don't know the {name} settings page."
    try:
        os.startfile(uri)  # type: ignore[attr-defined]
        return True, f"Opening {name} settings."
    except (OSError, AttributeError):
        return False, "I couldn't open Windows Settings."


def set_dark_mode(on: bool) -> tuple[bool, str]:
    if sys.platform != "win32":
        return False, "Windows only."
    import winreg

    path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
            for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
                winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, 0 if on else 1)
        return True, "Dark mode is on." if on else "Light mode is on."
    except OSError as exc:
        return False, f"I couldn't change the theme: {exc}"


def set_wifi(on: bool) -> tuple[bool, str]:
    state = "enabled" if on else "disabled"
    result = subprocess.run(
        ["netsh", "interface", "set", "interface", "name=Wi-Fi", f"admin={state}"],
        capture_output=True, text=True, creationflags=CREATE_NO_WINDOW,
    )
    if result.returncode == 0:
        return True, f"Wi-Fi turned {'on' if on else 'off'}."
    open_page("wifi")
    return False, "Windows needs administrator rights to switch Wi-Fi by command, so I opened the Wi-Fi settings for you."
