# Kraken
# JIN2 · @jin_22ee · 2026. Free for learning and personal projects. See LICENSE.txt.
# Don't repost it or sell it as your own, and don't use it to train AI models.
#
# run:   pip install -r requirements.txt
#        python kraken.py
# keys:  Space pause · R restart · S screenshot · Esc quit

import multiprocessing
import os
import sys
import time
from collections import deque
from pathlib import Path

import numpy as np
import pygame

TAU = np.pi * 2

# letters, dark to bright
POOLS = ["1il!;:", "rtfjcvxz=+", "aeoun0{}[]<>", "08B$#&%Q"]
CHARS = " .,:~+*^01|/\\-_#()x" + "".join(POOLS)
AT = {c: i for i, c in enumerate(CHARS)}
FILL = np.array([[AT[p[k % len(p)]] for k in range(12)] for p in POOLS])


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def outline_letter(gx, gy):
    ax, ay = np.abs(gx), np.abs(gy)
    c = np.where(ax > 2 * ay, AT["|"], np.where(ay > 2 * ax, np.where(gy > 0, AT["_"], AT["-"]),
                 np.where(gx * gy > 0, AT["/"], AT["\\"])))
    return np.where((ax + ay) == 0, AT["+"], c)



SPEED = 0.96
START = 3.0
LOOP = (20.0 - START) / SPEED
FPS = 30
GLOW = 0.9
TRAIL = 0.12

TAG_COLOR = [[0, 0, 0], [118, 116, 128], [214, 210, 222], [70, 66, 80], [255, 255, 255]]
SKIN, RIM, CUP, BUB = 1, 2, 3, 4

# bubbles: x, size, phase
rnd = np.random.default_rng(7)
BUBBLES = [(rnd.uniform(-6.8, 6.8), rnd.choice([0.1, 0.1, 0.2]), rnd.uniform()) for _ in range(7)]

# path in, curl side, length, thickness, delay, phase
ARMS = [
    ([(-12, -2.5), (-6.0, -2.2), (-2.8, 0.2), (-1.6, 3.0)], 1, 14.0, 1.4, 1.4, 1.9),
    ([(3.9, -13.0), (3.9, -6.5), (3.0, -2.6), (3.4, 0.8)], -1, 13.0, 1.4, 2.4, 3.3),
    ([(-2.5, -13), (-3.6, -6.5), (-0.6, -2.6), (-1.6, 1.6), (0.2, 3.9), (3.2, 4.4)], -1, 21.0, 2.4, 0.0, 0.0),
    ([(2.0, -12.5), (2.6, -7.0), (1.0, -4.4)], -1, 9.0, 1.1, 3.6, 4.6),
]
CURL = [(3.4, 1.2, 6.5), (3.0, 0.9, 5.0), (3.0, 0.8, 5.5), (3.0, 0.8, 5.5)]   # strength, opening, reach from tip
BIG = 2
N = 280
DU = 0.05


def build_path(way):
    w = np.array(way, float)
    back = w[0] + (w[0] - w[1]) / np.linalg.norm(w[0] - w[1]) * 30
    w = np.vstack([back, w, w[-1] + (w[-1] - w[-2]) * 0.3])
    pts = []
    for i in range(1, len(w) - 2):   # catmull-rom
        p0, p1, p2, p3 = w[i - 1], w[i], w[i + 1], w[i + 2]
        for u in np.linspace(0, 1, 200, endpoint=False):
            pts.append(0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u ** 2
                              + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3))
    pts = np.array(pts)
    acc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    u = np.arange(0, acc[-1], DU)
    P = np.stack([np.interp(u, acc, pts[:, 0]), np.interp(u, acc, pts[:, 1])], 1)
    d = np.gradient(P, axis=0)
    th = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    inside = np.nonzero((np.abs(P[:, 0]) < 7.4) & (np.abs(P[:, 1]) < 7.8))[0]
    return P, th, inside[0] * DU if len(inside) else 30.0


PATHS = [build_path(a[0]) for a in ARMS]


def leave(k, t):
    y = np.clip((t - 13.0 - ARMS[k][4] * 0.2) / 6.3, 0, 1)
    return smooth(y) ** 1.4


def reach(k, t):
    P, _, enter = PATHS[k]
    start, full = enter - 0.3, len(P) * DU - 0.2
    x = np.clip((t - 0.5 - ARMS[k][4] * 0.6) / 7.0, 0, 1)
    come = 1 - (1 - smooth(x)) ** 1.5
    return start + (full - start) * come * (1 - leave(k, t))


