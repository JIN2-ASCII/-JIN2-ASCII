# Candlelight
# JIN2 · @jin_22ee · 2026. Free for learning and personal projects. See LICENSE.txt.
# Don't repost it or sell it as your own, and don't use it to train AI models.
#
# run:   pip install -r requirements.txt
#        python candlelight.py
# keys:  Space pause · R restart · S screenshot · Esc quit

import multiprocessing
import os
import sys
import time
from collections import deque
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pygame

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


def rays(g, cy, cx, reach, glint_tag, strength=1.0, diag=0.7):
    """four-point star with short diagonals"""
    char, lum, tag, rows, cols = g.char, g.lum, g.tag, g.rows, g.cols
    for dist in range(1, reach + 1):
        fade = (1 - dist / (reach + 1)) * strength
        for (dy, dx, ch) in ((0, 1, "-"), (0, -1, "-"), (1, 0, "|"), (-1, 0, "|")):
            yy, xx = cy + dy * dist, cx + dx * dist * 2
            if 0 <= yy < rows and 0 <= xx < cols and lum[yy, xx] < fade:
                char[yy, xx], lum[yy, xx], tag[yy, xx] = AT[ch], fade, glint_tag
        if dist <= reach // 2:
            for (dy, dx, ch) in ((1, 1, "\\"), (-1, -1, "\\"), (1, -1, "/"), (-1, 1, "/")):
                yy, xx = cy + dy * dist, cx + dx * dist
                if 0 <= yy < rows and 0 <= xx < cols and lum[yy, xx] < fade * diag:
                    char[yy, xx], lum[yy, xx], tag[yy, xx] = AT[ch], fade * diag, glint_tag
    char[cy, cx], lum[cy, cx] = AT["*"], 1.0



DURATION, SPEED = 17.5, 1.4
LOOP = DURATION / SPEED
FPS = 30
GLOW, TRAIL = 0.8, 0.3
W_ART, FLOOR_Y, SC = 1080, 905, 96
YAW, PITCH, SWAY = 0.2, -0.1, 0.42
LIT = (2.0, 4.4, 6.6)
PUFF = 10.0
BLOW = (12.9, 12.6, 13.2)
OUT = tuple(b + 0.25 for b in BLOW)
PEW, WAX = 0, 1
TAG_COLOR = [[204, 164, 88], [255, 238, 200], [255, 236, 150], [255, 150, 40], [255, 96, 30],
             [255, 200, 128], [160, 160, 172], [120, 160, 255], [214, 36, 48], [226, 234, 255], [200, 232, 255]]
PEWT, WAXT, CORE, OUTER, EMBER, WARM, SMOKE, BLUE, BEADT, SNOWT, ICET = range(11)
BEAD, GLS = 2, 3

CANDLES = ((0.0, 0.0, 4.85, 7.2, 0.46, 0.05), (2.7, 0.0, 3.65, 5.5, 0.42, -0.06), (-2.5, 0.0, 3.2, 4.8, 0.42, 0.07))
DRIPS = (
    ((-0.95, 1.25, 1.0, 8.0), (-0.25, 0.7, 2.5, 7.0), (0.5, 1.7, 0.5, 9.0), (1.25, 0.8, 3.0, 8.0), (-1.55, 0.55, 4.0, 7.0)),
    ((-0.8, 0.9, 1.5, 8.0), (0.0, 1.3, 0.8, 9.0), (0.75, 0.6, 3.0, 7.0), (1.4, 0.9, 2.0, 8.0)),
    ((-1.2, 0.7, 2.0, 7.0), (-0.4, 1.1, 1.0, 9.0), (0.4, 0.55, 3.5, 7.0), (1.0, 1.0, 0.5, 8.0)),
)


def rx(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def sph(x, y, z, c, r):
    return np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2) - r


def ell(x, y, z, c, r):
    X, Y, Z = (x - c[0]) / r[0], (y - c[1]) / r[1], (z - c[2]) / r[2]
    k0 = np.sqrt(X * X + Y * Y + Z * Z)
    k1 = np.sqrt((X / r[0]) ** 2 + (Y / r[1]) ** 2 + (Z / r[2]) ** 2)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def cap(x, y, z, a, b, r):
    px, py, pz = x - a[0], y - a[1], z - a[2]
    bx, by, bz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    h = np.clip((px * bx + py * by + pz * bz) / (bx * bx + by * by + bz * bz), 0, 1)
    return np.sqrt((px - bx * h) ** 2 + (py - by * h) ** 2 + (pz - bz * h) ** 2) - r


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def bezier(p, n):
    p = np.asarray(p, float)
    u = np.linspace(0, 1, n)[:, None]
    return (1 - u) ** 3 * p[0] + 3 * (1 - u) ** 2 * u * p[1] + 3 * (1 - u) * u * u * p[2] + u ** 3 * p[3]


