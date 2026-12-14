#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Loaf Achieved: a flour-dusted robot's first sourdough.

Pure Python standard library only (math, os, random, struct, zlib):
a tiny hand-rolled rasterizer draws one warm storybook scene -- a cute
kitchen robot, chef hat askew and apron dusted in flour, hoisting a
golden scored sourdough loaf on a wooden board overhead in a warm
bakery kitchen. Rendered at 2x and box-downscaled for smooth edges.
Deterministic; writes /output/entry.png (or ./entry.png locally).
"""

import math
import os
import random
import struct
import zlib

S = 2                       # supersample factor
W = H = 1024
CW = W * S                  # canvas is CW x CW RGBA
INK = (94, 52, 32)          # warm brown outline
CREAM = (255, 243, 222)
WHITE = (255, 251, 242)


# ------------------------------------------------------------ rasterizer
class Canvas:
    def __init__(self):
        self.buf = bytearray(CW * CW * 4)
        self._tables = {}

    def span(self, y, x0, x1, color):
        if y < 0 or y >= CW:
            return
        x0 = max(0, x0)
        x1 = min(CW, x1)
        if x1 <= x0:
            return
        start = (y * CW + x0) * 4
        self.buf[start:start + (x1 - x0) * 4] = \
            bytes(color + (255,)) * (x1 - x0)

    def span_alpha(self, y, x0, x1, color, alpha):
        if alpha >= 255:
            self.span(y, x0, x1, color)
            return
        if y < 0 or y >= CW or alpha <= 0:
            return
        x0 = max(0, x0)
        x1 = min(CW, x1)
        if x1 <= x0:
            return
        key = (color, alpha)
        tables = self._tables.get(key)
        if tables is None:
            inv = 255 - alpha
            tables = [bytes((color[c] * alpha + v * inv) // 255
                            for v in range(256)) for c in range(3)]
            self._tables[key] = tables
        base = (y * CW) * 4
        for c in range(3):
            a = base + x0 * 4 + c
            b = base + x1 * 4 + c
            self.buf[a:b:4] = bytes(self.buf[a:b:4]).translate(tables[c])

    def _emit(self, y, x0, x1, color, alpha, clip):
        """Emit one scanline span, optionally clipped to ellipse union."""
        if clip is None:
            if alpha >= 255:
                self.span(y, x0, x1, color)
            else:
                self.span_alpha(y, x0, x1, color, alpha)
            return
        ivs = []
        for ccx, ccy, crx, cry in clip:      # clip ellipses, canvas coords
            dy = (y + 0.5 - ccy) / cry
            if -1.0 < dy < 1.0:
                dx = crx * math.sqrt(1.0 - dy * dy)
                ivs.append((int(ccx - dx), int(ccx + dx)))
        ivs.sort()
        for a, b in ivs:
            a = max(a, x0)
            b = min(b, x1)
            if b > a:
                if alpha >= 255:
                    self.span(y, a, b, color)
                else:
                    self.span_alpha(y, a, b, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255, clip=None):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y + 0.5 - cy) / ry
            if -1.0 < dy < 1.0:
                dx = rx * math.sqrt(1.0 - dy * dy)
                self._emit(y, int(cx - dx), int(cx + dx), color, alpha, clip)

    def ellipse_o(self, cx, cy, rx, ry, color, ow=5):
        """Filled ellipse with outline."""
        self.ellipse(cx, cy, rx, ry, INK)
        self.ellipse(cx, cy, rx - ow, ry - ow, color)

    def rect(self, x0, y0, x1, y1, color, alpha=255, clip=None):
        for y in range(int(y0 * S), int(y1 * S)):
            self._emit(y, int(x0 * S), int(x1 * S), color, alpha, clip)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=255):
        x0, y0, x1, y1, r = x0 * S, y0 * S, x1 * S, y1 * S, r * S
        for y in range(int(y0), int(y1)):
            yy = y + 0.5
            if yy < y0 + r:
                dy = (y0 + r - yy) / r
            elif yy > y1 - r:
                dy = (yy - (y1 - r)) / r
            else:
                dy = 0.0
            inset = r - r * math.sqrt(max(0.0, 1.0 - dy * dy)) if dy else 0
            if alpha >= 255:
                self.span(y, int(x0 + inset), int(x1 - inset), color)
            else:
                self.span_alpha(y, int(x0 + inset), int(x1 - inset),
                                color, alpha)

    def rrect_o(self, x0, y0, x1, y1, r, color, ow=5):
        self.rrect(x0, y0, x1, y1, r, INK)
        self.rrect(x0 + ow, y0 + ow, x1 - ow, y1 - ow,
                   max(2, r - ow), color)

    def polygon(self, pts, color, alpha=255):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            yy = y + 0.5
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if alpha >= 255:
                    self.span(y, int(xs[i]), int(xs[i + 1]), color)
                else:
                    self.span_alpha(y, int(xs[i]), int(xs[i + 1]),
                                    color, alpha)

    def polygon_o(self, pts, color, ow=5):
        self.polygon(pts, color)
        for i in range(len(pts)):
            self.line([pts[i], pts[(i + 1) % len(pts)]], ow, INK)

    def line(self, pts, width, color, alpha=255):
        """Thick polyline with round caps and joints."""
        r = width / 2.0
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            dx, dy = x2 - x1, y2 - y1
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln * r, dx / ln * r
            self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)],
                         color, alpha)
        for x, y in pts:
            self.ellipse(x, y, r, r, color, alpha)

    def arc(self, cx, cy, rx, ry, start, end, width, color, alpha=255):
        steps = max(8, int(abs(end - start) / 6))
        pts = []
        for i in range(steps + 1):
            a = math.radians(start + (end - start) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.line(pts, width, color, alpha)

    def vgrad(self, x0, y0, x1, y1, top, bottom, r=0):
        for yi in range(int(y0), int(y1)):
            t = (yi - y0) / max(1.0, (y1 - y0 - 1))
            color = tuple(int(top[c] + (bottom[c] - top[c]) * t)
                          for c in range(3))
            if r:
                self.rrect(x0, yi, x1, yi + 1.6, min(r, 1.6), color)
            else:
                self.rect(x0, yi, x1, yi + 1, color)

    def glow(self, cx, cy, rx, ry, color, alpha):
        """Soft glow: layered alpha ellipses, widest faintest first."""
        for i in range(5, 0, -1):
            f = 0.55 + 0.16 * i
            self.ellipse(cx, cy, rx * f, ry * f, color,
                          alpha=max(6, alpha // (i + 1)))

    def puff(self, cx, cy, r, alpha=150, tint=(255, 252, 246)):
        rng = random.Random(int(cx * 7 + cy))
        for _ in range(9):
            a = rng.uniform(0, math.tau)
            dist = rng.uniform(0, r * 0.55)
            rr = rng.uniform(r * 0.42, r * 0.72)
            x = cx + dist * math.cos(a)
            y = cy + dist * math.sin(a) * 0.7
            self.ellipse(x, y, rr, rr * 0.78, tint, alpha // 3)
        self.ellipse(cx, cy, r * 0.62, r * 0.48, tint, alpha // 3)

    def speckles(self, region, n, colors, rmax, seed, alpha=90, clip=None):
        rng = random.Random(seed)
        for _ in range(n):
            x = rng.uniform(region[0], region[2])
            y = rng.uniform(region[1], region[3])
            if clip is not None and not any(
                    ((x - ccx) / crx) ** 2 + ((y - ccy) / cry) ** 2 < 1
                    for ccx, ccy, crx, cry in clip):
                continue
            r = rng.uniform(1, rmax)
            self.ellipse(x, y, r, r, colors[rng.randrange(len(colors))],
                         alpha)

    def star(self, cx, cy, r, color):
        pts = []
        for i in range(8):
            ang = math.pi / 4 * i - math.pi / 2
            rad = r if i % 2 == 0 else r * 0.34
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        self.polygon(pts, color)

    def handprint(self, cx, cy, scale, rot, color, alpha=200):
        a = math.radians(rot)
        ca, sa = math.cos(a), math.sin(a)

        def tr(x, y):
            return (cx + (x * ca - y * sa) * scale,
                    cy + (x * sa + y * ca) * scale)

        px, py = tr(0, 12)
        self.ellipse(px, py, 17 * scale, 19 * scale, color, alpha)
        for dx, dy in ((-21, -22), (-8, -30), (5, -31), (18, -25), (27, -2)):
            self.line([tr(dx * 0.5, 2), tr(dx, dy)], 10 * scale,
                      color, alpha)

    def blob(self, cx, cy, rx, ry, base, dark, light, ow=5):
        """Ellipse with soft bottom shade + top highlight: cheap 3D form."""
        clip = [(cx * S, cy * S, rx * S, ry * S)]
        self.ellipse(cx, cy, rx, ry, base)
        self.ellipse(cx - rx * 0.1, cy + ry * 0.62, rx * 0.95, ry * 0.62,
                     dark, 105, clip)
        self.ellipse(cx - rx * 0.22, cy - ry * 0.52, rx * 0.55, ry * 0.4,
                     light, 115, clip)
        if ow:
            self.arc(cx, cy, rx - ow / 2, ry - ow / 2, 0, 360, ow, INK)


C = Canvas()

# ------------------------------------------------------------- tiny font
# Stroke glyphs in a 0.7 x 1.0 box (y down), just the letters we need.
GLYPHS = {
    "f": [[(0.58, 0.02), (0.38, 0.0), (0.3, 0.18), (0.3, 1.0)],
          [(0.1, 0.42), (0.54, 0.42)]],
    "r": [[(0.15, 0.35), (0.15, 1.0)],
          [(0.15, 0.52), (0.34, 0.36), (0.54, 0.42), (0.56, 0.66)]],
    "e": [[(0.56, 0.56), (0.14, 0.56), (0.14, 0.44), (0.34, 0.34),
           (0.56, 0.44), (0.56, 0.76), (0.34, 0.97), (0.14, 0.86)]],
    "s": [[(0.56, 0.44), (0.34, 0.34), (0.14, 0.46), (0.2, 0.63),
           (0.5, 0.73), (0.56, 0.88), (0.34, 0.99), (0.12, 0.9)]],
    "h": [[(0.15, 0.0), (0.15, 1.0)],
          [(0.15, 0.56), (0.34, 0.38), (0.56, 0.46), (0.56, 1.0)]],
    "!": [[(0.32, 0.05), (0.32, 0.68)]],
    "u": [[(0.14, 0.35), (0.14, 0.84), (0.34, 0.99), (0.56, 0.84),
           (0.56, 0.35)], [(0.56, 0.72), (0.56, 1.0)]],
    "d": [[(0.56, 0.0), (0.56, 1.0)]],
    "g": [[(0.56, 0.38), (0.56, 0.94), (0.34, 1.1), (0.14, 0.98)]],
    "F": [[(0.58, 0.0), (0.15, 0.0), (0.15, 1.0)],
          [(0.15, 0.48), (0.48, 0.48)]],
    "L": [[(0.15, 0.0), (0.15, 1.0), (0.58, 1.0)]],
    "U": [[(0.12, 0.0), (0.12, 0.8), (0.35, 1.0), (0.58, 0.8),
           (0.58, 0.0)]],
    "R": [[(0.15, 1.0), (0.15, 0.0), (0.44, 0.0), (0.58, 0.2),
           (0.44, 0.46), (0.15, 0.46)],
          [(0.36, 0.46), (0.58, 1.0)]],
}


def text(cx, cy, height, s, color, width):
    adv = 0.82 * height
    x = cx - adv * len(s) / 2 + 0.06 * height
    y = cy - height / 2
    for ch in s:
        if ch in "oOdg":
            if ch == "O":
                C.arc(x + 0.35 * height, y + 0.5 * height,
                      0.24 * height, 0.48 * height, 0, 360, width, color)
            else:
                C.arc(x + 0.35 * height, y + 0.67 * height,
                      0.22 * height, 0.31 * height, 0, 360, width, color)
        if ch == "!":
            C.ellipse(x + 0.32 * height, y + 0.92 * height,
                      width * 0.75, width * 0.75, color)
        for stroke in GLYPHS.get(ch, []):
            C.line([(x + px * height, y + py * height) for px, py in stroke],
                   width, color)
        x += adv


# ---------------------------------------------------------------- kitchen
def kitchen():
    C.vgrad(0, 0, 1024, 1024, (255, 219, 172), (246, 168, 112))
    # sun rays from the window
    C.polygon([(120, 150), (310, 190), (640, 880), (300, 900)],
              (255, 240, 190), 46)
    C.polygon([(90, 320), (300, 350), (520, 900), (220, 900)],
              (255, 240, 190), 36)

    # arched window (left)
    C.rrect_o(58, 84, 330, 468, 46, CREAM, 5)
    C.vgrad(74, 100, 314, 452, (255, 241, 196), (255, 186, 122))
    C.rrect(74, 100, 314, 452, 36, (255, 220, 160), 60)
    C.glow(161, 183, 70, 70, (255, 226, 140), 190)
    C.ellipse(191, 179, 39, 39, (255, 214, 96))
    C.polygon([(74, 452), (74, 392), (170, 352), (262, 400), (314, 378),
               (314, 452)], (226, 146, 92))
    C.polygon([(74, 452), (74, 420), (200, 386), (314, 424), (314, 452)],
              (198, 116, 72))
    C.line([(194, 100), (194, 452)], 10, CREAM)
    C.line([(74, 282), (314, 282)], 10, CREAM)
    for sx, sgn in ((58, 1), (330, -1)):    # curtains
        for i in range(3):
            x = sx + sgn * (26 + i * 26)
            C.ellipse_o(x, 194 - i * 13, 27, 118 - i * 17,
                        (205, 96, 74), 4)
    for i in range(5):                      # scalloped valance
        C.ellipse_o(102 + i * 56, 97, 37, 36, (217, 110, 82), 4)
    C.rrect_o(44, 458, 344, 486, 10, (176, 112, 66), 5)   # sill
    C.polygon_o([(252, 458), (262, 424), (300, 424), (310, 458)],
                (196, 100, 66), 4)
    for dx, dy in ((-16, -34), (0, -46), (16, -34), (-8, -24), (10, -22)):
        C.ellipse_o(281 + dx, 424 + dy, 14, 12, (110, 164, 96), 3)

    # bunting across the top
    cols = [(217, 110, 82), (240, 184, 96), (110, 164, 150),
            (238, 150, 140), (250, 214, 140)]
    prev = None
    for i in range(13):
        t = i / 12
        x = 30 + t * 964
        y = 26 + math.sin(t * math.pi) * 44
        if prev:
            C.line([prev, (x, y)], 4, (140, 90, 58))
        if i < 12:
            t2 = (i + 1) / 12
            x2 = 30 + t2 * 964
            y2 = 26 + math.sin(t2 * math.pi) * 44
            C.polygon_o([(x + 6, y + 2), (x2 - 6, y2 + 2),
                         ((x + x2) / 2, (y + y2) / 2 + 52)],
                        cols[i % len(cols)], 3)
        prev = (x, y)

    # shelves (right) with jars, bowls, plant
    def shelf(y):
        C.rrect_o(676, y, 972, y + 20, 8, (176, 112, 66), 5)
        for bx in (706, 922):
            C.polygon_o([(bx, y + 20), (bx + 26, y + 20), (bx, y + 52)],
                        (140, 84, 48), 4)

    def jar(x, ybase, w, h, content, lid=(150, 90, 52)):
        C.rrect_o(x, ybase - h, x + w, ybase, 12, (255, 248, 232), 4)
        C.rrect(x + 5, ybase - h * 0.62, x + w - 5, ybase - 5, 9, content)
        C.rrect_o(x - 3, ybase - h - 16, x + w + 3, ybase - h + 4, 7, lid, 4)
        C.line([(x + 10, ybase - h + 14), (x + 10, ybase - 16)], 6,
               (255, 255, 255), 150)

    jar(700, 212, 62, 96, (252, 246, 232))            # flour
    jar(778, 212, 54, 78, (222, 170, 96))             # grains
    jar(846, 212, 58, 88, (196, 92, 70), lid=(110, 164, 150))  # jam
    C.polygon_o([(922, 212), (930, 182), (962, 182), (970, 212)],
                (110, 164, 150), 4)
    for dx, dy in ((-14, -30), (2, -42), (16, -28)):
        C.ellipse_o(946 + dx, 184 + dy, 13, 11, (110, 164, 96), 3)
    shelf(212)
    for i, c in enumerate([(217, 110, 82), (110, 164, 150), (240, 184, 96)]):
        y = 344 - i * 26
        C.arc(750, y - 18, 50, 26, 0, 180, 16, c)
        C.line([(700, y - 18), (800, y - 18)], 5, INK)
    jar(838, 344, 56, 82, (240, 200, 120))
    jar(908, 344, 50, 66, (252, 246, 232))
    shelf(344)

    # chalkboard sign
    C.rrect_o(700, 412, 962, 566, 14, (66, 92, 88), 6)
    text(845, 466, 46, "fresh!", CREAM, 6)
    text(845, 520, 30, "sourdough", (255, 226, 170), 4)
    C.line([(772, 494), (918, 494)], 4, (255, 226, 170), 200)  # chalk rule

    # hanging lamp
    C.line([(612, 0), (612, 74)], 6, INK)
    C.glow(612, 145, 95, 85, (255, 222, 150), 130)
    C.polygon_o([(612, 66), (556, 138), (668, 138)], (84, 140, 132), 5)
    C.ellipse_o(612, 145, 20, 17, (255, 226, 140), 4)

    # utensil rail on the left wall: whisk, ladle, spatula
    C.line([(84, 556), (292, 556)], 9, (150, 92, 52))
    for ux in (118, 188, 258):
        C.ellipse_o(ux, 556, 9, 9, (240, 184, 96), 3)
    C.line([(118, 564), (118, 610)], 10, (150, 92, 52))
    for off in (-20, -10, 0, 10, 20):        # whisk wires
        C.arc(118 + off, 653, 14, 49, 300, 240 + 360, 5, (170, 160, 150))
    C.line([(188, 564), (188, 640)], 10, (150, 92, 52))
    C.ellipse_o(188, 663, 28, 27, (198, 138, 84), 4)
    C.ellipse(188, 662, 16, 16, (226, 176, 120))
    C.line([(258, 564), (258, 622)], 10, (150, 92, 52))
    C.rrect_o(232, 618, 284, 692, 12, (217, 110, 82), 4)
    for x in (246, 258, 270):
        C.line([(x, 632), (x, 678)], 5, (170, 76, 56))

    # counter
    C.vgrad(0, 838, 1024, 1024, (196, 128, 78), (150, 92, 52))
    C.line([(0, 838), (1024, 838)], 7, INK)
    C.line([(0, 850), (1024, 850)], 5, (230, 170, 110))
    for y in (896, 952):
        C.line([(0, y), (1024, y)], 4, (128, 76, 42), 190)
    for x in range(90, 1024, 170):
        C.line([(x, 852), (x - 26, 1024)], 3, (128, 76, 42), 120)
    C.speckles((0, 90, 1024, 830), 260, [(255, 255, 255), (214, 140, 90)],
               2.6, seed=11, alpha=42)


def props():
    # gingham cloth under the stool
    clip = [(513 * S, 961 * S, 225 * S, 45 * S)]
    C.ellipse(513, 961, 225, 45, (250, 240, 224))
    for x in range(300, 740, 44):
        C.rect(x, 916, x + 22, 1006, (217, 110, 82), 110, clip)
    for y in range(916, 1010, 30):
        C.rect(288, y, 738, y + 15, (217, 110, 82), 110, clip)
    C.arc(513, 961, 223, 43, 0, 360, 4, INK)

    # tipped flour sack, spilling (bottom left)
    C.ellipse(200, 958, 130, 24, (90, 48, 26), 90)
    C.ellipse(202, 947, 116, 29, WHITE)                # spill
    C.blob(198, 852, 102, 96, (232, 204, 164), (186, 150, 104),
           (252, 234, 200))
    C.ellipse_o(200, 770, 72, 30, (214, 182, 134), 5)
    C.ellipse(200, 771, 54, 19, WHITE)
    C.rrect_o(116, 782, 284, 822, 12, (222, 192, 148), 5)
    for x in (150, 198, 246):
        C.line([(x, 788), (x, 816)], 4, (170, 132, 88))
    C.rrect_o(138, 836, 260, 900, 10, (250, 240, 222), 4)
    text(199, 868, 40, "FLOUR", (150, 96, 58), 6)
    for dx, dy in ((-66, 10), (75, 12), (4, 18)):      # spill puffs
        C.puff(200 + dx, 940 + dy, 30, alpha=170)
    C.line([(300, 952), (356, 918)], 13, (176, 112, 66))   # scoop
    C.ellipse_o(365, 912, 27, 20, (198, 138, 84), 4)
    C.ellipse(365, 910, 17, 12, WHITE)

    # mixing bowl + rolling pin (bottom right)
    C.ellipse(849, 952, 123, 24, (90, 48, 26), 90)
    C.polygon([(736, 884), (956, 884), (920, 950), (772, 950)],
              (84, 140, 132))
    C.arc(846, 884, 110, 78, 0, 180, 8, INK)
    C.ellipse_o(846, 884, 110, 32, (104, 164, 154), 5)
    C.blob(846, 856, 60, 38, (246, 224, 186), (214, 182, 134),
           (255, 244, 214), ow=4)
    C.line([(818, 842), (874, 842)], 6, (196, 156, 104))
    C.line([(846, 826), (846, 858)], 6, (196, 156, 104))
    C.line([(902, 852), (952, 796)], 15, (176, 112, 66))   # spoon
    C.ellipse_o(957, 789, 17, 17, (198, 138, 84), 4)
    C.line([(712, 976), (916, 992)], 48, INK)
    C.line([(712, 976), (916, 992)], 38, (228, 184, 128))
    C.line([(724, 966), (904, 982)], 8, (246, 214, 164))
    C.ellipse_o(699, 976, 21, 18, (176, 112, 66), 4)
    C.ellipse_o(929, 992, 21, 18, (176, 112, 66), 4)
    C.speckles((660, 840, 1000, 1010), 90, [(255, 255, 255)], 3,
               seed=23, alpha=150)
    C.speckles((30, 840, 420, 1010), 110, [(255, 255, 255)], 3.4,
               seed=29, alpha=170)


# ------------------------------------------------------------------- robot
def robot():
    # stool the tiny robot stands on
    C.ellipse(516, 969, 148, 23, (90, 48, 26), 110)
    for lx, tilt in ((428, -26), (604, 26)):
        C.polygon_o([(lx - 15, 892), (lx + 15, 892),
                     (lx + tilt + 13, 982), (lx + tilt - 13, 982)],
                    (150, 92, 52), 5)
    C.line([(414, 946), (622, 946)], 12, (150, 92, 52))
    C.rrect_o(392, 864, 644, 900, 14, (186, 122, 72), 5)
    C.line([(406, 880), (630, 880)], 4, (140, 84, 48), 190)

    # legs + shoes
    for lx in (462, 552):
        C.rrect_o(lx - 26, 816, lx + 26, 876, 20, (84, 140, 132), 5)
        C.ellipse_o(lx + 2, 871, 46, 21, (205, 96, 74), 5)
        C.ellipse(lx - 12, 864, 18, 8, (238, 150, 124))

    # round body
    C.blob(510, 739, 122, 113, (250, 238, 218), (216, 192, 158),
           (255, 252, 240))
    C.arc(510, 739, 109, 100, 96, 168, 26, (110, 164, 154))
    C.arc(510, 739, 109, 100, 12, 84, 26, (110, 164, 154))

    # apron: straps, bib, skirt, pocket, heart
    C.line([(452, 640), (470, 706)], 17, WHITE)
    C.line([(572, 640), (554, 706)], 17, WHITE)
    C.polygon_o([(452, 700), (572, 700), (606, 838), (418, 838)], WHITE, 5)
    C.line([(452, 700), (572, 700)], 5, (226, 200, 168))
    C.polygon_o([(600, 742), (648, 720), (646, 762)], (217, 110, 82), 4)
    C.polygon_o([(600, 742), (640, 776), (612, 782)], (205, 96, 74), 4)
    C.ellipse_o(602, 743, 13, 13, (217, 110, 82), 4)
    for i in range(6):                       # scalloped hem
        C.arc(441 + i * 31, 830, 17, 18, 0, 180, 5, (217, 150, 120))
    C.rrect_o(466, 756, 558, 828, 12, (250, 240, 222), 4)
    C.ellipse(503, 784, 12, 12, (217, 110, 82))        # heart
    C.ellipse(521, 784, 12, 12, (217, 110, 82))
    C.polygon([(493, 788), (531, 788), (512, 818)], (217, 110, 82))
    # pressure gauge pinned to the bib, needle in the red with pride
    C.ellipse_o(512, 726, 26, 26, (255, 248, 232), 5)
    C.arc(512, 726, 16, 16, 180, 360, 5, (205, 96, 74))
    C.line([(512, 732), (528, 714)], 6, INK)
    C.ellipse(512, 732, 6, 6, (205, 96, 74))
    # flour smears + handprints on apron (beige on white so they read)
    C.ellipse(476, 734, 48, 30, (234, 220, 194), 200)
    C.ellipse(559, 823, 43, 27, (234, 220, 194), 180)
    C.ellipse(468, 819, 32, 23, (234, 220, 194), 160)
    C.handprint(466, 796, 1.0, -18, (214, 192, 158), 255)
    C.handprint(562, 732, 0.78, 24, (214, 192, 158), 255)
    C.speckles((400, 640, 624, 850), 130, [(255, 255, 255)], 3,
               seed=37, alpha=200)

    # neck ring + head dome
    C.rrect_o(468, 612, 556, 648, 12, (110, 164, 154), 5)
    C.blob(510, 524, 166, 132, (252, 242, 224), (218, 194, 160),
           (255, 253, 244))
    for ex in (344, 676):                    # ear caps
        C.ellipse_o(ex, 537, 30, 37, (84, 140, 132), 5)
        C.ellipse_o(ex, 537, 13, 17, (240, 184, 96), 4)
    for cx, cy, r in ((292, 466, 15), (724, 600, 13)):   # sweat drops
        C.polygon_o([(cx, cy - r * 2), (cx + r, cy + r * 0.4),
                     (cx - r, cy + r * 0.4)], (150, 206, 226), 4)
        C.ellipse_o(cx, cy + r * 0.55, r * 1.05, r * 1.15,
                    (150, 206, 226), 4)
        C.ellipse(cx - r * 0.3, cy + r * 0.4, r * 0.32, r * 0.45,
                  (226, 246, 252))

    # face screen
    C.rrect_o(392, 442, 632, 626, 78, (38, 62, 66), 6)
    C.ellipse(490, 496, 70, 44, (190, 230, 224), 46)
    C.arc(458, 491, 34, 25, 205, 330, 10, (255, 214, 130))   # proud brows
    C.arc(567, 482, 33, 24, 210, 335, 10, (255, 214, 130))
    C.glow(463, 530, 42, 46, (255, 196, 92), 170)            # glowing eye
    C.ellipse(463, 528, 27, 34, (255, 206, 92))
    C.ellipse(464, 521, 14, 19, INK)
    C.ellipse(463, 514, 7, 8, (255, 255, 255))
    C.arc(568, 531, 34, 31, 195, 345, 15, (255, 206, 92))    # squint
    for cx in (430, 596):                                    # rosy cheeks
        C.glow(cx, 568, 30, 20, (244, 140, 118), 165)
    pts = [(514, 577)]                                       # proud grin
    for i in range(21):
        a = math.radians(8 + 164 * i / 20)
        pts.append((514 + 36 * math.cos(a), 577 + 37 * math.sin(a)))
    C.polygon(pts, (122, 52, 40))
    C.arc(514, 577, 36, 37, 8, 172, 5, INK)
    pts = [(515, 591)]
    for i in range(17):
        a = math.radians(180 * i / 16)
        pts.append((515 + 21 * math.cos(a), 591 + 21 * math.sin(a)))
    C.polygon(pts, (240, 140, 128))                          # tongue

    # flour dust on dome + a handprint wiped across the screen corner
    C.speckles((360, 400, 660, 520), 150, [(255, 255, 255)], 3.4,
               seed=41, alpha=215)
    C.ellipse(434, 451, 66, 35, (255, 255, 255), 140)
    C.handprint(598, 578, 0.62, 30, (255, 255, 255), 150)

    # tilted chef hat: puffs + band rotated about the hat centre
    hx, hy, rot = 348, 398, math.radians(-18)
    ca, sa = math.cos(rot), math.sin(rot)

    def hp(x, y):
        return (hx + x * ca - y * sa, hy + x * sa + y * ca)

    for dx, dy, r in ((-64, -28, 56), (0, -62, 68), (64, -28, 56),
                      (-32, -14, 52), (34, -14, 52)):
        px, py = hp(dx, dy)
        C.ellipse_o(px, py, r, r * 0.92, (255, 253, 248), 5)
    C.polygon_o([hp(-78, 2), hp(78, 2), hp(78, 60), hp(-78, 60)],
                (255, 248, 236), 5)
    for dx in (-42, 0, 42):
        C.line([hp(dx, 10), hp(dx, 52)], 4, (226, 200, 168))
    C.speckles((300, 280, 470, 440), 46, [(238, 228, 208)], 4,
               seed=43, alpha=200)


def arms_and_loaf():
    # raised segmented arms: shoulder -> elbow out -> hand under board
    for sh, el, ha in (((408, 668), (322, 512), (402, 352)),
                       ((616, 668), (700, 496), (606, 344))):
        C.line([sh, el], 44, INK)
        C.line([sh, el], 34, (110, 164, 154))
        C.line([el, ha], 40, INK)
        C.line([el, ha], 30, (128, 182, 170))
        C.ellipse_o(el[0], el[1], 27, 27, (84, 140, 132), 5)
        C.ellipse_o(el[0], el[1], 10, 10, (240, 184, 96), 4)
        C.ellipse_o(sh[0], sh[1], 30, 30, (84, 140, 132), 5)
    C.arc(304, 504, 52, 52, 120, 215, 7, (150, 96, 58), 190)  # effort arcs
    C.arc(720, 488, 52, 52, 325, 420, 7, (150, 96, 58), 190)

    # board shadow on the head, then the board
    C.ellipse(515, 399, 185, 31, (120, 70, 40), 80)
    C.rrect_o(262, 318, 764, 372, 18, (210, 156, 96), 6)
    C.rrect(268, 324, 758, 342, 9, (234, 188, 128))
    C.line([(276, 358), (750, 358)], 5, (170, 112, 62))
    for gx in (360, 470, 580, 680):
        C.arc(gx, 340, 44, 18, 15, 165, 4, (170, 112, 62), 210)
    C.ellipse_o(769, 341, 37, 19, (196, 138, 84), 5)          # handle
    C.ellipse(780, 341, 8, 7, (120, 72, 40))

    # ---- the lopsided loaf: leans right, sags over the board's edge ----
    # (cx, cy, rx, ry, crust colour); centres rotated -6 deg (clockwise)
    # about the board contact point so the whole loaf leans.
    raw = [(706, 282, 80, 90, (204, 128, 62)),     # drooping lobe
           (715, 354, 53, 74, (196, 118, 56)),     # sagging drip
           (536, 227, 180, 103, (220, 148, 74)),   # main body
           (532, 174, 112, 82, (234, 168, 92)),    # crown
           (416, 250, 86, 68, (212, 138, 68)),     # small left shoulder
           (516, 306, 64, 38, (216, 142, 70)),     # uneven base bumps
           (620, 297, 60, 39, (210, 136, 66))]
    a = math.radians(6)
    ca, sa = math.cos(a), math.sin(a)
    loaf = []
    for cx, cy, rx, ry, col in raw:
        dx, dy = cx - 512, cy - 332
        loaf.append((512 + dx * ca - dy * sa, 332 + dx * sa + dy * ca,
                     rx, ry, col))
    for cx, cy, rx, ry, col in loaf:               # union outline pass
        C.ellipse(cx, cy, rx + 5, ry + 5, INK)
    for cx, cy, rx, ry, col in loaf:               # crust pass
        C.ellipse(cx, cy, rx, ry, col)
    clip = [(cx * S, cy * S, rx * S, ry * S) for cx, cy, rx, ry, _ in loaf]
    clip_img = [(cx, cy, rx, ry) for cx, cy, rx, ry, _ in loaf]
    C.ellipse(565, 348, 235, 92, (162, 94, 44), 88, clip)     # baked base
    C.ellipse(532, 148, 132, 68, (252, 204, 132), 120, clip)  # top glow
    C.ellipse(719, 376, 73, 76, (146, 80, 38), 90, clip)      # droop shade
    C.ellipse(520, 143, 104, 43, (255, 248, 232), 112, clip)  # flour dust
    C.ellipse(650, 177, 94, 43, (255, 248, 232), 82, clip)
    # scoring slashes: cream opening with a shadow lip
    for cx, cy, ln, tilt in ((455, 200, 96, -18), (556, 168, 110, -14),
                             (662, 196, 90, -6)):
        for off, col, wdt in ((9, (156, 90, 42), 24),
                              (0, (254, 234, 198), 20)):
            x1 = cx - ln / 2 * math.cos(math.radians(tilt))
            y1 = cy - ln / 2 * math.sin(math.radians(tilt)) + off
            x2 = cx + ln / 2 * math.cos(math.radians(tilt))
            y2 = cy + ln / 2 * math.sin(math.radians(tilt)) + off
            C.line([(x1, y1), (cx, cy - 22 + off), (x2, y2)], wdt, col)
    for x1, y1, x2, y2 in ((392, 252, 448, 272), (512, 262, 574, 250),
                           (618, 268, 668, 292), (700, 330, 742, 318)):
        C.line([(x1, y1), ((x1 + x2) / 2, (y1 + y2) / 2 + 10), (x2, y2)],
               5, (166, 98, 46), 190)              # crackle
    C.speckles((350, 120, 760, 420), 150,
               [(255, 248, 232), (156, 90, 42)], 3, seed=53, alpha=120,
               clip=clip_img)

    # mitten hands gripping the board, fingers curled over the front edge
    for hx, hy in ((402, 360), (606, 352)):
        C.ellipse_o(hx, hy + 10, 36, 24, (250, 238, 218), 5)
        for fx in (-22, 0, 22):
            C.ellipse_o(hx + fx, hy - 16, 11, 18, (252, 242, 224), 4)

    # crumbs escaping the droop
    for cx, cy, r in ((758, 470, 13), (722, 522, 9), (778, 544, 7)):
        C.ellipse_o(cx, cy, r, r, (219, 146, 74), 4)
        C.line([(cx - r, cy - r - 26), (cx - r, cy - r - 10)], 5,
               (150, 96, 58), 190)
        C.line([(cx + r, cy - r - 22), (cx + r, cy - r - 8)], 5,
               (150, 96, 58), 190)

    # steam curls
    for cx, top in ((452, 44), (556, 26), (656, 52)):
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((cx + math.sin(t * math.pi * 2.2) * 20,
                        118 - t * (118 - top)))
        C.line(pts, 15, (255, 255, 255), 92)

    # flour puffs where loaf meets board + sparkles of pride
    C.puff(356, 330, 36, alpha=120)
    C.puff(330, 452, 36, alpha=110)
    for cx, cy, r in ((300, 210, 26), (788, 168, 30), (824, 300, 20),
                      (262, 330, 18), (700, 84, 20)):
        C.star(cx, cy, r, (255, 206, 92))
        C.star(cx, cy, r * 0.45, (255, 246, 210))


# ------------------------------------------------------------ PNG output
def downscale(buf):
    """Box-downscale the 2x RGBA canvas to 1024x1024 RGB rows.

    Big-int trick: per-byte halving with a 0x7f mask averages bytes
    without carries between channels, so whole rows average in C.
    """
    mask = int.from_bytes(b"\x7f\x7f\x7f\x7f" * CW, "little")
    rows = []
    stride = CW * 4
    for oy in range(H):
        a = int.from_bytes(buf[(2 * oy) * stride:(2 * oy + 1) * stride],
                           "little")
        b = int.from_bytes(buf[(2 * oy + 1) * stride:(2 * oy + 2) * stride],
                           "little")
        v = ((a >> 1) & mask) + ((b >> 1) & mask)       # vertical average
        h = ((v >> 1) & mask) + ((v >> 33) & mask)      # horizontal average
        hb = h.to_bytes(stride, "little")
        row = bytearray(W * 3)
        for k in range(3):
            row[k::3] = hb[k::8]
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    kitchen()
    props()
    robot()
    arms_and_loaf()
    dest = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    write_png(dest, downscale(C.buf))


if __name__ == "__main__":
    main()
