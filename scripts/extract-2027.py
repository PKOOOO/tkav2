#!/usr/bin/env python3
"""Build both "2027" images in public/decor/ from public/brand/2027.svg.

    2027.webp          hanging from its strings, for tablet and desktop
    2027-numbers.webp  the numbers alone, for phones

The drawing's numbers are white; both images fill them with the site's Brand
Blue. Both keep the source's full 1400px width, on purpose: do not resize them.

Cropping cannot make the second one, because two of the strings run down the
front of the numbers above the ones they hold. So the strings, knots and knot
holes are painted out, and the stretches of outline they covered are redrawn.

Every coordinate below was read off this one drawing, in its embedded 1400px
raster with the first TOP rows dropped. A new export needs new ones.

    python3 scripts/extract-2027.py
"""

import importlib.util
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
TOP = 1680
QUALITY = 95
BRAND_BLUE = (28, 87, 150)  # "Brand Blue" in app/globals.css
WHITE = (240, 245, 253)  # the numbers' face, as drawn

# (x0, x1, y): a knot over the top outline, which passes y; hole included.
KNOTS = [(290, 418, 77), (880, 1004, 567), (388, 518, 1262), (965, 1104, 1697)]
KNOT_DEPTH = 135

# (x0, x1, y, inside): a string over an outline; inside is +1 if the number is
# below the line there, -1 if above.
CROSSINGS = [(446, 488, 90, 1), (444, 486, 951, -1), (1032, 1072, 575, 1), (1028, 1070, 1458, -1)]

# (x0, x1, y0, y1): a string over white, between its two crossings.
OVER_WHITE = [(446, 488, 105, 938), (1028, 1072, 592, 1442)]

# (x0, x1, y0, y1): a string or knot over nothing.
OVER_NOTHING = [
    (320, 405, 0, 60), (446, 490, 0, 60), (905, 995, 0, 550), (1030, 1075, 0, 555),
    (420, 510, 970, 1245), (1000, 1095, 1478, 1682),
]

# The 0's inner outline where the last string touches it: rows, a column inside
# the hole, and the outline's width. Its hole-side edge is intact all the way.
TOUCHING = (850, 1180, 960, 10)


def load():
    spec = importlib.util.spec_from_file_location(
        "extract_team", Path(__file__).with_name("extract-team.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def is_white(px):
    return px[..., 3] > 250 and px[..., :3].min() > 170


def fill_row(a, y, x0, x1):
    """Fill x0..x1 from whichever neighbours are the number's white face."""
    left, right = a[y, x0 - 1].copy(), a[y, x1 + 1].copy()
    if not is_white(left):
        left = right
    if not is_white(right):
        right = left
    if is_white(left):
        t = np.linspace(0, 1, x1 - x0 + 1)[:, None]
        a[y, x0 : x1 + 1] = left * (1 - t) + right * t


def bridge(a, x0, x1, y, inside, depth):
    """Redraw the outline across x0..x1, filling one side and clearing the other."""
    xs, ys, widths = [], [], []
    for x in [*range(x0 - 40, x0), *range(x1 + 1, x1 + 41)]:
        col = a[y - 45 : y + 46, x]
        dark = np.flatnonzero((col[:, 3] > 128) & (col[:, :3].max(axis=1) < 70))
        if 4 <= len(dark) <= 22:
            xs.append(x), ys.append(y - 45 + dark.mean()), widths.append(len(dark))
    assert len(xs) > 40, f"outline not found at {x0},{y}"
    curve = np.polyfit(np.array(xs) - x0, ys, 3)
    half = np.median(widths) / 2 + 0.5

    lo, hi = (y - 30, y + depth) if inside > 0 else (y - depth, y + 30)
    for row in range(lo, hi + 1):
        fill_row(a, row, x0, x1)
    white = np.array([240, 245, 253, 255.0])
    for x in range(x0, x1 + 1):
        centre = np.polyval(curve, x - x0)
        for row in range(lo, hi + 1):
            d = (row - centre) * inside  # positive inside the number
            ink = np.clip(half + 0.5 - abs(d), 0, 1)
            if d < 0:
                a[row, x] = (0, 0, 0, 255 * ink)
            else:
                base = a[row, x] if is_white(a[row, x]) else white
                a[row, x] = base * (1 - ink) + np.array([0, 0, 0, 255.0]) * ink


def string_mask(a):
    """0..1 per pixel: 1 on the blue strings and knots, 0 on the numbers.

    The face's shadows are bluish too, but never this dark.
    """
    blue = (a[..., 2] - a[..., 0] > 35) & (a[..., 0] < 122) & (a[..., 3] > 20)
    mask = Image.fromarray((blue * 255).astype("uint8"))
    # Close over the creases and highlights between the strands, ending slightly
    # inside the rope: its rim was blended with white and would show as a halo.
    mask = mask.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(11))
    return np.asarray(mask.filter(ImageFilter.GaussianBlur(0.7))) / 255


def paint(a, keep=None):
    """Tint the white face Brand Blue. Black stays black, shadows stay shadows."""
    out = a.copy()
    tint = np.clip(a[..., :3] / np.array(WHITE), 0, 1).mean(axis=-1, keepdims=True)
    out[..., :3] = tint * np.array(BRAND_BLUE)
    if keep is not None:
        out[..., :3] += (a[..., :3] - out[..., :3]) * keep[..., None]
    return out


def save(a, name):
    image = Image.fromarray(a.round().clip(0, 255).astype("uint8"), "RGBA")
    image = image.crop(image.getchannel("A").point(lambda v: 255 * (v > 8)).getbbox())
    target = ROOT / "public" / "decor" / name
    image.save(target, "WEBP", quality=QUALITY, method=4)
    print(f"{name} {target.stat().st_size / 1024:.0f}KB {image.width}x{image.height}")


def main() -> None:
    svg = ROOT / "public" / "brand" / "2027.svg"
    full = np.asarray(load().composite(svg.read_bytes(), svg.name)).astype(float)
    pool = ThreadPoolExecutor()
    hanging = pool.submit(lambda: save(paint(full, keep=string_mask(full)), "2027.webp"))

    a = full[TOP:].copy()

    for x0, x1, y0, y1 in OVER_NOTHING:
        a[y0 : y1 + 1, x0 : x1 + 1] = 0
    for x0, x1, y0, y1 in OVER_WHITE:
        for y in range(y0, y1 + 1):
            # Only the blue itself: the 0's inner outline runs right beside it.
            px = a[y, x0 : x1 + 1]
            blue = np.flatnonzero((px[:, 2] - px[:, 0] > 35) & (px[:, 3] > 20))
            if len(blue):
                fill_row(a, y, x0 + max(blue[0] - 2, 0), min(x0 + blue[-1] + 3, x1))
    y0, y1, hole, width = TOUCHING
    for y in range(y0, y1 + 1):
        edge = hole + int(np.argmax(a[y, hole:, 3] > 128))
        a[y, edge : edge + width] = (0, 0, 0, 255)
    for x0, x1, y, inside in CROSSINGS:
        bridge(a, x0, x1, y, inside, 30)
    for x0, x1, y in KNOTS:
        bridge(a, x0, x1, y, 1, KNOT_DEPTH)

    save(paint(a), "2027-numbers.webp")
    hanging.result()


if __name__ == "__main__":
    main()