def arm(k, t):
    GP, GT, _ = PATHS[k]
    _, side, L, r0, _, ph = ARMS[k]
    s = np.linspace(0, L, N)
    ds = s[1]
    tip = L - s
    ui = np.clip(((reach(k, t) - L + s) / DU).astype(int), 0, len(GP) - 1)

    squeeze = 1 + 0.3 * smooth((t - 10.2) / 1.0) * (1 - smooth((t - 12.4) / 1.4))
    out = smooth(leave(k, t) * 1.6)
    fade = 1 - 0.6 * out
    if k == BIG:
        curl = 0.85 + 0.15 * np.sin(0.8 * t + ph)
        sway = (s / L) ** 1.3 * (np.sin(TAU * s / 9.0 - 0.9 * t + ph)
                                 + 0.25 * np.sin(TAU * s / 3.8 - 1.7 * t + 2 * ph))
    else:
        curl = 0.35 + np.sin(0.6 * t + ph)
        sway = (s / L) * 1.7 * (np.sin(TAU * s / 11.0 - t + ph)
                                + 0.15 * np.sin(TAU * s / 4.0 - 1.9 * t + 2 * ph))
    curl = curl * squeeze * (1 - out) + 1.25 * out
    sway = sway * fade

    nrm = np.stack([-np.sin(GT[ui]), np.cos(GT[ui])], 1)
    base = GP[ui] + nrm * sway[:, None]
    d = np.gradient(base, axis=0)
    th = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))

    cc, ca, cz = CURL[k]
    roll = side * cc * curl / (tip + ca) * smooth((cz - tip) / 2.5)
    th = th + np.cumsum(roll) * ds
    z = np.nonzero(np.abs(roll) > 1e-4)[0]
    z0 = z[0] if len(z) else N - 1
    P = base.copy()
    steps = np.stack([np.cos(th[z0:-1]), np.sin(th[z0:-1])], 1) * ds
    P[z0:] = base[z0] + np.concatenate([[[0, 0]], np.cumsum(steps, 0)])

    R = r0 * np.clip(1 - s / L, 0, 1) ** 0.75 + 0.04
    R = R * (1 + 0.06 * np.sin(TAU * s / 5 - 1.2 * t + ph))
    Q = np.concatenate([[0], np.cumsum(ds / (0.95 * R[:-1]))])   # sucker spacing
    return P, th, R, Q, side


