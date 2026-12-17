"""The Snooze Is Load-Bearing.

A giant orange cat sleeps blissfully on top of a tiny alarm clock,
squashing it flat. The clock strains, sweats and pushes at the cat's
belly with both little arms. It does not help. No text anywhere:
the clock face carries dots, never numerals.
Pure standard library; writes a 1024x1024 PNG.
"""
import math
import os
import struct
import zlib

W = H = 1024
px = bytearray(W * H * 3)


def blend(x, y, col, a):
    if a <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if a > 1.0:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    px[i] = int(px[i] * ia + col[0] * a)
    px[i + 1] = int(px[i + 1] * ia + col[1] * a)
    px[i + 2] = int(px[i + 2] * ia + col[2] * a)


def shape(bbox, dist_fn, col, alpha=1.0):
    x0, y0, x1, y1 = bbox
    x0 = max(0, int(x0)); y0 = max(0, int(y0))
    x1 = min(W - 1, int(x1)); y1 = min(H - 1, int(y1))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            d = dist_fn(x + 0.5, y + 0.5)
            if d < 1.0:
                blend(x, y, col, alpha * (0.5 - d if d > -0.5 else 1.0))


def ellipse(cx, cy, rx, ry, col, rot=0.0, alpha=1.0):
    c, s = math.cos(rot), math.sin(rot)
    m = min(rx, ry)
    R = max(rx, ry) + 2

    def d(x, y):
        dx, dy = x - cx, y - cy
        u = (dx * c + dy * s) / rx
        v = (-dx * s + dy * c) / ry
        return (math.sqrt(u * u + v * v) - 1.0) * m

    shape((cx - R, cy - R, cx + R, cy + R), d, col, alpha)


def ring(cx, cy, rx, ry, width, col, rot=0.0, alpha=1.0):
    c, s = math.cos(rot), math.sin(rot)
    m = min(rx, ry)
    R = max(rx, ry) + width + 2

    def d(x, y):
        dx, dy = x - cx, y - cy
        u = (dx * c + dy * s) / rx
        v = (-dx * s + dy * c) / ry
        return abs(math.sqrt(u * u + v * v) - 1.0) * m - width / 2.0

    shape((cx - R, cy - R, cx + R, cy + R), d, col, alpha)


def capsule(x1, y1, x2, y2, width, col, alpha=1.0):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy or 1.0
    r = width / 2.0

    def d(x, y):
        t = ((x - x1) * dx + (y - y1) * dy) / L2
        t = 0.0 if t < 0 else 1.0 if t > 1 else t
        ex, ey = x - (x1 + t * dx), y - (y1 + t * dy)
        return math.sqrt(ex * ex + ey * ey) - r

    shape((min(x1, x2) - r - 2, min(y1, y2) - r - 2,
           max(x1, x2) + r + 2, max(y1, y2) + r + 2), d, col, alpha)


def poly(points, col, alpha=1.0):
    n = len(points)

    def inside(x, y):
        c = False
        j = n - 1
        for i in range(n):
            xi, yi = points[i]
            xj, yj = points[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                c = not c
            j = i
        return c

    def seg_dist(x, y, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy or 1.0
        t = ((x - a[0]) * dx + (y - a[1]) * dy) / L2
        t = 0.0 if t < 0 else 1.0 if t > 1 else t
        ex, ey = x - (a[0] + t * dx), y - (a[1] + t * dy)
        return math.sqrt(ex * ex + ey * ey)

    def d(x, y):
        m = min(seg_dist(x, y, points[i], points[(i + 1) % n]) for i in range(n))
        return -m if inside(x, y) else m

    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    shape((min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2), d, col, alpha)


def arc(cx, cy, r, a0, a1, width, col, alpha=1.0, ry=None):
    ry = r if ry is None else ry
    steps = max(8, int(abs(a1 - a0) * r / 6))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + ry * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], width, col, alpha)
        prev = p


def bezier(p0, p1, p2, p3, width, col, alpha=1.0):
    prev = None
    for i in range(41):
        t = i / 40.0
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        if prev:
            capsule(prev[0], prev[1], x, y, width, col, alpha)
        prev = (x, y)


def rounded_rect(cx, cy, hw, hh, rad, col, alpha=1.0):
    def d(x, y):
        qx = abs(x - cx) - (hw - rad)
        qy = abs(y - cy) - (hh - rad)
        ax, ay = max(qx, 0.0), max(qy, 0.0)
        return math.sqrt(ax * ax + ay * ay) + min(max(qx, qy), 0.0) - rad

    shape((cx - hw - 2, cy - hh - 2, cx + hw + 2, cy + hh + 2), d, col, alpha)


# palette
INK = (38, 32, 54)
CAT = (245, 154, 60)
CAT_D = (217, 111, 30)
CAT_L = (255, 217, 168)
PINK = (244, 130, 140)
TEAL = (18, 138, 150)
TEAL_D = (11, 96, 110)
CREAM = (255, 244, 214)
GOLD = (246, 190, 60)
GOLD_D = (214, 148, 32)
WHITE = (255, 255, 255)
SWEAT = (120, 205, 240)