def tube(x, y, z, pts, r0, r1):
    d = np.full(x.shape, 1e3)
    for i in range(len(pts) - 1):
        r = r0 + (r1 - r0) * i / (len(pts) - 2)
        d = smin(d, cap(x, y, z, (pts[i][0], pts[i][1], 0.0), (pts[i + 1][0], pts[i + 1][1], 0.0), r), 0.05)
    return d


ARM_R = bezier([(0.1, 1.5), (1.6, 1.6), (2.6, 2.4), (2.7, 3.4)], 9)
ARM_L = bezier([(-0.1, 1.7), (-1.6, 1.5), (-2.5, 2.1), (-2.5, 3.0)], 9)
CURL_R = bezier([(1.6, 1.7), (2.3, 0.9), (3.3, 0.9), (3.5, 1.6)], 8)
SCRL_R = bezier([(0.9, 1.5), (1.5, 2.4), (0.9, 3.0), (0.55, 2.5)], 8)
SCRL_L = bezier([(-0.9, 1.6), (-1.5, 2.3), (-1.0, 2.9), (-0.6, 2.4)], 8)
CURL_L = bezier([(-1.4, 1.5), (-2.0, 0.9), (-3.0, 0.85), (-3.2, 1.45)], 8)
STEM = bezier([(0.0, 0.6), (0.2, 1.8), (-0.15, 3.0), (0.0, 4.65)], 12)


def drip_state(i, t):
    cx, cz, yb, yt, R, _ = CANDLES[i]
    top = yt - 0.14 * smooth((t - LIT[i]) / 14.0)
    out = []
    for phi, ln, delay, dur in DRIPS[i]:
        prog = smooth((t - LIT[i] - delay) / dur)
        length = ln * (0.3 + 0.7 * prog)
        out.append((phi, length, top - length, prog))
    return top, out


def stand(x, y, z):
    d = ell(x, y, z, (0, 0.25, 0), (2.9, 0.3, 2.1))
    d = smin(d, ell(x, y, z, (0, 0.62, 0), (2.1, 0.22, 1.5)), 0.2)
    d = smin(d, tube(x, y, z, STEM, 0.36, 0.2), 0.15)
    for by, bw, bh in ((1.9, 0.46, 0.5), (3.15, 0.38, 0.42)):
        d = smin(d, ell(x, y, z, (0.0, by, 0), (bw, bh, bw)), 0.1)
    for ry_, rr_ in ((1.5, 0.5), (2.1, 0.42), (3.2, 0.45), (4.1, 0.4)):
        d = smin(d, ell(x, y, z, (0.0, ry_, 0), (rr_, 0.07, rr_)), 0.05)
    for bx in (-2.4, -1.6, -0.8, 0.8, 1.6, 2.4):
        d = smin(d, sph(x, y, z, (bx, 0.55 + 0.05 * abs(bx), 1.55 - 0.12 * abs(bx)), 0.11), 0.03)
    for cy, r in ((1.1, 0.42), (2.45, 0.5), (3.85, 0.4)):
        d = smin(d, sph(x, y, z, (0.05 * np.sin(cy), cy, 0), r), 0.12)
    for fx, fz in ((-2.3, 0.9), (2.3, 0.9), (0.0, -1.8)):
        d = smin(d, sph(x, y, z, (fx, 0.0, fz), 0.3), 0.1)
    d = d + 0.05 * np.cos(14 * np.arctan2(z, x)) * (np.hypot(x, z) > 2.2) * (y < 0.6)
    for pts, r0, r1 in ((ARM_R, 0.2, 0.14), (ARM_L, 0.2, 0.14), (CURL_R, 0.13, 0.08), (CURL_L, 0.13, 0.08),
                        (SCRL_R, 0.11, 0.07), (SCRL_L, 0.11, 0.07)):
        d = smin(d, tube(x, y, z, pts, r0, r1), 0.1)
    for lx, ly, a in ((0.5, 2.0, 0.6), (-0.5, 2.9, -0.6), (0.45, 3.3, 0.5), (-0.4, 1.4, -0.5)):
        c, s = np.cos(a), np.sin(a)
        X, Y = (x - lx) * c + (y - ly) * s, -(x - lx) * s + (y - ly) * c
        d = smin(d, ell(X, Y, z, (0, 0, 0.05), (0.42, 0.14, 0.1)), 0.08)
    for cx, cz, yb, yt, R, _ in CANDLES:
        d = smin(d, ell(x, y, z, (cx, yb - 0.3, cz), (R * 1.5, 0.22, R * 1.5)), 0.1)
        d = smin(d, ell(x, y, z, (cx, yb - 0.1, cz), (R * 2.1, 0.06, R * 2.1)), 0.04)
    return d