def frame(clock, cols, rows, aspect):
    t = clock * SPEED + START
    W = 15.0
    H = W / aspect
    r, c = np.mgrid[0:rows, 0:cols]
    X = (c + 0.5) / cols * W - W / 2
    Y = H / 2 - (r + 0.5) / rows * H
    cell = np.stack([X.ravel(), Y.ravel()], 1)
    n = rows * cols

    top = np.full(n, -1e9)
    owner = np.full(n, -1)
    nx, ny, qq, vv = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)

    for k in range(len(ARMS)):
        P, th, R, Q, side = arm(k, t)
        lo, hi = P.min(0) - R.max(), P.max(0) + R.max()
        idx = np.nonzero((cell[:, 0] > lo[0]) & (cell[:, 0] < hi[0]) & (cell[:, 1] > lo[1]) & (cell[:, 1] < hi[1]))[0]
        if not len(idx):
            continue
        d = cell[idx, None, :] - P[None, :, :]
        h2 = R[None, :] ** 2 - (d ** 2).sum(-1)
        score = np.sqrt(np.maximum(h2, 0)) + np.where(h2 > 0, 0.004 * np.arange(N) + 10 * k, -1e9)
        best = score.argmax(1)
        sc = score[np.arange(len(idx)), best]
        win = sc > top[idx]
        idx, best, sc = idx[win], best[win], sc[win]
        dv = cell[idx] - P[best]
        tx, ty = np.cos(th[best]), np.sin(th[best])
        top[idx], owner[idx] = sc, k
        nx[idx], ny[idx] = dv[:, 0] / R[best], dv[:, 1] / R[best]
        qq[idx] = Q[best] + (dv[:, 0] * tx + dv[:, 1] * ty) / (0.95 * R[best])
        vv[idx] = (-dv[:, 0] * ty + dv[:, 1] * tx) * side / R[best]

    body = owner >= 0
    nz = np.sqrt(np.clip(1 - nx ** 2 - ny ** 2, 0, 1))
    light = np.array([-0.45, 0.6, 0.66]); light /= np.linalg.norm(light)
    diff = np.clip(nx * light[0] + ny * light[1] + nz * light[2], 0, 1)
    blotch = 0.5 + 0.5 * np.sin(qq * 2.1 + vv * 4.0) * np.sin(qq * 0.9 - vv * 2.6 + 1.3)
    turn = 0.25 + 0.75 * nz ** 0.7
    shade = (0.12 + 0.66 * diff) * turn * (0.8 + 0.3 * blotch)

    # two staggered rows of suckers
    sucker = np.zeros(n)
    for off, shift in ((0.52, 0.0), (0.08, 0.5)):
        dq = (qq + shift) - np.round(qq + shift)
        squash = np.sqrt(np.clip(1 - off ** 2, 0.05, 1))
        e2 = (dq * 0.95 / 0.36) ** 2 + ((vv - off) / (0.36 * squash)) ** 2
        sucker = np.maximum(sucker, np.where(e2 < 1, 1 - e2, 0))
    sucker = np.where(body & (np.abs(vv) < 0.95), sucker, 0)

    own = owner.reshape(rows, cols)
    body = body.reshape(rows, cols)
    pad = np.pad(own, 1, constant_values=-1)
    edge = np.zeros_like(body); gx = np.zeros((rows, cols)); gy = np.zeros((rows, cols))
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nb = pad[1 + dy:rows + 1 + dy, 1 + dx:cols + 1 + dx]
        e = body & (nb != own)
        edge |= e; gx += dx * e; gy += dy * e

    h = (r * 7919 + c * 104729) % 9973
    S = shade.reshape(rows, cols)
    level = np.clip((S * 3.4).astype(int), 0, 3)
    char = np.where(body, FILL[level, (h + int(t * 3) + h % 11) % 12], 0)
    lum = np.where(body, np.clip(0.3 + 0.8 * S, 0, 1), 0.0)
    tag = np.where(body, SKIN, 0)

    rim = (sucker > 0).reshape(rows, cols)
    cup = (sucker > 0.62).reshape(rows, cols)
    char = np.where(rim, AT["0"], char)
    char = np.where(cup, np.where(h % 2 == 0, AT["o"], AT["."]), char)
    lum = np.where(rim, np.clip(0.45 + 0.7 * S, 0, 1), lum)
    lum = np.where(cup, 0.35 + 0.3 * S, lum)
    tag = np.where(rim, RIM, tag)
    tag = np.where(cup, CUP, tag)

    char = np.where(edge, outline_letter(-gx, -gy), char)
    lum = np.where(edge, 0.32 + 0.25 * S, lum)
    tag = np.where(edge, SKIN, tag)

    # bubbles
    water = ~body
    cw, ch = W / cols, H / rows
    for bx, br, ph in BUBBLES:
        f = (clock / LOOP * 2 + ph) % 1
        by = -H / 2 + 1.4 + f * (H - 1.2)
        x = bx + 0.15 * np.sin(2.3 * t + ph * 9)
        c0, r0 = int((x + W / 2) / cw), int((H / 2 - by) / ch)
        if 0 <= r0 < rows and 0 <= c0 < cols and water[r0, c0]:
            char[r0, c0] = AT["o" if br > 0.15 else "."]
            lum[r0, c0], tag[r0, c0] = 0.55 + br, BUB

    cells = int(body.sum())
    return char, lum, tag, {"cells": cells}, cells


# window

TITLE = "Kraken - JIN2"
SIGN = "@jin_22ee · 2026"
COLORS = np.array(TAG_COLOR, np.float32) / 255
CW, CH, FONT_PX = 7, 11, 12
W, H = 1080, 960
COLS, ROWS = W // CW, H // CH
DIM, PINK = (110, 104, 120), (255, 122, 182)
MONO = "consolas,menlo,dejavusansmono,couriernew,monospace"


def hud(info):
    return f"tentacles 4  skin {info['cells']:05d}"