def background():
    top, mid, bot = (34, 42, 84), (92, 70, 122), (196, 116, 110)
    for y in range(H):
        t = y / H
        if t < 0.55:
            k = t / 0.55
            col = tuple(int(top[i] + (mid[i] - top[i]) * k) for i in range(3))
        else:
            k = (t - 0.55) / 0.45
            col = tuple(int(mid[i] + (bot[i] - mid[i]) * k) for i in range(3))
        row = bytes(col) * W
        px[y * W * 3:(y + 1) * W * 3] = row
    # dawn halo behind the cat
    ellipse(512, 430, 415, 415, (244, 178, 106), alpha=0.45)
    ellipse(512, 430, 355, 355, (250, 214, 150), alpha=0.75)
    # stars fading into dawn
    for (x, y, r) in [(90, 90, 5), (180, 60, 4), (850, 80, 5), (940, 150, 4),
                      (70, 220, 4), (955, 300, 4), (770, 45, 3), (300, 55, 3)]:
        capsule(x - r * 2, y, x + r * 2, y, 4, WHITE, alpha=0.8)
        capsule(x, y - r * 2, x, y + r * 2, 4, WHITE, alpha=0.8)
    # floor and rug
    poly([(0, 848), (1024, 848), (1024, 1024), (0, 1024)], (62, 48, 92))
    ellipse(512, 918, 440, 88, (88, 62, 120))
    ring(512, 918, 390, 72, 10, (126, 92, 156))
    ring(512, 918, 300, 52, 8, (126, 92, 156), alpha=0.7)
    ellipse(512, 905, 300, 46, (30, 24, 52), alpha=0.45)  # contact shadow


def clock():
    # buckled legs and splayed feet, drawn first
    capsule(415, 845, 355, 905, 30, TEAL_D)
    capsule(355, 905, 300, 918, 26, TEAL_D)
    capsule(609, 845, 672, 905, 30, TEAL_D)
    capsule(672, 905, 728, 918, 26, TEAL_D)
    ellipse(288, 922, 52, 20, INK, rot=-0.12)
    ellipse(740, 922, 52, 20, INK, rot=0.12)
    capsule(360, 590, 405, 640, 22, TEAL_D)
    capsule(664, 590, 619, 640, 22, TEAL_D)
    # squashed body: wider than tall, the cat is winning
    ellipse(512, 712, 222, 188, TEAL)
    ring(512, 712, 222, 188, 10, TEAL_D)
    ellipse(512, 712, 186, 152, CREAM)
    ring(512, 712, 186, 152, 7, (226, 196, 140))
    # tick dots only -- never numerals
    for i in range(12):
        a = i * math.pi / 6
        x, y = 512 + 162 * math.cos(a), 712 + 130 * math.sin(a)
        ellipse(x, y, 9 if i % 3 == 0 else 6, 9 if i % 3 == 0 else 6, TEAL_D)
    # hands frozen at getting-up time
    capsule(512, 742, 512, 672, 13, INK)
    capsule(512, 742, 578, 772, 13, INK)
    ellipse(512, 742, 15, 15, GOLD_D)
    # straining face: eyes bulging upward at the cat
    for ex in (448, 576):
        ellipse(ex, 668, 34, 42, WHITE)
        ring(ex, 668, 34, 42, 6, INK)
        ellipse(ex, 642, 13, 15, INK)
        ellipse(ex + 4, 637, 4, 5, WHITE)
        capsule(ex - 36, 618, ex + 30, 606, 11, INK)  # raised brow
    # gritted teeth
    rounded_rect(512, 812, 70, 30, 16, INK)
    rounded_rect(512, 812, 64, 24, 13, WHITE)
    for dx in (-40, -14, 14, 40):
        capsule(512 + dx, 790, 512 + dx, 834, 5, INK)
    capsule(450, 812, 574, 812, 5, INK)
    # blush of effort
    ellipse(398, 748, 30, 16, (240, 120, 110), alpha=0.75)
    ellipse(626, 748, 30, 16, (240, 120, 110), alpha=0.75)
    # sweat flying off
    for (x, y, s) in [(238, 660, 1.0), (196, 740, 0.8), (790, 660, 1.0),
                      (830, 745, 0.8), (262, 580, 0.7), (766, 580, 0.7)]:
        ellipse(x, y, 15 * s, 20 * s, SWEAT)
        poly([(x - 13 * s, y - 6 * s), (x + 13 * s, y - 6 * s),
              (x, y - 38 * s)], SWEAT)
        ellipse(x - 5 * s, y + 4 * s, 4 * s, 7 * s, WHITE, alpha=0.8)