def pearls(x, y, z):
    d = np.full(x.shape, 1e3)
    for k in range(26):
        u = k / 25
        ang = 5.2 * u * np.pi
        c = (0.5 * np.sin(ang), 1.1 + 3.2 * u, 0.5 * np.cos(ang))
        d = np.minimum(d, sph(x, y, z, c, 0.095))
    for k in range(16):
        u = k / 15
        c = (-0.3 - 2.0 * u, 0.82 - 0.2 * u * u, 0.85 + 0.55 * u)
        d = np.minimum(d, sph(x, y, z, c, 0.095))
    for k in range(10):
        u = k / 9
        c = (1.0 + 1.5 * np.sin(u * 2.4), 0.73, 1.0 + 0.5 * np.cos(u * 4.0))
        d = np.minimum(d, sph(x, y, z, c, 0.095))
    return d


def pend(x, y, z):
    d = np.full(x.shape, 1e3)
    for pts, ids in ((ARM_R, (2, 4, 6)), (ARM_L, (2, 4, 6)), (CURL_R, (3, 5)), (CURL_L, (3, 5))):
        for k in ids:
            ax, ay = pts[k]
            ln = 0.28 + 0.05 * (k % 3)
            d = np.minimum(d, cap(x, y, z, (ax, ay - 0.1, 0.0), (ax, ay - ln, 0.0), 0.022))
            d = np.minimum(d, ell(x, y, z, (ax, ay - ln - 0.14, 0.0), (0.085, 0.16, 0.085)))
    return d


def wax_field(x, y, z, t, puddle):
    d = np.full(x.shape, 1e3)
    for i, (cx, cz, yb, yt, R, tilt) in enumerate(CANDLES):
        top, drips = drip_state(i, t)
        dx, dz = x - cx, z - cz
        rho = np.sqrt(dx * dx + dz * dz)
        surf = top - 0.15 * (1 - np.clip(rho / R, 0, 1) ** 2) + tilt * dx
        c = 0.8 * np.maximum(np.maximum(rho - R, y - surf), yb - y)
        for phi, length, head, prog in drips:
            px, pz = cx + 0.96 * R * np.sin(phi), cz + 0.96 * R * np.cos(phi)
            c = smin(c, cap(x, y, z, (px, top - 0.05, pz), (px, head + 0.06, pz), 0.15), 0.09)
            c = smin(c, sph(x, y, z, (px, head, pz), 0.22), 0.09)
            if prog > 0.55:
                tau = (t * 0.33 + phi * 0.9) % 1.0
                fy = head - 0.2 - 2.4 * tau * tau
                if fy > yb - 0.05:
                    c = np.minimum(c, ell(x, y, z, (px, fy, pz), (0.055, 0.09, 0.055)))
        d = np.minimum(d, c)
    for (px, pz, base, r) in puddle:
        d = np.minimum(d, ell(x, y, z, (px, base, pz), (r, 0.05, r * 0.7)))
    return d


def bump(t, c, w):
    return smooth((t - c + w) / w) * (1 - smooth((t - c) / w))


def wind(t):
    return 0.6 * bump(t, PUFF, 0.8) + smooth((t - 12.1) / 0.6) * (1 - smooth((t - 13.6) / 1.0))


def lean(i, t):
    base = 0.22 * np.sin(1.7 * t + i * 2.1) + 0.12 * np.sin(3.3 * t + i * 4.0)
    g1 = bump(t, PUFF, 0.8)
    g2 = smooth((t - BLOW[i] + 0.5) / 0.5)
    return base - 0.5 * g1 - 0.9 * g2, g1 + g2


