"""Same fire, 55% or 65% trees: which forest survives?

Site percolation on a square grid: every cell holds a tree with probability p, and fire passes only between trees
that touch (4 neighbours). Fires die out below p = 0.593 and cross the whole forest above it. Each tree lights its
neighbours after a random delay, so the front looks alive; which trees burn does not depend on the delays.
"""
import heapq
import numpy as np, cv2
from ..engine import *
from ..sound import *

GW, GH, CELL = 156, 72, 6
DUR, REVEAL = 15.6, 11.9
X0 = (W - GW * CELL) // 2
PRE = .55                                                  # seconds already burnt in the first frame
PAN = [(.55, 478, 120), (.65, 984, 3)]                       # trees, top of the panel, seed


def forest(p, seed):
    rng = np.random.default_rng(seed); tree = rng.random((GH, GW)) < p
    T = np.full((GH, GW), np.inf); q = []
    for y in range(GH):
        if tree[y, 0]: T[y, 0] = rng.uniform(-.15, .15); heapq.heappush(q, (T[y, 0], y, 0))
    while q:
        t, y, x = heapq.heappop(q)
        if t > T[y, x]: continue
        for a, b in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= a < GH and 0 <= b < GW and tree[a, b]:
                n = t + rng.uniform(.5, 1.5)
                if n < T[a, b]: T[a, b] = n; heapq.heappush(q, (n, a, b))
    return tree, T, rng.random((GH, GW))


