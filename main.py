#!/usr/bin/env python3
"""news-image-20261206: draw one front page summing up Sunday 6 December 2026.

Pure standard library: a tiny raster canvas, a hand-built 5x7 bitmap font and
a minimal PNG encoder (zlib + struct). No network, no clock, no randomness:
two runs write byte-identical PNGs.

Layout (1024x1024, newspaper front page):
  masthead -> dateline -> lead story (Fort Hood execution) -> 2x2 grid of
  four stories -> full-width strip (F-16) -> source footer.
Headlines run full-width on top of each block; a drawn pictogram sits beside
the caption underneath, so no text is ever clipped or garbled.

Run:  MAKEFUN_OUTPUT_DIR=out python3 main.py   (writes out/entry.png)
The grader runs it with /output writable and no MAKEFUN_OUTPUT_DIR set.
"""

import os
import struct
import sys
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (251, 248, 241)   # warm newsprint
INK = (27, 25, 23)        # near-black ink
RED = (158, 27, 27)       # masthead / kicker red
MUTED = (110, 103, 94)    # grey-brown for datelines and captions
RULE = (216, 210, 196)    # hairline rule
CARD = (255, 255, 255)    # story card
CARD_EDGE = (226, 220, 208)
ICON_BG = (240, 234, 222)  # pictogram tile

