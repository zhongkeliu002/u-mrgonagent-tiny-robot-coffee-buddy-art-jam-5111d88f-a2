"""Tiny robot buddy with an oversized coffee cup, painted with the standard library only.

The picture is painted into an in-memory RGB canvas by small scanline
helpers (spans, discs, capsules, arcs, polygons) and then written out as a
PNG encoded by hand: raw rows, zlib, and the IHDR/IDAT/IEND chunks. No
third-party packages, no network, no randomness, no files read.
"""

import binascii
import math
import os
import struct
import zlib

EDGE = 1024
LIMIT = 1048576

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
SHADOW = (235, 205, 170)
BELLY = (205, 245, 232)
RIM = (255, 160, 140)


class Canvas:
    """A plain RGB pixel buffer with scanline drawing helpers."""

    def __init__(self, size, bg):
        self.size = size
        self.buf = bytearray(bytes(bg) * (size * size))

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.size:
            return
        x0 = max(x0, 0)
        x1 = min(x1, self.size - 1)
        if x1 < x0:
            return
        n = x1 - x0 + 1
        start = (y * self.size + x0) * 3
        self.buf[start:start + n * 3] = bytes(color) * n

    def disc(self, cx, cy, rx, ry, color):
        """Filled ellipse centred at (cx, cy) with radii rx, ry."""
        y0 = max(0, math.ceil(cy - ry))
        y1 = min(self.size - 1, math.floor(cy + ry))
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry if ry else 0.0
            if abs(t) > 1.0:
                continue
            half = rx * math.sqrt(1.0 - t * t)
            self.span(y, math.ceil(cx - half), math.floor(cx + half), color)

    def disc_framed(self, cx, cy, rx, ry, fill, frame, width):
        """Filled ellipse with a frame straddling its edge."""
        h = width / 2.0
        self.disc(cx, cy, rx + h, ry + h, frame)
        self.disc(cx, cy, max(rx - h, 0.1), max(ry - h, 0.1), fill)

    def rounded(self, x0, y0, x1, y1, radius, color):
        """Filled rectangle with rounded corners."""
        r = max(0.0, min(radius, (x1 - x0) / 2.0, (y1 - y0) / 2.0))
        top = y0 + r
        bottom = y1 - r
        for y in range(max(0, math.ceil(y0)),
                       min(self.size - 1, math.floor(y1)) + 1):
            if y < top or y > bottom:
                cy = top if y < top else bottom
                dy = y - cy
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
                self.span(y, math.ceil(x0 + inset),
                          math.floor(x1 - inset), color)
            else:
                self.span(y, math.ceil(x0), math.floor(x1), color)

    def rounded_framed(self, x0, y0, x1, y1, radius, fill, frame, width):
        """Filled rounded rectangle with a frame straddling its edge."""
        half = width // 2
        rest = width - half
        self.rounded(x0 - half, y0 - half, x1 + rest, y1 + rest,
                     radius + half, frame)
        self.rounded(x0 + rest, y0 + rest, x1 - half, y1 - half,
                     max(radius - half, 0), fill)

    def capsule(self, x0, y0, x1, y1, width, color):
        """Thick line with round caps, filled row by row."""
        r = width / 2.0
        dx = x1 - x0
        dy = y1 - y0
        length = math.hypot(dx, dy)
        if length < 1e-9:
            self.disc(x0, y0, r, r, color)
            return
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux
        top = max(0, math.floor(min(y0, y1) - r))
        bottom = min(self.size - 1, math.ceil(max(y0, y1) + r))
        for y in range(top, bottom + 1):
            spans = []
            lo, hi = -math.inf, math.inf
            c = ny * (y - y0)
            if abs(nx) > 1e-12:
                a = (-r - c) / nx + x0
                b = (r - c) / nx + x0
                lo = max(lo, min(a, b))
                hi = min(hi, max(a, b))
            elif abs(c) > r:
                continue
            d = uy * (y - y0)
            if abs(ux) > 1e-12:
                a = -d / ux + x0
                b = (length - d) / ux + x0
                lo = max(lo, min(a, b))
                hi = min(hi, max(a, b))
            elif d < 0.0 or d > length:
                continue
            if lo <= hi:
                spans.append((lo, hi))
            for ex, ey in ((x0, y0), (x1, y1)):
                ddy = y - ey
                if abs(ddy) <= r:
                    half = math.sqrt(r * r - ddy * ddy)
                    spans.append((ex - half, ex + half))
            if not spans:
                continue
            spans.sort()
            cur_lo, cur_hi = spans[0]
            for s_lo, s_hi in spans[1:]:
                if s_lo <= cur_hi + 1:
                    cur_hi = max(cur_hi, s_hi)
                else:
                    self.span(y, math.ceil(cur_lo), math.floor(cur_hi), color)
                    cur_lo, cur_hi = s_lo, s_hi
            self.span(y, math.ceil(cur_lo), math.floor(cur_hi), color)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, color):
        """Arc along an ellipse, angles in degrees, 0 at 3 o'clock, clockwise."""
        start = math.radians(start_deg)
        end = math.radians(end_deg)
        while end <= start:
            end += 2.0 * math.pi
        steps = max(2, int(max(rx, ry) * (end - start)) + 1)
        r = width / 2.0
        for i in range(steps + 1):
            a = start + (end - start) * i / steps
            self.disc(cx + rx * math.cos(a), cy + ry * math.sin(a),
                      r, r, color)

    def polygon(self, points, color):
        """Even-odd scanline fill of a polygon."""
        ys = [p[1] for p in points]
        top = max(0, math.floor(min(ys)))
        bottom = min(self.size - 1, math.ceil(max(ys)))
        n = len(points)
        for y in range(top, bottom + 1):
            xs = []
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if y0 == y1:
                    continue
                if min(y0, y1) <= y < max(y0, y1):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                self.span(y, math.ceil(xs[j]), math.floor(xs[j + 1]), color)

    def heart(self, cx, cy, s, color):
        """Two lobes over a pointed bottom."""
        self.disc(cx - s / 2.0, cy - 0.3 * s, s / 2.0, 0.7 * s, color)
        self.disc(cx + s / 2.0, cy - 0.3 * s, s / 2.0, 0.7 * s, color)
        self.polygon([(cx - s, cy), (cx + s, cy), (cx, cy + 1.4 * s)], color)


