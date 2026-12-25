#!/usr/bin/env python3
"""See the art on your computer, no Pico or screen needed.

Runs the real generator and render functions from art_engine.py with
stand-ins for the hardware modules, and saves what the panel would show
as PNG files at 296x128, one bit per pixel.

    pip install pillow
    python3 tools/preview.py                 one picture of each kind
    python3 tools/preview.py --count 12      twelve of each
    python3 tools/preview.py --seed 7        the same pictures every time
    python3 tools/preview.py --no-dither     what button C does
"""
import argparse
import pathlib
import random
import sys
import types

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_engine():
    """Load art_engine.py without starting its main loop."""
    for name in ("board", "digitalio", "usb_cdc", "rtc"):
        sys.modules[name] = types.ModuleType(name)
    driver = types.ModuleType("pico_inky")
    driver.PicoInky = object
    sys.modules["pico_inky"] = driver

    source = (ROOT / "art_engine.py").read_text()
    body, call, rest = source.rpartition("\nmain()")
    if not call or rest.strip():
        raise SystemExit("art_engine.py no longer ends with main()")
    engine = types.ModuleType("art_engine")
    exec(compile(body, "art_engine.py", "exec"), engine.__dict__)
    return engine


class Panel:
    """Stands in for PicoInky: 1 is black ink, 0 is bare paper."""

    def __init__(self, width, height):
        self.image = Image.new("1", (width, height), 1)
        self._px = self.image.load()

    def pixel(self, x, y, color=1):
        self._px[x, y] = 0 if color else 1


def draw(engine, name, seed, dither=True):
    random.seed(seed)
    buf = engine.make_buffer()
    engine.GENERATORS[name](buf)
    panel = Panel(engine.WIDTH, engine.HEIGHT)
    engine.render(panel, buf, dither)
    return panel.image


def main():
    parser = argparse.ArgumentParser(description="Preview the e-paper art.")
    parser.add_argument("--count", type=int, default=1, help="pictures of each kind")
    parser.add_argument("--seed", type=int, default=None, help="first seed (default: random)")
    parser.add_argument("--no-dither", action="store_true")
    parser.add_argument("--out", type=pathlib.Path, default=ROOT / "preview")
    args = parser.parse_args()

    engine = load_engine()
    first = args.seed if args.seed is not None else random.randrange(100000)
    args.out.mkdir(parents=True, exist_ok=True)
    for name in engine.PRIMITIVES:
        for seed in range(first, first + args.count):
            path = args.out / f"{name.lower()}_{seed}.png"
            draw(engine, name, seed, not args.no_dither).save(path)
            print(path)


if __name__ == "__main__":
    main()
