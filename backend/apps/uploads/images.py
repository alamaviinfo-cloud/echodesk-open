"""Image re-encode: what we store and link is never the uploaded file itself.

- The pixel count is read from the header first (at most `max_image_pixels`) and Pillow's
  `DecompressionBombWarning` is an error, so a crafted header cannot make us decode gigapixels.
- EXIF (GPS, camera, owner), XMP and comments are dropped; the orientation is applied to the pixels first so
  nothing turns sideways. The ICC profile stays (colours, nothing personal).
- HEIC/HEIF becomes JPEG; animated GIF/WebP keep their frames.
"""

import io
import warnings
from dataclasses import dataclass

JPEG_QUALITY = 88
WEBP_QUALITY = 80


class ImageRejected(Exception):
    """Not a decodable image within our limits (too many pixels, a decompression bomb, broken data)."""


@dataclass
class Reencoded:
    data: bytes
    mime: str


_OUTPUT = {
    "JPEG": ("image/jpeg", "JPEG"),
    "MPO": ("image/jpeg", "JPEG"),
    "PNG": ("image/png", "PNG"),
    "GIF": ("image/gif", "GIF"),
    "WEBP": ("image/webp", "WEBP"),
    "HEIF": ("image/jpeg", "JPEG"),
    "HEIC": ("image/jpeg", "JPEG"),
}


def _register_heif() -> None:
    from pillow_heif import register_heif_opener

    register_heif_opener()


def _open(data: bytes, max_pixels: int):
    from PIL import Image

    _register_heif()
    image = Image.open(io.BytesIO(data))
    width, height = image.size
    if width <= 0 or height <= 0 or width * height > max_pixels:
        raise ImageRejected("too many pixels")
    return image


def _clean_frame(image):
    """The pixels only: orientation applied, every metadata block left behind."""
    from PIL import ImageOps

    image = ImageOps.exif_transpose(image) or image
    image.load()
    clean = image.copy()
    clean.info = {
        key: value for key, value in image.info.items() if key in ("icc_profile", "transparency", "duration", "loop")
    }
    return clean


def _save(image, fmt: str, *, animated_frames=None) -> bytes:
    out = io.BytesIO()
    icc = image.info.get("icc_profile")
    options = {"icc_profile": icc} if icc else {}
    if fmt == "JPEG":
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        image.save(out, "JPEG", quality=JPEG_QUALITY, optimize=True, **options)
    elif fmt == "PNG":
        image.save(out, "PNG", optimize=True, **options)
    elif fmt == "GIF":
        frames = animated_frames or [image]
        frames[0].save(
            out,
            "GIF",
            save_all=len(frames) > 1,
            append_images=frames[1:],
            loop=image.info.get("loop", 0),
            duration=image.info.get("duration", 100),
        )
    else:  # WEBP
        frames = animated_frames or [image]
        frames[0].save(
            out,
            "WEBP",
            quality=WEBP_QUALITY,
            save_all=len(frames) > 1,
            append_images=frames[1:],
            duration=image.info.get("duration", 100),
            loop=image.info.get("loop", 0),
            **options,
        )
    return out.getvalue()


def _frames(image) -> list:
    from PIL import ImageSequence

    if not getattr(image, "is_animated", False):
        return []
    return [frame.copy() for frame in ImageSequence.Iterator(image)]


def _preview(image, width: int) -> bytes:
    preview = image.copy()
    if preview.mode not in ("RGB", "RGBA"):
        preview = preview.convert("RGBA" if "A" in preview.getbands() or "transparency" in preview.info else "RGB")
    preview.thumbnail((width, width))
    out = io.BytesIO()
    preview.save(out, "WEBP", quality=WEBP_QUALITY)
    return out.getvalue()


def reencode(data: bytes, *, max_pixels: int) -> Reencoded:
    from PIL import Image

    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            image = _open(data, max_pixels)
            fmt = (image.format or "").upper()
            if fmt not in _OUTPUT:
                raise ImageRejected("format")
            mime, output = _OUTPUT[fmt]
            frames = [_clean_frame(frame) for frame in _frames(image)] if output in ("GIF", "WEBP") else []
            clean = frames[0] if frames else _clean_frame(image)
            encoded = _save(clean, output, animated_frames=frames or None)
            return Reencoded(data=encoded, mime=mime)
        except ImageRejected:
            raise
        except (Image.DecompressionBombError, Image.DecompressionBombWarning, OSError, ValueError, SyntaxError) as exc:
            raise ImageRejected(type(exc).__name__) from exc


# Declared Content-Type → the only Pillow plugins allowed to decode it (no HEIF or other decoders).
_DECLARED = {"image/jpeg": ("JPEG",), "image/png": ("PNG",), "image/webp": ("WEBP",), "image/gif": ("GIF",)}


def thumbnail(data: bytes, mime: str, *, max_pixels: int, width: int = 400) -> bytes:
    """A static `width` px WebP of the first frame, metadata dropped. Decoded only by the plugin of
    the declared type; nothing else is encoded (no full-size copy)."""
    from PIL import Image

    formats = _DECLARED.get(mime)
    if formats is None:
        raise ImageRejected("format")
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            image = Image.open(io.BytesIO(data), formats=formats)
            width_px, height_px = image.size
            if width_px <= 0 or height_px <= 0 or width_px * height_px > max_pixels:
                raise ImageRejected("too many pixels")
            return _preview(_clean_frame(image), width)
        except ImageRejected:
            raise
        except (Image.DecompressionBombError, Image.DecompressionBombWarning, OSError, ValueError, SyntaxError) as exc:
            raise ImageRejected(type(exc).__name__) from exc
