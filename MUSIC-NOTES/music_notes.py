# Music Notes
# JIN2 · @jin_22ee · 2026. Free for learning and personal projects. See LICENSE.txt.
# Don't repost it or sell it as your own, and don't use it to train AI models.
#
# run:   pip install -r requirements.txt
#        python music_notes.py
# keys:  Space pause · R restart · S screenshot · Esc quit

import multiprocessing
import os
import sys
import time
from collections import deque
from pathlib import Path

import numpy as np
import pygame
from PIL import Image, ImageFilter

LOOP = 20.0
FPS = 30
TRAIL = 0.2
GLOW = 0.7

NOTE_COLOR = [246, 242, 250]
STAFF_COLOR = [246, 242, 250]

KINDS = ["quarter", "eighth", "pair", "half", "sixteenth", "triple", "eighth", "quarter", "pair", "sixteenth"]
N_NOTES = 16
NOTE_SIZE = 0.75

BEAT = 1.25                     # hops per second
HOP = 2.6                       # how high they hop

SNAKE = 0.16                    # left and right
WAVE = 0.45                     # up and down
ROLL = 0.45                     # how much the road tilts

CAM_Y = 2.5                     # camera height

CW, CH, FONT_PX = 5, 8, 9
W, H = 1080, 960
COLS, ROWS = W // CW, H // CH
PW, PH, FOCAL, HORIZON = 540, 480, 330, 0.2
FAR, NEAR = 32.0, 1.4
SP = 0.42                       # gap between two staff lines
SPEED = (FAR + 1.0) / LOOP
TAU = np.pi * 2

LIGHT = np.array([-0.55, 0.75, 0.55])
LIGHT /= np.linalg.norm(LIGHT)
SHINE = LIGHT + [0, 0, 1]
SHINE /= np.linalg.norm(SHINE)

# letters, dark to bright
POOLS = ["1il!;:", "rtfjcvxz=+", "aeoun0{}[]<>", "08B$#&%Q"]
CHARS = " .,:~+*^01|/\\-_#()x" + "".join(POOLS)
AT = {c: i for i, c in enumerate(CHARS)}
FILL = np.array([[AT[p[k % len(p)]] for k in range(12)] for p in POOLS])

rng = np.random.default_rng(7)


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def centre(d, t):
    x = SNAKE * (3.75 + d) * np.sin(0.2 * d - 0.7 * t + 0.6) * smooth(d / 6)
    y = WAVE * np.sin(0.22 * d - 0.9 * t + 2.0) * smooth(d / 5)
    return np.stack([x, y, -d], -1)


def axes(d, t):
    # forward, across and up of the road at depth d
    C = centre(d, t)
    F = centre(d - 0.05, t) - centre(d + 0.05, t)
    F /= np.linalg.norm(F, axis=-1, keepdims=True)
    A = np.cross([0, 1.0, 0], F)
    A /= np.linalg.norm(A, axis=-1, keepdims=True)
    U = np.cross(F, A)
    roll = (ROLL * np.sin(0.17 * d - 1.1 * t) * smooth(d / 4))[..., None]
    A, U = A * np.cos(roll) + U * np.sin(roll), U * np.cos(roll) - A * np.sin(roll)
    return C, F, A, U


def front(t):
    # how close the staff has unrolled so far
    return FAR - (FAR - NEAR) * (1 - (1 - np.clip(0.55 + t / 3.2, 0, 1)) ** 2.4)


# note parts, measured in staff gaps. each point keeps x, y and a normal for the light
def blob(cx, cy, rx, ry, rot, hollow=False, step=0.03):
    g = np.mgrid[-1.1:1.1:step, -1.1:1.1:step].reshape(2, -1).T * max(rx, ry)
    c, s = np.cos(rot), np.sin(rot)
    u, v = (g @ [[c, -s], [s, c]]).T
    r = (u / rx) ** 2 + (v / ry) ** 2
    keep = (r < 1) & (r > 0.45) if hollow else r < 1
    u, v, r = u[keep], v[keep], r[keep]
    if hollow:
        q = (np.sqrt(r) - 0.835) / 0.165
        nu, nv, nz = u / rx * q, v / ry * q, np.sqrt(np.clip(1 - q * q, 0, 1))
    else:
        nu, nv, nz = u / rx, v / ry, np.sqrt(np.clip(1 - r, 0, 1))
    return np.c_[g[keep] + [cx, cy], nu * c - nv * s, nu * s + nv * c, nz + 0.25]