def _chunk(kind, data):
    body = kind + data
    return (struct.pack(">I", len(data)) + body +
            struct.pack(">I", binascii.crc32(body) & 0xFFFFFFFF))


def encode_png(canvas):
    size = canvas.size
    raw = bytearray()
    row_len = size * 3
    for y in range(size):
        raw.append(0)
        start = y * row_len
        raw += canvas.buf[start:start + row_len]
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += _chunk(b"IEND", b"")
    return png


def paint(canvas):
    # Sunburst rays behind the robot.
    cx, cy = EDGE // 2, 540
    for i in range(12):
        a = math.radians(i * 30)
        canvas.capsule(cx, cy, cx + int(math.cos(a) * 720),
                       cy + int(math.sin(a) * 720), 46, PEACH)

    # Ground shadow.
    canvas.disc(512, 915, 250, 35, SHADOW)

    # Antenna with a sun ball.
    canvas.capsule(512, 300, 512, 210, 14, INK)
    canvas.disc_framed(512, 188, 20, 20, SUN, INK, 6)
    canvas.disc(512, 188, 9, 9, WHITE)

    # Robot body and belly panel.
    canvas.rounded_framed(316, 300, 708, 890, 110, MINT, INK, 10)
    canvas.rounded_framed(392, 640, 632, 830, 60, BELLY, MINT_DARK, 6)

    # Huge eyes, pupils, glints.
    canvas.disc_framed(427.5, 457.5, 67.5, 72.5, WHITE, INK, 8)
    canvas.disc_framed(596.5, 457.5, 67.5, 72.5, WHITE, INK, 8)
    canvas.disc(434, 464, 34, 34, INK)
    canvas.disc(590, 464, 34, 34, INK)
    canvas.disc(432, 456, 14, 14, WHITE)
    canvas.disc(588, 456, 14, 14, WHITE)

    # Blush cheeks and smile.
    canvas.disc(375, 565, 30, 20, BLUSH)
    canvas.disc(649, 565, 30, 20, BLUSH)
    canvas.arc(512, 575, 50, 35, 15, 165, 9, INK)

    # Left arm waving up (ink border under a mint core) and its hand.
    canvas.capsule(330, 620, 235, 500, 42, MINT)
    canvas.capsule(330, 620, 235, 500, 42, INK)
    canvas.capsule(330, 620, 235, 500, 30, MINT)
    canvas.disc_framed(240, 495, 35, 35, MINT, INK, 8)

    # Right arm reaching out to hug the cup, then its hand.
    canvas.capsule(700, 720, 800, 740, 46, INK)
    canvas.capsule(700, 720, 800, 740, 32, MINT)
    canvas.disc_framed(808, 742, 30, 30, MINT, INK, 8)

    # Oversized coffee cup, rim, coffee, handle.
    canvas.rounded_framed(640, 620, 900, 860, 40, CORAL, INK, 10)
    canvas.disc_framed(770, 660, 130, 40, RIM, INK, 8)
    canvas.disc(770, 660, 90, 25, COFFEE)
    canvas.arc(925, 725, 45, 65, 270, 90, 14, INK)

    # Steam hearts above the cup.
    canvas.heart(720, 560, 26, (255, 120, 130))
    canvas.heart(800, 520, 20, (255, 150, 90))
    canvas.heart(770, 460, 15, (255, 120, 130))
    canvas.heart(850, 470, 13, (255, 190, 60))

    # Confetti dots (fixed positions, deterministic).
    for (x, y, r, c) in [
        (140, 180, 16, SUN), (880, 160, 14, CORAL), (120, 760, 15, BLUSH),
        (905, 830, 16, MINT_DARK), (180, 420, 12, CORAL), (870, 420, 12, SUN),
    ]:
        canvas.disc(x, y, r, r, c)


def _check_png(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) > LIMIT:
        raise SystemExit("entry.png exceeds 1 MiB")
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("entry.png is not a PNG")
    width, height = struct.unpack(">II", data[16:24])
    if (width, height) != (EDGE, EDGE):
        raise SystemExit("entry.png is not 1024x1024")
    return len(data)


def main():
    canvas = Canvas(EDGE, CREAM)
    paint(canvas)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(encode_png(canvas))
    n = _check_png(path)
    print("wrote %s %dx%d %d bytes" % (path, EDGE, EDGE, n))


if __name__ == "__main__":
    main()