def glyphs():
    font = pygame.font.SysFont(MONO, FONT_PX)
    atlas = []
    for ch in CHARS:
        s = pygame.Surface((CW, CH))
        g = font.render(ch, True, (255, 255, 255))
        s.blit(g, ((CW - g.get_width()) // 2, (CH - g.get_height()) // 2))
        atlas.append(pygame.surfarray.array3d(s)[:, :, 0].T.astype(np.float32) / 255)
    return np.stack(atlas)


class Canvas:
    def __init__(self, atlas):
        self.atlas = (atlas * 255).astype(np.uint8)
        self.shape = pygame.Surface((COLS * CW, ROWS * CH))
        self.trail = pygame.Surface((W, H))
        self.fade = (int(TRAIL * 255),) * 3

    def reset(self):
        self.trail.fill((0, 0, 0))

    def draw(self, res):
        char, lum, tag, info, count = res
        mask = self.atlas[char.T].transpose(0, 3, 1, 2).reshape(COLS * CW, ROWS * CH)
        pygame.surfarray.blit_array(self.shape, np.repeat(mask[..., None], 3, 2))
        col = np.clip(COLORS[tag] * lum[..., None] * 255, 0, 255).astype(np.uint8)
        tint = pygame.transform.scale(pygame.surfarray.make_surface(col.transpose(1, 0, 2)), self.shape.get_size())
        self.shape.blit(tint, (0, 0), special_flags=pygame.BLEND_MULT)
        self.trail.fill(self.fade, special_flags=pygame.BLEND_MULT)
        self.trail.blit(self.shape, (0, 0), special_flags=pygame.BLEND_MAX)
        return self.trail, info, count


def blur(surf, k, radius):
    small = pygame.transform.smoothscale(surf, (W // k, H // k))
    if hasattr(pygame.transform, "gaussian_blur"):
        small = pygame.transform.gaussian_blur(small, max(1, radius // k))
    return pygame.transform.smoothscale(small, (W, H))


def glow_layer(surf, amount):
    layer = surf.copy()
    layer.fill((int(255 * amount),) * 3, special_flags=pygame.BLEND_MULT)
    return layer


def window_size():
    info = pygame.display.Info()
    k = 1.0
    if info.current_w > 0 and info.current_h > 0:
        k = min(1.0, 0.85 * info.current_h / H, 0.95 * info.current_w / W)
    return int(W * k), int(H * k)


def render(t):
    char, lum, tag, info, count = frame(t, COLS, ROWS, (COLS * CW) / (ROWS * CH))
    return char.astype(np.uint8), lum.astype(np.float32), tag.astype(np.uint8), info, count


class Frames:
    # frames are computed ahead on several CPU cores, then shown in order at FPS

    def __init__(self):
        n = max(1, min(8, (os.cpu_count() or 2) - 1))
        self.pool = multiprocessing.Pool(n) if n > 1 else None
        self.ahead = 3 * n
        self.queue = deque()
        self.restart()

    def restart(self):
        self.queue.clear()
        self.k = 0
        self.fill()

    def fill(self):
        while len(self.queue) < self.ahead:
            t = (self.k % int(LOOP * FPS)) / FPS
            job = self.pool.apply_async(render, (t,)) if self.pool else None
            self.queue.append((t, job))
            self.k += 1

    def next(self):
        # never blocks, so keys still work while a frame is being drawn
        t, job = self.queue[0]
        if job is not None and not job.ready():
            return None
        self.queue.popleft()
        self.fill()
        return t, (job.get() if job is not None else render(t))

    def close(self):
        if self.pool:
            self.pool.terminate()


def main():
    pygame.init()
    size = window_size()
    window = pygame.display.set_mode(size)
    pygame.display.set_caption(TITLE)
    screen = pygame.Surface((W, H))
    small = pygame.font.SysFont(MONO, 17)
    canvas, clock = Canvas(glyphs()), pygame.time.Clock()
    frames = Frames()
    t, paused, art = 0.0, False, None
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                frames.close()
                pygame.quit()
                return
            if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                paused = not paused
            if e.type == pygame.KEYDOWN and e.key == pygame.K_r:
                frames.restart()
                canvas.reset()
            if e.type == pygame.KEYDOWN and e.key == pygame.K_s:
                pygame.image.save(screen, str(Path(__file__).with_name(f"kraken_{int(time.time())}.png")))
        clock.tick(FPS)
        if not paused:
            nxt = frames.next()
            if nxt is not None:
                t, res = nxt
                if t == 0.0:
                    canvas.reset()
                art, info, count = canvas.draw(res)
        screen.fill((0, 0, 0))
        if art is None:
            screen.blit(small.render("loading", True, DIM), (64, H // 2))
        else:
            screen.blit(art, (0, 0))
            screen.blit(glow_layer(blur(art, 4, 5), 0.75 * GLOW), (0, 0), special_flags=pygame.BLEND_ADD)
            screen.blit(glow_layer(blur(art, 8, 22), 0.45 * GLOW), (0, 0), special_flags=pygame.BLEND_ADD)
            y = H - 70
            screen.blit(small.render(SIGN, True, (120, 112, 128)), (64, y - 26))
            screen.blit(small.render(hud(info), True, DIM), (64, y))
            screen.blit(small.render(f"letters {count:05,d}", True, DIM), (64, y + 26))
            tt = small.render(f"{'●' if int(t * 2) % 2 == 0 else ' '} t {t:05.2f}s", True, PINK)
            screen.blit(tt, (W - 64 - tt.get_width(), 30))
        window.blit(screen if size == (W, H) else pygame.transform.smoothscale(screen, size), (0, 0))
        pygame.display.flip()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
