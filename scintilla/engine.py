"""Scintilla: small engine for silent simulation Shorts (1080x1920, 30 fps).

A frame is: background + light buffer (additive, 16 bit, fades into trails) + its glow (blurred at quarter
size) + text. `Film` pipes frames to ffmpeg; the sound (sound.py) is made from the events of the simulation.
"""
import ctypes, hashlib, os, subprocess, tempfile
from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
HERE = Path(__file__).resolve().parent
# colours as BGR 0..255
def bgr(h): return np.array([int(h[i:i + 2], 16) for i in (4, 2, 0)], np.float32)
TEAL, GOLD, CREAM, RED, VIOLET = bgr('3fdcd6'), bgr('ffbd47'), bgr('ece8dd'), bgr('ff5a4d'), bgr('a58bff')
FONTS = '/usr/share/fonts/opentype/inter/InterDisplay-%s.otf'
cv2.setNumThreads(2)


def _lib():
    src = (HERE / 'light.c').read_bytes()
    so = Path(tempfile.gettempdir()) / f'scintilla-{hashlib.sha1(src).hexdigest()[:12]}.so'
    if not so.exists():
        tmp = so.with_suffix(f'.{os.getpid()}')
        subprocess.run(['gcc', '-O3', '-march=x86-64-v3', '-ffp-contract=off', '-fno-math-errno', '-shared', '-fPIC', '-o', str(tmp),
                        str(HERE / 'light.c'), '-lm'], check=True)
        tmp.rename(so)
    return ctypes.CDLL(str(so))


LIB = _lib()
F, I = ctypes.c_float, ctypes.c_int
def ptr(a): return a.ctypes.data_as(ctypes.c_void_p)


class Light:
    def __init__(s):
        s.b = np.zeros((H, W, 3), np.uint16)
        s.o = np.zeros((H, W, 3), np.uint8)

    def fade(s, k): LIB.fade(ptr(s.b), ctypes.c_long(s.b.size), I(int(k * 256)))

    def seg(s, x0, y0, x1, y1, w, c):
        c = np.asarray(c, np.float32)
        LIB.seg(ptr(s.b), W, H, F(x0), F(y0), F(x1), F(y1), F(w), ptr(c))

    def dot(s, x, y, r, c):
        c = np.asarray(c, np.float32)
        LIB.glowdot(ptr(s.b), W, H, F(x), F(y), F(r), ptr(c))

    def over(s, bg, extra=None, glow=1.0):
        """bg + light (+ extra, an 8-bit light layer) + glow of both"""
        LIB.to8(ptr(s.b), ptr(s.o), ctypes.c_long(s.b.size))
        o = s.o if extra is None else cv2.add(s.o, extra)
        q = cv2.resize(o, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        g = cv2.addWeighted(cv2.GaussianBlur(q, (0, 0), 3), .75 * glow, cv2.GaussianBlur(q, (0, 0), 11), .85 * glow, 0)
        g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
        # screen the glow on, so that bright cores keep their colour
        base = cv2.add(bg, o)
        return cv2.add(base, cv2.multiply(g, 255 - base, scale=1 / 255))


def background():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.clip(np.hypot((x - W / 2) / 900, (y - 880) / 1250), 0, 1)[..., None]
    im = bgr('101a2c') * (1 - r) ** 1.3 + bgr('05070d') * (1 - (1 - r) ** 1.3)
    im[24::54, 27::54] += 16
    im += np.random.default_rng(0).uniform(-.8, .8, im.shape)      # dither: no banding in the dark
    return np.clip(im, 0, 255).astype(np.uint8)


@lru_cache(512)
def text(s, size, color='ece8dd', weight='Bold'):
    f = ImageFont.truetype(FONTS % weight, size)
    f2 = f.getbbox(s); w, h = f2[2] + 8, int(size * 1.35)
    im = Image.new('L', (w, h), 0)
    ImageDraw.Draw(im).text((4, int(size * .08)), s, font=f, fill=255)
    return np.asarray(im), bgr(color)


def put(fr, s, x, y, size, color='ece8dd', weight='Bold', anchor='c', a=1.0, shadow=True):
    """text with its top at y; anchor l / c / r"""
    if a <= 0 or not s: return
    m, c = text(s, size, color, weight)
    x0 = int(x - (m.shape[1] / 2 if anchor == 'c' else m.shape[1] if anchor == 'r' else 0)); y0 = int(y)
    h, w = m.shape
    if shadow:                                      # a soft dark halo keeps words readable over light
        pad = 26
        big = cv2.GaussianBlur(cv2.copyMakeBorder(m, pad, pad, pad, pad, cv2.BORDER_CONSTANT), (0, 0), 11)
        _blend(fr, big, np.zeros(3, np.float32), x0 - pad, y0 - pad, a * .8)
    _blend(fr, m, c, x0, y0, a)


def _blend(fr, m, c, x0, y0, a):
    h, w = m.shape
    ax, ay, bx, by = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if bx <= ax or by <= ay: return
    al = m[ay - y0:by - y0, ax - x0:bx - x0, None].astype(np.float32) * (a / 255)
    roi = fr[ay:by, ax:bx]
    roi[:] = (roi * (1 - al) + c * al + .5).astype(np.uint8)


def ease(t, a, b):
    k = min(1, max(0, (t - a) / (b - a))); return k * k * (3 - 2 * k)


def sign(fr, a=1.0): put(fr, 'scintilla  ·  simulation', W / 2, 1478, 30, '8a93a6', 'Medium', a=a, shadow=False)


class Film:
    """with Film(path) as f: f.add(frame) ... ; silent h264, written under a temporary name"""
    def __init__(s, path, crf=17): s.path, s.crf = Path(path), crf

    def __enter__(s):
        s.tmp = s.path.with_name(s.path.stem + '.part.mp4')
        s.p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                                '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(s.crf), '-pix_fmt', 'yuv420p',
                                '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                                '-vf', 'scale=out_color_matrix=bt709:out_range=tv', str(s.tmp)], stdin=subprocess.PIPE)
        return s

    def add(s, fr): s.p.stdin.write(fr.tobytes())

    def __exit__(s, *e):
        s.p.stdin.close()
        if s.p.wait() == 0 and e[0] is None: s.tmp.rename(s.path)


def mux(video, wav, out):
    """sound under the picture, at about -15 LUFS (two passes), picture copied"""
    import json, re
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(wav), '-af', 'loudnorm=I=-15:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    m = json.loads(re.search(r'\{[^{}]*"input_i"[^{}]*\}', r)[0])
    af = (f"loudnorm=I=-15:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    tmp = Path(out).with_name(Path(out).stem + '.part.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-i', str(wav), '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-af', af, '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', str(tmp)], check=True)
    tmp.rename(out)
