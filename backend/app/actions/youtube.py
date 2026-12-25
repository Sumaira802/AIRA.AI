import time
from urllib.parse import quote_plus

from . import browser, keyboard


def play(query: str, browser_name: str | None = None, n: int = 1) -> tuple[bool, str]:
    """Open the first YouTube result for the query. Needs internet (YouTube itself is online)."""
    url, title = None, None
    try:
        from yt_dlp import YoutubeDL

        opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True}
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch{max(1, n)}:{query}", download=False)
        entries = (info or {}).get("entries") or []
        if entries:
            e = entries[min(max(1, n), len(entries)) - 1]
            url = e.get("url") or ""
            if not url.startswith("http"):
                url = f"https://www.youtube.com/watch?v={e.get('id')}"
            title = e.get("title")
    except Exception:
        url = None

    if url:
        browser.open_url(url, browser_name)
        return True, f"Playing {title or query} on YouTube" + (f" (result number {n})." if n > 1 else ".")

    browser.youtube_results(query, browser_name)
    return True, f"I opened the YouTube results for {query}. Install yt-dlp to play the first result automatically."


def open_youtube(browser_name: str | None = "edge") -> tuple[bool, str]:
    url = "https://www.youtube.com"
    if (browser_name or "edge") == "edge":
        return browser.focus_or_open_edge(url)
    used = browser.open_url(url, browser_name)
    return True, f"Opened YouTube in {used}."


def search_and_enter(query: str, browser_name: str | None = "edge") -> tuple[bool, str]:
    url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
    if browser.foreground_is_youtube():
        keyboard.press("/")
        time.sleep(0.25)
        keyboard.press("ctrl", "a")
        keyboard.type_text(query)
        time.sleep(0.2)
        keyboard.press("enter")
    elif (browser_name or "edge") == "edge":
        browser.focus_or_open_edge(url)
    else:
        browser.open_url(url, browser_name)
    return True, f"Searched YouTube for {query} and pressed Enter."


def open_first_video() -> tuple[bool, str]:
    return browser.click_first_result(prefer_youtube=True)


def playback(control: str) -> tuple[bool, str]:
    keys = {"pause": "space", "play": "space", "next": ("shift", "n")}
    spec = keys.get(control)
    if not spec:
        return False, "Unsupported YouTube playback action."
    if isinstance(spec, tuple):
        keyboard.press(*spec)
    else:
        keyboard.press(spec)
    return True, f"YouTube {control}."