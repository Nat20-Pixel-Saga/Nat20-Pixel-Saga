"""Lead or plastic: which one stops neutrons?

Thermal neutrons (25 meV) on 5 cm of lead and 5 cm of polyethylene: a 3-D random walk with isotropic scattering,
drawn from the side. Cross sections in barn: Pb scattering 11.118, absorption 0.171; C 5.551; H 50 per atom in a
solid at 25 meV (between 20.5 free and 82 bound), absorption 0.3326.
"""
import ctypes
import numpy as np, cv2
from ..engine import *
from ..engine import _blend
from ..sound import *

NA = .602214076
N, DUR, BEAM, REVEAL = 1000, 13.8, (-.5, 7.8), 10.0
SEED = 108
SPEED, CM = 900., 86.                                      # px/s, px per cm
Z0, ZT, ZB = 452., 742., 742. + 5 * 86.
COLS = [('LEAD', 50., 460.), ('PLASTIC', 570., 460.)]
MAT = {'LEAD': (11.34 / 207.2 * NA * 11.118, 11.34 / 207.2 * NA * .171),
       'PLASTIC': (.94 / 14.027 * NA * (2 * 50 + 5.551), .94 / 14.027 * NA * (2 * .3326 + .0035))}


class Side:
    def __init__(s, k, seed):
        s.name, s.x, s.w = COLS[k]; ss, sa = MAT[s.name]
        s.mfp, s.pabs = CM / (ss + sa), sa / (ss + sa)
        s.st = np.zeros(N, np.int32); s.p = np.zeros((N, 6), np.float32)
        s.born = np.sort(np.random.default_rng(seed).uniform(*BEAM, N)).astype(np.float32)
        s.n = {1: 0, 2: 0, 3: 0}; s.ev = np.zeros(4 * N, np.int32); s.evx = np.zeros(4 * N, np.float32); s.hits = []

    def step(s, L, t, dt):
        k = LIB.neutrons(ptr(L.b), W, H, N, ptr(s.st), ptr(s.p), ptr(s.born), F(t), F(dt), F(s.x), F(s.w), F(Z0), F(ZT), F(ZB),
                         F(s.mfp), F(s.pabs), F(SPEED), ptr(TEAL * .62), ptr(GOLD), ptr(VIOLET * .8), ptr(s.ev), ptr(s.evx))
        for e, x in zip(s.ev[:k], s.evx[:k]):
            s.n[int(e)] += 1
            if e == 1: s.hits.append((t + dt * (x % 1), (x - s.x) / s.w))


def slabs():
    """the two blocks: dark metal and milky plastic"""
    bg = background().astype(np.float32); rng = np.random.default_rng(4)
    for name, x, w in COLS:
        x0, x1, y0, y1 = int(x), int(x + w), int(ZT), int(ZB)
        yy = np.linspace(0, 1, y1 - y0)[:, None, None]
        if name == 'LEAD':
            tex = cv2.GaussianBlur(rng.standard_normal((y1 - y0, x1 - x0)).astype(np.float32), (0, 0), sigmaX=26, sigmaY=1)
            c = bgr('3b4352') * (1.12 - .35 * yy) + tex[..., None] / tex.std() * 3
            edge = bgr('8d98ad')
        else:
            c = bgr('43366b') * (1.1 - .3 * yy) + 0 * bg[y0:y1, x0:x1]; edge = bgr('b7a6ff')
        bg[y0:y1, x0:x1] = c
        for yl in (y0, y1 - 3): bg[yl:yl + 3, x0:x1] = edge * .8
        for xl in (x0, x1 - 3): bg[y0:y1, xl:xl + 3] = edge * .35
    return np.clip(bg, 0, 255).astype(np.uint8)


def render(path, wav, only=None, seed=None):
    settled = render(None, None, only=set(), seed=seed)[2] + .06 if only is None else REVEAL + 1       # a first run without pictures
    LIB.seed(ctypes.c_uint64(seed or SEED))
    L = Light(); bg = slabs(); S = [Side(0, 1), Side(1, 2)]; nf = int(DUR * FPS)
    # the blocks' names belong to the background, so that neutrons pass over them
    for s in S: put(bg, s.name, s.x + s.w / 2, (ZT + ZB) / 2 - 46, 68, 'f3f0e6', 'Bold', a=.92, shadow=False)
    lamp = np.zeros((H, W, 3), np.uint8)
    for s in S: cv2.line(lamp, (int(s.x) + 20, int(Z0)), (int(s.x + s.w) - 20, int(Z0)), (TEAL * .8).tolist(), 4, cv2.LINE_AA)
    for s in S: s.step(L, -.5, .5)                        # the beam is already on its way in the first frame
    L.b[:] = 0
    out = []
    film = Film(path) if only is None else None
    if film: film.__enter__()
    pulse = [0., 0.]
    for i in range(nf):
        t = i / FPS
        L.fade(.80)
        before = [s.n[1] for s in S]
        for s in S: s.step(L, t, 1 / FPS)
        for k, s in enumerate(S): pulse[k] = max(pulse[k] * .82, min(1, s.n[1] - before[k]))
        if only is not None and i not in only: continue
        on = 1 - ease(t, BEAM[1] - .1, BEAM[1] + .5)
        fr = L.over(bg, cv2.convertScaleAbs(lamp, alpha=on) if on > 0 else None)
        q, r = 1 - ease(t, REVEAL - .35, REVEAL), ease(t, REVEAL, REVEAL + .35)
        put(fr, 'Lead or plastic:', W / 2, 212, 82, a=q); put(fr, 'which one stops neutrons?', W / 2, 314, 66, '3fdcd6', a=q)
        put(fr, 'Plastic.', W / 2, 200, 104, 'ffbd47', a=r)
        put(fr, 'Its hydrogen scatters neutrons', W / 2, 326, 46, weight='SemiBold', a=r)
        put(fr, 'far better than lead does.', W / 2, 382, 46, weight='SemiBold', a=r)
        for k, s in enumerate(S):
            x = s.x + s.w / 2
            put(fr, f'{s.n[1]}', x, 1262 - 5 * pulse[k], 118 + 0 * int(pulse[k]), 'ffbd47')
            put(fr, 'of 1,000 got through' if t >= settled else 'got through', x, 1402, 36, weight='Medium')
        sign(fr)
        if film: film.add(fr)
        else: out.append(fr)
    if film: film.__exit__(None, None, None)
    last = [round(float(max(h[0] for h in s.hits)), 2) for s in S]
    print('through', [s.n[1] for s in S], 'last hit', last, flush=True)
    if only is not None: return out or (S[0].n[1], S[1].n[1], max(last))
    # sound: every neutron that gets through rings; lead is a shower of light plucks, plastic a few clear bells
    m = Mix(DUR); rng = np.random.default_rng(5)
    m.pad([0, 7, 12, 16], .05)
    for t, x in S[0].hits: m.add(t, pluck(hz(24 + scale(int(rng.integers(0, 10)))), .3, 16), .10 + .05 * rng.random(), -.75 + .5 * x)
    for t, x in S[1].hits: m.add(t, bell(hz(12 + scale(int(x * 7))), 1.3), .33, .2 + .6 * x)
    m.motif(REVEAL)
    if wav: m.save(wav)
    return out