def cat():
    # great melted body draped over the clock
    ellipse(528, 428, 398, 208, CAT, rot=-0.07)
    ellipse(560, 512, 320, 128, CAT_L, rot=-0.05, alpha=0.9)  # belly sag
    # tail curling up on the right, tip twitching in a dream
    bezier((852, 492), (962, 472), (968, 322), (884, 244), 72, CAT)
    for (x1, y1, x2, y2) in [(922, 430, 962, 408), (940, 352, 976, 338),
                             (918, 284, 950, 266)]:
        capsule(x1, y1, x2, y2, 20, CAT_D)
    ellipse(880, 240, 40, 40, CAT_L)
    # back stripes
    for (x, y, dx, dy) in [(470, 252, 6, 52), (560, 240, 4, 56),
                           (650, 252, -2, 52), (735, 282, -10, 46),
                           (392, 272, 12, 44)]:
        capsule(x, y, x + dx, y + dy, 24, CAT_D)
    # hind paw flopped out on the left
    ellipse(238, 572, 88, 52, CAT, rot=0.5)
    ellipse(196, 606, 46, 34, CAT_L, rot=0.5)
    for f in (-1, 0, 1):
        capsule(178 + f * 22, 588, 168 + f * 26, 612, 7, CAT_D)
    # front paw dangling limp over the clock's right side
    capsule(782, 500, 800, 636, 84, CAT)
    ellipse(802, 664, 52, 62, CAT)
    ellipse(802, 692, 34, 36, CAT_L)
    for f in (-1, 0, 1):
        capsule(802 + f * 24, 700, 802 + f * 28, 726, 8, CAT_D)
    # head resting heavily on the left
    poly([(196, 330), (168, 196), (292, 268)], CAT)          # upright ear
    poly([(208, 306), (194, 232), (262, 272)], PINK)
    poly([(392, 300), (478, 252), (452, 372)], CAT)          # folded ear
    poly([(404, 306), (452, 278), (436, 346)], PINK)
    ellipse(308, 408, 162, 148, CAT)
    ellipse(308, 470, 104, 78, CAT_L)                        # muzzle / chin
    for (x, y) in [(262, 282), (308, 272), (354, 282)]:      # forehead stripes
        capsule(x, y, x, y + 40, 17, CAT_D)
    # blissfully shut eyes
    arc(238, 398, 34, 0.25, math.pi - 0.25, 13, INK, ry=26)
    arc(378, 398, 34, 0.25, math.pi - 0.25, 13, INK, ry=26)
    # nose and tiny contented mouth
    poly([(288, 448), (328, 448), (308, 472)], PINK)
    arc(288, 472, 20, 0.15, math.pi * 0.85, 8, INK, ry=15)
    arc(328, 472, 20, 0.15, math.pi * 0.85, 8, INK, ry=15)
    ellipse(208, 462, 30, 17, PINK, alpha=0.65)
    ellipse(408, 462, 30, 17, PINK, alpha=0.65)
    # whiskers drooping in sleep
    for (x1, y1, x2, y2) in [(222, 452, 118, 438), (224, 474, 126, 486),
                             (394, 452, 498, 438), (392, 474, 490, 486)]:
        capsule(x1, y1, x2, y2, 6, WHITE, alpha=0.9)
    # sleep bubbles drifting up -- no letters, just bubbles
    for (x, y, r) in [(150, 300, 16), (112, 238, 24), (140, 158, 34)]:
        ellipse(x, y, r, r, WHITE, alpha=0.35)
        ring(x, y, r, r, 5, WHITE, alpha=0.85)
        ellipse(x - r * 0.35, y - r * 0.35, r * 0.22, r * 0.22, WHITE, alpha=0.9)


def bells():
    # bells squashed out sideways by the cat, still ringing for all they are worth
    ellipse(272, 618, 72, 48, GOLD, rot=-0.85)
    ring(272, 618, 72, 48, 9, GOLD_D, rot=-0.85)
    ellipse(752, 618, 72, 48, GOLD, rot=0.85)
    ring(752, 618, 72, 48, 9, GOLD_D, rot=0.85)
    ellipse(238, 588, 16, 16, GOLD_D)
    ellipse(786, 588, 16, 16, GOLD_D)
    for (cx, cy, r, a0, a1) in [(262, 612, 104, 2.4, 4.2), (262, 612, 140, 2.55, 4.05),
                                (762, 612, 104, -1.05, 0.75), (762, 612, 140, -0.9, 0.6)]:
        arc(cx, cy, r, a0, a1, 11, WHITE, alpha=0.9)


def arms():
    # little arms pushing up into the cat's belly, drawn over the fur
    capsule(322, 742, 356, 626, 30, TEAL)
    capsule(702, 742, 668, 626, 30, TEAL)
    for (hx, hy, sgn) in [(356, 612, -1), (668, 612, 1)]:
        ellipse(hx, hy, 32, 25, TEAL)
        ring(hx, hy, 32, 25, 5, TEAL_D)
        for f in (-1, 0, 1):
            capsule(hx + f * 17, hy - 16, hx + f * 26 + sgn * 4, hy - 48, 12, TEAL)
    # fur dimples where the hands press
    arc(356, 596, 52, 0.3, math.pi - 0.3, 7, CAT_D, alpha=0.55, ry=30)
    arc(668, 596, 52, 0.3, math.pi - 0.3, 7, CAT_D, alpha=0.55, ry=30)


def main():
    background()
    clock()
    cat()
    bells()
    arms()
    raw = b"".join(b"\x00" + bytes(px[y * W * 3:(y + 1) * W * 3])
                   for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or (
        "/output" if os.path.isdir("/output") else ".")
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
