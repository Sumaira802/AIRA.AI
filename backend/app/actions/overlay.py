"""Draws numbered boxes over the screen (click-through) for a few seconds. Run by marks.py as its own process.
Usage: python overlay.py items.json seconds"""
import ctypes
import json
import sys
import tkinter as tk

try:
    ctypes.windll.user32.SetProcessDPIAware()
except Exception:
    pass

items = json.load(open(sys.argv[1], encoding="utf-8"))
seconds = float(sys.argv[2])

user32 = ctypes.windll.user32
left, top = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)        # virtual screen origin
width, height = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)

root = tk.Tk()
root.overrideredirect(True)
root.attributes("-topmost", True)
root.attributes("-transparentcolor", "black")
root.geometry(f"{width}x{height}+{left}+{top}")
canvas = tk.Canvas(root, bg="black", highlightthickness=0)
canvas.pack(fill="both", expand=True)

for n, it in enumerate(items, 1):
    x, y, w, h = it["x"] - left, it["y"] - top, it["w"], it["h"]
    canvas.create_rectangle(x, y, x + w, y + h, outline="#38D6FF", width=2)
    label = str(n)
    bw = 10 + 9 * len(label)
    canvas.create_rectangle(x, y, x + bw, y + 20, fill="#38D6FF", outline="")
    canvas.create_text(x + bw / 2, y + 10, text=label, fill="#001018", font=("Segoe UI", 10, "bold"))

root.update()
hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
style = user32.GetWindowLongW(hwnd, -20)
user32.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x20 | 0x08000000)       # layered + click-through + no-activate
root.after(int(seconds * 1000), root.destroy)
root.mainloop()
