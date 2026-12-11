#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

A flat, hand-drawn-by-code illustration of the inside of a fridge at
3 a.m.: a wedge of cheese is the karaoke headliner on the middle
shelf, spotlit by the fridge bulb, while a milk carton and a ketchup
bottle sing backup and the rest of the food watches from the shelf
below.  Everything is drawn with plain geometry into a pixel buffer
and encoded as a PNG with only the Python standard library, so the
program runs anywhere Python 3 does and always writes the same bytes.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # the gate wants a 1024 x 1024 image
SS = 2               # supersampling factor, downsampled for smooth edges
W = SIZE * SS
H = SIZE * SS


def mix(a, b, t):
    """Blend colour a toward colour b by t (0..1)."""
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """A tiny RGB rasteriser: spans, ellipses, polygons, thick lines."""

    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, colour):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        start = (y * W + x0) * 3
        self.px[start:start + (x1 - x0 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)

    def span_alpha(self, y, x0, x1, colour, alpha):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        keep = 1.0 - alpha
        px = self.px
        i = (y * W + x0) * 3
        for _ in range(x0, x1 + 1):
            px[i] = int(px[i] * keep + colour[0] * alpha)
            px[i + 1] = int(px[i + 1] * keep + colour[1] * alpha)
            px[i + 2] = int(px[i + 2] * keep + colour[2] * alpha)
            i += 3

    def rect(self, x, y, w, h, colour):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS - 1, colour)

    def rect_alpha(self, x, y, w, h, colour, alpha):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span_alpha(yy, x * SS, (x + w) * SS - 1, colour, alpha)

    def rrect(self, x, y, w, h, r, colour):
        for yy in range(int(y * SS), int((y + h) * SS)):
            v = yy / SS
            inset = 0.0
            if v < y + r:
                d = (y + r) - v
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            elif v > y + h - r:
                d = v - (y + h - r)
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            self.span(yy, (x + inset) * SS, (x + w - inset) * SS - 1, colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            v = (yy / SS - cy) / ry
            if abs(v) > 1:
                continue
            half = rx * math.sqrt(1 - v * v)
            self.span(yy, (cx - half) * SS, (cx + half) * SS, colour)

    def ellipse_alpha(self, cx, cy, rx, ry, colour, alpha):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            v = (yy / SS - cy) / ry
            if abs(v) > 1:
                continue
            half = rx * math.sqrt(1 - v * v)
            self.span_alpha(yy, (cx - half) * SS, (cx + half) * SS, colour, alpha)

    def circle(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def poly(self, points, colour):
        ys = [p[1] for p in points]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            v = yy / SS
            hits = []
            for i in range(len(points)):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % len(points)]
                if (y1 <= v < y2) or (y2 <= v < y1):
                    hits.append(x1 + (v - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(yy, hits[i] * SS, hits[i + 1] * SS, colour)

    def poly_alpha(self, points, colour, alpha):
        ys = [p[1] for p in points]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            v = yy / SS
            hits = []
            for i in range(len(points)):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % len(points)]
                if (y1 <= v < y2) or (y2 <= v < y1):
                    hits.append(x1 + (v - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span_alpha(yy, hits[i] * SS, hits[i + 1] * SS, colour, alpha)

    def line(self, x1, y1, x2, y2, width, colour):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, colour)

    def arc(self, cx, cy, r, start_deg, end_deg, width, colour):
        steps = max(2, int(abs(end_deg - start_deg) / 4))
        prev = None
        for i in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], p[0], p[1], width, colour)
            prev = p


# Palette: a cold dark fridge, one warm spotlight, loud food colours.
INK = (16, 24, 44)          # outlines, limbs, pupils
NIGHT = (5, 9, 22)          # outside the fridge
FRAME = (38, 74, 104)       # fridge body / door frame
FRAME_HI = (92, 140, 175)
CAVITY_TOP = (24, 58, 92)
CAVITY_BOT = (8, 22, 44)
GLOW = (150, 205, 240)
SHELF = (140, 200, 232)
CHEESE = (255, 196, 46)
CHEESE_DARK = (232, 146, 24)
CHEESE_HOLE = (240, 164, 30)
MILK = (238, 246, 252)
MILK_BLUE = (52, 132, 214)
KETCHUP = (214, 44, 44)
KETCHUP_DARK = (164, 28, 36)
PINK = (255, 110, 168)
CYAN = (80, 220, 230)
WHITE = (255, 255, 255)


def eye(c, x, y, r, look_x=0, look_y=-2):
    c.circle(x, y, r, WHITE)
    c.circle(x + look_x, y + look_y, r * 0.48, INK)
    c.circle(x + look_x + r * 0.16, y + look_y - r * 0.16, r * 0.16, WHITE)


def open_mouth(c, x, y, rx, ry):
    c.ellipse(x, y, rx, ry, (92, 24, 36))
    c.ellipse(x, y + ry * 0.42, rx * 0.62, ry * 0.45, (238, 110, 128))
    c.rect(x - rx * 0.72, y - ry, rx * 1.44, ry * 0.34, WHITE)


def note(c, x, y, scale, colour, tilt=1):
    """A musical note: tilted head, stem, flag."""
    c.ellipse(x, y, 17 * scale, 12 * scale, colour)
    c.ellipse(x - 4 * scale, y - 3 * scale, 6 * scale, 4 * scale,
              mix(colour, WHITE, 0.45))
    sx = x + 14 * scale * tilt
    c.rect(min(sx, sx + 6 * scale), y - 62 * scale, 6 * scale, 62 * scale, colour)
    c.poly([(sx, y - 62 * scale), (sx + 30 * scale * tilt, y - 48 * scale),
            (sx + 30 * scale * tilt, y - 28 * scale),
            (sx, y - 40 * scale)], colour)


def sparkle(c, x, y, r, colour):
    c.poly([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
            (x + r * 0.28, y + r * 0.28), (x, y + r),
            (x - r * 0.28, y + r * 0.28), (x - r, y),
            (x - r * 0.28, y - r * 0.28)], colour)


def shelf(c, y):
    """A glass fridge shelf with a bright front edge."""
    c.rect_alpha(128, y, 768, 14, SHELF, 0.28)
    c.rect(128, y + 12, 768, 6, mix(SHELF, WHITE, 0.35))
    c.rect(140, y + 18, 12, 26, mix(FRAME, INK, 0.35))
    c.rect(872, y + 18, 12, 26, mix(FRAME, INK, 0.35))


def shoe(c, x, y, colour):
    c.ellipse(x, y, 30, 13, colour)
    c.rect(x - 30, y + 6, 60, 7, WHITE)


def draw_scene(c):
    # The dark kitchen around the fridge, a few sleepy stars of dust.
    c.rect(0, 0, SIZE, SIZE, NIGHT)
    for x, y, r in [(38, 150, 3), (980, 220, 4), (30, 560, 3),
                    (988, 700, 3), (52, 900, 4), (972, 940, 3)]:
        c.circle(x, y, r, mix(NIGHT, GLOW, 0.55))

    # Fridge body and the cold cavity inside it.
    c.rrect(64, 36, 896, 952, 38, FRAME)
    c.rrect(64, 36, 896, 952, 38, FRAME)
    for yy in range(76 * SS, 948 * SS):
        v = yy / SS
        t = (v - 76) / 872
        inset = 0.0
        if v < 102:
            d = 102 - v
            inset = 26 - math.sqrt(max(0.0, 26 * 26 - d * d))
        elif v > 922:
            d = v - 922
            inset = 26 - math.sqrt(max(0.0, 26 * 26 - d * d))
        c.span(yy, (104 + inset) * SS, (920 - inset) * SS - 1,
               mix(CAVITY_TOP, CAVITY_BOT, t))

    # Cold glow pooling in the middle of the cavity.
    for i in range(22, 0, -1):
        t = i / 22
        c.ellipse(512, 470, 392 * t, 345 * t,
                  mix(mix(CAVITY_TOP, CAVITY_BOT, 0.45), GLOW, 0.30 * (1 - t)))

    # Back-wall seams and the vent slits, top left.
    for x in (300, 512, 724):
        c.rect_alpha(x, 92, 4, 830, WHITE, 0.05)
    for i in range(4):
        c.rrect(140, 108 + i * 22, 92, 10, 5, mix(CAVITY_BOT, INK, 0.4))

    # The wall clock says exactly what time it is: 3:00.
    c.circle(806, 186, 60, FRAME_HI)
    c.circle(806, 186, 50, (240, 238, 222))
    for k in range(12):
        a = math.radians(k * 30)
        c.line(806 + 40 * math.cos(a), 186 + 40 * math.sin(a),
               806 + 46 * math.cos(a), 186 + 46 * math.sin(a), 4, INK)
    c.line(806, 186, 806, 150, 7, INK)          # minute hand: twelve
    c.line(806, 186, 838, 186, 9, INK)          # hour hand: three
    c.circle(806, 186, 7, KETCHUP)

    # The fridge bulb, and its warm spotlight cone onto the stage shelf.
    for i in range(10, 0, -1):
        c.circle(512, 122, 14 + i * 9, mix(CAVITY_TOP, (255, 226, 150),
                                          0.10 + 0.05 * (10 - i)))
    c.poly_alpha([(512, 128), (322, 654), (706, 654)], (255, 216, 130), 0.20)
    c.poly_alpha([(512, 128), (402, 654), (632, 654)], (255, 226, 160), 0.16)
    c.rrect(486, 84, 52, 22, 8, mix(FRAME, INK, 0.3))
    c.circle(512, 122, 21, (255, 238, 180))
    c.circle(505, 115, 7, WHITE)
    for a in (200, 235, 270, 305, 340):
        rad = math.radians(a)
        c.line(512 + 34 * math.cos(rad), 122 + 34 * math.sin(rad),
               512 + 48 * math.cos(rad), 122 + 48 * math.sin(rad),
               5, (255, 226, 150))

    # ---- Top shelf: the ones who are (mostly) still asleep. ----
    dim = lambda col: mix(col, CAVITY_BOT, 0.22)
    # Butter, snoring.
    c.ellipse(228, 326, 86, 14, dim((190, 214, 232)))
    c.rrect(168, 262, 120, 58, 14, dim((252, 226, 140)))
    c.rrect(168, 262, 120, 18, 9, dim((255, 240, 180)))
    c.arc(206, 296, 11, 15, 165, 5, INK)
    c.arc(252, 296, 11, 15, 165, 5, INK)
    for zx, zy, s in [(306, 238, 13), (336, 204, 18)]:
        c.line(zx, zy, zx + s, zy, 6, CYAN)
        c.line(zx + s, zy, zx, zy + s, 6, CYAN)
        c.line(zx, zy + s, zx + s, zy + s, 6, CYAN)
    # Jam jar, lid on, eyes shut.
    c.rrect(382, 226, 84, 106, 16, dim((196, 40, 70)))
    c.rrect(376, 208, 96, 26, 9, dim((240, 190, 70)))
    c.rrect(396, 266, 56, 44, 8, dim((250, 240, 214)))
    c.circle(424, 288, 13, dim(KETCHUP))
    c.arc(408, 252, 9, 15, 165, 5, INK)
    c.arc(442, 252, 9, 15, 165, 5, INK)
    # Eggs in their carton; one has woken up and is watching.
    c.poly([(536, 332), (556, 282), (688, 282), (708, 332)],
           (176, 146, 108))
    for ex in (578, 622, 666):
        c.ellipse(ex, 268, 24, 32, (244, 238, 224))
    eye(c, 614, 262, 8, look_y=3)
    eye(c, 634, 262, 8, look_y=3)
    c.arc(578, 268, 8, 15, 165, 4, INK)
    c.arc(666, 268, 8, 15, 165, 4, INK)
    shelf(c, 332)

    # ---- Middle shelf: the stage. ----
    # Milk carton, singing backup on the left.
    c.line(196, 540, 138, 452, 17, INK)
    c.circle(134, 446, 15, MILK)
    c.line(292, 548, 348, 500, 17, INK)
    c.circle(354, 496, 15, MILK)
    c.poly([(182, 456), (240, 398), (298, 456)], MILK_BLUE)
    c.poly([(240, 398), (298, 456), (240, 456)], mix(MILK_BLUE, INK, 0.25))
    c.line(240, 402, 240, 456, 5, mix(MILK_BLUE, INK, 0.45))
    c.rrect(182, 456, 116, 196, 10, MILK)
    c.rect(182, 560, 116, 92, MILK_BLUE)
    c.circle(240, 606, 27, WHITE)
    c.circle(240, 606, 17, MILK_BLUE)
    eye(c, 216, 502, 13, look_x=4, look_y=-3)
    eye(c, 262, 502, 13, look_x=4, look_y=-3)
    open_mouth(c, 240, 538, 15, 18)
    c.circle(196, 528, 10, mix(PINK, WHITE, 0.35))
    c.circle(286, 528, 10, mix(PINK, WHITE, 0.35))
    shoe(c, 212, 656, MILK_BLUE)
    shoe(c, 272, 656, MILK_BLUE)
    note(c, 150, 392, 0.85, CYAN)

    # Ketchup bottle, dancing backup on the right.
    c.line(742, 548, 686, 470, 17, INK)
    c.circle(682, 464, 15, KETCHUP)
    c.line(816, 556, 876, 506, 17, INK)
    c.circle(882, 500, 15, KETCHUP)
    c.rrect(760, 404, 44, 34, 8, (250, 240, 214))
    c.poly([(738, 500), (758, 436), (806, 436), (826, 500)], KETCHUP)
    c.rrect(732, 496, 100, 156, 20, KETCHUP)
    c.rrect(732, 496, 26, 156, 13, mix(KETCHUP, WHITE, 0.22))
    c.rrect(748, 566, 68, 62, 10, (250, 240, 214))
    c.circle(782, 592, 18, KETCHUP)
    c.poly([(782, 570), (768, 560), (782, 566), (796, 560)],
           (52, 160, 76))
    eye(c, 762, 522, 12, look_x=-4, look_y=-3)
    eye(c, 802, 522, 12, look_x=-4, look_y=-3)
    open_mouth(c, 782, 550, 13, 15)
    shoe(c, 756, 656, KETCHUP_DARK)
    c.line(812, 640, 848, 628, 15, INK)
    shoe(c, 858, 624, KETCHUP_DARK)
    note(c, 884, 404, 0.85, PINK, tilt=-1)

    # The headliner: a wedge of cheese with shades and a microphone.
    c.ellipse_alpha(518, 652, 196, 20, INK, 0.35)
    c.line(424, 556, 362, 438, 19, INK)          # free arm, thrown high
    c.circle(358, 430, 17, CHEESE)
    c.poly([(348, 652), (688, 652), (518, 350)], CHEESE)
    c.circle(518, 356, 27, CHEESE)
    c.poly([(348, 652), (688, 652), (670, 610), (366, 610)], CHEESE_DARK)
    for hx, hy, hr in [(448, 556, 27), (612, 584, 21), (552, 442, 18),
                       (478, 492, 14), (420, 610, 15)]:
        c.circle(hx, hy, hr, CHEESE_HOLE)
        c.arc(hx, hy, hr - 3, 200, 330, 5, mix(CHEESE_HOLE, CHEESE_DARK, 0.6))
    sparkle(c, 518, 322, 22, (255, 238, 160))
    # Sunglasses, because of course.
    c.line(452, 500, 398, 478, 10, INK)
    c.line(586, 500, 640, 478, 10, INK)
    c.rrect(442, 478, 78, 48, 16, INK)
    c.rrect(524, 478, 78, 48, 16, INK)
    c.rect(514, 492, 18, 9, INK)
    c.line(458, 518, 486, 486, 8, mix(INK, CYAN, 0.55))
    c.line(540, 518, 568, 486, 8, mix(INK, CYAN, 0.55))
    open_mouth(c, 522, 572, 34, 27)              # belting the chorus
    c.circle(448, 556, 13, mix(PINK, CHEESE, 0.45))
    c.circle(596, 556, 13, mix(PINK, CHEESE, 0.45))
    # Microphone arm across the body, mic right at the mouth.
    c.line(632, 588, 592, 606, 19, INK)
    c.circle(588, 608, 16, CHEESE)
    c.line(588, 608, 562, 556, 13, (52, 58, 74))
    c.circle(558, 546, 27, (70, 78, 98))
    c.arc(558, 546, 18, 160, 380, 4, (150, 160, 184))
    c.arc(558, 546, 10, 160, 380, 4, (150, 160, 184))
    shoe(c, 436, 656, PINK)
    shoe(c, 604, 656, PINK)
    note(c, 330, 372, 1.05, PINK)
    note(c, 706, 344, 0.95, (255, 214, 84), tilt=-1)
    note(c, 646, 452, 0.7, CYAN)
    for x, y, col in [(372, 428, PINK), (668, 404, CYAN), (300, 540, CYAN),
                      (736, 560, (255, 214, 84)), (420, 386, (255, 214, 84)),
                      (612, 392, PINK)]:
        sparkle(c, x, y, 11, col)
    shelf(c, 652)

    # ---- Bottom shelf: the audience, up past its bedtime. ----
    # Egg, both arms up.
    c.line(176, 838, 132, 772, 15, (86, 112, 150))
    c.line(244, 838, 288, 772, 15, (86, 112, 150))
    c.ellipse(210, 816, 52, 68, (250, 244, 230))
    eye(c, 192, 800, 11, look_y=-4)
    eye(c, 228, 800, 11, look_y=-4)
    open_mouth(c, 210, 834, 12, 14)
    # Tomato, losing it.
    c.line(312, 838, 266, 780, 15, (86, 112, 150))
    c.line(408, 838, 454, 780, 15, (86, 112, 150))
    c.circle(360, 826, 60, (226, 58, 52))
    c.ellipse(338, 800, 18, 26, mix((226, 58, 52), WHITE, 0.28))
    for a in (210, 250, 290, 330):
        rad = math.radians(a)
        c.poly([(360, 772), (360 + 34 * math.cos(rad), 772 + 20 * math.sin(rad)),
                (360 + 12 * math.cos(rad + 0.5), 780)], (52, 160, 76))
    eye(c, 338, 820, 12, look_y=-4)
    eye(c, 382, 820, 12, look_y=-4)
    open_mouth(c, 360, 852, 15, 16)
    # Pickle, filming it all on a glowing phone.
    c.line(552, 836, 586, 764, 15, (86, 112, 150))
    c.ellipse(512, 812, 47, 76, (74, 168, 84))
    for bx, by in [(488, 762), (532, 792), (492, 838), (534, 862)]:
        c.circle(bx, by, 7, mix((74, 168, 84), WHITE, 0.35))
    eye(c, 494, 800, 11, look_y=-4)
    eye(c, 528, 800, 11, look_y=-4)
    c.arc(512, 826, 15, 25, 155, 6, INK)
    c.ellipse_alpha(586, 730, 46, 46, CYAN, 0.30)
    c.rrect(567, 700, 38, 62, 8, INK)
    c.rrect(573, 707, 26, 42, 5, mix(CYAN, WHITE, 0.45))
    c.circle(586, 756, 4, WHITE)
    # Cupcake, cherry still on.
    c.line(622, 848, 578, 792, 15, (86, 112, 150))
    c.line(706, 848, 750, 792, 15, (86, 112, 150))
    c.poly([(618, 884), (634, 812), (694, 812), (710, 884)], PINK)
    for sx in (640, 664, 688):
        c.line(sx, 820, sx - 4, 880, 7, mix(PINK, WHITE, 0.4))
    c.circle(636, 806, 30, (252, 240, 226))
    c.circle(664, 786, 34, (252, 240, 226))
    c.circle(694, 806, 30, (252, 240, 226))
    c.circle(664, 750, 16, KETCHUP)
    c.line(664, 736, 678, 720, 5, (52, 120, 60))
    eye(c, 650, 800, 10, look_y=-4)
    eye(c, 680, 800, 10, look_y=-4)
    open_mouth(c, 665, 826, 11, 12)
    # Avocado half, swaying along.
    c.line(772, 846, 730, 788, 15, (86, 112, 150))
    c.line(852, 846, 894, 788, 15, (86, 112, 150))
    c.ellipse(812, 820, 52, 66, (46, 120, 62))
    c.ellipse(812, 820, 41, 55, (168, 216, 120))
    c.circle(812, 848, 19, (128, 84, 48))
    eye(c, 794, 800, 10, look_y=-4)
    eye(c, 830, 800, 10, look_y=-4)
    c.arc(812, 816, 13, 25, 155, 6, INK)
    shelf(c, 884)

    # Crisper drawer front, cold mist, and the frame's inner shadow.
    c.rrect(150, 902, 724, 34, 14, mix(FRAME, GLOW, 0.18))
    c.rrect(442, 914, 140, 10, 5, mix(FRAME, INK, 0.35))
    for mx, my, mr in [(240, 896, 130), (520, 906, 160), (800, 896, 130),
                       (380, 668, 110), (660, 668, 110)]:
        c.ellipse_alpha(mx, my, mr, 20, (210, 235, 250), 0.12)
    c.rect_alpha(104, 76, 24, 872, INK, 0.28)
    c.rect_alpha(896, 76, 24, 872, INK, 0.28)
    c.rect_alpha(104, 76, 816, 18, INK, 0.22)
    # Hinges on the right, so the frame reads as a fridge door opening.
    for hy in (210, 760):
        c.rrect(928, hy, 26, 74, 8, mix(FRAME, INK, 0.35))
        c.circle(941, hy + 37, 7, FRAME_HI)


def downsample(px):
    """Box-downsample the supersampled buffer to SIZE x SIZE RGB rows."""
    rows = []
    stride = W * 3
    for y in range(SIZE):
        top = (2 * y) * stride
        bot = top + stride
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (px[i] + px[i + 3] + px[j] + px[j + 3] + 2) >> 2
            row[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4] + 2) >> 2
            row[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5] + 2) >> 2
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    # This bounty hands the program no input files; the picture is fixed.
    _input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    canvas = Canvas()
    draw_scene(canvas)
    data = png_bytes(downsample(canvas.px))
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
