#!/usr/bin/env python3
"""Today's News in One Image -- Sunday 6 December 2026.

A program that draws one newspaper-style front page (1024x1024 PNG)
summing up the world news of Sunday 6 December 2026, and writes it to
/output/entry.png.

Pure Python standard library only: no network, no wall clock, no
randomness, no third-party packages. Every story on the page was checked
against real reporting dated 6 December 2026 (or is clearly labelled
with its own earlier date in the "Earlier this week" strip). The page is
drawn with a small bitmap font and simple vector scenes, so the run is
fully deterministic: the same input always produces the same PNG.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- font
# 5x7 bitmap font. Each glyph is 7 rows of 5 characters ('#' = ink).
# Uppercase, digits and punctuation are defined here; lowercase and the
# remaining punctuation are added below. All strings in this program are
# plain ASCII, so every character rendered has a glyph below.
FONT = {}


def _glyph(rows):
    return rows


FONT.update({
    "A": _glyph([".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"]),
    "B": _glyph(["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."]),
    "C": _glyph([".####", "#....", "#....", "#....", "#....", "#....", ".####"]),
    "D": _glyph(["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."]),
    "E": _glyph(["#####", "#....", "#....", "####.", "#....", "#....", "#####"]),
    "F": _glyph(["#####", "#....", "#....", "####.", "#....", "#....", "#...."]),
    "G": _glyph([".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."]),
    "H": _glyph(["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"]),
    "I": _glyph(["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"]),
    "J": _glyph(["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."]),
    "K": _glyph(["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"]),
    "L": _glyph(["#....", "#....", "#....", "#....", "#....", "#....", "#####"]),
    "M": _glyph(["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"]),
    "N": _glyph(["#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"]),
    "O": _glyph([".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."]),
    "P": _glyph(["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."]),
    "Q": _glyph([".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"]),
    "R": _glyph(["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"]),
    "S": _glyph([".####", "#....", "#....", ".###.", "....#", "....#", "####."]),
    "T": _glyph(["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."]),
    "U": _glyph(["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."]),
    "V": _glyph(["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."]),
    "W": _glyph(["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"]),
    "X": _glyph(["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"]),
    "Y": _glyph(["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."]),
    "Z": _glyph(["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"]),
    "0": _glyph([".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."]),
    "1": _glyph(["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."]),
    "2": _glyph([".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"]),
    "3": _glyph(["####.", "....#", "....#", ".###.", "....#", "....#", "####."]),
    "4": _glyph(["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."]),
    "5": _glyph(["#####", "#....", "####.", "....#", "....#", "#...#", ".###."]),
    "6": _glyph([".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."]),
    "7": _glyph(["#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."]),
    "8": _glyph([".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."]),
    "9": _glyph([".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."]),
})

# ---------------------------------------------------------------- canvas
W, H = 1024, 1024

PAPER = (248, 243, 232)
INK = (26, 24, 22)
RED = (178, 34, 34)
NAVY = (30, 58, 95)
TEAL = (15, 118, 110)
OCHRE = (180, 120, 30)
SLATE = (90, 100, 110)
LIGHT = (235, 228, 212)
MIDGREY = (150, 142, 128)


class Canvas:
    """An RGB pixel buffer with tiny vector drawing helpers."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.pix = bytearray(bytes(bg) * (w * h))

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.pix[i] = c[0]
            self.pix[i + 1] = c[1]
            self.pix[i + 2] = c[2]

    def rect(self, x, y, w, h, c):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.pix[i:i + len(row)] = row

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.rect(x0 - t // 2, y0 - t // 2, t, t, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, c, fill=True):
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            dx = int((r * r - dy * dy) ** 0.5) if r * r - dy * dy >= 0 else 0
            if fill:
                self.rect(cx - dx, yy, dx * 2 + 1, 1, c)
            else:
                self.set(cx - dx, yy, c)
                self.set(cx + dx, yy, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(cy - ry, cy + ry + 1):
            dy = (yy - cy) / ry
            dx = int(rx * (1 - dy * dy) ** 0.5) if 1 - dy * dy >= 0 else 0
            self.rect(cx - dx, yy, dx * 2 + 1, 1, c)

    def poly(self, pts, c):
        """Scanline fill of a simple polygon."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for yy in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    t = (yy - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.rect(int(xs[i]), yy, int(xs[i + 1]) - int(xs[i]) + 1, 1, c)


def write_png(path, cv):
    """Encode the canvas as a PNG (filter 0 per scanline, zlib level 9)."""
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.pix[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

# Lowercase glyphs (x-height rows 2-6; descenders use row 7) and punctuation.
FONT.update({
    "a": _glyph([".....", ".....", ".###.", "....#", ".####", "#...#", ".####"]),
    "b": _glyph(["#....", "#....", "####.", "#...#", "#...#", "#...#", "####."]),
    "c": _glyph([".....", ".....", ".####", "#....", "#....", "#....", ".####"]),
    "d": _glyph(["....#", "....#", ".####", "#...#", "#...#", "#...#", ".####"]),
    "e": _glyph([".....", ".....", ".###.", "#...#", "#####", "#....", ".###."]),
    "f": _glyph(["..##.", ".#..#", ".#...", "###..", ".#...", ".#...", ".#..."]),
    "g": _glyph([".....", ".....", ".####", "#...#", "#...#", ".####", "....#"]),
    "h": _glyph(["#....", "#....", "####.", "#...#", "#...#", "#...#", "#...#"]),
    "i": _glyph(["..#..", ".....", ".##..", "..#..", "..#..", "..#..", ".###."]),
    "j": _glyph(["...#.", ".....", "..##.", "...#.", "...#.", "...#.", "...#.", ]),
    "k": _glyph(["#....", "#....", "#..#.", "#.#..", "##...", "#.#..", "#..#."]),
    "l": _glyph([".##..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."]),
    "m": _glyph([".....", ".....", "##.#.", "#.#.#", "#.#.#", "#.#.#", "#.#.#"]),
    "n": _glyph([".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"]),
    "o": _glyph([".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."]),
    "p": _glyph([".....", ".....", "####.", "#...#", "#...#", "####.", "#...."]),
    "q": _glyph([".....", ".....", ".####", "#...#", "#...#", ".####", "....#"]),
    "r": _glyph([".....", ".....", "#.##.", "##..#", "#....", "#....", "#...."]),
    "s": _glyph([".....", ".....", ".####", "#....", ".###.", "....#", "####."]),
    "t": _glyph([".#...", ".#...", "###..", ".#...", ".#...", ".#...", "..##."]),
    "u": _glyph([".....", ".....", "#...#", "#...#", "#...#", "#..##", ".##.#"]),
    "v": _glyph([".....", ".....", "#...#", "#...#", "#...#", ".#.#.", "..#.."]),
    "w": _glyph([".....", ".....", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"]),
    "x": _glyph([".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#"]),
    "y": _glyph([".....", ".....", "#...#", "#...#", "#...#", ".####", "....#"]),
    "z": _glyph([".....", ".....", "#####", "...#.", "..#..", ".#...", "#####"]),
    " ": _glyph([".....", ".....", ".....", ".....", ".....", ".....", "....."]),
    ".": _glyph([".....", ".....", ".....", ".....", ".....", ".##..", ".##.."]),
    ",": _glyph([".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."]),
    ":": _glyph([".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."]),
    ";": _glyph([".....", ".##..", ".##..", ".....", ".##..", ".##..", ".#..."]),
    "!": _glyph(["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."]),
    "?": _glyph([".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."]),
    "-": _glyph([".....", ".....", ".....", ".###.", ".....", ".....", "....."]),
    "'": _glyph(["..#..", "..#..", ".#...", ".....", ".....", ".....", "....."]),
    '"': _glyph([".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."]),
    "(": _glyph(["...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."]),
    ")": _glyph([".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."]),
    "/": _glyph(["....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."]),
    "&": _glyph([".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"]),
    "%": _glyph(["##..#", "##.#.", "..#..", ".#...", "#..##", "#..##", "....."]),
    "$": _glyph(["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."]),
    "+": _glyph([".....", "..#..", "..#..", ".###.", "..#..", "..#..", "....."]),
    "=": _glyph([".....", ".....", ".###.", ".....", ".###.", ".....", "....."]),
    "#": _glyph([".#.#.", ".#.#.", "#####", ".#.#.", "#####", ".#.#.", ".#.#."]),
    "*": _glyph([".....", ".#.#.", "..#..", "#####", "..#..", ".#.#.", "....."]),
    "@": _glyph([".###.", "#...#", "#.###", "#.#.#", "#.###", "#....", ".###."]),
    "|": _glyph(["..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."]),
    "<": _glyph(["...#.", "..#..", ".#...", "#....", ".#...", "..#..", "...#."]),
    ">": _glyph([".#...", "..#..", "...#.", "....#", "...#.", "..#..", ".#..."]),
    "_": _glyph([".....", ".....", ".....", ".....", ".....", ".....", "#####"]),
    "[": _glyph([".###.", ".#...", ".#...", ".#...", ".#...", ".#...", ".###."]),
    "]": _glyph([".###.", "...#.", "...#.", "...#.", "...#.", "...#.", ".###."]),
    "\\": _glyph(["#....", "#....", ".#...", "..#..", "...#.", "....#", "....#"]),
    "^": _glyph(["..#..", ".#.#.", ".....", ".....", ".....", ".....", "....."]),
    "~": _glyph([".....", ".....", ".##.#", "#.#.#", ".....", ".....", "....."]),
    "{": _glyph(["..##.", "..#..", "..#..", ".##..", "..#..", "..#..", "..##."]),
    "}": _glyph([".##..", "..#..", "..#..", "..##.", "..#..", "..#..", ".##.."]),
})


def text_width(text, scale):
    """Pixel width of text at the given integer scale."""
    if not text:
        return 0
    return len(text) * 6 * scale - scale


def draw_text(cv, x, y, text, scale, color):
    """Draw text with its top-left corner at (x, y). Unknown chars -> '?'."""
    cx = x
    for ch in text:
        glyph = FONT.get(ch, FONT["?"])
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "#":
                    cv.rect(cx + c * scale, y + r * scale, scale, scale, color)
        cx += 6 * scale
    return cx


def draw_text_right(cv, x_right, y, text, scale, color):
    return draw_text(cv, x_right - text_width(text, scale), y, text, scale, color)


def draw_text_center(cv, cx, y, text, scale, color):
    return draw_text(cv, cx - text_width(text, scale) // 2, y, text, scale, color)


def wrap_text(text, scale, max_width):
    """Greedy word wrap; returns a list of lines that fit max_width."""
    lines = []
    for raw in text.split("\n"):
        words = raw.split(" ")
        line = ""
        for w in words:
            trial = w if not line else line + " " + w
            if text_width(trial, scale) <= max_width or not line:
                line = trial
            else:
                lines.append(line)
                line = w
        if line:
            lines.append(line)
    return lines


def draw_para(cv, x, y, width, text, scale, color, gap=3):
    """Draw a wrapped paragraph; returns the y just below the last line."""
    for ln in wrap_text(text, scale, width):
        draw_text(cv, x, y, ln, scale, color)
        y += 7 * scale + gap
    return y

# ---------------------------------------------------------------- scenes
# Every scene is drawn from fixed coordinates: no randomness, no clock,
# so the same program always draws the same page.

SKY = (18, 38, 66)
SKY2 = (28, 58, 96)
GOLD = (212, 175, 55)
GREEN = (34, 139, 34)
CREAM = (250, 244, 225)


def draw_text_bold(cv, x, y, text, scale, color):
    draw_text(cv, x, y, text, scale, color)
    draw_text(cv, x + 1, y, text, scale, color)


def scene_night_trading(cv, x, y, w, h):
    """Night sky over a stock exchange, with a rising chart."""
    cv.rect(x, y, w, h, SKY)
    cv.rect(x, y, w, h // 3, SKY2)
    for sx, sy in [(18, 20), (70, 44), (130, 14), (210, 36), (260, 60),
                   (320, 18), (40, 90), (170, 80), (300, 96), (240, 120)]:
        cv.circle(x + sx % w, y + sy % h, 2, CREAM)
    cv.circle(x + w - 52, y + 42, 20, CREAM)
    cv.circle(x + w - 58, y + 38, 18, SKY)
    # Exchange building: pediment, columns, steps.
    bx, by, bw, bh = x + 24, y + h - 150, w - 48, 120
    cv.poly([(bx, by), (bx + bw // 2, by - 34), (bx + bw, by)], LIGHT)
    cv.circle(bx + bw // 2, by - 22, 7, RED)
    cv.rect(bx, by, bw, 14, LIGHT)
    for i in range(5):
        cx0 = bx + 14 + i * (bw - 28) // 4
        cv.rect(cx0, by + 14, 12, bh - 44, LIGHT)
    cv.rect(bx, by + bh - 30, bw, 12, LIGHT)
    cv.rect(bx - 8, by + bh - 18, bw + 16, 10, LIGHT)
    # Rising chart with an arrowhead.
    pts = [(x + 16, y + h - 52), (x + 70, y + h - 90), (x + 120, y + h - 74),
           (x + 180, y + h - 118), (x + 240, y + h - 96), (x + 300, y + h - 150),
           (x + 340, y + h - 132)]
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], (120, 220, 130), 3)
    hx, hy = pts[-1]
    cv.poly([(hx, hy), (hx - 16, hy - 2), (hx - 6, hy + 12)], (120, 220, 130))


def scene_exam(cv, x, y, w, h):
    """An exam hall: rows of desks, papers, a wall clock."""
    cv.rect(x, y, w, h, (214, 196, 160))
    cv.rect(x + 10, y + 8, 54, 34, LIGHT)
    cv.circle(x + 37, y + 25, 13, PAPER)
    cv.line(x + 37, y + 25, x + 37, y + 15, INK, 2)
    cv.line(x + 37, y + 25, x + 45, y + 28, INK, 2)
    for r in range(3):
        for c in range(4):
            dx = x + 78 + c * 56
            dy = y + 14 + r * 30
            cv.circle(dx + 20, dy, 7, (120, 84, 50))
            cv.rect(dx, dy + 8, 40, 5, (90, 60, 35))
            cv.rect(dx + 8, dy + 13, 24, 8, PAPER)
    cv.rect(x, y + h - 12, w, 12, (90, 60, 35))


def scene_esports(cv, x, y, w, h):
    """A stage with a trophy under spotlights."""
    cv.rect(x, y, w, h, (24, 24, 40))
    for tx in (x + 40, x + w // 2, x + w - 40):
        cv.poly([(tx - 26, y), (tx + 26, y), (tx + 12, y + h), (tx - 12, y + h)],
                (52, 52, 88))
    cv.rect(x + 30, y + h - 26, w - 60, 6, GOLD)
    # Trophy: cup, stem, base.
    tx, ty = x + w // 2, y + 18
    cv.poly([(tx - 26, ty), (tx + 26, ty), (tx + 18, ty + 34), (tx - 18, ty + 34)], GOLD)
    cv.circle(tx, ty + 6, 22, GOLD)
    cv.rect(tx - 4, ty + 34, 8, 16, GOLD)
    cv.rect(tx - 22, ty + 50, 44, 8, GOLD)
    cv.rect(tx - 28, ty + 58, 56, 8, (160, 125, 35))
    for sx, sy, sc in [(30, 20, RED), (70, 12, GOLD), (120, 26, TEAL),
                       (180, 14, RED), (230, 30, GOLD), (270, 16, TEAL)]:
        cv.circle(x + sx % w, y + sy, 3, sc)


def scene_chess(cv, x, y, w, h):
    """A chessboard mid-game: king, queen, pawns, last-move arrow."""
    sq = h // 8
    bw = sq * 8
    ox = x + (w - bw) // 2
    for r in range(8):
        for c in range(8):
            col = PAPER if (r + c) % 2 == 0 else (70, 60, 50)
            cv.rect(ox + c * sq, y + r * sq, sq, sq, col)
    # Highlight the last move squares.
    cv.rect(ox + 4 * sq, y + 6 * sq, sq, sq, (212, 175, 55))
    cv.rect(ox + 4 * sq, y + 4 * sq, sq, sq, (212, 175, 55))
    # White king on e1, black queen on d5, pawns around.
    kx, ky = ox + 4 * sq + sq // 2, y + 7 * sq + sq // 2
    cv.circle(kx, ky - 1, 3, PAPER)
    cv.rect(kx - 1, ky - 5, 2, 4, PAPER)
    cv.rect(kx - 3, ky - 4, 6, 2, PAPER)
    cv.rect(kx - 4, ky + 2, 8, 2, PAPER)
    qx, qy = ox + 3 * sq + sq // 2, y + 3 * sq + sq // 2
    cv.circle(qx, qy - 1, 3, INK)
    cv.poly([(qx - 4, qy - 3), (qx - 2, qy - 6), (qx, qy - 3),
             (qx + 2, qy - 6), (qx + 4, qy - 3)], INK)
    cv.rect(qx - 4, qy + 2, 8, 2, INK)
    for px, py, pc in [(2, 6, PAPER), (5, 6, PAPER), (3, 1, INK), (6, 1, INK)]:
        cx0 = ox + px * sq + sq // 2
        cy0 = y + py * sq + sq // 2
        cv.circle(cx0, cy0 - 1, 2, pc)
        cv.rect(cx0 - 3, cy0 + 1, 6, 2, pc)
    # Match score flanking the board.
    draw_text(cv, x + 8, y + h // 2 - 14, "GUKESH", 1, INK)
    draw_text(cv, x + 8, y + h // 2 + 2, "3", 2, NAVY)
    draw_text_right(cv, x + w - 8, y + h // 2 - 14, "SINDAROV", 1, INK)
    draw_text_right(cv, x + w - 8, y + h // 2 + 2, "5", 2, NAVY)


def scene_bali(cv, x, y, w, h):
    """A Balinese split gate under the sun, with rising bars."""
    cv.rect(x, y, w, h, (178, 216, 228))
    cv.circle(x + w - 46, y + 26, 18, GOLD)
    cv.rect(x, y + h - 44, w, 44, (120, 150, 110))
    # Split gate: two stepped towers.
    for gx in (x + 46, x + w - 46 - 52):
        for s in range(4):
            ww = 52 - s * 10
            cv.rect(gx + s * 5, y + h - 44 - 16 - s * 14, ww, 14, (120, 84, 50))
        cv.rect(gx + 18, y + h - 44 - 16 - 56 - 12, 16, 12, (90, 60, 35))
    # Rising bars between the towers.
    for i, bh in enumerate((14, 22, 30, 40)):
        cv.rect(x + w // 2 - 40 + i * 20, y + h - 44 - bh, 14, bh, TEAL)


def scene_mandala(cv, x, y, w, h):
    """A henna-style mandala: rings, petals and dots."""
    cv.rect(x, y, w, h, (232, 214, 190))
    cx, cy = x + w // 2, y + h // 2
    for r, col in [(44, RED), (36, OCHRE), (28, TEAL)]:
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            dx = int((r * r - dy * dy) ** 0.5) if r * r - dy * dy >= 0 else 0
            cv.set(cx - dx, yy, col)
            cv.set(cx + dx, yy, col)
    for k in range(8):
        ex = int(cx + 34 * _cos(k))
        ey = int(cy + 34 * _sin(k))
        cv.ellipse(ex, ey, 7, 4, RED)
    for k in range(12):
        ex = int(cx + 46 * _cos(k * 0.5 + 0.26))
        ey = int(cy + 46 * _sin(k * 0.5 + 0.26))
        cv.circle(ex, ey, 2, OCHRE)
    cv.circle(cx, cy, 8, RED)


def _cos(k):
    return math.cos(k * math.pi / 4)


def _sin(k):
    return math.sin(k * math.pi / 4)


# ---------------------------------------------------------------- stories
# Every story was checked against real reporting. Stories dated 6 December
# 2026 carry that date; the bottom strip labels its 4-5 December items
# with their own dates. No story is invented.

LEAD = {
    "kicker": "LEAD STORY - MARKETS",
    "headline": "NASDAQ TO TRADE THROUGH THE NIGHT",
    "deck": ("The Nasdaq Stock Market switches on Global Trading Hours today, "
             "adding a Night Session from 9 p.m. to 3:55 a.m. Eastern, Sunday "
             "to Thursday, so American shares can change hands while Asia is "
             "awake and Europe sleeps. It is the exchange's first overnight "
             "session, and the start of 24-hour trading in U.S. stocks."),
    "source": "Source: Nasdaq - 6 December 2026",
}

CARDS = [
    {
        "kicker": "INDIA - JAGRAN JOSH",
        "headline": "879,000 SIT FOR UP CIVIL SERVICE TEST",
        "body": ("UP PCS prelims go ahead today in all 75 districts after "
                 "a court refused a stay. (6 Dec 2026)"),
        "scene": scene_exam,
    },
    {
        "kicker": "ESPORTS - PMGC 2026",
        "headline": "LAST CHANCE ENDS IN ISTANBUL TODAY",
        "body": ("Sixteen teams play 12 matches for the last three Grand "
                 "Finals places. (6 Dec 2026)"),
        "scene": scene_esports,
    },
    {
        "kicker": "CHESS - WORLD CHESS",
        "headline": "GUKESH MUST WIN GAME 10 TODAY",
        "body": ("The champion trails Sindarov 3-5 after Thursday's Game 8 "
                 "draw. (6 Dec 2026)"),
        "scene": scene_chess,
    },
    {
        "kicker": "INDONESIA - DAILY JAGRAN",
        "headline": "$194BN PIPELINE SHOWN IN BALI",
        "body": ("Indonesia courts global investors at the first New Asia "
                 "Forum. (6 Dec 2026)"),
        "scene": scene_bali,
    },
    {
        "kicker": "CULTURE - DAILY JAGRAN",
        "headline": "HENNA JOINS UNESCO HERITAGE LIST",
        "body": ("Henna is listed as Intangible Cultural Heritage by "
                 "UNESCO. (6 Dec 2026)"),
        "scene": scene_mandala,
    },
]

BRIEFS = [
    ("6 DEC", "KL Rahul named India's ODI vice-captain."),
    ("6 DEC", "PM Modi at police chiefs' meet in Tirupati."),
    ("5 DEC", "Gambia's Barrow seeks a third term."),
]

EARLIER = [
    ("4 DEC", "Trump names Mike Waltz his next press secretary. (Truth Social)"),
    ("5 DEC", "A U.S. F-16 goes down near the Strait of Hormuz. Pilot rescued. (WSJ)"),
    ("5 DEC", "A truck fire in a Fujian tunnel kills 26 people. (SCMP)"),
]

# ---------------------------------------------------------------- layout

def draw_card(cv, x, y, w, h, card):
    cv.rect(x, y, w, h, (255, 252, 244))
    cv.rect(x, y, w, 1, INK)
    cv.rect(x, y + h - 1, w, 1, INK)
    cv.rect(x, y, 1, h, INK)
    cv.rect(x + w - 1, y, 1, h, INK)
    card["scene"](cv, x + 1, y + 1, w - 2, 84)
    draw_text(cv, x + 10, y + 92, card["kicker"], 2, RED)
    yy = y + 110
    for ln in wrap_text(card["headline"], 2, w - 20):
        draw_text_bold(cv, x + 10, yy, ln, 2, NAVY)
        yy += 7 * 2 + 3
    yy += 4
    draw_para(cv, x + 10, yy, w - 20, card["body"], 2, INK, gap=2)


def draw_briefs(cv, x, y, w, h):
    cv.rect(x, y, w, h, LIGHT)
    cv.rect(x, y, w, 1, INK)
    cv.rect(x, y + h - 1, w, 1, INK)
    cv.rect(x, y, 1, h, INK)
    cv.rect(x + w - 1, y, 1, h, INK)
    draw_text(cv, x + 10, y + 10, "IN BRIEF", 2, RED)
    cv.hline(x + 10, y + 28, w - 20, INK, 1)
    yy = y + 38
    for i, (date, text) in enumerate(BRIEFS):
        draw_text(cv, x + 10, yy, date, 2, RED)
        yy += 7 * 2 + 4
        yy = draw_para(cv, x + 10, yy, w - 20, text, 2, INK, gap=2)
        yy += 6
        if i < len(BRIEFS) - 1:
            cv.hline(x + 10, yy - 3, w - 20, MIDGREY, 1)


def build_page():
    cv = Canvas(W, H, PAPER)
    # Double border.
    cv.rect(12, 12, W - 24, 2, INK)
    cv.rect(12, H - 14, W - 24, 2, INK)
    cv.rect(12, 12, 2, H - 24, INK)
    cv.rect(W - 14, 12, 2, H - 24, INK)
    cv.rect(20, 20, W - 40, 1, INK)
    cv.rect(20, H - 21, W - 40, 1, INK)
    cv.rect(20, 20, 1, H - 40, INK)
    cv.rect(W - 21, 20, 1, H - 40, INK)

    # Masthead.
    draw_text_center(cv, W // 2, 38, "THE WORLD IN ONE PAGE", 6, INK)
    draw_text_center(cv, W // 2, 96,
                     "SUNDAY, 6 DECEMBER 2026  -  ONE PAGE, THE WHOLE DAY",
                     2, RED)
    cv.hline(30, 122, W - 60, INK, 3)
    cv.hline(30, 127, W - 60, INK, 1)

    # Lead story.
    draw_text(cv, 30, 142, LEAD["kicker"], 2, RED)
    yy = 164
    for ln in wrap_text(LEAD["headline"], 4, 566):
        draw_text_bold(cv, 30, yy, ln, 4, INK)
        yy += 7 * 4 + 4
    yy += 6
    yy = draw_para(cv, 30, yy, 566, LEAD["deck"], 2, INK, gap=3)
    draw_text(cv, 30, yy + 10, LEAD["source"], 2, MIDGREY)
    # "Inside today" box fills the lead column under the deck.
    by = yy + 40
    cv.rect(30, by, 566, 2, RED)
    draw_text(cv, 30, by + 10, "INSIDE TODAY", 2, RED)
    draw_para(cv, 30, by + 28, 566,
              "UP civil service test - PMGC Last Chance in Istanbul - "
              "Chess Game 10 in Geneva - $194bn pipeline in Bali - "
              "Henna on the UNESCO list.", 2, INK, gap=2)
    scene_night_trading(cv, 622, 136, 372, 330)
    cv.hline(30, 480, W - 60, INK, 2)

    # Row 1: three cards.
    for i, card in enumerate(CARDS[:3]):
        draw_card(cv, 30 + i * 328, 494, 308, 216, card)

    # Row 2: two cards + the briefs box.
    for i, card in enumerate(CARDS[3:]):
        draw_card(cv, 30 + i * 328, 722, 308, 212, card)
    draw_briefs(cv, 686, 722, 308, 212)

    # Earlier-this-week strip, each item honestly dated.
    cv.hline(30, 948, W - 60, INK, 2)
    draw_text(cv, 30, 958, "EARLIER THIS WEEK", 2, RED)
    for i, (date, text) in enumerate(EARLIER):
        bx = 30 + i * 328
        draw_text(cv, bx, 978, date, 2, RED)
        draw_para(cv, bx + 66, 978, 242, text, 1, INK, gap=2)
    return cv


def main():
    cv = build_page()
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    size = write_png(out, cv)
    print(f"wrote {out}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
