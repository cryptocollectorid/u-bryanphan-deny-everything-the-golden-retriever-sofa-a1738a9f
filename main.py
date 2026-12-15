#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa Cushion Contest.

Draws one editorial-cartoon PNG (1024x1024): a golden retriever sitting
proudly in the crater of an exploded sofa cushion, white stuffing everywhere,
wearing a calm "wasn't me" face. Pure Python standard library, no network.
Rendered at 2x and box-downsampled for smooth edges; PNG encoded with zlib.
Writes $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
"""

import math
import os
import struct
import zlib

W = H = 1024
S = 2  # supersample factor

# ---- palette -------------------------------------------------------------
WALL = (242, 227, 201)
WALL_STRIPE = (237, 219, 190)
FLOOR = (192, 133, 82)
FLOOR_LINE = (169, 111, 63)
BASEBOARD = (251, 243, 226)
RUG = (182, 83, 63)
RUG_IN = (196, 100, 75)
RUG_DARK = (143, 59, 44)
WOOD = (122, 74, 43)
SOFA = (44, 117, 114)
SOFA_DARK = (23, 64, 62)
SOFA_MID = (55, 145, 140)
SOFA_LIGHT = (65, 163, 157)
SOFA_SEAM = (32, 92, 89)
HOLE = (18, 48, 46)
FLUFF = (255, 255, 255)
FLUFF_SH = (213, 223, 231)
FLUFF_LINE = (178, 195, 206)
GOLD = (239, 169, 74)
GOLD_DARK = (201, 123, 45)
GOLD_LIGHT = (247, 196, 110)
CREAM = (255, 241, 214)
CREAM2 = (255, 243, 218)
DOG_LINE = (90, 58, 30)
INK = (51, 48, 43)
COLLAR = (192, 57, 43)
TAG = (244, 197, 66)
STAR = (250, 214, 110)


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(col) * n

    def fill_all(self, col):
        self.buf[:] = bytes(col) * (self.w * self.h)

    def rect(self, x0, y0, x1, y1, col):
        for y in range(int(y0 * S), int(y1 * S) + 1):
            self.span(y, int(x0 * S), int(x1 * S), col)

    def ellipse(self, cx, cy, rx, ry, col, angle=0.0):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        if angle == 0.0:
            for y in range(int(cy - ry), int(cy + ry) + 1):
                t = (y - cy) / ry
                if abs(t) > 1:
                    continue
                dx = rx * math.sqrt(1 - t * t)
                self.span(y, int(cx - dx), int(cx + dx), col)
        else:
            ca, sa = math.cos(angle), math.sin(angle)
            R = max(rx, ry)
            for y in range(int(cy - R), int(cy + R) + 1):
                # solve span of rotated ellipse on this row by sampling ends
                xs = []
                for x in range(int(cx - R), int(cx + R) + 1, 2):
                    dx, dy = x - cx, y - cy
                    u = dx * ca + dy * sa
                    v = -dx * sa + dy * ca
                    if (u / rx) ** 2 + (v / ry) ** 2 <= 1:
                        xs.append(x)
                if xs:
                    self.span(y, xs[0], xs[-1], col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def polygon(self, pts, col):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(nodes[i]), int(nodes[i + 1]), col)

    def stamp(self, cx, cy, r, col):
        self.circle(cx, cy, r, col)

    def line(self, p1, p2, width, col):
        dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        steps = max(2, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.stamp(p1[0] + (p2[0] - p1[0]) * t,
                       p1[1] + (p2[1] - p1[1]) * t, width / 2, col)

    def polyline(self, pts, width, col, closed=False):
        seq = list(pts) + ([pts[0]] if closed else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a, b, width, col)

    def bezier(self, p0, p1, p2, p3, width, col):
        steps = 90
        for i in range(steps + 1):
            t = i / steps
            mt = 1 - t
            x = (mt**3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t**3 * p3[0])
            y = (mt**3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t**3 * p3[1])
            self.stamp(x, y, width / 2, col)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col):
        steps = max(12, int(abs(a1 - a0) * max(rx, ry) / 3))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.stamp(cx + rx * math.cos(a), cy + ry * math.sin(a),
                       width / 2, col)

    def ellipse_outline(self, cx, cy, rx, ry, width, col):
        self.arc(cx, cy, rx, ry, 0, 2 * math.pi, width, col)


def rot(pt, centre, deg):
    a = math.radians(deg)
    dx, dy = pt[0] - centre[0], pt[1] - centre[1]
    return (centre[0] + dx * math.cos(a) - dy * math.sin(a),
            centre[1] + dx * math.sin(a) + dy * math.cos(a))


def rrect_pts(cx, cy, w, h, r, deg=0.0):
    pts = []
    corners = [(cx + w / 2 - r, cy - h / 2 + r, -90),
               (cx + w / 2 - r, cy + h / 2 - r, 0),
               (cx - w / 2 + r, cy + h / 2 - r, 90),
               (cx - w / 2 + r, cy - h / 2 + r, 180)]
    for ccx, ccy, start in corners:
        for i in range(9):
            a = math.radians(start + i * 11.25)
            pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
    if deg:
        pts = [rot(p, (cx, cy), deg) for p in pts]
    return pts


def rrect(c, cx, cy, w, h, r, col, line_col=None, line_w=6, deg=0.0):
    pts = rrect_pts(cx, cy, w, h, r, deg)
    c.polygon(pts, col)
    if line_col:
        c.polyline(pts, line_w, line_col, closed=True)


FLUFF_SHAPE = [(0, 0, 1.0), (-0.72, 0.16, 0.7), (0.72, 0.16, 0.74),
               (-0.42, -0.34, 0.66), (0.44, -0.3, 0.68), (0.02, 0.38, 0.78),
               (-0.95, 0.42, 0.48), (0.98, 0.44, 0.5)]


def fluff(c, cx, cy, r, arcs=True):
    """A puffy cloud of sofa stuffing: shadow scallops + white top."""
    for dx, dy, k in FLUFF_SHAPE:
        c.circle(cx + dx * r + r * 0.10, cy + dy * r + r * 0.16, r * k, FLUFF_SH)
    for dx, dy, k in FLUFF_SHAPE:
        c.circle(cx + dx * r, cy + dy * r, r * k, FLUFF)
    if arcs and r >= 30:
        c.arc(cx - r * 0.38, cy - r * 0.28, r * 0.3, r * 0.22,
              math.radians(160), math.radians(320), 3.5, FLUFF_LINE)
        c.arc(cx + r * 0.45, cy + r * 0.3, r * 0.26, r * 0.19,
              math.radians(190), math.radians(340), 3.5, FLUFF_LINE)


def star(c, cx, cy, r, col=STAR):
    pts = []
    for i in range(8):
        a = math.radians(i * 45 - 90)
        rr = r if i % 2 == 0 else r * 0.34
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    c.polygon(pts, col)


def paw_print(c, cx, cy, s, col, deg=0):
    c.ellipse(cx, cy, 16 * s, 13 * s, col)
    for dx, dy in [(-20, -16), (-7, -24), (7, -24), (20, -16)]:
        p = rot((cx + dx * s, cy + dy * s), (cx, cy), deg)
        c.ellipse(p[0], p[1], 6.5 * s, 8.5 * s, col)


def draw():
    c = Canvas(W * S, H * S)

    # ---- room ------------------------------------------------------------
    c.fill_all(WALL)
    for x in range(0, W, 128):
        c.rect(x, 0, x + 63, 712, WALL_STRIPE)
    c.rect(0, 712, W, H, FLOOR)
    for y in range(764, H, 52):
        c.line((0, y), (W, y), 4, FLOOR_LINE)
    for i, y in enumerate(range(712, H, 52)):
        for x in range((i % 2) * 170 + 90, W, 340):
            c.line((x, y), (x, y + 52), 4, FLOOR_LINE)
    c.rect(0, 690, W, 714, BASEBOARD)
    c.line((0, 690), (W, 690), 4, (214, 196, 164))

    # crooked picture frame (knocked askew by the explosion)
    fc, fdeg = (182, 208), -9
    frame = [rot(p, fc, fdeg) for p in
             [(fc[0] - 118, fc[1] - 90), (fc[0] + 118, fc[1] - 90),
              (fc[0] + 118, fc[1] + 90), (fc[0] - 118, fc[1] + 90)]]
    c.polygon(frame, WOOD)
    inner = [rot(p, fc, fdeg) for p in
             [(fc[0] - 98, fc[1] - 70), (fc[0] + 98, fc[1] - 70),
              (fc[0] + 98, fc[1] + 70), (fc[0] - 98, fc[1] + 70)]]
    c.polygon(inner, (206, 231, 240))
    sun = rot((fc[0] + 52, fc[1] - 34), fc, fdeg)
    c.circle(sun[0], sun[1], 24, STAR)
    hill = [rot(p, fc, fdeg) for p in
            [(fc[0] - 98, fc[1] + 70), (fc[0] - 40, fc[1] + 6),
             (fc[0] + 6, fc[1] + 40), (fc[0] + 48, fc[1] - 2),
             (fc[0] + 98, fc[1] + 34), (fc[0] + 98, fc[1] + 70)]]
    c.polygon(hill, (110, 168, 110))
    c.polyline(frame, 5, (90, 54, 30), closed=True)

    # wall clock, also crooked, fluff stuck to it
    c.circle(848, 200, 64, WOOD)
    c.circle(848, 200, 52, BASEBOARD)
    c.line((848, 200), (848, 162), 7, INK)
    c.line((848, 200), (878, 216), 7, INK)
    c.circle(848, 200, 7, COLLAR)
    for a in range(0, 360, 90):
        p1 = (848 + 42 * math.cos(math.radians(a)),
              200 + 42 * math.sin(math.radians(a)))
        p2 = (848 + 48 * math.cos(math.radians(a)),
              200 + 48 * math.sin(math.radians(a)))
        c.line(p1, p2, 5, INK)

    # rug
    c.ellipse(512, 912, 442, 104, RUG)
    c.ellipse(512, 912, 392, 86, RUG_IN)
    c.arc(512, 912, 417, 95, 0, 2 * math.pi, 4, RUG_DARK)

    # ---- sofa ------------------------------------------------------------
    c.ellipse(512, 828, 408, 42, RUG_DARK)  # shadow on rug
    for lx in (168, 856):
        c.polygon([(lx - 20, 752), (lx + 20, 752), (lx + 13, 822),
                   (lx - 13, 822)], WOOD)
    # backrest
    rrect(c, 512, 502, 806, 336, 72, SOFA, SOFA_DARK, 7)
    # back cushions (centre one knocked askew)
    rrect(c, 298, 478, 322, 252, 56, SOFA_MID, SOFA_DARK, 6, deg=-3)
    rrect(c, 726, 478, 322, 252, 56, SOFA_MID, SOFA_DARK, 6, deg=3)
    rrect(c, 512, 452, 316, 244, 56, SOFA_LIGHT, SOFA_DARK, 6, deg=7)
    for bx, by, bd in [(298, 478, -3), (726, 478, 3), (512, 452, 7)]:
        seam = rrect_pts(bx, by, 272, 202, 44, bd)
        c.polyline(seam, 3.5, SOFA_SEAM, closed=True)
    for bx, by in [(238, 440), (352, 448), (672, 448), (786, 440)]:
        c.circle(bx, by, 8, SOFA_SEAM)
    # seat front panel
    rrect(c, 512, 706, 768, 158, 42, SOFA, SOFA_DARK, 7)
    # surviving seat cushions
    rrect(c, 262, 642, 272, 98, 38, SOFA_LIGHT, SOFA_DARK, 6, deg=-2)
    rrect(c, 762, 642, 272, 98, 38, SOFA_LIGHT, SOFA_DARK, 6, deg=2)
    for bx, bd in [(262, -2), (762, 2)]:
        c.polyline(rrect_pts(bx, 642, 226, 56, 26, bd), 3.5, SOFA_SEAM,
                   closed=True)
    # burst seams on the surviving cushions, stuffing peeking out
    for sx, sy in [(196, 676), (236, 682), (276, 684), (316, 680),
                   (708, 680), (748, 684), (788, 682), (828, 676)]:
        c.circle(sx, sy, 10, FLUFF)
    c.polyline([(180, 672), (230, 684), (280, 686), (332, 676)], 4, HOLE)
    c.polyline([(692, 676), (744, 686), (794, 684), (844, 672)], 4, HOLE)
    # arms
    rrect(c, 148, 626, 176, 282, 64, SOFA, SOFA_DARK, 7)
    rrect(c, 876, 626, 176, 282, 64, SOFA, SOFA_DARK, 7)
    c.arc(148, 540, 62, 34, math.pi, 2 * math.pi, 4, SOFA_SEAM)
    c.arc(876, 540, 62, 34, math.pi, 2 * math.pi, 4, SOFA_SEAM)
    for ax in (148, 876):
        c.polyline(rrect_pts(ax, 640, 116, 220, 44), 3.5, SOFA_SEAM,
                   closed=True)

    # ---- the exploded centre cushion ------------------------------------
    # stuffing erupting behind where the dog will sit
    fluff(c, 348, 572, 76)
    fluff(c, 678, 572, 76)
    fluff(c, 402, 452, 54)
    fluff(c, 624, 446, 58)
    fluff(c, 512, 540, 78)
    # crater: jagged torn rim, dark hollow middle
    rim = []
    for i in range(28):
        a = i / 28 * 2 * math.pi
        jag = 1.0 + (0.16 if i % 2 else -0.05)
        rim.append((512 + 178 * jag * math.cos(a),
                    656 + 66 * jag * math.sin(a)))
    c.polygon(rim, SOFA_MID)
    c.polyline(rim, 5, SOFA_DARK, closed=True)
    c.ellipse(512, 656, 148, 52, HOLE)
    # torn fabric flaps flung outward, stitching still attached
    flaps = [
        [(420, 628), (322, 586), (352, 640), (300, 656), (398, 676)],
        [(604, 628), (702, 586), (672, 640), (724, 656), (626, 676)],
        [(452, 700), (404, 758), (470, 736), (492, 780), (512, 706)],
        [(572, 700), (620, 758), (554, 736), (532, 780), (512, 706)],
    ]
    for flap in flaps:
        c.polygon(flap, SOFA_LIGHT)
        c.polyline(flap, 5, SOFA_DARK, closed=True)
    for flap in flaps[:2]:
        for t in (0.2, 0.42, 0.64, 0.86):
            x = flap[0][0] + (flap[1][0] - flap[0][0]) * t
            y = flap[0][1] + (flap[1][1] - flap[0][1]) * t
            c.line((x - 7, y - 4), (x + 7, y + 4), 4, CREAM)
    fluff(c, 356, 646, 44)
    fluff(c, 668, 646, 44)

    # ---- the culprit ------------------------------------------------------
    # tail sweeping out over the right cushion, feathered
    c.bezier((640, 676), (748, 632), (808, 682), (814, 742), 54, GOLD_DARK)
    c.bezier((640, 676), (748, 632), (808, 682), (814, 742), 40, GOLD)
    c.bezier((706, 668), (766, 684), (798, 712), (806, 742), 16, GOLD_LIGHT)
    # haunches + hind paws
    for hx in (392, 632):
        c.ellipse(hx, 700, 88, 82, GOLD)
        c.arc(hx, 700, 88, 82, math.radians(95), math.radians(430), 6, DOG_LINE)
    for px in (366, 658):
        c.ellipse(px, 778, 46, 27, GOLD_LIGHT)
        c.arc(px, 778, 46, 27, math.radians(0), math.radians(180), 6, DOG_LINE)
        for tx in (-16, 2, 20):
            c.line((px + tx, 788), (px + tx, 800), 4, DOG_LINE)
    # body + cream chest
    c.ellipse(512, 598, 152, 168, GOLD)
    c.ellipse_outline(512, 598, 152, 168, 6, DOG_LINE)
    c.ellipse(512, 630, 94, 132, CREAM)
    # front legs planted either side of the crater, paws on the edge
    for lx in (450, 574):
        rrect(c, lx, 706, 64, 158, 28, GOLD, DOG_LINE, 6)
        c.ellipse(lx, 786, 44, 27, GOLD_LIGHT)
        c.arc(lx, 786, 44, 27, math.radians(0), math.radians(180), 6, DOG_LINE)
        for tx in (-16, 2, 20):
            c.line((lx + tx, 796), (lx + tx, 808), 4, DOG_LINE)
    # ears (behind head, flopping onto shoulders)
    c.ellipse(392, 436, 50, 108, GOLD_DARK, angle=math.radians(10))
    c.ellipse(632, 436, 50, 108, GOLD_DARK, angle=math.radians(-10))
    c.ellipse(398, 452, 28, 78, GOLD, angle=math.radians(10))
    c.ellipse(626, 452, 28, 78, GOLD, angle=math.radians(-10))
    # neck ruff
    for rx, ry, rr in [(434, 496, 30), (474, 514, 32), (512, 520, 34),
                       (550, 514, 32), (590, 496, 30)]:
        c.circle(rx, ry, rr, CREAM)
    # collar + tag sitting proud on the chest
    c.arc(512, 498, 102, 68, math.radians(24), math.radians(156), 22, COLLAR)
    c.circle(512, 572, 16, TAG)
    c.ellipse_outline(512, 572, 16, 16, 4, DOG_LINE)
    c.circle(512, 572, 5, COLLAR)
    # head, chin up, proud
    c.ellipse(512, 394, 130, 114, GOLD)
    c.ellipse_outline(512, 394, 130, 114, 6, DOG_LINE)
    c.ellipse(512, 444, 98, 72, GOLD_LIGHT)  # cheeks
    # muzzle
    c.ellipse(512, 454, 64, 48, CREAM2)
    c.arc(512, 454, 64, 48, math.radians(25), math.radians(155), 4, (160, 116, 70))
    c.ellipse(512, 432, 31, 22, INK)  # nose
    c.ellipse(501, 424, 10, 6, (140, 135, 128))
    c.line((512, 452), (512, 470), 5, DOG_LINE)
    # flat, unbothered mouth with the tiniest smirk
    c.bezier((480, 480), (502, 485), (528, 485), (546, 476), 6, DOG_LINE)
    # eyes glancing sideways: "who, me?"
    for ex in (460, 564):
        c.ellipse(ex, 390, 21, 24, FLUFF)
        c.ellipse_outline(ex, 390, 21, 24, 5, DOG_LINE)
        c.circle(ex - 9, 394, 10, INK)          # pupil hard left
        c.circle(ex - 12, 390, 3.5, FLUFF)      # glint
        # heavy, unbothered eyelid
        c.ellipse(ex, 372, 23, 15, GOLD)
        c.arc(ex, 390, 21, 24, math.radians(195), math.radians(345), 5,
              DOG_LINE)
    # one brow raised in innocence, the other dead flat
    c.arc(460, 352, 30, 16, math.radians(195), math.radians(345), 7, DOG_LINE)
    c.line((536, 360), (592, 356), 7, DOG_LINE)
    # evidence: fluff on the head, fluff on one ear
    fluff(c, 464, 288, 27, arcs=False)
    fluff(c, 646, 358, 20, arcs=False)
    fluff(c, 404, 330, 22, arcs=False)

    # ---- fallout ----------------------------------------------------------
    # the two torn halves of the centre cushion, leaning against the dog,
    # jagged ripped edges with stuffing spilling out
    left_half = [(262, 730), (246, 664), (258, 612), (306, 590), (368, 592),
                 (404, 606), (374, 634), (408, 656), (372, 684), (402, 710),
                 (348, 732)]
    # halves flung outward, leaning away from the crater
    left_half = [rot(p, (300, 728), -17) for p in left_half]
    right_half = [(1024 - x, y) for x, y in reversed(left_half)]
    for half in (left_half, right_half):
        c.polygon(half, SOFA_LIGHT)
        c.polyline(half, 5, SOFA_DARK, closed=True)
    # piping seams following the lean
    c.polyline([rot(p, (300, 728), -17) for p in
                [(284, 714), (270, 662), (280, 622), (320, 606)]], 3.5,
               SOFA_SEAM)
    c.polyline([(1024 - x, y) for x, y in
                [rot(p, (300, 728), -17) for p in
                 [(284, 714), (270, 662), (280, 622), (320, 606)]]], 3.5,
               SOFA_SEAM)
    # stuffing bursting from the ripped edges
    fluff(c, 408, 636, 30, arcs=False)
    fluff(c, 616, 636, 30, arcs=False)
    # stuffing spilling over the front edge between the paws
    fluff(c, 512, 752, 30, arcs=False)
    fluff(c, 250, 618, 30, arcs=False)   # puffs resting on the cushions
    fluff(c, 776, 614, 30, arcs=False)
    fluff(c, 448, 858, 38)          # stuffing spilled onto the rug
    fluff(c, 148, 876, 48)          # drifts on the floor
    fluff(c, 862, 880, 52)
    fluff(c, 96, 956, 40)
    fluff(c, 934, 958, 42)
    # airborne puffs still settling
    for ax, ay, ar in [(128, 380, 27), (902, 368, 28), (168, 540, 24),
                       (864, 540, 25), (716, 152, 24),
                       (96, 668, 23), (932, 676, 23)]:
        fluff(c, ax, ay, ar, arcs=False)
    # loose single wisps
    for wx, wy in [(240, 300), (780, 280), (356, 96), (660, 84), (120, 452),
                   (910, 452), (428, 180), (596, 196), (210, 640), (820, 640)]:
        c.circle(wx, wy, 9, FLUFF)
        c.circle(wx + 12, wy + 4, 7, FLUFF)
    # torn scrap of cushion fabric on the rug
    scrap = [(706, 884), (772, 862), (756, 892), (792, 906), (724, 922),
             (700, 904)]
    c.polygon(scrap, SOFA_LIGHT)
    c.polyline(scrap, 5, SOFA_DARK, closed=True)
    fluff(c, 742, 892, 24, arcs=False)
    # paw prints in the fluff, leading away from the scene
    paw_print(c, 372, 876, 1.0, RUG_DARK, deg=-18)
    paw_print(c, 306, 926, 1.05, RUG_DARK, deg=-24)
    paw_print(c, 238, 972, 1.1, FLOOR_LINE, deg=-28)
    # sparkle of a job well done
    star(c, 322, 452, 26)
    star(c, 706, 440, 30)
    star(c, 640, 238, 20)
    star(c, 380, 226, 18)

    return c


def encode_png(c):
    # box-downsample 2x -> 1024x1024
    raw = bytearray()
    buf, w = c.buf, c.w
    for y in range(H):
        raw.append(0)
        row0 = (2 * y) * w * 3
        row1 = (2 * y + 1) * w * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for ch in range(3):
                raw.append((buf[i0 + ch] + buf[i0 + 3 + ch]
                            + buf[i1 + ch] + buf[i1 + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = encode_png(draw())
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