def stroke(pts, w0, w1=None, step=0.03):
    pts = np.asarray(pts, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    u = np.arange(0, d[-1], step) / d[-1]
    P = np.c_[np.interp(u, d / d[-1], pts[:, 0]), np.interp(u, d / d[-1], pts[:, 1])]
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    N = np.c_[-T[:, 1], T[:, 0]]
    w = w0 + ((w0 if w1 is None else w1) - w0) * u
    k = np.linspace(-0.5, 0.5, max(3, int(w0 / step) + 2))
    out = (P[:, None] + N[:, None] * (w[:, None, None] * k[None, :, None])).reshape(-1, 2)
    q = np.broadcast_to(2 * k, (len(P), len(k)))
    nrm = (N[:, None] * q[..., None]).reshape(-1, 2)
    return np.c_[out, nrm, np.sqrt(np.clip(1 - q * q, 0, 1)).ravel() + 0.25]


def head(x=0.0, y=0.0, hollow=False):
    return blob(x, y, 0.62, 0.43, 0.4, hollow)


def stem(x=0.0, y=0.0, h=3.3):
    return stroke([[x + 0.56, y + 0.15], [x + 0.56, y + h]], 0.13)


def flag(x, y, h=3.3):
    tx, ty = x + 0.56, y + h
    return stroke([[tx, ty], [tx + 0.35, ty - 0.6], [tx + 0.85, ty - 1.3], [tx + 0.7, ty - 2.0]], 0.38, 0.08)


def beam(x0, y0, x1, y1, n=1):
    return np.concatenate([stroke([[x0 + 0.5, y0 - 0.55 * i], [x1 + 0.62, y1 - 0.55 * i]], 0.36) for i in range(n)])


def note(kind):
    parts = {
        "quarter": [head(), stem()],
        "half": [head(hollow=True), stem()],
        "eighth": [head(), stem(), flag(0, 0)],
        "sixteenth": [head(), stem(), flag(0, 0), flag(0, -0.8)],
        "pair": [head(), stem(), head(1.7, 0.5), stem(1.7, 0.5, 2.9), beam(0, 3.3, 1.7, 3.4)],
        "triple": [head(), stem(), head(1.6, 1.0), stem(1.6, 1.0, 2.5), head(3.2, 0.5), stem(3.2, 0.5, 3.0),
                   beam(0, 3.3, 3.2, 3.5, 2)],
    }[kind]
    P = np.concatenate(parts)
    P[:, 0] -= P[:, 0].mean()
    P[:, 2:] /= np.linalg.norm(P[:, 2:], axis=1, keepdims=True)
    return P


NOTES = [dict(P=note(KINDS[i % len(KINDS)]),
              off=(i + rng.uniform(-0.25, 0.25)) / N_NOTES * (FAR + 1.0),
              lane=int(rng.choice([-2, -1, 0, 1, 2])),
              ph=rng.uniform(0, 1)) for i in range(N_NOTES)]
for n in NOTES:
    # 1 to 3 trips a loop, speeding up and slowing down but never going back
    n["m"] = int(rng.choice([1, 2, 3], p=[0.5, 0.35, 0.15]))
    n["k"] = int(rng.choice([1, 2, 3]))
    n["a"] = rng.uniform(0.3, 0.8) * 0.6 * n["m"] * SPEED * LOOP / (TAU * n["k"])
    n["q"] = rng.uniform(0, TAU)


def bounce(t, n):
    u = (BEAT * t + n["ph"]) % 1.0
    return 4 * u * (1 - u), np.exp(-(min(u, 1 - u) / 0.06) ** 2)


def ride(n, t):
    return n["m"] * SPEED * t + n["a"] * np.sin(TAU * n["k"] * t / LOOP + n["q"]) + n["off"]


def depth_of(n, t):
    return FAR - ride(n, t) % (FAR + 1.0)


def waiting(n, t):
    # notes caught in front of the staff at the start wait for their next lap
    lap = ride(n, t) // (FAR + 1.0) == ride(n, 0.0) // (FAR + 1.0)
    return lap and depth_of(n, 0.0) < front(0.0)


def staff(t):
    d = 1 / np.linspace(1 / FAR, 1 / NEAR, 5000)
    d = d[d >= front(t)]
    C, F, A, U = axes(d, t)
    fade = np.clip((d - front(t)) / 1.5, 0, 1) if front(t) > NEAR + 0.1 else 1.0
    lit = 0.25 + 0.55 * np.clip(U @ LIGHT, 0, 1) ** 2
    pts, lum = [], []
    for j in (-2, -1, 0, 1, 2):
        glint = sum(np.exp(-((d - (FAR + 4 - (7.0 * t + c) % (FAR + 8)) - 0.9 * j) / 1.3) ** 2) for c in (0, 19))
        for w in (-0.022, 0.0, 0.022):
            pts.append(C + A * (j * SP + w))
            lum.append(fade * np.clip(lit * (0.8 + 0.05 * j) + 0.75 * glint, 0, 1))
    return np.concatenate(pts), np.concatenate(lum)


def notes(t):
    pts, lum = [], []
    k = SP * NOTE_SIZE
    for n in NOTES:
        d = depth_of(n, t)
        if d < 0.2 or waiting(n, t):
            continue
        grow = smooth((FAR - d) / 3.0)
        if grow <= 0.01:
            continue
        h, squash = bounce(t, n)
        C, F, A, U = (v[0] for v in axes(np.array([d]), t))
        yaw = 0.45 * np.sin(TAU * (0.35 * t + n["ph"]))
        A, F = A * np.cos(yaw) + F * np.sin(yaw), F * np.cos(yaw) - A * np.sin(yaw)

        nx, ny, nz = n["P"][:, 2:].T
        N = A * nx[:, None] + U * ny[:, None] + F * nz[:, None]
        face = np.clip(0.38 + 0.55 * np.clip(N @ LIGHT, 0, 1) + 0.5 * np.clip(N @ SHINE, 0, 1) ** 30, 0, 1)
        S = A * nx[:, None] + U * ny[:, None]
        S /= np.linalg.norm(S, axis=1, keepdims=True) + 1e-9
        side = 0.25 + 0.4 * np.clip(S @ LIGHT, 0, 1)

        x = n["P"][:, 0] * (1 + 0.12 * squash) * grow
        y = n["P"][:, 1] * (1 - 0.2 * squash) * grow + 0.55 + HOP * h
        flat = C + A * (n["lane"] * SP) + U * 0.02 + A * (x * k)[:, None] + U * (y * k)[:, None]
        for s in np.linspace(0, 1, 6):
            pts.append(flat - F * (0.16 * s))
            lum.append(grow * (face if s == 0 else side * (1 - 0.3 * s)))
    if not pts:
        return np.zeros((0, 3)), np.zeros(0)
    return np.concatenate(pts), np.concatenate(lum)


def project(P, w, h):
    depth = -P[:, 2]
    f = FOCAL * w / PW
    keep = depth > 0.12
    px = (w / 2 + f * P[keep, 0] / depth[keep]).astype(int)
    py = (h * HORIZON - f * (P[keep, 1] - CAM_Y) / depth[keep]).astype(int)
    ok = (px >= 0) & (px < w) & (py >= 0) & (py < h)
    return px[ok], py[ok], keep.nonzero()[0][ok], depth[keep][ok]


def fog(depth):
    return np.clip(1.1 - 0.014 * depth, 0.35, 1)


def picture(t):
    P, L = notes(t)
    img = np.zeros(PH * PW)
    if len(P):
        px, py, idx, depth = project(P, PW, PH)
        order = np.argsort(-depth)
        img[(py * PW + px)[order]] = (L[idx] * fog(depth))[order]
    im = Image.fromarray((np.clip(img.reshape(PH, PW), 0, 1) * 255).astype(np.uint8))
    return im.filter(ImageFilter.MaxFilter(3))


def frame(t):
    img = np.asarray(picture(t).resize((COLS * CW, ROWS * CH), Image.LANCZOS), np.float32) / 255
    cell = img.reshape(ROWS, CH, COLS, CW).mean((1, 3))

    # staff lines go straight onto the grid, one letter thick, so the five stay apart
    P, L = staff(t)
    px, py, idx, depth = project(P, COLS * CW, ROWS * CH)
    line = np.zeros(ROWS * COLS)
    np.maximum.at(line, (py // CH) * COLS + px // CW, L[idx] * fog(depth))
    line = line.reshape(ROWS, COLS)

    y, x = np.mgrid[0:ROWS, 0:COLS]
    pick = (y * 31 + x * 7 + int(t * 3)) % 12
    pool = np.clip(((cell - 0.15) / 0.8 * 4).astype(int), 0, 3)
    char = np.where(cell > 0.15, FILL[pool, pick], 0)
    lum = np.where(cell > 0.15, np.clip(0.3 + 0.75 * cell, 0, 1), 0)
    tag = np.zeros_like(char)
    on_line = (char == 0) & (line > 0.05)
    char = np.where(on_line, FILL[np.digitize(line, [0.45, 0.8, 0.95]), pick], char)
    lum = np.where(on_line, 0.12 + 0.85 * line, lum)
    tag = np.where(on_line, 1, tag)
    edge = (char == 0) & (cell > 0.05)
    char = np.where(edge, AT[":"], char)
    lum = np.where(edge, 0.3, lum)
    return char, lum, tag, dict(t=t), int((char > 0).sum())


# window

TITLE = "Music Notes - JIN2"
SIGN = "@jin_22ee · 2026"
COLORS = np.array([NOTE_COLOR, STAFF_COLOR], np.float32) / 255
DIM, PINK = (110, 104, 120), (255, 122, 182)
MONO = "consolas,menlo,dejavusansmono,couriernew,monospace"


def hud(info):
    t = info["t"]
    return f"depth {front(t):04.1f}   beat {(BEAT * t) % 1:.2f}"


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
    char, lum, tag, info, count = frame(t)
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
        # the next frame, or None if it isn't ready yet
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
                pygame.image.save(screen, str(Path(__file__).with_name(f"music_notes_{int(time.time())}.png")))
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
