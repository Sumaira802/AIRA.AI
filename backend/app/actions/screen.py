"""Lets AIRA 'see' the screen, offline: a screenshot is read with Windows' built-in OCR (no internet, no API)."""
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from . import keyboard, uia
from .window_control import ghost

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

_SCRIPT = r'''
param([string]$Out, [string]$Image)
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System.Runtime.InteropServices;
public class AiraDpi { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }
"@
[void][AiraDpi]::SetProcessDPIAware()
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
if ($Image) {
  $png = $Image
} else {
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
  $png = Join-Path $env:TEMP "aira_screen.png"
  $bmp.Save($png, [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
}

[void][Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
[void][Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics, ContentType=WindowsRuntime]
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) {
  $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op))
  [void]$t.Wait(-1)
  $t.Result
}
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($png)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$sbmp = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$res = Await ($engine.RecognizeAsync($sbmp)) ([Windows.Media.Ocr.OcrResult])
$words = foreach ($line in $res.Lines) { foreach ($w in $line.Words) {
  [pscustomobject]@{ t=$w.Text; x=[int]$w.BoundingRect.X; y=[int]$w.BoundingRect.Y; w=[int]$w.BoundingRect.Width; h=[int]$w.BoundingRect.Height; l=$line.Text } } }
@{ left=$b.Left; top=$b.Top; words=@($words) } | ConvertTo-Json -Depth 4 -Compress | Out-File -Encoding utf8 $Out
'''


_SERVER_SCRIPT = r"""
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System.Runtime.InteropServices;
public class AiraDpi2 { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }
"@
[void][AiraDpi2]::SetProcessDPIAware()
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
[void][Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics, ContentType=WindowsRuntime]
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) {
  $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op))
  [void]$t.Wait(-1)
  $t.Result
}
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
function Run-Ocr($img, $left, $top) {
  $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($img)) ([Windows.Storage.StorageFile])
  $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $sbmp = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $res = Await ($engine.RecognizeAsync($sbmp)) ([Windows.Media.Ocr.OcrResult])
  $stream.Dispose()
  $words = foreach ($line in $res.Lines) { foreach ($w in $line.Words) {
    [pscustomobject]@{ t=$w.Text; x=[int]$w.BoundingRect.X; y=[int]$w.BoundingRect.Y; w=[int]$w.BoundingRect.Width; h=[int]$w.BoundingRect.Height; l=$line.Text } } }
  @{ left=$left; top=$top; words=@($words) } | ConvertTo-Json -Depth 4 -Compress
}
[Console]::Out.WriteLine("READY"); [Console]::Out.Flush()
while (($cmd = [Console]::In.ReadLine()) -ne $null) {
  try {
    if ($cmd -eq 'SCAN') {
      $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
      $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
      $g = [System.Drawing.Graphics]::FromImage($bmp)
      $g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
      $img = Join-Path $env:TEMP "aira_screen_srv.bmp"
      $bmp.Save($img, [System.Drawing.Imaging.ImageFormat]::Bmp)
      $g.Dispose(); $bmp.Dispose()
      $out = Run-Ocr $img $b.Left $b.Top
    } elseif ($cmd.StartsWith('FILE:')) {
      $out = Run-Ocr $cmd.Substring(5) 0 0
    } else { $out = '{"error":"unknown command"}' }
  } catch { $out = '{"error":"' + ($_.Exception.Message -replace '["\\\r\n]', ' ') + '"}' }
  [Console]::Out.WriteLine($out); [Console]::Out.Flush()
}
"""


class _OcrServer:
    """One PowerShell program that keeps Windows OCR loaded, so each look at the screen takes a fraction of a second."""

    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()
        self.failures = 0

    @property
    def usable(self) -> bool:
        return self.failures < 2

    def _readline(self, timeout: float) -> str:
        box: list[bytes] = []
        done = threading.Event()

        def reader(proc=self.proc):
            try:
                box.append(proc.stdout.readline())
            finally:
                done.set()

        threading.Thread(target=reader, daemon=True).start()
        if not done.wait(timeout):
            self.proc.kill()
            self.proc = None
            raise RuntimeError("The screen reader did not answer in time.")
        return box[0].decode("utf-8-sig", "ignore").strip() if box else ""

    def _start(self):
        script = Path(tempfile.gettempdir()) / "aira_ocr_server.ps1"
        script.write_text(_SERVER_SCRIPT, encoding="utf-8")
        self.proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW,
        )
        if self._readline(45) != "READY":
            raise RuntimeError("The screen reader did not start.")

    def request(self, command: str) -> dict:
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self._start()
            self.proc.stdin.write((command + "\n").encode("utf-8"))
            self.proc.stdin.flush()
            data = json.loads(self._readline(40))
        if "error" in data:
            raise RuntimeError(data["error"])
        return data


_server = _OcrServer()


def ocr_file(path: str) -> str:
    """Text found in a picture file (a photo or screenshot of an assignment). Windows OCR, offline."""
    data = scan(image=path)
    lines, seen = [], set()
    for w in data["words"]:
        line = (w.get("l") or "").strip()
        if line and line not in seen:
            seen.add(line)
            lines.append(line)
    return "\n".join(lines)


