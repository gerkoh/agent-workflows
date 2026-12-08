"""Render terminal text as a PNG 'screenshot': render_log.py OUT.png TITLE < text"""
import sys
from PIL import Image, ImageDraw, ImageFont
out, title = sys.argv[1], sys.argv[2]
lines = [title, ""] + sys.stdin.read().rstrip("\n").splitlines()


def mono(size, bold=False):
    """First monospace font found: Linux DejaVu, then macOS Menlo, then Pillow's built-in."""
    names = (["/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"] if bold else []) + [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
    ]
    for name in names:
        try:
            return ImageFont.truetype(name, size, index=1 if bold and name.endswith(".ttc") else 0)
        except OSError:
            continue
    return ImageFont.load_default(size)


font, bold = mono(15), mono(16, bold=True)
w = max(int(font.getlength(l)) for l in lines) + 40
h = 22 * len(lines) + 30
img = Image.new("RGB", (max(w, 400), h), "#14181f")
d = ImageDraw.Draw(img)
for i, l in enumerate(lines):
    color = "#9cdcfe" if i == 0 else ("#f48771" if any(k in l for k in ("FAIL", "ERROR", "AssertionError")) else ("#89d185" if l.startswith("OK") else "#d4d4d4"))
    d.text((20, 15 + 22 * i), l, font=bold if i == 0 else font, fill=color)
img.save(out)
