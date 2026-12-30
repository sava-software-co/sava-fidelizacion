"""Business logo kept next to its data, so it survives restarts and redeploys (pure logic)."""

from __future__ import annotations

import base64
import hashlib
import io
import warnings

from PIL import Image

MAX_BYTES = 2_000_000
MAX_SIZE = (512, 512)
SEAL_SIZE = (168, 168)
FORMATS = ("PNG", "JPEG")
STORED = "datos:"  # ``Business.logo_path`` = "datos:<version>": the image is in the data storage


def prepare(raw: bytes) -> bytes:
    """Validate and redraw the upload as a small PNG (drops metadata and anything hidden)."""
    if len(raw) > MAX_BYTES:
        raise ValueError("El logo pesa más de 2 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(io.BytesIO(raw), formats=FORMATS).convert("RGBA")
    except Exception as exc:  # Pillow raises many types for a damaged file
        raise ValueError("El archivo no es una imagen válida.") from exc
    img.thumbnail(MAX_SIZE)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def reference(png: bytes) -> str:
    """Value for ``Business.logo_path``; changes with the image, so caches refresh by themselves."""
    return STORED + hashlib.sha256(png).hexdigest()[:16]


def is_stored(logo_path: str) -> bool:
    return logo_path.startswith(STORED)


def file_for(data_path: str) -> str:
    """``data/negocios/ana.xlsx`` -> ``data/negocios/ana-logo.png`` (each business only its own)."""
    return f"{data_path.removesuffix('.xlsx')}-logo.png"


def seal(png: bytes) -> bytes:
    """The logo at stamp size (sharp on a phone), light enough to travel with every card."""
    img = Image.open(io.BytesIO(png), formats=("PNG",)).convert("RGBA")
    img.thumbnail(SEAL_SIZE, Image.Resampling.LANCZOS)
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


def data_uri(png: bytes) -> str:
    return f"data:image/png;base64,{base64.b64encode(png).decode()}"