def scan(image: str | None = None) -> dict:
    """Takes a screenshot and returns {'left','top','words':[{t,x,y,w,h,l}]}. Raises RuntimeError on failure."""
    if sys.platform != "win32":
        raise RuntimeError("Screen reading works on Windows only.")
    if _server.usable:
        try:
            data = _server.request("FILE:" + image if image else "SCAN")
            words = data.get("words") or []
            data["words"] = [words] if isinstance(words, dict) else words
            _server.failures = 0
            return data
        except Exception:
            _server.failures += 1
    tmp = Path(tempfile.gettempdir())
    script, out = tmp / "aira_ocr.ps1", tmp / "aira_ocr.json"
    script.write_text(_SCRIPT, encoding="utf-8")
    if out.exists():
        out.unlink()
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Out", str(out)]
        + (["-Image", image] if image else []),
        capture_output=True, text=True, timeout=60, creationflags=CREATE_NO_WINDOW,
    )
    if not out.exists():
        raise RuntimeError("Could not read the screen. " + (result.stderr.strip()[:200] or "OCR is not available."))
    data = json.loads(out.read_text(encoding="utf-8-sig"))
    words = data.get("words") or []
    if isinstance(words, dict):
        words = [words]
    data["words"] = words
    return data


def _norm(s: str) -> str:
    return re.sub(r"[^\w]", "", s.lower(), flags=re.UNICODE)


def _find(data: dict, text: str):
    tokens = [_norm(t) for t in text.split() if _norm(t)]
    words = data["words"]
    n = len(tokens)
    matches = []
    if n == 0:
        return matches
    for i in range(len(words) - n + 1):
        chunk = words[i:i + n]
        if all(
            _norm(w["t"]) == tok or difflib.SequenceMatcher(None, _norm(w["t"]), tok).ratio() >= 0.82
            for w, tok in zip(chunk, tokens)
        ):
            x1 = min(w["x"] for w in chunk)
            y1 = min(w["y"] for w in chunk)
            x2 = max(w["x"] + w["w"] for w in chunk)
            y2 = max(w["y"] + w["h"] for w in chunk)
            matches.append((data["left"] + (x1 + x2) // 2, data["top"] + (y1 + y2) // 2))
    matches.sort(key=lambda p: (p[1], p[0]))
    return matches


ALIASES = {
    "excel": ["sheets", "excel"], "spreadsheet": ["sheets"], "ppt": ["slides", "ppt"], "powerpoint": ["slides"],
    "presentation": ["slides"], "word": ["docs", "word"], "document": ["docs"], "documents": ["docs"],
}


def _candidates(text: str) -> list[str]:
    return [text] + [a for a in ALIASES.get(text.lower().strip(), []) if a.lower() != text.lower()]


def click_text(text: str, button: str = "left", double: bool = False, icon_fallback: bool = True) -> tuple[bool, str]:
    """Clicks a button/menu/text by name: UI Automation first (exact), then the screen reader (OCR)."""
    for name in _candidates(text):
        if button == "left" and not double and uia.click_named(name, timeout=0.5):
            return True, f"Clicked \"{name}\"."
    with ghost():
        try:
            data = scan()
        except RuntimeError as exc:
            return False, str(exc)
        for name in _candidates(text):
            matches = _find(data, name)
            if matches:
                x, y = matches[0]
                keyboard.click_at(x, y, button, double)
                extra = f" ({len(matches)} matches, I used the top one)" if len(matches) > 1 else ""
                return True, f"Clicked \"{name}\".{extra}"
    if icon_fallback:
        from . import icons

        return icons.click_icon(text, button, double)
    return False, f"I can't see \"{text}\" on the screen."


def click_first_in_region(
    rect: tuple[int, int, int, int],
    min_y_offset: int = 120,
    max_y_offset: int = 520,
    x_ratio: float = 0.55,
) -> tuple[bool, str]:
    """Fallback click inside a list/results pane when OCR text labels are dynamic."""
    left, top, right, bottom = rect
    if right - left <= 0 or bottom - top <= 0:
        return False, "No active window found."
    x = int(left + (right - left) * x_ratio)
    y = min(bottom - 60, max(top + min_y_offset, top + (min_y_offset + max_y_offset) // 2))
    with ghost():
        keyboard.click_at(x, y)
    return True, "Clicked the first visible item."


def move_to_text(text: str) -> tuple[bool, str]:
    with ghost():
        try:
            data = scan()
        except RuntimeError as exc:
            return False, str(exc)
        for name in _candidates(text):
            matches = _find(data, name)
            if matches:
                keyboard.move_to(*matches[0])
                return True, f"Moved the mouse to \"{name}\"."
    return False, f"I can't see \"{text}\" on the screen."


def read_screen(limit: int = 600) -> tuple[bool, str]:
    try:
        with ghost():
            data = scan()
    except RuntimeError as exc:
        return False, str(exc)
    lines, seen = [], set()
    for w in data["words"]:
        line = w["l"].strip()
        if line and line not in seen:
            seen.add(line)
            lines.append(line)
    if not lines:
        return True, "The screen looks empty, I can't read any text."
    text = " | ".join(lines)
    return True, "I can see: " + (text[:limit] + "..." if len(text) > limit else text)