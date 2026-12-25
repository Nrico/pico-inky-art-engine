#!/usr/bin/env python3
"""Rebuilds the pictures in images/ from the real engine. Needs Pillow."""
from PIL import Image, ImageChops, ImageDraw

import preview

OUT = preview.ROOT / "images"
PAPER, INK, FRAME, WALL = (226, 226, 218), (34, 35, 36), (250, 250, 248), (203, 208, 206)

PICKS = {
    "SUPERFORMULA_STARS": (105, 144, 132),
    "VORONOI_ANGLES": (6, 10, 7),
    "VECTOR_GRID_ARCS": (4, 9, 12),
    "RADIAL_SYMMETRY_ATTRACTOR": (234, 232, 201),
    "DOMAIN_WARP_BLOBS": (1, 5, 13),
    "MULTI_LAYER_COMPOSITION": (123, 128, 139),
}


def tint(bits, scale):
    grey = bits.convert("L").resize((bits.width * scale, bits.height * scale), Image.NEAREST)
    return Image.composite(Image.new("RGB", grey.size, PAPER), Image.new("RGB", grey.size, INK), grey)


def framed(bits, scale, border):
    art = tint(bits, scale)
    im = Image.new("RGB", (art.width + 2 * border, art.height + 2 * border), FRAME)
    im.paste(art, (border, border))
    ImageDraw.Draw(im).rectangle((border - 1, border - 1, border + art.width, border + art.height), outline=(214, 214, 208))
    return im


def on_wall(card, margin):
    im = Image.new("RGB", (card.width + 2 * margin, card.height + 2 * margin), WALL)
    d = ImageDraw.Draw(im)
    d.rectangle((margin + 5, margin + 7, margin + card.width + 5, margin + card.height + 7), fill=(178, 184, 182))
    im.paste(card, (margin, margin))
    return im


def main():
    e = preview.load_engine()
    art = {(n, s): preview.draw(e, n, s) for n, seeds in PICKS.items() for s in seeds}

    # Gallery: one row per kind.
    cells = [[framed(art[n, s], 1, 12) for s in seeds] for n, seeds in PICKS.items()]
    w, h, gap = cells[0][0].width, cells[0][0].height, 22
    wall = Image.new("RGB", (3 * w + 4 * gap, 6 * h + 7 * gap), WALL)
    d = ImageDraw.Draw(wall)
    for r, row in enumerate(cells):
        for c, cell in enumerate(row):
            x, y = gap + c * (w + gap), gap + r * (h + gap)
            d.rectangle((x + 4, y + 5, x + w + 4, y + h + 5), fill=(178, 184, 182))
            wall.paste(cell, (x, y))
    wall.save(OUT / "gallery.png", optimize=True)

    for name, seeds in PICKS.items():
        framed(art[name, seeds[0]], 1, 8).save(OUT / f"{name.lower()}.png", optimize=True)

    # Button C, before and after.
    seed = 239
    pair = [framed(preview.draw(e, "RADIAL_SYMMETRY_ATTRACTOR", seed, dither), 1, 12) for dither in (True, False)]
    both = Image.new("RGB", (2 * w + 3 * gap, h + 2 * gap), WALL)
    both.paste(pair[0], (gap, gap))
    both.paste(pair[1], (2 * gap + w, gap))
    both.save(OUT / "button-c.png", optimize=True)

    # The animation. Real e-paper flashes black and white as it refreshes;
    # the flash here is drawn in, and the wait is shortened from a minute.
    order = [("SUPERFORMULA_STARS", 105), ("RADIAL_SYMMETRY_ATTRACTOR", 234), ("VORONOI_ANGLES", 10),
             ("MULTI_LAYER_COMPOSITION", 123), ("RADIAL_SYMMETRY_ATTRACTOR", 201), ("DOMAIN_WARP_BLOBS", 1),
             ("RADIAL_SYMMETRY_ATTRACTOR", 232), ("VECTOR_GRID_ARCS", 4)]
    frames, times = [], []

    def add(bits, ms):
        frames.append(on_wall(framed(bits, 2, 26), 38))
        times.append(ms)

    size = (e.WIDTH, e.HEIGHT)
    for key in order:
        bits = art[key]
        if frames:
            add(ImageChops.invert(bits.convert("L")).convert("1"), 130)
            add(Image.new("1", size, 1), 110)
            add(Image.new("1", size, 0), 110)
        add(bits, 1700)
    palette = frames[0].quantize(16, dither=Image.Dither.NONE)
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    frames[0].save(OUT / "art.gif", save_all=True, append_images=frames[1:], duration=times, loop=0, optimize=True)


if __name__ == "__main__":
    main()
