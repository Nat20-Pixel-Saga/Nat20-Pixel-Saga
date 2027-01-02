"""python -m scintilla.render s01_neutrons [s02_traffic ...] --out DIR     (or: all)"""
import argparse, importlib, tempfile, time
from pathlib import Path
from .engine import mux
HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('items', nargs='+'); ap.add_argument('--out', default='out'); a = ap.parse_args()
    items = sorted(p.stem for p in (HERE / 'shorts').glob('s[0-9]*.py')) if a.items == ['all'] else a.items
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for it in items:
        t = time.time(); m = importlib.import_module(f'scintilla.shorts.{it}')
        with tempfile.TemporaryDirectory() as tmp:
            v, w = Path(tmp) / 'v.mp4', Path(tmp) / 's.wav'
            m.render(v, w); mux(v, w, out / f'scintilla-{it}.mp4')
        print(f'{it}: {out}/scintilla-{it}.mp4 in {time.time() - t:.0f} s', flush=True)


if __name__ == '__main__': main()
