"""Build the transparent SAVA brand assets used by the UI.

Usage: python scripts/make_brand_assets.py /path/to/LOGO-SAVA

Reads the official artwork ("LOGO COLIBRI.png" and "LOGO.jpg") and writes, into ``assets/``:
- ``sava-colibri.png``: white hummingbird on transparent background.
- ``sava-logo-blanco.png``: white hummingbird + SAVA wordmark on transparent background.
- ``sava-icon.png``: hummingbird on a rounded blue square (favicon / app icon).
- ``sava-logo-color.png``: two-tone wordmark for light backgrounds (blue bird, navy SAVA).
- ``sava-colibri-azul.png``: SAVA-blue hummingbird for light backgrounds.

``--from-assets`` rebuilds only the two light-background variants from the white cutouts that
are already in ``assets/`` (no source artwork needed).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parent.parent / "assets"
SAVA_BLUE = (37, 99, 235)
SAVA_NAVY = (11, 27, 58)


def _white_cutout(img: Image.Image, low: float, high: float) -> Image.Image:
    """Turn the light shapes of a dark artwork into pure white with a soft alpha edge."""
    lum = np.asarray(img.convert("L"), dtype=np.float32)
    alpha = np.clip((lum - low) / (high - low), 0.0, 1.0)
    out = np.zeros((*lum.shape, 4), dtype=np.uint8)
    out[..., :3] = 255
    out[..., 3] = (alpha * 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def _trim(img: Image.Image, pad: int = 0) -> Image.Image:
    box = img.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if box is None:
        raise ValueError("cutout is empty")
    left, top, right, bottom = box
    return img.crop((max(left - pad, 0), max(top - pad, 0), right + pad, bottom + pad))


def _fit_width(img: Image.Image, width: int) -> Image.Image:
    height = round(img.height * width / img.width)
    return img.resize((width, height), Image.Resampling.LANCZOS)


def make_colibri(src: Path) -> Image.Image:
    art = Image.open(src / "LOGO COLIBRI.png").convert("RGB")
    # Crop away the rounded-square border of the artwork; the bird lives in the middle.
    bird = _white_cutout(art.crop((100, 150, 940, 850)), low=125, high=175)
    return _fit_width(_trim(bird, pad=6), 512)


def make_wordmark(src: Path) -> Image.Image:
    art = Image.open(src / "LOGO.jpg").convert("RGB")
    logo = _white_cutout(art.crop((240, 270, 1000, 560)), low=150, high=205)
    return _fit_width(_trim(logo, pad=6), 720)


def make_icon(colibri: Image.Image, size: int = 192) -> Image.Image:
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gradient = np.zeros((size, size, 4), dtype=np.uint8)
    top, bottom = np.array([59, 130, 246]), np.array([29, 78, 216])
    for y in range(size):
        t = y / (size - 1)
        gradient[y, :, :3] = (top * (1 - t) + bottom * t).astype(np.uint8)
    gradient[..., 3] = 255
    square = Image.fromarray(gradient, "RGBA")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=size // 4, fill=255)
    base.paste(square, (0, 0), mask)
    bird = _fit_width(colibri, round(size * 0.62))
    base.alpha_composite(bird, ((size - bird.width) // 2, (size - bird.height) // 2))
    return base


def tint(cutout: Image.Image, rgb: tuple[int, int, int]) -> Image.Image:
    """Recolor a white cutout, keeping its alpha (shading lives in the alpha channel)."""
    out = np.zeros((cutout.height, cutout.width, 4), dtype=np.uint8)
    out[..., :3] = rgb
    out[..., 3] = np.asarray(cutout.getchannel("A"))
    return Image.fromarray(out, "RGBA")


def make_color_wordmark(white: Image.Image) -> Image.Image:
    """Blue hummingbird + navy "SAVA" for white pages (the bird sits top-left of the letters)."""
    alpha = np.asarray(white.getchannel("A"))
    h, w = alpha.shape
    ys, xs = np.mgrid[0:h, 0:w]
    bird = (ys < round(h * 0.435)) | (xs < round(w * 0.29))
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.where(bird[..., None], SAVA_BLUE, SAVA_NAVY)
    out[..., 3] = alpha
    return Image.fromarray(out, "RGBA")


def make_light_variants() -> None:
    white = Image.open(ASSETS / "sava-logo-blanco.png").convert("RGBA")
    make_color_wordmark(white).save(ASSETS / "sava-logo-color.png")
    bird = Image.open(ASSETS / "sava-colibri.png").convert("RGBA")
    tint(bird, SAVA_BLUE).save(ASSETS / "sava-colibri-azul.png")


def main(src_dir: str) -> None:
    src = Path(src_dir)
    colibri = make_colibri(src)
    colibri.save(ASSETS / "sava-colibri.png")
    make_wordmark(src).save(ASSETS / "sava-logo-blanco.png")
    make_icon(colibri).save(ASSETS / "sava-icon.png")
    make_light_variants()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    if sys.argv[1] == "--from-assets":
        make_light_variants()
    else:
        main(sys.argv[1])
