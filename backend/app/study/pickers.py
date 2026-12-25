"""Windows' own "open file" and "choose folder" windows, opened by the backend (so the app needs no extra package)."""
import subprocess
import sys

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

_HEAD = r"""
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$owner = New-Object System.Windows.Forms.Form
$owner.TopMost = $true
$owner.ShowInTaskbar = $false
$owner.StartPosition = 'Manual'
$owner.Location = New-Object System.Drawing.Point(-3000, -3000)
$owner.Size = New-Object System.Drawing.Size(1, 1)
$owner.Show()
$owner.Activate()
"""

_FILES = _HEAD + r"""
$d = New-Object System.Windows.Forms.OpenFileDialog
$d.Title = 'Choose the assignment (files or photos)'
$d.Multiselect = $true
$d.Filter = 'Assignments|*.pdf;*.docx;*.txt;*.md;*.png;*.jpg;*.jpeg;*.bmp;*.webp|All files|*.*'
if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) {
  foreach ($f in $d.FileNames) { [Console]::Out.WriteLine($f) }
}
$owner.Close()
"""

_FOLDER = _HEAD + r"""
$d = New-Object System.Windows.Forms.FolderBrowserDialog
$d.Description = 'Choose the folder where the assignment should be saved'
if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Out.WriteLine($d.SelectedPath) }
$owner.Close()
"""


def _run(script: str) -> list[str]:
    if sys.platform != "win32":
        raise RuntimeError("The file window works on Windows only.")
    out = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-STA", "-Command", script],
        capture_output=True, timeout=900, creationflags=CREATE_NO_WINDOW,
    )
    return [line.strip() for line in out.stdout.decode("utf-8", "ignore").splitlines() if line.strip()]


def pick_files() -> list[str]:
    return _run(_FILES)


def pick_folder() -> str | None:
    found = _run(_FOLDER)
    return found[0] if found else None
