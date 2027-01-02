"""Can one tap of the brakes cause a traffic jam?

22 cars on a 230 m ring (as in the experiment of Sugiyama et al., New J. Phys. 10, 033001, 2008), each following the
one in front by the Intelligent Driver Model. Even spacing, same speed; one driver brakes for 1.5 s.
"""
import numpy as np, cv2
from ..engine import *
from ..sound import *

NC, LEN, CAR = 22, 230., 4.5
A, B, T, S0, V0 = .3, 1.5, .6, 1.5, 12.
SPEED = 4.                                                 # times real time
TAP, DUR = 1.7, 17.0                                       # seconds of film
CX, CY, R = 540., 905., 372.
PXM = 2 * np.pi * R / LEN


def simulate():
    g = LEN / NC - CAR; vs = np.linspace(0, V0, 20001)[:-1]
    ve = vs[np.argmin(abs((S0 + vs * T) / np.sqrt(1 - (vs / V0) ** 4) - g))]
    dt = .01; n = int(DUR * SPEED / dt) + 200; sub = round(SPEED / FPS / dt * 1e6) / 1e6
    x = np.arange(NC) * LEN / NC; v = np.full(NC, ve); X, V = [x], [v]; t0 = TAP * SPEED
    for k in range(n):
        lead = np.roll(x, -1).copy(); lead[-1] += LEN
        gap = lead - x - CAR; dv = v - np.roll(v, -1)
        acc = A * (1 - (v / V0) ** 4 - ((S0 + np.maximum(0, v * T + v * dv / (2 * np.sqrt(A * B)))) / np.maximum(gap, .1)) ** 2)
        if t0 <= k * dt < t0 + 1.5: acc[TAPPER] = -2.
        vn = np.maximum(0, v + np.maximum(acc, -9) * dt); x = x + (v + vn) / 2 * dt; v = vn
        X.append(x); V.append(v)
    X, V = np.array(X), np.array(V); tt = np.arange(DUR * FPS + 2) * SPEED / FPS / dt; i = tt.astype(int); f = (tt - i)[:, None]
    return ve, X[i] * (1 - f) + X[i + 1] * f, V[i] * (1 - f) + V[i + 1] * f, X, dt


TAPPER = 16


def col(v, ve):
    k = float(np.clip(v / ve, 0, 1.15))
    return RED * (1 - k / .5) + GOLD * (k / .5) if k < .5 else GOLD * (1 - min(1, (k - .5) / .45)) + TEAL * min(1, (k - .5) / .45)


def pos(s, r=R):
    a = s / LEN * 2 * np.pi - np.pi / 2
    return CX + r * np.cos(a), CY + r * np.sin(a), a


def road():
    bg = background()
    cv2.circle(bg, (int(CX), int(CY)), int(R), (46, 36, 28), 84, cv2.LINE_AA)
    for r in (R - 42, R + 42): cv2.circle(bg, (int(CX), int(CY)), int(r), (104, 92, 78), 3, cv2.LINE_AA)
    return bg