def render(path, wav, only=None):
    F_ = [forest(p, s) for p, _, s in PAN]
    end = max(np.where(np.isfinite(T), T, 0).max() for _, T, _ in F_); step = (REVEAL + PRE - .9) / end      # seconds of film per step
    F_ = [(tr, T * step - PRE, n) for tr, T, n in F_]
    share = [np.isfinite(T).sum() / tr.sum() for tr, T, _ in F_]; reach = [(np.flatnonzero(np.isfinite(T).any(0)).max() + 1) / GW for _, T, _ in F_]
    print('burnt', np.round(share, 3), 'reached', np.round(reach, 2), 'trees', [round(float(tr.mean()), 3) for tr, _, _ in F_], 'last flames',
          [round(float(T[np.isfinite(T)].max()), 1) for _, T, _ in F_], 'steps/s', round(1 / step, 1), flush=True)
    L = Light(); bg = background(); out = []; nf = int(DUR * FPS); rng = np.random.default_rng(1)
    grid = np.zeros((CELL, CELL), np.uint8); grid[:CELL - 1, :CELL - 1] = 255; mask = np.tile(grid, (GH, GW))[..., None]
    for _, y, _ in PAN:
        cv2.rectangle(bg, (X0 - 9, y - 9), (X0 + GW * CELL + 7, y + GH * CELL + 7), (52, 40, 30), 2, cv2.LINE_AA)
    sparks = []; burn = np.zeros((2, nf)); film = Film(path) if only is None else None
    if film: film.__enter__()
    for i in range(nf):
        t = i / FPS; L.fade(.86); base = bg.copy(); hot = np.zeros((H, W, 3), np.uint8); gone = []
        for k, ((tr, T, n), (p, y, _)) in enumerate(zip(F_, PAN)):
            age = t - T; life = .34 + .3 * n; on = tr & (age >= 0) & (age < life); ash = tr & (age >= life)
            gone.append((on | ash).sum() / tr.sum()); burn[k, i] = on.sum()
            green = (bgr('1f8f7a') * (.62 + .5 * n[..., None]))
            c = np.where(tr[..., None], green, 0)
            cool = np.clip((age - life) / 1.1, 0, 1)[..., None]
            c = np.where(ash[..., None], bgr('c2431f') * (1 - cool) * .8 + bgr('2b2326') * cool, c)
            fl = np.where(on, np.clip(1 - age / life, 0, 1), 0)[..., None]
            f = (bgr('fff0c0') * fl + bgr('ff7a22') * (1 - fl)) * on[..., None] * (.8 + .2 * rng.random((GH, GW, 1)))
            up = lambda a: cv2.resize(np.clip(a, 0, 255).astype(np.uint8), (GW * CELL, GH * CELL), interpolation=cv2.INTER_NEAREST)
            r = (slice(y, y + GH * CELL), slice(X0, X0 + GW * CELL))
            base[r] = np.where((mask > 0) & (cv2.resize(tr.astype(np.uint8), (GW * CELL, GH * CELL), interpolation=cv2.INTER_NEAREST)[..., None] > 0), up(c * ~on[..., None]), base[r])
            hot[r] = up(f) & mask
            ys, xs = np.nonzero(on & (age < 1 / FPS + .001))                     # sparks rise from fresh flames
            for a, b in zip(ys, xs):
                if rng.random() < .22: sparks.append([X0 + b * CELL + 3, y + a * CELL + 3, rng.normal(14, 30), rng.uniform(-150, -60), rng.uniform(.5, 1.1), 0.])
        for s in sparks:
            x, yy = s[0], s[1]; s[2] += rng.normal(0, 14); s[0] += s[2] / FPS; s[1] += s[3] / FPS; s[5] += 1 / FPS; q = max(0, 1 - s[5] / s[4])
            L.seg(x, yy, s[0], s[1], 2.2, bgr('ffa040') * .75 * q)
        sparks = [s for s in sparks if s[5] < s[4]]
        if only is not None and i not in only: continue
        fr = L.over(base, hot, glow=.9); q, r = 1 - ease(t, REVEAL - .35, REVEAL), ease(t, REVEAL, REVEAL + .4)
        put(fr, 'Same fire.', W / 2, 166, 70, a=q); put(fr, 'Which forest survives?', W / 2, 252, 78, 'ffbd47', a=q)
        put(fr, 'The tipping point: 59% trees.', W / 2, 166, 70, 'ffbd47', a=r)
        put(fr, 'Below it, fires die out.', W / 2, 262, 46, weight='SemiBold', a=r); put(fr, 'Above it, they cross the forest.', W / 2, 318, 46, weight='SemiBold', a=r)
        for g, (p, y, _) in zip(gone, PAN):
            put(fr, f'{p * 100:.0f}% trees', X0, y - 66, 46, '5fd8b8', anchor='l', shadow=False)
            put(fr, f'{g * 100:.0f}% burnt', 900, y - 66, 46, 'ff8a3c', anchor='r', shadow=False)
        sign(fr)
        if film: film.add(fr)
        else: out.append(fr)
    if film: film.__exit__(None, None, None)
    if only is not None: return out
    # sound: every tree that catches fire crackles, over the roar of everything burning
    m = Mix(DUR); m.pad([-5, 2, 7, 10], .04, r=3)
    for k, (tr, T, n) in enumerate(F_):
        tt = np.sort(T[np.isfinite(T)]); keep = tt if len(tt) <= 2600 else rng.choice(tt, 2600, replace=False)
        for a in keep: m.add(a, crack(rng, .03, rng.uniform(1500, 5200)), rng.uniform(.03, .16) * (1.5 if k == 0 else 1), rng.uniform(-.8, .8))
    t = np.arange(m.n) / SR; x = rng.standard_normal(m.n); X = np.fft.rfft(x); fq = np.fft.rfftfreq(m.n, 1 / SR)
    roar = np.fft.irfft(X * np.exp(-((fq - 180) / 260) ** 2), m.n); roar /= np.abs(roar).max()
    env = np.interp(t, np.arange(nf) / FPS, np.convolve(np.sqrt(burn.sum(0)), np.ones(9) / 9, 'same')); m.b[:m.n] += (roar * env / env.max() * .5)[:, None].astype(np.float32)
    m.motif(REVEAL, .5); m.save(wav)
    return out
