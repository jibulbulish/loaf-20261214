#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Loaf Achieved: a flour-dusted robot's first sourdough.

Draws one warm, storybook scene with PIL: a tiny earnest kitchen robot,
apron and face dusted in flour, hoisting a hilariously lopsided sourdough
loaf overhead on a wooden board. Rendered at 2x and downscaled for smooth
edges. Deterministic; writes /output/entry.png (or ./entry.png locally).
"""

import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2                      # supersample factor
W = H = 1024
CW, CH = W * S, H * S
INK = (94, 52, 32, 255)    # warm brown outline


def X(v):
    return v * S


def box(b):
    return [X(b[0]), X(b[1]), X(b[2]), X(b[3])]


def pts(p):
    return [(X(a), X(b)) for a, b in p]


def ell(d, b, **kw):
    if "width" in kw:
        kw["width"] = max(1, int(kw["width"] * S))
    d.ellipse(box(b), **kw)


def rr(d, b, r, **kw):
    if "width" in kw:
        kw["width"] = max(1, int(kw["width"] * S))
    d.rounded_rectangle(box(b), radius=X(r), **kw)


def line(d, p, width, fill):
    d.line(pts(p), width=max(1, int(width * S)), fill=fill, joint="curve")
    for a, b in (p[0], p[-1]):          # round caps
        r = width / 2
        ell(d, (a - r, b - r, a + r, b + r), fill=fill)


def poly(d, p, **kw):
    if "width" in kw:
        kw["width"] = max(1, int(kw["width"] * S))
    d.polygon(pts(p), **kw)


def arc(d, b, start, end, width, fill):
    d.arc(box(b), start, end, width=max(1, int(width * S)), fill=fill)


def layer():
    return Image.new("RGBA", (CW, CH), (0, 0, 0, 0))


def soft_blur(lay, radius):
    """Blur via downscale: same soft look, far cheaper on a 2048 canvas."""
    if radius <= 0:
        return lay
    small = lay.resize((CW // 4, CH // 4), Image.BILINEAR)
    small = small.filter(ImageFilter.GaussianBlur(max(1, X(radius) / 4)))
    return small.resize((CW, CH), Image.BILINEAR)


def paste(img, lay, blur=0):
    img.alpha_composite(soft_blur(lay, blur))


def vgrad(top, bottom, w=CW, h=CH):
    g = Image.new("RGB", (1, 256))
    for i in range(256):
        t = i / 255
        g.putpixel((0, i), tuple(int(top[c] + (bottom[c] - top[c]) * t)
                                  for c in range(3)))
    return g.resize((w, h)).convert("RGBA")


def blob(img, b, base, dark, light, outline=INK, ow=5):
    """Ellipse with clipped bottom shade + top highlight: cheap 3D form."""
    lay = layer()
    d = ImageDraw.Draw(lay)
    ell(d, b, fill=base + (255,))
    mask = Image.new("L", (CW, CH), 0)
    ImageDraw.Draw(mask).ellipse(box(b), fill=255)
    sh = layer()
    sd = ImageDraw.Draw(sh)
    w_, h_ = b[2] - b[0], b[3] - b[1]
    ell(sd, (b[0] - w_ * 0.25, b[1] + h_ * 0.42, b[2] + w_ * 0.1, b[3] + h_ * 0.45),
        fill=dark + (110,))
    ell(sd, (b[0] + w_ * 0.12, b[1] + h_ * 0.04, b[0] + w_ * 0.62, b[1] + h_ * 0.42),
        fill=light + (120,))
    sh = soft_blur(sh, 14)
    sh.putalpha(Image.composite(sh.getchannel("A"),
                                Image.new("L", (CW, CH), 0), mask))
    lay.alpha_composite(sh)
    if outline:
        ImageDraw.Draw(lay).ellipse(box(b), outline=outline,
                                    width=max(1, int(ow * S)))
    img.alpha_composite(lay)


def star(d, cx, cy, r, fill):
    p = []
    for i in range(8):
        ang = math.pi / 4 * i - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.34
        p.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    poly(d, p, fill=fill)


def puff(img, cx, cy, r, alpha=150, tint=(255, 252, 246)):
    lay = layer()
    d = ImageDraw.Draw(lay)
    rng = random.Random(int(cx * 7 + cy))
    for _ in range(9):
        a = rng.uniform(0, math.tau)
        dist = rng.uniform(0, r * 0.55)
        rr_ = rng.uniform(r * 0.42, r * 0.72)
        x, y = cx + dist * math.cos(a), cy + dist * math.sin(a) * 0.7
        ell(d, (x - rr_, y - rr_ * 0.78, x + rr_, y + rr_ * 0.78),
            fill=tint + (alpha,))
    paste(img, lay, blur=5)


def handprint(img, cx, cy, scale, rot, alpha=190, tint=(255, 255, 255)):
    lay = Image.new("RGBA", (int(X(120)), int(X(120))), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    c = 60
    ell(d, box((c - 17, c - 6, c + 17, c + 30)), fill=tint + (alpha,))
    for dx, dy, ln in ((-20, -16, 20), (-8, -26, 26), (5, -27, 25),
                       (17, -20, 20), (26, 2, 16)):
        d.line([(X(c + dx * 0.55), X(c + dy * 0.4)),
                (X(c + dx), X(c + dy - ln * 0.35))],
               width=int(X(10 * scale)), fill=tint + (alpha,))
        r = 5.5 * scale
        ell(d, (c + dx - r, c + dy - ln * 0.35 - r,
                c + dx + r, c + dy - ln * 0.35 + r),
            fill=tint + (alpha,))
    lay = lay.rotate(rot, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(lay, (int(X(cx) - lay.width / 2),
                              int(X(cy) - lay.height / 2)))


def speckles(img, region, n, colors, rmax, seed, alpha=90):
    lay = layer()
    d = ImageDraw.Draw(lay)
    rng = random.Random(seed)
    for _ in range(n):
        x = rng.uniform(region[0], region[2])
        y = rng.uniform(region[1], region[3])
        r = rng.uniform(1, rmax)
        c = colors[rng.randrange(len(colors))]
        ell(d, (x - r, y - r, x + r, y + r), fill=c + (alpha,))
    img.alpha_composite(lay)


def font(size):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"):
        try:
            return ImageFont.truetype(path, int(X(size)))
        except OSError:
            continue
    return ImageFont.load_default()


# ---------------------------------------------------------------- kitchen
def kitchen(img):
    d = ImageDraw.Draw(img)
    img.alpha_composite(vgrad((255, 219, 172), (246, 168, 112)))
    d = ImageDraw.Draw(img)

    # sun rays from the window
    lay = layer()
    ld = ImageDraw.Draw(lay)
    poly(ld, [(120, 150), (310, 190), (640, 880), (300, 900)],
         fill=(255, 240, 190, 52))
    poly(ld, [(90, 320), (300, 350), (520, 900), (220, 900)],
         fill=(255, 240, 190, 40))
    paste(img, lay, blur=16)
    d = ImageDraw.Draw(img)

    # window (arched, left)
    rr(d, (58, 84, 330, 468), 46, fill=(255, 243, 222, 255), outline=INK, width=5)
    sky = vgrad((255, 241, 196), (255, 186, 122), int(X(240)), int(X(352)))
    mask = Image.new("L", (int(X(240)), int(X(352))), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, int(X(240)), int(X(352))], radius=int(X(36)), fill=255)
    img.paste(sky, (int(X(74)), int(X(100))), mask)
    d = ImageDraw.Draw(img)
    glow = layer()
    ell(ImageDraw.Draw(glow), (96, 118, 226, 248), fill=(255, 226, 140, 200))
    paste(img, glow, blur=18)
    d = ImageDraw.Draw(img)
    ell(d, (152, 140, 230, 218), fill=(255, 214, 96, 255))
    poly(d, [(74, 452), (74, 392), (170, 352), (262, 400), (314, 378),
             (314, 452)], fill=(226, 146, 92, 255))
    poly(d, [(74, 452), (74, 420), (200, 386), (314, 424), (314, 452)],
         fill=(198, 116, 72, 255))
    line(d, [(194, 100), (194, 452)], 10, (255, 243, 222, 255))
    line(d, [(74, 282), (314, 282)], 10, (255, 243, 222, 255))
    rr(d, (58, 84, 330, 468), 46, outline=INK, width=5)
    # curtains
    for sx in (58, 330):
        sgn = 1 if sx == 58 else -1
        for i in range(3):
            x = sx + sgn * i * 26
            ell(d, (min(x, x + sgn * 52), 76 + i * 8,
                    max(x, x + sgn * 52), 312 - i * 34),
                fill=(205, 96, 74, 255), outline=INK, width=4)
    for i in range(5):                       # scalloped valance
        x = 66 + i * 56
        ell(d, (x, 62, x + 72, 132), fill=(217, 110, 82, 255),
            outline=INK, width=4)
    rr(d, (44, 458, 344, 486), 10, fill=(176, 112, 66, 255), outline=INK, width=5)
    # tiny plant on the sill
    poly(d, [(252, 458), (262, 424), (300, 424), (310, 458)],
         fill=(196, 100, 66, 255), outline=INK, width=4)
    for dx, dy in ((-16, -34), (0, -46), (16, -34), (-8, -24), (10, -22)):
        ell(d, (281 + dx - 13, 424 + dy - 10, 281 + dx + 13, 424 + dy + 12),
            fill=(110, 164, 96, 255), outline=INK, width=3)

    # bunting across the top
    cols = [(217, 110, 82), (240, 184, 96), (110, 164, 150),
            (238, 150, 140), (250, 214, 140)]
    prev = None
    for i in range(13):
        t = i / 12
        x = 30 + t * 964
        y = 26 + math.sin(t * math.pi) * 44
        if prev:
            line(d, [prev, (x, y)], 4, (140, 90, 58, 255))
        if i < 12:
            t2 = (i + 1) / 12
            x2 = 30 + t2 * 964
            y2 = 26 + math.sin(t2 * math.pi) * 44
            poly(d, [(x + 6, y + 2), (x2 - 6, y2 + 2),
                     ((x + x2) / 2, (y + y2) / 2 + 52)],
                 fill=cols[i % len(cols)] + (255,), outline=INK, width=3)
        prev = (x, y)

    # shelves (right) with jars, bowls, plant
    def shelf(y):
        rr(d, (676, y, 972, y + 20), 8, fill=(176, 112, 66, 255),
           outline=INK, width=5)
        for bx in (706, 922):
            poly(d, [(bx, y + 20), (bx + 26, y + 20), (bx, y + 52)],
                 fill=(140, 84, 48, 255), outline=INK, width=4)

    def jar(x, ybase, w, h, content, lid=(150, 90, 52)):
        rr(d, (x, ybase - h, x + w, ybase), 12,
           fill=(255, 248, 232, 235), outline=INK, width=4)
        rr(d, (x + 5, ybase - h * 0.62, x + w - 5, ybase - 5), 9,
           fill=content + (255,))
        rr(d, (x - 3, ybase - h - 16, x + w + 3, ybase - h + 4), 7,
           fill=lid + (255,), outline=INK, width=4)
        line(d, [(x + 10, ybase - h + 14), (x + 10, ybase - 16)], 6,
             (255, 255, 255, 160))

    jar(700, 212, 62, 96, (252, 246, 232))            # flour
    jar(778, 212, 54, 78, (222, 170, 96))             # grains
    jar(846, 212, 58, 88, (196, 92, 70), lid=(110, 164, 150))  # jam
    poly(d, [(922, 212), (930, 182), (962, 182), (970, 212)],
         fill=(110, 164, 150, 255), outline=INK, width=4)
    for dx, dy in ((-14, -30), (2, -42), (16, -28)):
        ell(d, (946 + dx - 12, 184 + dy - 9, 946 + dx + 12, 184 + dy + 11),
            fill=(110, 164, 96, 255), outline=INK, width=3)
    shelf(212)
    for i, c in enumerate([(217, 110, 82), (110, 164, 150), (240, 184, 96)]):
        y = 344 - i * 26
        arc(d, (700, y - 44, 800, y + 8), 0, 180, 16, c + (255,))
        line(d, [(700, y - 18), (800, y - 18)], 5, INK)
    jar(838, 344, 56, 82, (240, 200, 120))
    jar(908, 344, 50, 66, (252, 246, 232))
    shelf(344)

    # chalkboard sign
    rr(d, (700, 412, 962, 566), 14, fill=(66, 92, 88, 255), outline=INK, width=6)
    rr(d, (716, 428, 946, 550), 8, outline=(255, 243, 222, 160), width=3)
    f = font(38)
    d.text((X(831), X(470)), "fresh!", font=f, anchor="mm",
           fill=(255, 243, 222, 255))
    f2 = font(25)
    d.text((X(831), X(520)), "sourdough", font=f2, anchor="mm",
           fill=(255, 226, 170, 255))
    for sx in (730, 932):                    # chalk wheat sprigs
        line(d, [(sx, 536), (sx, 452)], 4, (255, 243, 222, 220))
        for i in range(4):
            y = 466 + i * 17
            ell(d, (sx - 11, y, sx, y + 16), outline=(255, 243, 222, 220), width=3)
            ell(d, (sx, y, sx + 11, y + 16), outline=(255, 243, 222, 220), width=3)

    # hanging lamp
    line(d, [(612, 0), (612, 74)], 6, INK)
    glow = layer()
    ell(ImageDraw.Draw(glow), (520, 60, 704, 230), fill=(255, 222, 150, 130))
    paste(img, glow, blur=26)
    d = ImageDraw.Draw(img)
    poly(d, [(612, 66), (556, 138), (668, 138)], fill=(84, 140, 132, 255),
         outline=INK, width=5)
    ell(d, (592, 128, 632, 162), fill=(255, 226, 140, 255), outline=INK, width=4)

    # utensil rail on the left wall: whisk, ladle, spatula
    line(d, [(84, 556), (292, 556)], 9, (150, 92, 52, 255))
    for ux in (118, 188, 258):
        ell(d, (ux - 8, 548, ux + 8, 564), fill=(240, 184, 96, 255),
            outline=INK, width=3)
    line(d, [(118, 564), (118, 610)], 10, (150, 92, 52, 255))
    for off in (-20, -10, 0, 10, 20):        # whisk wires
        arc(d, (118 + off - 14, 604, 118 + off + 14, 702), 300, 240, 5,
            (170, 160, 150, 255))
    line(d, [(188, 564), (188, 640)], 10, (150, 92, 52, 255))
    ell(d, (160, 636, 216, 690), fill=(198, 138, 84, 255), outline=INK, width=4)
    ell(d, (172, 646, 204, 678), fill=(226, 176, 120, 255))
    line(d, [(258, 564), (258, 622)], 10, (150, 92, 52, 255))
    rr(d, (232, 618, 284, 692), 12, fill=(217, 110, 82, 255), outline=INK, width=4)
    for x in (246, 258, 270):
        line(d, [(x, 632), (x, 678)], 5, (170, 76, 56, 255))

    # counter
    top = vgrad((196, 128, 78), (150, 92, 52), CW, int(X(186)))
    img.paste(top, (0, int(X(838))))
    d = ImageDraw.Draw(img)
    line(d, [(0, 838), (1024, 838)], 7, INK)
    line(d, [(0, 850), (1024, 850)], 5, (230, 170, 110, 255))
    for y in (896, 952):
        line(d, [(0, y), (1024, y)], 4, (128, 76, 42, 200))
    for x in range(90, 1024, 170):
        line(d, [(x, 852), (x - 26, 1024)], 3, (128, 76, 42, 130))
    speckles(img, (0, 90, 1024, 830), 260, [(255, 255, 255), (214, 140, 90)],
             2.6, seed=11, alpha=42)


def props(img):
    d = ImageDraw.Draw(img)
    # gingham cloth under the stool
    cloth = layer()
    cd = ImageDraw.Draw(cloth)
    ell(cd, (288, 916, 738, 1006), fill=(250, 240, 224, 255))
    for x in range(300, 740, 44):
        cd.rectangle(box((x, 916, x + 22, 1006)), fill=(217, 110, 82, 120))
    for y in range(916, 1010, 30):
        cd.rectangle(box((288, y, 738, y + 15)), fill=(217, 110, 82, 120))
    mask = Image.new("L", (CW, CH), 0)
    ImageDraw.Draw(mask).ellipse(box((288, 916, 738, 1006)), fill=255)
    cloth.putalpha(Image.composite(cloth.getchannel("A"),
                                   Image.new("L", (CW, CH), 0), mask))
    img.alpha_composite(cloth)
    d = ImageDraw.Draw(img)
    ell(d, (288, 916, 738, 1006), outline=INK, width=4)

    # tipped flour sack, spilling (bottom left)
    sh = layer()
    ell(ImageDraw.Draw(sh), (70, 934, 330, 982), fill=(90, 48, 26, 110))
    paste(img, sh, blur=10)
    d = ImageDraw.Draw(img)
    ell(d, (86, 918, 318, 976), fill=(255, 251, 242, 255))       # spill
    blob(img, (96, 756, 300, 948), (232, 204, 164), (186, 150, 104),
         (252, 234, 200))
    d = ImageDraw.Draw(img)
    ell(d, (128, 740, 272, 800), fill=(214, 182, 134, 255), outline=INK, width=5)
    ell(d, (146, 752, 254, 790), fill=(255, 251, 242, 255))
    rr(d, (116, 782, 284, 822), 12, fill=(222, 192, 148, 255), outline=INK, width=5)
    for x in (150, 198, 246):
        line(d, [(x, 788), (x, 816)], 4, (170, 132, 88, 255))
    rr(d, (138, 836, 260, 900), 10, fill=(250, 240, 222, 255), outline=INK, width=4)
    f = font(32)
    d.text((X(199), X(868)), "FLOUR", font=f, anchor="mm",
           fill=(150, 96, 58, 255))
    for dx, dy in ((-30, 26), (34, 30), (2, 44)):                # spill puffs
        puff(img, 200 + dx * 2.2, 940 + dy * 0.4, 30, alpha=170)
    d = ImageDraw.Draw(img)
    line(d, [(300, 952), (356, 918)], 13, (176, 112, 66, 255))   # scoop handle
    ell(d, (338, 892, 392, 932), fill=(198, 138, 84, 255), outline=INK, width=4)
    ell(d, (348, 898, 382, 922), fill=(255, 251, 242, 255))

    # mixing bowl + rolling pin (bottom right)
    sh = layer()
    ell(ImageDraw.Draw(sh), (726, 928, 972, 976), fill=(90, 48, 26, 110))
    paste(img, sh, blur=10)
    d = ImageDraw.Draw(img)
    arc(d, (736, 806, 956, 962), 0, 180, 30, (84, 140, 132, 255))
    poly(d, [(736, 884), (956, 884), (920, 950), (772, 950)],
         fill=(84, 140, 132, 255))
    ell(d, (736, 852, 956, 916), fill=(104, 164, 154, 255), outline=INK, width=5)
    blob(img, (786, 818, 906, 894), (246, 224, 186), (214, 182, 134),
         (255, 244, 214), ow=4)
    d = ImageDraw.Draw(img)
    line(d, [(818, 842), (874, 842)], 6, (196, 156, 104, 255))
    line(d, [(846, 826), (846, 858)], 6, (196, 156, 104, 255))
    line(d, [(902, 852), (952, 796)], 15, (176, 112, 66, 255))   # spoon
    ell(d, (940, 772, 974, 806), fill=(198, 138, 84, 255), outline=INK, width=4)
    line(d, [(712, 976), (916, 992)], 48, INK)
    line(d, [(712, 976), (916, 992)], 38, (228, 184, 128, 255))
    line(d, [(724, 966), (904, 982)], 8, (246, 214, 164, 255))
    ell(d, (678, 958, 720, 994), fill=(176, 112, 66, 255), outline=INK, width=4)
    ell(d, (908, 974, 950, 1010), fill=(176, 112, 66, 255), outline=INK, width=4)
    speckles(img, (660, 840, 1000, 1010), 90, [(255, 255, 255)], 3,
             seed=23, alpha=150)
    speckles(img, (30, 840, 420, 1010), 110, [(255, 255, 255)], 3.4,
             seed=29, alpha=170)


# ------------------------------------------------------------------- robot
def robot(img):
    d = ImageDraw.Draw(img)
    # stool the tiny robot stands on
    sh = layer()
    ell(ImageDraw.Draw(sh), (368, 946, 664, 992), fill=(90, 48, 26, 130))
    paste(img, sh, blur=10)
    d = ImageDraw.Draw(img)
    for lx, tilt in ((428, -26), (604, 26)):
        poly(d, [(lx - 15, 892), (lx + 15, 892),
                 (lx + tilt + 13, 982), (lx + tilt - 13, 982)],
             fill=(150, 92, 52, 255), outline=INK, width=5)
    line(d, [(414, 946), (622, 946)], 12, (150, 92, 52, 255))
    rr(d, (392, 864, 644, 900), 14, fill=(186, 122, 72, 255), outline=INK, width=5)
    line(d, [(406, 880), (630, 880)], 4, (140, 84, 48, 200))

    # arms first (behind body top, hands reach the board) -- drawn in loaf()
    # legs + shoes
    for lx in (462, 552):
        rr(d, (lx - 26, 816, lx + 26, 876), 20, fill=(84, 140, 132, 255),
           outline=INK, width=5)
        ell(d, (lx - 44, 850, lx + 48, 892), fill=(205, 96, 74, 255),
            outline=INK, width=5)
        ell(d, (lx - 30, 856, lx + 6, 872), fill=(238, 150, 124, 255))

    # round body
    blob(img, (388, 626, 632, 852), (250, 238, 218), (216, 192, 158),
         (255, 252, 240))
    d = ImageDraw.Draw(img)
    # teal side panels
    arc(d, (388, 626, 632, 852), 96, 168, 26, (110, 164, 154, 255))
    arc(d, (388, 626, 632, 852), 12, 84, 26, (110, 164, 154, 255))

    # apron: straps, bib, skirt, pocket, heart
    line(d, [(452, 640), (470, 706)], 17, (255, 251, 242, 255))
    line(d, [(572, 640), (554, 706)], 17, (255, 251, 242, 255))
    poly(d, [(452, 700), (572, 700), (606, 838), (418, 838)],
         fill=(255, 251, 242, 255), outline=INK, width=5)
    line(d, [(452, 700), (572, 700)], 5, (226, 200, 168, 255))
    # waist bow at the side
    poly(d, [(600, 742), (648, 720), (646, 762)], fill=(217, 110, 82, 255),
         outline=INK, width=4)
    poly(d, [(600, 742), (640, 776), (612, 782)], fill=(205, 96, 74, 255),
         outline=INK, width=4)
    ell(d, (590, 730, 614, 756), fill=(217, 110, 82, 255), outline=INK, width=4)
    for i in range(6):                       # scalloped hem
        x = 424 + i * 31
        arc(d, (x, 812, x + 34, 848), 0, 180, 5, (217, 150, 120, 255))
    rr(d, (466, 756, 558, 828), 12, fill=(250, 240, 222, 255), outline=INK, width=4)
    # heart on pocket
    ell(d, (492, 772, 514, 796), fill=(217, 110, 82, 255))
    ell(d, (510, 772, 532, 796), fill=(217, 110, 82, 255))
    poly(d, [(493, 788), (531, 788), (512, 818)], fill=(217, 110, 82, 255))
    # pressure gauge pinned to the bib, needle in the red with pride
    ell(d, (486, 700, 538, 752), fill=(255, 248, 232, 255), outline=INK, width=5)
    arc(d, (496, 710, 528, 742), 180, 360, 5, (205, 96, 74, 255))
    line(d, [(512, 732), (528, 714)], 6, INK)
    ell(d, (506, 726, 518, 738), fill=(205, 96, 74, 255))
    # flour smears + handprints on apron (white on white: soft grey edge)
    smear = layer()
    sd = ImageDraw.Draw(smear)
    ell(sd, (428, 704, 524, 764), fill=(234, 220, 194, 215))
    ell(sd, (516, 796, 602, 850), fill=(234, 220, 194, 195))
    ell(sd, (436, 796, 500, 842), fill=(234, 220, 194, 170))
    paste(img, smear, blur=7)
    handprint(img, 466, 796, 1.0, -18, alpha=255, tint=(214, 192, 158))
    handprint(img, 562, 732, 0.78, 24, alpha=255, tint=(214, 192, 158))
    d = ImageDraw.Draw(img)
    speckles(img, (400, 640, 624, 850), 130, [(255, 255, 255)], 3,
             seed=37, alpha=200)

    # neck ring + head dome
    rr(d, (468, 612, 556, 648), 12, fill=(110, 164, 154, 255), outline=INK, width=5)
    blob(img, (344, 392, 676, 656), (252, 242, 224), (218, 194, 160),
         (255, 253, 244))
    d = ImageDraw.Draw(img)
    # ear caps
    for ex in (344, 676):
        ell(d, (ex - 30, 500, ex + 30, 574), fill=(84, 140, 132, 255),
            outline=INK, width=5)
        ell(d, (ex - 13, 520, ex + 13, 554), fill=(240, 184, 96, 255),
            outline=INK, width=4)
    # effort sweat drops flying off the dome
    for cx, cy, r, tilt in ((292, 466, 15, -24), (724, 600, 13, 24)):
        drop = Image.new("RGBA", (int(X(70)), int(X(90))), (0, 0, 0, 0))
        dd = ImageDraw.Draw(drop)
        dd.polygon(pts([(35, 6), (52, 48), (18, 48)]), fill=(150, 206, 226, 255))
        dd.ellipse(box((16, 38, 54, 78)), fill=(150, 206, 226, 255),
                   outline=INK, width=int(X(4)))
        dd.ellipse(box((26, 50, 38, 66)), fill=(226, 246, 252, 255))
        drop = drop.rotate(tilt, resample=Image.BICUBIC, expand=True)
        img.alpha_composite(drop, (int(X(cx) - drop.width / 2),
                                   int(X(cy) - drop.height / 2)))
    d = ImageDraw.Draw(img)

    # face screen
    rr(d, (392, 442, 632, 626), 78, fill=(38, 62, 66, 255), outline=INK, width=6)
    sheen = layer()
    ell(ImageDraw.Draw(sheen), (420, 452, 560, 540), fill=(190, 230, 224, 52))
    paste(img, sheen, blur=12)
    d = ImageDraw.Draw(img)
    # raised proud brows
    arc(d, (424, 466, 492, 516), 205, 330, 10, (255, 214, 130, 255))
    arc(d, (534, 458, 600, 506), 210, 335, 10, (255, 214, 130, 255))
    # left eye: big glowing, looking up at the loaf
    glow = layer()
    ell(ImageDraw.Draw(glow), (424, 486, 502, 574), fill=(255, 196, 92, 170))
    paste(img, glow, blur=13)
    d = ImageDraw.Draw(img)
    ell(d, (436, 494, 490, 562), fill=(255, 206, 92, 255))
    ell(d, (450, 502, 478, 540), fill=(94, 52, 32, 255))
    ell(d, (456, 506, 470, 522), fill=(255, 255, 255, 255))
    # right eye: squinting with pride (happy arc)
    arc(d, (534, 500, 602, 562), 195, 345, 15, (255, 206, 92, 255))
    # rosy cheeks
    for cx in (430, 596):
        ch = layer()
        ell(ImageDraw.Draw(ch), (cx - 30, 548, cx + 30, 588),
            fill=(244, 140, 118, 165))
        paste(img, ch, blur=9)
    d = ImageDraw.Draw(img)
    # open proud grin
    d.pieslice(box((478, 540, 550, 614)), 8, 172, fill=(122, 52, 40, 255),
               outline=INK, width=int(X(5)))
    d.pieslice(box((494, 570, 536, 612)), 0, 180, fill=(240, 140, 128, 255))

    # flour dust on dome + a handprint wiped across the screen corner
    speckles(img, (360, 400, 660, 520), 150, [(255, 255, 255)], 3.4,
             seed=41, alpha=215)
    smear = layer()
    ell(ImageDraw.Draw(smear), (368, 416, 500, 486), fill=(255, 255, 255, 165))
    paste(img, smear, blur=10)
    handprint(img, 598, 578, 0.62, 30, alpha=150)
    d = ImageDraw.Draw(img)

    # tilted chef hat (drawn on its own layer, rotated)
    hat = Image.new("RGBA", (int(X(300)), int(X(240))), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hat)
    for hx, hy, hr in ((86, 108, 56), (150, 74, 68), (214, 108, 56),
                       (118, 122, 52), (184, 122, 52)):
        hd.ellipse(box((hx - hr, hy - hr, hx + hr, hy + hr)),
                   fill=(255, 253, 248, 255), outline=INK, width=int(X(5)))
    hd.rounded_rectangle(box((72, 138, 228, 196)), radius=int(X(16)),
                         fill=(255, 248, 236, 255), outline=INK,
                         width=int(X(5)))
    for x in (108, 150, 192):
        hd.line([(X(x), X(146)), (X(x), X(188))], width=int(X(4)),
                fill=(226, 200, 168, 255))
    rng = random.Random(43)
    for _ in range(46):
        x, y = rng.uniform(40, 260), rng.uniform(14, 190)
        r = rng.uniform(1.5, 4)
        hd.ellipse(box((x - r, y - r, x + r, y + r)),
                   fill=(238, 228, 208, 220))
    hat = hat.rotate(20, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(hat, (int(X(232)), int(X(266))))


def arms_and_loaf(img):
    d = ImageDraw.Draw(img)
    # raised segmented arms: shoulder -> elbow out -> hand under board
    for sh, el, ha in (((408, 668), (322, 512), (402, 352)),
                       ((616, 668), (700, 496), (606, 344))):
        line(d, [sh, el], 44, INK)
        line(d, [sh, el], 34, (110, 164, 154, 255))
        line(d, [el, ha], 40, INK)
        line(d, [el, ha], 30, (128, 182, 170, 255))
        ell(d, (el[0] - 27, el[1] - 27, el[0] + 27, el[1] + 27),
            fill=(84, 140, 132, 255), outline=INK, width=5)
        ell(d, (el[0] - 10, el[1] - 10, el[0] + 10, el[1] + 10),
            fill=(240, 184, 96, 255), outline=INK, width=4)
        ell(d, (sh[0] - 30, sh[1] - 30, sh[0] + 30, sh[1] + 30),
            fill=(84, 140, 132, 255), outline=INK, width=5)
    # effort arcs by the elbows
    arc(d, (252, 452, 356, 556), 120, 215, 7, (150, 96, 58, 200))
    arc(d, (668, 436, 772, 540), 325, 60, 7, (150, 96, 58, 200))

    # board shadow on the head, then the board
    sh = layer()
    ell(ImageDraw.Draw(sh), (330, 368, 700, 430), fill=(120, 70, 40, 90))
    paste(img, sh, blur=14)
    d = ImageDraw.Draw(img)
    rr(d, (262, 318, 764, 372), 18, fill=(210, 156, 96, 255), outline=INK, width=6)
    rr(d, (262, 318, 764, 342), 10, fill=(234, 188, 128, 255))
    line(d, [(276, 358), (750, 358)], 5, (170, 112, 62, 255))
    for gx in (360, 470, 580, 680):
        arc(d, (gx - 44, 322, gx + 44, 358), 15, 165, 4, (170, 112, 62, 220))
    ell(d, (732, 322, 806, 360), fill=(196, 138, 84, 255), outline=INK, width=5)
    ell(d, (772, 334, 788, 348), fill=(120, 72, 40, 255))

    # mitten hands gripping the board, fingers curled over the front edge
    for hx, hy in ((402, 360), (606, 352)):
        ell(d, (hx - 36, hy - 14, hx + 36, hy + 34),
            fill=(250, 238, 218, 255), outline=INK, width=5)
        for fx in (-22, 0, 22):
            ell(d, (hx + fx - 11, hy - 34, hx + fx + 11, hy + 2),
                fill=(252, 242, 224, 255), outline=INK, width=4)

    # ---- the lopsided loaf: leans right, sags over the board's edge ----
    loaf = layer()
    ld = ImageDraw.Draw(loaf)
    shapes = [(626, 192, 786, 372),      # drooping lobe past the board edge
              (662, 280, 768, 428),      # sagging drip below it
              (356, 124, 716, 330),      # main body
              (420, 92, 644, 256),       # crown
              (330, 182, 502, 318),      # small left shoulder
              (452, 268, 580, 344),      # uneven base bumps
              (560, 258, 680, 336)]
    fills = [(204, 128, 62), (196, 118, 56), (220, 148, 74),
             (234, 168, 92), (212, 138, 68), (216, 142, 70),
             (210, 136, 66)]
    for b, c in zip(shapes, fills):
        ell(ld, b, fill=c + (255,))
    mask = Image.new("L", (CW, CH), 0)
    md = ImageDraw.Draw(mask)
    for b in shapes:
        md.ellipse(box(b), fill=255)
    shade = layer()
    sd = ImageDraw.Draw(shade)
    ell(sd, (330, 256, 800, 440), fill=(162, 94, 44, 92))        # baked base
    ell(sd, (400, 80, 664, 216), fill=(252, 204, 132, 125))      # top glow
    ell(sd, (646, 300, 792, 452), fill=(146, 80, 38, 95))        # droop shade
    shade = soft_blur(shade, 16)
    shade.putalpha(Image.composite(shade.getchannel("A"),
                                   Image.new("L", (CW, CH), 0), mask))
    loaf.alpha_composite(shade)
    # flour dusting, clipped to the crust
    dust = layer()
    dd = ImageDraw.Draw(dust)
    ell(dd, (416, 100, 624, 186), fill=(255, 248, 232, 155))
    ell(dd, (556, 134, 744, 220), fill=(255, 248, 232, 115))
    dust = soft_blur(dust, 12)
    dust.putalpha(Image.composite(dust.getchannel("A"),
                                  Image.new("L", (CW, CH), 0), mask))
    loaf.alpha_composite(dust)
    ld = ImageDraw.Draw(loaf)
    # scoring slashes: cream opening with a shadow lip
    for cx, cy, ln, tilt in ((450, 186, 96, -18), (550, 156, 110, -14),
                              (656, 188, 90, -6)):
        for off, col, wdt in ((9, (156, 90, 42, 255), 24),
                              (0, (254, 234, 198, 255), 20)):
            x1 = cx - ln / 2 * math.cos(math.radians(tilt))
            y1 = cy - ln / 2 * math.sin(math.radians(tilt)) + off
            x2 = cx + ln / 2 * math.cos(math.radians(tilt))
            y2 = cy + ln / 2 * math.sin(math.radians(tilt)) + off
            line(ld, [(x1, y1), (cx, cy - 22 + off), (x2, y2)], wdt, col)
    # crackle lines on the crust
    for x1, y1, x2, y2 in ((392, 252, 448, 272), (512, 262, 574, 250),
                           (618, 268, 668, 292), (700, 330, 742, 318)):
        line(ld, [(x1, y1), ((x1 + x2) / 2, (y1 + y2) / 2 + 10), (x2, y2)],
             5, (166, 98, 46, 200))
    speckles(loaf, (350, 120, 760, 420), 150, [(255, 248, 232),
             (156, 90, 42)], 3, seed=53, alpha=120)
    # outline rim: mask minus shrunk mask
    inner = mask.filter(ImageFilter.MinFilter(int(X(5)) | 1))
    rim_alpha = Image.new("L", (CW, CH), 0)
    rim_alpha.paste(mask, (0, 0))
    rim_alpha.paste(Image.new("L", (CW, CH), 0), (0, 0), inner)
    rim = Image.new("RGBA", (CW, CH), INK)
    rim.putalpha(rim_alpha)
    loaf.alpha_composite(rim)
    loaf.putalpha(Image.composite(loaf.getchannel("A"),
                                  Image.new("L", (CW, CH), 0), mask))
    # the whole loaf leans, about to slide off to the right
    loaf = loaf.rotate(-6, resample=Image.BICUBIC,
                       center=(X(512), X(332)))
    img.alpha_composite(loaf)
    d = ImageDraw.Draw(img)

    # crumbs escaping the droop
    for cx, cy, r in ((758, 470, 13), (722, 522, 9), (778, 544, 7)):
        ell(d, (cx - r, cy - r, cx + r, cy + r), fill=(219, 146, 74, 255),
            outline=INK, width=4)
        line(d, [(cx - r, cy - r - 26), (cx - r, cy - r - 10)], 5,
             (150, 96, 58, 200))
        line(d, [(cx + r, cy - r - 22), (cx + r, cy - r - 8)], 5,
             (150, 96, 58, 200))

    # steam curls
    steam = layer()
    std = ImageDraw.Draw(steam)
    for cx, top in ((452, 44), (556, 26), (656, 52)):
        p = []
        for i in range(25):
            t = i / 24
            p.append((cx + math.sin(t * math.pi * 2.2) * 20,
                      118 - t * (118 - top)))
        std.line(pts(p), width=int(X(17)), fill=(255, 255, 255, 195),
                 joint="curve")
    paste(img, steam, blur=6)

    # flour puffs where loaf meets board + sparkles of pride
    puff(img, 356, 330, 44, alpha=150)
    puff(img, 700, 322, 40, alpha=140)
    puff(img, 330, 452, 36, alpha=110)
    d = ImageDraw.Draw(img)
    for cx, cy, r in ((300, 210, 26), (788, 168, 30), (824, 300, 20),
                      (262, 330, 18), (700, 84, 20)):
        star(d, cx, cy, r, (255, 206, 92, 255))
        star(d, cx, cy, r * 0.45, (255, 246, 210, 255))


def main():
    img = Image.new("RGBA", (CW, CH), (255, 219, 172, 255))
    kitchen(img)
    props(img)
    robot(img)
    arms_and_loaf(img)

    # gentle vignette
    vig = Image.new("L", (CW, CH), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([X(-180), X(-140), X(1204), X(1164)], fill=255)
    vig = soft_blur(vig.convert("RGBA"), 90).getchannel("A")
    dark = Image.new("RGBA", (CW, CH), (96, 48, 28, 255))
    dark.putalpha(Image.eval(vig, lambda v: int((255 - v) * 0.34)))
    img.alpha_composite(dark)

    out = img.convert("RGB").resize((W, H), Image.LANCZOS)
    dest = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    out.save(dest, "PNG", optimize=True)


if __name__ == "__main__":
    main()