def render(path, wav, only=None):
    ve, X, V, Xf, dt = simulate(); nf = int(DUR * FPS)
    slow = V < 1.4; stop = V.min(1)
    first = next((i for i in range(nf) if stop[i] < .15), None) / FPS
    reveal = first + 1.1
    gapmin = min(float((np.r_[x[1:], x[0] + LEN] - x).min() - CAR) for x in X)
    print(f'even speed {ve * 3.6:.1f} km/h, first full stop at {first:.1f} s of film ({(first - TAP) * SPEED:.0f} s after the tap), '
          f'reveal {reveal:.1f}, smallest gap {gapmin:.2f} m, slow cars at the end {slow[nf].sum()}', flush=True)
    L = Light(); bg = road(); out = []
    film = Film(path) if only is None else None
    if film: film.__enter__()
    sm = np.zeros((H, W, 3), np.uint8); ang = None; angs = []
    for i in range(nf):
        t = i / FPS; L.fade(.84)
        cars = np.zeros((H, W, 3), np.uint8)
        for c in range(NC):
            x0, y0, a = pos(X[i, c]); cc = col(V[i, c], ve); d = (-np.sin(a), np.cos(a))
            xp, yp, _ = pos(X[i, c] - V[i, c] * SPEED / FPS)
            b = (x0 - d[0] * CAR * PXM / 2, y0 - d[1] * CAR * PXM / 2)          # rear bumper: streak of light
            L.seg(xp - d[0] * 23, yp - d[1] * 23, b[0], b[1], 9, cc * .34)
            if V[i, c] < ve * .6: L.dot(b[0], b[1], 10, RED * .16 * (1 - V[i, c] / (ve * .6)))
            box = cv2.boxPoints(((x0, y0), (CAR * PXM - 7, 19), np.degrees(a) + 90))
            cv2.polylines(cars, [np.round(box * 16).astype(np.int32)], True, cc.tolist(), 7, cv2.LINE_AA, 4)
            cv2.fillPoly(cars, [np.round(box * 16).astype(np.int32)], cc.tolist(), cv2.LINE_AA, 4)
            f, g = np.array(d), np.array((d[1], -d[0])); m = np.array([x0, y0]) + f * 5              # windscreen
            ws = np.array([m + g * 9, m - g * 9, m - g * 7 + f * 8, m + g * 7 + f * 8])
            cv2.fillPoly(cars, [np.round(ws * 16).astype(np.int32)], (cc * .22).tolist(), cv2.LINE_AA, 4)
        # where the jam is: circular mean of the slow cars, smoothed
        if slow[i].sum() >= 2:
            z = np.exp(2j * np.pi * X[i, slow[i]] / LEN).mean(); z /= abs(z)
            ang = z if ang is None else ang * .93 + z * .07; ang /= abs(ang)
        angs.append(ang)
        if only is not None and i not in only: continue
        r = ease(t, reveal, reveal + .4); q = 1 - ease(t, reveal - .35, reveal)
        arrow = np.zeros((H, W, 3), np.uint8)
        if ang is not None and r > 0:
            th = np.angle(ang) - np.pi / 2; rr = R + 82                            # an arc outside the road, pointing backwards
            p = np.array([(CX + rr * np.cos(th + u), CY + rr * np.sin(th + u)) for u in np.linspace(.42, -.42, 40)])
            cv2.polylines(arrow, [np.round(p * 16).astype(np.int32)], False, (RED * r).tolist(), 9, cv2.LINE_AA, 4)
            e, dr = p[-1], (p[-1] - p[-4]) / np.linalg.norm(p[-1] - p[-4]); nr = np.array([-dr[1], dr[0]])
            tri = np.array([e + dr * 34, e + nr * 23, e - nr * 23])
            cv2.fillPoly(arrow, [np.round(tri * 16).astype(np.int32)], (RED * r).tolist(), cv2.LINE_AA, 4)
        tapa = ease(t, TAP - .05, TAP + .1) * (1 - ease(t, TAP + 1.5, TAP + 1.9))
        if tapa > 0:
            x0, y0, a = pos(X[i, TAPPER]); u = (t - TAP) % .5 / .5
            cv2.circle(arrow, (int(x0 * 16), int(y0 * 16)), int((38 + 30 * u) * 16), (RED * tapa * (1 - u)).tolist(), 6, cv2.LINE_AA, 4)
        fr = L.over(bg, cv2.add(cars, arrow), glow=.62)
        put(fr, 'Can one tap of the brakes', W / 2, 204, 70, a=q); put(fr, 'cause a traffic jam?', W / 2, 296, 82, '3fdcd6', a=q)
        put(fr, 'Yes.', W / 2, 176, 104, 'ffbd47', a=r)
        put(fr, 'The jam rolls backwards,', W / 2, 302, 48, weight='SemiBold', a=r)
        put(fr, 'with nothing blocking the road.', W / 2, 360, 48, weight='SemiBold', a=r)
        v = float(V[i].min()) * 3.6; hexc = '%02x%02x%02x' % tuple(int(k) for k in col(V[i].min(), ve)[::-1])
        put(fr, 'slowest car', W / 2, CY - 142, 40, weight='Medium'); put(fr, f'{v:.0f}', W / 2, CY - 96, 168, hexc, a=1)
        put(fr, 'km/h', W / 2, CY + 96, 44, weight='Medium')
        if tapa > 0:
            x0, y0, a = pos(X[i, TAPPER], R - 118); put(fr, 'tap', x0, y0 - 28, 46, 'ff5a4d', a=tapa)
        put(fr, '22 cars  ·  shown at 4× speed', W / 2, 1412, 36, weight='Medium', a=.9)
        sign(fr)
        if film: film.add(fr)
        else: out.append(fr)
    if film: film.__exit__(None, None, None)
    if only is not None: return out
    # sound: each car plays its note as it passes the top of the ring; the even beat falls apart with the traffic
    m = Mix(DUR); m.pad([0, 7, 11, 14], .045); tt = np.arange(len(Xf)) * dt / SPEED
    k = np.floor(Xf / LEN); ev = sorted((tt[j + 1], c) for c in range(NC) for j in np.flatnonzero(np.diff(k[:, c]) > 0))
    line = [0, 2, 4, 5, 7, 5, 4, 2]
    for n, (te, c) in enumerate(ev): m.add(te, wood(hz(12 + scale(line[n % 8])), .4), .36, .25 * (-1) ** n)
    b = _brake(); m.add(TAP, b, .22, .1)
    # the jam itself: a low hum that grows with the number of standing cars
    t = np.arange(m.n) / SR; env = np.interp(t, np.arange(nf) / FPS, np.convolve(slow[:nf].sum(1) / 14, np.ones(15) / 15, 'same'))
    hum = (np.sin(2 * np.pi * 73.4 * t) + .5 * np.sin(2 * np.pi * 110 * t + .6) + .25 * np.sin(2 * np.pi * 146.8 * t)) * env * .10
    m.b[:m.n] += hum[:, None].astype(np.float32)
    m.motif(reveal); m.save(wav)
    return out


def _brake():
    rng = np.random.default_rng(3); t = np.arange(int(.9 * SR)) / SR; x = rng.standard_normal(len(t)); y = np.zeros_like(x)
    f = np.fft.rfftfreq(len(t), 1 / SR); X = np.fft.rfft(x) * np.exp(-((f - 2300) / 700) ** 2); y = np.fft.irfft(X, len(t))
    return (y / np.abs(y).max() * np.minimum(1, t / .05) * np.exp(-3.4 * t)).astype(np.float32)