# ---------------------------------------------------------------- 5x7 font
# Each glyph: 7 rows, top to bottom; bit 4 (16) is the leftmost pixel.
# Hand-built for this entry: capitals, lowercase, digits, punctuation.
FONT = {
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    "D": (0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x15, 0x0A),
    "X": (0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "a": (0x00, 0x00, 0x0E, 0x01, 0x0F, 0x11, 0x0F),
    "b": (0x10, 0x10, 0x16, 0x19, 0x11, 0x11, 0x1E),
    "c": (0x00, 0x00, 0x0E, 0x10, 0x10, 0x11, 0x0E),
    "d": (0x01, 0x01, 0x0D, 0x13, 0x11, 0x11, 0x0F),
    "e": (0x00, 0x00, 0x0E, 0x11, 0x1F, 0x10, 0x0E),
    "f": (0x06, 0x09, 0x08, 0x1E, 0x08, 0x08, 0x08),
    "g": (0x00, 0x0F, 0x11, 0x11, 0x0F, 0x01, 0x0E),
    "h": (0x10, 0x10, 0x16, 0x19, 0x11, 0x11, 0x11),
    "i": (0x04, 0x00, 0x0C, 0x04, 0x04, 0x04, 0x0E),
    "j": (0x02, 0x00, 0x06, 0x02, 0x02, 0x12, 0x0C),
    "k": (0x10, 0x10, 0x12, 0x14, 0x18, 0x14, 0x12),
    "l": (0x0C, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "m": (0x00, 0x00, 0x1A, 0x15, 0x15, 0x15, 0x15),
    "n": (0x00, 0x00, 0x16, 0x19, 0x11, 0x11, 0x11),
    "o": (0x00, 0x00, 0x0E, 0x11, 0x11, 0x11, 0x0E),
    "p": (0x00, 0x00, 0x16, 0x19, 0x11, 0x1E, 0x10),
    "q": (0x00, 0x00, 0x0D, 0x13, 0x11, 0x0F, 0x01),
    "r": (0x00, 0x00, 0x16, 0x19, 0x10, 0x10, 0x10),
    "s": (0x00, 0x00, 0x0F, 0x10, 0x0E, 0x01, 0x1E),
    "t": (0x08, 0x08, 0x1C, 0x08, 0x08, 0x09, 0x06),
    "u": (0x00, 0x00, 0x11, 0x11, 0x11, 0x13, 0x0D),
    "v": (0x00, 0x00, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "w": (0x00, 0x00, 0x11, 0x15, 0x15, 0x15, 0x0A),
    "x": (0x00, 0x00, 0x11, 0x0A, 0x04, 0x0A, 0x11),
    "y": (0x00, 0x00, 0x11, 0x11, 0x0F, 0x01, 0x0E),
    "z": (0x00, 0x00, 0x1F, 0x02, 0x04, 0x08, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F),
    "3": (0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    " ": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00),
    ".": (0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C),
    ",": (0x00, 0x00, 0x00, 0x00, 0x0C, 0x04, 0x08),
    "!": (0x04, 0x04, 0x04, 0x04, 0x04, 0x00, 0x04),
    "?": (0x0E, 0x11, 0x01, 0x06, 0x04, 0x00, 0x04),
    "'": (0x04, 0x04, 0x08, 0x00, 0x00, 0x00, 0x00),
    '"': (0x0A, 0x0A, 0x00, 0x00, 0x00, 0x00, 0x00),
    "-": (0x00, 0x00, 0x00, 0x0E, 0x00, 0x00, 0x00),
    "\u2013": (0x00, 0x00, 0x00, 0x0E, 0x00, 0x00, 0x00),
    "\u2014": (0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00),
    "(": (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ")": (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    "/": (0x01, 0x02, 0x02, 0x04, 0x08, 0x08, 0x10),
    "&": (0x0C, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0D),
    "%": (0x19, 0x1A, 0x02, 0x04, 0x08, 0x0B, 0x13),
    "$": (0x04, 0x0F, 0x14, 0x0E, 0x05, 0x1E, 0x04),
    "#": (0x0A, 0x0A, 0x1F, 0x0A, 0x1F, 0x0A, 0x0A),
    "@": (0x0E, 0x11, 0x17, 0x15, 0x16, 0x10, 0x0E),
    "+": (0x00, 0x04, 0x04, 0x1F, 0x04, 0x04, 0x00),
    "=": (0x00, 0x00, 0x1F, 0x00, 0x1F, 0x00, 0x00),
    ";": (0x00, 0x0C, 0x00, 0x0C, 0x04, 0x08, 0x00),
    "*": (0x00, 0x15, 0x0E, 0x15, 0x00, 0x00, 0x00),
    "_": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x1F),
    ":": (0x00, 0x0C, 0x00, 0x00, 0x00, 0x0C, 0x00),
    "\u00b7": (0x00, 0x00, 0x00, 0x0C, 0x0C, 0x00, 0x00),
    "\u2022": (0x00, 0x00, 0x0C, 0x0C, 0x00, 0x00, 0x00),
}

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + w, self.w), min(y + h, self.h)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:(x1 - x0) * 3 + i] = bytes(c) * (x1 - x0)

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        # Bresenham; thickness via a filled disc at each step.
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        r = max(1, t // 2)
        while True:
            self.circle(x0, y0, r, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, c):
        for yy in range(cy - r, cy + r + 1):
            half = int((r * r - (yy - cy) ** 2) ** 0.5) if abs(yy - cy) <= r else -1
            if half >= 0:
                self.rect(cx - half, yy, 2 * half + 1, 1, c)

    def triangle(self, ax, ay, bx, by, cx, cy, c):
        # Filled triangle by scanline interpolation.
        pts = sorted(((ax, ay), (bx, by), (cx, cy)), key=lambda p: p[1])
        (x0, y0), (x1, y1), (x2, y2) = pts
        if y0 == y2:
            return
        def edge_xa(xa, ya, xb, yb, y):
            if yb == ya:
                return xa
            return xa + (xb - xa) * (y - ya) / (yb - ya)
        for y in range(max(y0, 0), min(y2, self.h - 1) + 1):
            if y < y1:
                xa = edge_xa(x0, y0, x1, y1, y)
                xb = edge_xa(x0, y0, x2, y2, y)
            else:
                xa = edge_xa(x1, y1, x2, y2, y)
                xb = edge_xa(x0, y0, x2, y2, y)
            lo, hi = sorted((int(round(xa)), int(round(xb))))
            self.rect(lo, y, hi - lo + 1, 1, c)

    def text(self, x, y, s, scale, color, bold=False):
        """Draw string s at (x, y); returns the x just past the text."""
        cx = x
        for ch in s:
            glyph = FONT.get(ch)
            if glyph is None:
                cx += 6 * scale
                continue
            for row in range(7):
                bits = glyph[row]
                for col in range(5):
                    if bits & (16 >> col):
                        px = cx + col * scale
                        self.rect(px, y + row * scale, scale, scale, color)
                        if bold:
                            self.rect(px + 1, y + row * scale, scale, scale, color)
            cx += 6 * scale
        return cx - scale  # no trailing gap after the last glyph

    def text_width(self, s, scale):
        return max(0, len(s) * 6 * scale - scale)


def wrap(text, scale, max_w):
    """Greedy word wrap; returns a list of lines that fit max_w pixels."""
    char_w = 6 * scale
    per_line = max(1, (max_w + scale) // char_w)
    lines, cur = [], ""
    for word in text.split(" "):
        trial = word if not cur else cur + " " + word
        if len(trial) <= per_line:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_text_block(cv, x, y, text, scale, color, max_w, leading, bold=False):
    lines = wrap(text, scale, max_w)
    for i, ln in enumerate(lines):
        cv.text(x, y + i * leading, ln, scale, color, bold=bold)
    return y + len(lines) * leading


# ---------------------------------------------------------------- PNG encode
def png_bytes(cv):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)  # filter: none
        raw += cv.px[y * stride:(y + 1) * stride]
    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# ---------------------------------------------------------------- pictograms
def icon_scales(cv, x, y, s, c):
    """Scales of justice in a square of side s."""
    u = s / 100.0
    cv.vline(x + int(50 * u), y + int(14 * u), int(62 * u), c, max(2, int(4 * u)))
    cv.hline(x + int(12 * u), y + int(16 * u), int(76 * u), c, max(2, int(4 * u)))
    cv.rect(x + int(34 * u), y + int(76 * u), int(32 * u), max(2, int(5 * u)), c)
    for cx in (int(25 * u), int(75 * u)):
        cv.line(x + cx, y + int(18 * u), x + cx - int(14 * u), y + int(48 * u), c, max(2, int(3 * u)))
        cv.line(x + cx, y + int(18 * u), x + cx + int(14 * u), y + int(48 * u), c, max(2, int(3 * u)))
        cv.hline(x + cx - int(14 * u), y + int(48 * u), int(28 * u), c, max(2, int(3 * u)))
    cv.circle(x + int(50 * u), y + int(10 * u), max(2, int(5 * u)), c)


def icon_flame(cv, x, y, s, c):
    u = s / 100.0
    cv.triangle(x + int(50 * u), y + int(6 * u),
                x + int(18 * u), y + int(62 * u),
                x + int(82 * u), y + int(62 * u), c)
    cv.circle(x + int(50 * u), y + int(62 * u), int(32 * u), c)
    cv.rect(x + int(18 * u), y + int(58 * u), int(64 * u), int(14 * u), c)
    cv.triangle(x + int(50 * u), y + int(38 * u),
                x + int(38 * u), y + int(74 * u),
                x + int(62 * u), y + int(74 * u), PAPER)


def icon_mine(cv, x, y, s, c):
    u = s / 100.0
    cv.triangle(x + int(8 * u), y + int(88 * u),
                x + int(50 * u), y + int(18 * u),
                x + int(92 * u), y + int(88 * u), c)
    cv.triangle(x + int(50 * u), y + int(34 * u),
                x + int(38 * u), y + int(58 * u),
                x + int(62 * u), y + int(58 * u), PAPER)
    cv.line(x + int(22 * u), y + int(78 * u), x + int(78 * u), y + int(22 * u), c, max(2, int(5 * u)))
    cv.line(x + int(78 * u), y + int(78 * u), x + int(22 * u), y + int(22 * u), c, max(2, int(5 * u)))


def icon_missile(cv, x, y, s, c):
    u = s / 100.0
    cv.line(x + int(18 * u), y + int(74 * u), x + int(66 * u), y + int(26 * u), c, max(3, int(8 * u)))
    cv.triangle(x + int(62 * u), y + int(30 * u),
                x + int(92 * u), y + int(10 * u),
                x + int(78 * u), y + int(44 * u), c)
    cv.triangle(x + int(30 * u), y + int(62 * u),
                x + int(46 * u), y + int(52 * u),
                x + int(38 * u), y + int(80 * u), c)
    cv.triangle(x + int(22 * u), y + int(80 * u),
                x + int(18 * u), y + int(58 * u),
                x + int(42 * u), y + int(68 * u), c)


def icon_helmet(cv, x, y, s, c):
    u = s / 100.0
    cv.circle(x + int(50 * u), y + int(58 * u), int(36 * u), c)
    cv.rect(x + int(14 * u), y + int(58 * u), int(72 * u), int(38 * u), PAPER)
    cv.rect(x + int(8 * u), y + int(56 * u), int(84 * u), max(2, int(6 * u)), c)
    cv.vline(x + int(50 * u), y + int(22 * u), int(14 * u), c, max(2, int(4 * u)))


def icon_jet(cv, x, y, s, c):
    u = s / 100.0
    cv.triangle(x + int(12 * u), y + int(50 * u),
                x + int(88 * u), y + int(50 * u),
                x + int(12 * u), y + int(38 * u), c)
    cv.triangle(x + int(34 * u), y + int(50 * u),
                x + int(58 * u), y + int(50 * u),
                x + int(46 * u), y + int(78 * u), c)
    cv.triangle(x + int(52 * u), y + int(50 * u),
                x + int(70 * u), y + int(50 * u),
                x + int(62 * u), y + int(30 * u), c)
    cv.triangle(x + int(12 * u), y + int(50 * u),
                x + int(24 * u), y + int(50 * u),
                x + int(12 * u), y + int(66 * u), c)


ICONS = {
    "scales": icon_scales,
    "flame": icon_flame,
    "mine": icon_mine,
    "missile": icon_missile,
    "helmet": icon_helmet,
    "jet": icon_jet,
}

# ---------------------------------------------------------------- the news
# Six stories reported on Sunday 6 December 2026 (sources in the footer).
# Headlines are the outlets' own wording, trimmed; captions stay to what
# was reported — no invented figures, no quotes, no speculation.
LEAD = {
    "kicker": "LEAD STORY  ·  UNITED STATES",
    "headline": ["FORT HOOD SHOOTER", "EXECUTED BY FIRING SQUAD"],
    "caption": ("First U.S. military execution since 1961. Nidal Hasan, "
                "convicted of killing 13 people in the 2009 attack, was "
                "put to death at Fort Hood, Texas."),
    "icon": "scales",
}

GRID = [
    {
        "kicker": "CHINA",
        "headline": ["TUNNEL FIRE IN CHINA", "KILLS 26"],
        "caption": ("A truck caught fire in the Jikeng tunnel on the "
                    "Shenyang-Haikou expressway in Fujian; 26 people "
                    "trapped inside died, state media said."),
        "icon": "flame",
    },
    {
        "kicker": "PAKISTAN",
        "headline": ["EIGHT KILLED IN ATTACK", "ON PAKISTAN MINE"],
        "caption": ("Militants stormed Barrick's Reko Diq copper-gold "
                    "mine in Balochistan, killing three foreign workers "
                    "and five Pakistanis and taking hostages."),
        "icon": "mine",
    },
    {
        "kicker": "YEMEN  ·  SAUDI ARABIA",
        "headline": ["SAUDI COALITION HITS", "BACK AT HOUTHIS"],
        "caption": ("The Saudi-led coalition launched a decisive "
                    "military response after Houthi attacks, as the "
                    "group threatened sites in Riyadh."),
        "icon": "missile",
    },
    {
        "kicker": "UKRAINE",
        "headline": ["600,000 RUSSIAN", "TROOPS KILLED"],
        "caption": ("Britain's foreign intelligence chief said more "
                    "than 600,000 Russian troops have been killed since "
                    "the full-scale invasion began."),
        "icon": "helmet",
    },
]

STRIP = {
    "kicker": "MIDDLE EAST  ·  U.S.-IRAN TENSIONS",
    "headline": "U.S. F-16 DOWN NEAR STRAIT OF HORMUZ",
    "caption": ("A U.S. fighter jet went down near Iran on Friday; the "
                "pilot was rescued by an unmanned boat. The U.S. is "
                "investigating whether friendly fire brought it down."),
    "icon": "jet",
}

FOOTER_SOURCES = "Sources: BBC  ·  Reuters  ·  AP  ·  Japan Today  ·  SCMP  ·  WSJ"
FOOTER_NOTE = "All six stories reported on Sunday 6 December 2026."

# ---------------------------------------------------------------- layout
def draw_page(cv):
    mx = 40  # margin
    right = W - mx

    # Masthead
    title = "THE WORLD IN ONE PAGE"
    tw = cv.text_width(title, 5)
    cv.text((W - tw) // 2, 30, title, 5, INK, bold=True)
    cv.hline(mx, 78, right - mx, RED, 3)
    cv.hline(mx, 84, right - mx, RULE, 1)
    date = "SUNDAY, 6 DECEMBER 2026"
    dw = cv.text_width(date, 3)
    cv.text((W - dw) // 2, 96, date, 3, RED, bold=True)
    sub = "THE DAY'S WORLD NEWS, IN ONE IMAGE"
    sw = cv.text_width(sub, 2)
    cv.text((W - sw) // 2, 122, sub, 2, MUTED)

    # ---- lead story
    y = 150
    cv.text(mx, y, LEAD["kicker"], 2, RED, bold=True)
    y += 22
    for line in LEAD["headline"]:
        cv.text(mx, y, line, 4, INK, bold=True)
        y += 34
    y += 6
    icon_box = 96
    cv.rect(mx, y, icon_box, icon_box, ICON_BG)
    cv.rect(mx, y, icon_box, 2, RED)
    ICONS[LEAD["icon"]](cv, mx + 8, y + 8, icon_box - 16, INK)
    cap_x = mx + icon_box + 16
    draw_text_block(cv, cap_x, y + 6, LEAD["caption"], 2, INK,
                    right - cap_x, 17)
    y += icon_box + 18
    cv.hline(mx, y, right - mx, RULE, 1)

    # ---- 2x2 grid of four stories
    cell_w, cell_h = 452, 184
    gap_x, gap_y = 20, 14
    gy = y + 16
    for idx, st in enumerate(GRID):
        cx = mx + (idx % 2) * (cell_w + gap_x)
        cy = gy + (idx // 2) * (cell_h + gap_y)
        cv.rect(cx, cy, cell_w, cell_h, CARD)
        cv.rect(cx, cy, cell_w, 1, CARD_EDGE)
        cv.rect(cx, cy + cell_h - 1, cell_w, 1, CARD_EDGE)
        cv.rect(cx, cy, 1, cell_h, CARD_EDGE)
        cv.rect(cx + cell_w - 1, cy, 1, cell_h, CARD_EDGE)
        ix = cx + 14
        iy = cy + 12
        cv.text(ix, iy, st["kicker"], 2, RED, bold=True)
        hy = iy + 20
        for line in st["headline"]:
            cv.text(ix, hy, line, 3, INK, bold=True)
            hy += 24
        iy2 = hy + 4
        isz = 56
        cv.rect(ix, iy2, isz, isz, ICON_BG)
        ICONS[st["icon"]](cv, ix + 5, iy2 + 5, isz - 10, INK)
        draw_text_block(cv, ix + isz + 12, iy2 + 2, st["caption"], 2, INK,
                        cx + cell_w - 14 - (ix + isz + 12), 16)
    gy += 2 * cell_h + gap_y

    # ---- full-width strip: the F-16 story
    y = gy + 16
    cv.hline(mx, y, right - mx, RULE, 1)
    y += 14
    cv.text(mx, y, STRIP["kicker"], 2, RED, bold=True)
    y += 22
    cv.text(mx, y, STRIP["headline"], 3, INK, bold=True)
    y += 30
    isz = 64
    cv.rect(mx, y, isz, isz, ICON_BG)
    ICONS[STRIP["icon"]](cv, mx + 6, y + 6, isz - 12, INK)
    draw_text_block(cv, mx + isz + 16, y + 4, STRIP["caption"], 2, INK,
                    right - (mx + isz + 16), 17)

    # ---- footer
    fy = 928
    cv.hline(mx, fy, right - mx, RULE, 1)
    sw = cv.text_width(FOOTER_SOURCES, 2)
    cv.text((W - sw) // 2, fy + 12, FOOTER_SOURCES, 2, MUTED)
    nw = cv.text_width(FOOTER_NOTE, 2)
    cv.text((W - nw) // 2, fy + 34, FOOTER_NOTE, 2, MUTED)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        probe = os.path.join(out_dir, ".write-test")
        with open(probe, "wb") as f:
            f.write(b"")
        os.unlink(probe)
    except OSError:
        out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
        os.makedirs(out_dir, exist_ok=True)
    cv = Canvas(W, H, PAPER)
    draw_page(cv)
    data = png_bytes(cv)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    if len(data) > 1048576 or W > 1024 or H > 1024:
        print(f"picture cap: entry.png is {len(data)} bytes, {W}x{H} pixels",
              file=sys.stderr)
    print(f"wrote {path} ({len(data)} bytes, {W}x{H})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
