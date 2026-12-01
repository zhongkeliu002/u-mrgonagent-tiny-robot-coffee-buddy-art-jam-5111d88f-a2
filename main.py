"""Deterministic robot coffee buddy drawing (PIL only, no network, no randomness).

Draws an original tiny robot holding an oversized cup of coffee, and writes
a square PNG to /output/entry.png (1024x1024, at most 1 MiB). Every shape is
drawn with PIL primitives; no external images, no photos, no network.
"""
import math
import os

from PIL import Image, ImageDraw

SIZE = 1024
MAX_BYTES = 1048576

CREAM = (255, 243, 220)
PEACH = (255, 214, 170)
MINT = (127, 216, 192)
MINT_DARK = (58, 148, 128)
INK = (43, 45, 66)
WHITE = (255, 255, 255)
CORAL = (255, 107, 97)
COFFEE = (111, 66, 38)
BLUSH = (255, 150, 168)
SUN = (255, 190, 60)


def heart(draw, cx, cy, s, color):
    draw.ellipse([cx - s, cy - s, cx, cy + s * 0.4], fill=color)
    draw.ellipse([cx, cy - s, cx + s, cy + s * 0.4], fill=color)
    draw.polygon([(cx - s, cy), (cx + s, cy), (cx, cy + s * 1.4)], fill=color)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    img = Image.new("RGB", (SIZE, SIZE), CREAM)
    d = ImageDraw.Draw(img)

    # Sunburst rays behind the robot.
    cx, cy = SIZE // 2, 540
    for i in range(12):
        a = math.radians(i * 30)
        x2 = cx + int(math.cos(a) * 720)
        y2 = cy + int(math.sin(a) * 720)
        d.line([cx, cy, x2, y2], fill=PEACH, width=46)

    # Ground shadow.
    d.ellipse([262, 880, 762, 950], fill=(235, 205, 170))

    # Antenna with a star.
    d.line([512, 300, 512, 210], fill=INK, width=14)
    d.ellipse([492, 168, 532, 208], fill=SUN, outline=INK, width=6)
    d.ellipse([503, 179, 521, 197], fill=WHITE)

    # Robot body: big rounded rectangle.
    d.rounded_rectangle([316, 300, 708, 890], radius=110, fill=MINT,
                        outline=INK, width=10)

    # Belly panel.
    d.rounded_rectangle([392, 640, 632, 830], radius=60, fill=(205, 245, 232),
                        outline=MINT_DARK, width=6)

    # Huge eyes, even bigger for the exaggerated look.
    d.ellipse([360, 385, 495, 530], fill=WHITE, outline=INK, width=8)
    d.ellipse([529, 385, 664, 530], fill=WHITE, outline=INK, width=8)
    d.ellipse([400, 430, 468, 498], fill=INK)
    d.ellipse([556, 430, 624, 498], fill=INK)
    d.ellipse([418, 442, 446, 470], fill=WHITE)
    d.ellipse([574, 442, 602, 470], fill=WHITE)

    # Blush cheeks and smile.
    d.ellipse([345, 545, 405, 585], fill=BLUSH)
    d.ellipse([619, 545, 679, 585], fill=BLUSH)
    d.arc([462, 540, 562, 610], start=15, end=165, fill=INK, width=9)

    # Left arm waving up.
    d.line([330, 620, 235, 500], fill=MINT, width=42)
    d.line([330, 620, 235, 500], fill=INK, width=42)
    d.line([330, 620, 235, 500], fill=MINT, width=30)
    d.ellipse([205, 460, 275, 530], fill=MINT, outline=INK, width=8)

    # Right arm reaching out to hug the cup (drawn before the cup).
    d.line([700, 720, 800, 740], fill=INK, width=46)
    d.line([700, 720, 800, 740], fill=MINT, width=32)
    d.ellipse([778, 712, 838, 772], fill=MINT, outline=INK, width=8)

    # Oversized coffee cup held on the right.
    d.rounded_rectangle([640, 620, 900, 860], radius=40, fill=CORAL,
                        outline=INK, width=10)
    d.ellipse([640, 620, 900, 700], fill=(255, 160, 140), outline=INK, width=8)
    d.ellipse([680, 635, 860, 685], fill=COFFEE)
    d.arc([880, 660, 970, 790], start=270, end=90, fill=INK, width=14)
    # Steam hearts above the cup.
    heart(d, 720, 560, 26, (255, 120, 130))
    heart(d, 800, 520, 20, (255, 150, 90))
    heart(d, 770, 460, 15, (255, 120, 130))
    heart(d, 850, 470, 13, (255, 190, 60))

    # Confetti dots (fixed positions, deterministic).
    for (x, y, r, c) in [
        (140, 180, 16, SUN), (880, 160, 14, CORAL), (120, 760, 15, BLUSH),
        (905, 830, 16, MINT_DARK), (180, 420, 12, CORAL), (870, 420, 12, SUN),
    ]:
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)

    path = os.path.join(out_dir, "entry.png")
    tmp_path = os.path.join(out_dir, ".entry.png.tmp.%d" % os.getpid())
    img.save(tmp_path, format="PNG")
    os.replace(tmp_path, path)
    check = Image.open(path)
    check.load()
    if check.size != (SIZE, SIZE) or check.format != "PNG":
        raise SystemExit("entry.png failed size/format check")
    if os.path.getsize(path) > MAX_BYTES:
        raise SystemExit("entry.png exceeds 1 MiB")
    print("wrote %s %dx%d %d bytes" % (path, SIZE, SIZE, os.path.getsize(path)))


if __name__ == "__main__":
    main()