def power(i, t):
    x = t - LIT[i]
    if x < 0:
        return 0.0
    g1 = bump(t, PUFF, 0.8)
    g2 = smooth((t - BLOW[i] + 0.5) / 0.5)
    flick = 1 + 0.08 * np.sin(11 * t + i) + 0.05 * np.sin(19 * t + 2 * i)
    out = smooth((t - OUT[i]) / 0.35)
    flutter = 1 + 0.4 * np.sin(38 * t) * g2 * (1 - out)
    return smooth(x / 0.5) * (1 + 0.9 * np.exp(-x / 0.35)) * flick * (1 - 0.45 * g1) * (1 - 0.5 * g2) * flutter * (1 - out)


def hsh(a, b, k=0):
    return ((int(a) * 73856093 ^ int(b) * 19349663 ^ int(k) * 83492791) % 1000) / 1000.0


def put(g, r, c, ch, lum, tag):
    if 0 <= r < g.rows and 0 <= c < g.cols and g.lum[r, c] < lum:
        g.char[r, c], g.lum[r, c], g.tag[r, c] = AT[ch], lum, tag


def frame(t, cols, rows, aspect):
    return scene(t * SPEED, cols, rows)


def scene(t, cols, rows):
    cw, ch = W_ART / cols, 954 / rows
    g = SimpleNamespace(rows=rows, cols=cols, char=np.zeros((rows, cols), int),
                        lum=np.zeros((rows, cols), np.float32), tag=np.zeros((rows, cols), int))
    A = ry(YAW + SWAY * np.sin(2 * np.pi * t / DURATION)) @ rx(PITCH)
    u = ((np.arange(cols) + 0.5) * cw - W_ART / 2) / SC
    v = (FLOOR_Y - (np.arange(rows) + 0.5) * ch) / SC
    U, V = np.meshgrid(u, v)
    box = (np.abs(U) < 4.3) & (V > -0.4) & (V < 9.2)
    ro = np.stack([U.ravel(), V.ravel(), np.full(U.size, 9.0)], 1) @ A.T
    rd = A @ np.array([0, 0, -1.0])
    puddle = [(-1.5, 0.95, 0.6, 0.32 + 0.1 * smooth((t - 9) / 9)), (1.9, 0.8, 0.58, 0.26),
              (-0.3, 1.25, 0.6, 0.2 + 0.12 * smooth((t - 7) / 10))]

    def field(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        ds = stand(x, y, z)
        dw = wax_field(x, y, z, t, puddle)
        dr = pearls(x, y, z)
        dg = pend(x, y, z)
        dm = np.minimum(ds, dw)
        dd = np.minimum(dm, dr)
        return np.minimum(dd, dg), np.where(dg < dd, GLS, np.where(dr < dm, BEAD, np.where(dw < ds, WAX, PEW)))

    s = np.zeros(len(ro))
    hit = np.zeros(len(ro), bool)
    live = box.ravel().copy()
    for _ in range(70):
        idx = np.nonzero(live)[0]
        if not len(idx):
            break
        dd, _ = field(ro[idx] + rd * s[idx, None])
        s[idx] += dd * 0.85
        hit[idx[dd < 0.01]] = True
        live[idx[(dd < 0.01) | (s[idx] > 18)]] = False

    hit_idx = np.nonzero(hit)[0]
    P = ro[hit_idx] + rd * s[hit_idx, None]
    _, mat = field(P)
    e = 0.012
    k = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], float)
    n = sum(kk * field(P + e * kk)[0][:, None] for kk in k)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    ao = np.clip(field(P + n * 0.2)[0] / 0.2, 0, 1)

    flames = []
    for i, (cx, cz, yb, yt, R, _) in enumerate(CANDLES):
        top, _ = drip_state(i, t)
        ln, gg = lean(i, t)
        flames.append((np.array([cx + 0.55 * ln, top + 0.62 * (1 - 0.3 * gg), cz]), power(i, t)))

    L = np.full(len(P), 0.0)
    for fi, (pos, pw) in enumerate(flames):
        if pw <= 0:
            continue
        spread = smooth((t - LIT[fi]) / 4.0)
        dv = pos - P
        dist = np.linalg.norm(dv, axis=1) + 1e-6
        l = dv / dist[:, None]
        att = (1.0 + 0.6 * spread) / (1.0 + (dist / (1.7 + 3.4 * spread)) ** 2) ** 2
        diff = 0.22 + 0.78 * np.clip((n * l).sum(1), 0, 1)
        half = l + np.array([0, 0, 1.0]) @ A.T
        half /= np.linalg.norm(half, axis=1, keepdims=True)
        spec = np.clip((n * half).sum(1), 0, 1) ** 18
        wax = (mat == WAX) * 0.55 * np.exp(-(dist / 0.95) ** 2)
        L += pw * (att * diff * (0.5 + 0.5 * ao) + 0.5 * att * spec + wax)

    def grid(a, fill):
        out = np.full(rows * cols, fill, float)
        out[hit_idx] = a
        return out.reshape(rows, cols)

    ncam = n @ A
    M, LL, D = grid(mat, -1), grid(L, 0.0), grid(s[hit_idx], 99.0)
    NX, NY = grid(ncam[:, 0], 0.0), grid(ncam[:, 1], 0.0)
    solid = M >= 0
    pm, pd = np.pad(M, 1, constant_values=-1), np.pad(D, 1, constant_values=99.0)
    edge = np.zeros_like(solid)
    for sl in ((slice(None, -2), slice(1, -1)), (slice(2, None), slice(1, -1)),
               (slice(1, -1), slice(None, -2)), (slice(1, -1), slice(2, None))):
        edge |= (pm[sl] < 0) | (pd[sl] - D > 1.2)
    edge &= solid

    rr, cc = np.indices((rows, cols))
    RAW = LL.copy()
    LL = LL * 1.5 + (M == GLS) * np.minimum(1.0, RAW * 3) * (0.1 + 0.7 * np.clip(np.sin(5 * t + cc * 0.9 + rr * 1.3), 0, 1))
    tone = np.where(LL > 0.8, 3, np.where(LL > 0.5, 2, np.where(LL > 0.3, 1, 0)))
    kk = (rr * 5 + cc * 3 + int(t * 1.5)) % 12
    dither = ((rr * 7 + cc * 13) % 10) * 0.012
    show = solid & ~edge & (LL > 0.05 + dither)
    edge &= LL > 0.04 + dither
    g.char[show] = FILL[tone, kk][show]
    g.lum[show] = (np.array([0.5, 0.7, 0.95, 1.15])[tone] * np.clip(0.6 + 0.5 * LL, 0, 1.3))[show]
    warm = RAW > 0.12
    g.tag[show] = np.where(M == GLS, ICET, np.where(M == BEAD, BEADT, np.where(M == WAX, WAXT, np.where(warm, WARM, PEWT))))[show]
    g.char[edge] = outline_letter(NX, -NY)[edge]
    g.lum[edge] = np.clip(0.3 + 0.9 * LL, 0.3, 1.3)[edge]
    g.tag[edge] = np.where(M == GLS, ICET, np.where(M == BEAD, BEADT, np.where(M == WAX, WAXT, np.where(warm, WARM, PEWT))))[edge]

    def screen(w):
        q = A.T @ w
        return int((FLOOR_Y - q[1] * SC) // ch), int((q[0] * SC + W_ART / 2) // cw)

    for i, (cx, cz, yb, yt, R, _) in enumerate(CANDLES):
        top, _ = drip_state(i, t)
        wr, wc = screen(np.array([cx, top + 0.04, cz]))
        pw = flames[i][1]
        if pw <= 0:
            age = t - OUT[i]
            if age < 0:
                put(g, wr, wc, "*", 0.9 + 0.3 * np.sin(5 * t + i * 2), EMBER)
                put(g, wr, wc + 1, "+", 0.6, EMBER)
                put(g, wr, wc - 1, "+", 0.6, EMBER)
                if i == 0:
                    for j in range(9):
                        put(g, wr - 1 - j, wc + int(2.5 * np.sin(2.2 * t + j * 0.6) * (j / 9)), ".:"[j % 2], 0.4 * (1 - j / 9), SMOKE)
            elif age < 3.0:
                glow = np.clip(1 - age / 1.5, 0, 1)
                put(g, wr, wc, "*", 0.9 * glow, EMBER)
                fade = np.clip(1 - (age - 1.5) / 1.3, 0, 1)
                for j in range(min(12, int(age * 7))):
                    put(g, wr - 1 - j, wc + int(3.0 * np.sin(2.2 * t + j * 0.6) * (j / 12)), ".:"[j % 2], 0.5 * (1 - j / 12) * fade, SMOKE)
            continue
        ln, gg = lean(i, t)
        H = 15 * (1 + 0.1 * np.sin(13 * t + i) + 0.06 * np.sin(23 * t + 3 * i)) * (1 - 0.3 * gg) * min(1.0, pw)
        for row_off in range(int(H) + 1):
            sy = row_off / max(H, 1)
            wd = 4.4 * np.sin(np.pi * np.clip(sy, 0, 1) ** 0.65) * (1 + 0.1 * np.sin(17 * t + row_off))
            off = (ln * SC / cw * 0.9) * sy ** 1.7 + 1.3 * np.sin(9 * t + i + row_off * 0.5) * sy ** 2
            for dc in range(-int(wd) - 1, int(wd) + 2):
                if abs(dc) > wd:
                    continue
                rr0, cc0 = wr - 1 - row_off, int(wc + dc + off)
                core = abs(dc) < 0.45 * wd and sy < 0.8
                if sy < 0.14:
                    put(g, rr0, cc0, "0", 0.9, BLUE)
                elif core:
                    put(g, rr0, cc0, "08B$#&%Q"[(row_off + dc + int(t * 8)) % 8], 1.5, CORE)
                else:
                    put(g, rr0, cc0, "+*xn^"[(row_off * 3 + dc + int(t * 6)) % 5], 1.05 - 0.4 * sy, OUTER)
        x0 = t - LIT[i]
        if 0 <= x0 < 0.7:
            rays(g, wr - 4, wc, int(3 + 9 * np.sin(np.pi * x0 / 0.7)), CORE, strength=1.8 * (1 - x0 / 0.7))

    for pos, pw in flames:
        if pw <= 0:
            continue
        hr, hc = screen(pos)
        hr -= 1
        rad = 15 + 4 * min(pw, 1.6)
        r0, r1 = max(hr - int(rad * 0.7), 0), min(hr + int(rad * 0.7), rows - 1)
        for rr_ in range(r0, r1 + 1):
            for cc_ in range(max(hc - int(rad * 1.5), 0), min(hc + int(rad * 1.5), cols - 1)):
                q = ((rr_ - hr) / (rad * 0.7)) ** 2 + ((cc_ - hc) / (rad * 1.5)) ** 2
                if q >= 1 or g.char[rr_, cc_] != 0:
                    continue
                w = (1 - q) ** 1.6 * min(pw, 1.4)
                if w > 0.07 and (rr_ * 3 + cc_ * 5 + int(t * 3)) % 4 < 1 + int(w * 3):
                    put(g, rr_, cc_, ".,:"[(rr_ + cc_) % 3] if w < 0.3 else "+*"[(rr_ + cc_) % 2], 0.12 + 0.7 * w, WARM)
    for j in range(12):
        a = (t - OUT[j % 3]) / 1.6
        if 0 <= a < 1:
            wr, wc = screen(flames[j % 3][0])
            put(g, int(wr - 4 - 14 * a * (0.4 + hsh(j, 1))), int(wc + (hsh(j, 2) - 0.5) * 18 * a), "*+."[j % 3],
                1.1 * (1 - a), EMBER if j % 2 else CORE)

    for i, (pos, pw) in enumerate(flames):
        if pw <= 0:
            continue
        wr, wc = screen(pos)
        for j in range(4):
            a = ((t - LIT[i]) * 0.22 + j * 0.25 + hsh(i, j, 5) * 0.2) % 1.0
            put(g, int(wr - 3 - 30 * a), int(wc + 9 * np.sin(5 * a + j * 1.7 + i) + 2 * (j - 1.5)), "*."[j % 2], 1.0 - a, EMBER)
    for j in range(46):
        sx = hsh(j, 1) * cols
        sy = (t * (2.2 + 2.4 * hsh(j, 2)) + hsh(j, 3) * rows) % (rows + 2) - 1
        r_, c_ = int(sy), int(sx + 2.5 * np.sin(t * 0.9 + j) - 14 * wind(t) * hsh(j, 5))
        if 0 <= r_ < rows and 0 <= c_ < cols and g.char[r_, c_] == 0:
            put(g, r_, c_, "*."[j % 3 == 0], 0.5 + 0.3 * hsh(j, 4), SNOWT)
    return g.char, g.lum, g.tag, sum(p for _, p in flames), int((g.char > 0).sum())


# window

TITLE = "Candlelight - JIN2"
SIGN = "@jin_22ee · 2026"
COLORS = np.array(TAG_COLOR, np.float32) / 255
CW, CH, FONT_PX = 6, 10, 11
W, H = 1080, 960
COLS, ROWS = W // CW, H // CH
DIM, PINK = (110, 104, 120), (255, 122, 182)
MONO = "consolas,menlo,dejavusansmono,couriernew,monospace"


def hud(info):
    return f"light {info:4.2f}"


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
                pygame.image.save(screen, str(Path(__file__).with_name(f"candlelight_{int(time.time())}.png")))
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
