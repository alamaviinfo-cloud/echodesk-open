"""What a file really is, from its magic bytes.

The declared mime and the name's extension only pick between members of one family (an OLE file named `.xls` is a
spreadsheet); they never let a type in. `sniff_head` works on the first bytes; `sniff_file` reads the whole file when
it must (office zips, ODF).
"""

import zipfile
from dataclasses import dataclass
from typing import BinaryIO

HEAD_BYTES = 8192

AUDIO_TYPES = frozenset({"audio/mpeg", "audio/mp4", "audio/ogg", "audio/wav"})
# Images we decode and re-encode (EXIF/GPS dropped) before anything is linked.
IMAGE_TYPES = frozenset({"image/jpeg", "image/png", "image/gif", "image/webp", "image/heic", "image/heif"})

_HEIF_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1"}
_AUDIO_MP4_BRANDS = {b"M4A ", b"M4B ", b"M4P "}

_OLE_BY_EXTENSION = {
    "doc": "application/msword",
    "xls": "application/vnd.ms-excel",
    "ppt": "application/vnd.ms-powerpoint",
}
_OOXML_BY_FOLDER = {
    "word/": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xl/": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ppt/": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}
_ODF_TYPES = {
    "application/vnd.oasis.opendocument.text",
    "application/vnd.oasis.opendocument.spreadsheet",
    "application/vnd.oasis.opendocument.presentation",
}
_TEXT_BY_EXTENSION = {"txt": "text/plain", "csv": "text/csv", "md": "text/plain", "tsv": "text/tab-separated-values"}
# Markup is text too; only routes that ask for it (`markup=True`: XML documents, SVG logos) get it.
_MARKUP_BY_EXTENSION = {"xml": "application/xml", "svg": "image/svg+xml"}
ZIP_FAMILY = "application/zip"


@dataclass(frozen=True)
class Sniffed:
    mime: str


def extension(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def _iso_media(head: bytes, name: str) -> Sniffed | None:
    if head[4:8] != b"ftyp":
        return None
    brands = {head[8:12]} | {head[i : i + 4] for i in range(16, min(len(head), 64), 4)}
    if head[8:12] in _HEIF_BRANDS or (brands & {b"heic", b"heix"}):
        return Sniffed("image/heic" if brands & {b"heic", b"heix", b"hevc", b"hevx"} else "image/heif")
    if head[8:12] in _AUDIO_MP4_BRANDS or extension(name) == "m4a":
        return Sniffed("audio/mp4")
    return None


def _riff(head: bytes) -> Sniffed | None:
    if not head.startswith(b"RIFF"):
        return None
    form = head[8:12]
    if form == b"WEBP":
        return Sniffed("image/webp")
    if form == b"WAVE":
        return Sniffed("audio/wav")
    return None


def _mp3(head: bytes) -> bool:
    return head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)


def _markup(head: bytes, name: str) -> str | None:
    start = head.lstrip(b"\xef\xbb\xbf \t\r\n")
    if not start.startswith(b"<"):
        return None
    mime = _MARKUP_BY_EXTENSION.get(extension(name))
    if mime is None and start.startswith(b"<svg"):
        mime = "image/svg+xml"
    if mime is None and start.startswith(b"<?xml"):
        mime = "image/svg+xml" if b"<svg" in head else "application/xml"
    return mime


def _text(head: bytes, name: str, markup: bool = False) -> Sniffed | None:
    mime = (_markup(head, name) if markup else None) or _TEXT_BY_EXTENSION.get(extension(name))
    if mime is None or b"\x00" in head:
        return None
    try:
        head.decode("utf-8")
    except UnicodeDecodeError as exc:
        # A multi-byte character cut by the head's end is still text.
        if exc.start < len(head) - 4:
            return None
    return Sniffed(mime)


def sniff_head(head: bytes, name: str, *, markup: bool = False) -> Sniffed | None:
    """The type from the first bytes, or None when it is not on the allowlist. Zips come back as the family
    (`application/zip`): which office format it is needs the whole file (`sniff_file`). `markup` also lets
    XML and SVG through (as text, never as an image)."""
    if head.startswith(b"\xff\xd8\xff"):
        return Sniffed("image/jpeg")
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return Sniffed("image/png")
    if head.startswith((b"GIF87a", b"GIF89a")):
        return Sniffed("image/gif")
    if head.startswith(b"%PDF-"):
        return Sniffed("application/pdf")
    if head.startswith(b"PK\x03\x04"):
        return Sniffed(ZIP_FAMILY)
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        mime = _OLE_BY_EXTENSION.get(extension(name))
        return Sniffed(mime) if mime else None
    if head.startswith(b"OggS"):
        return None if b"theora" in head[:128] else Sniffed("audio/ogg")
    for probe in (_iso_media, lambda h, _n: _riff(h)):
        found = probe(head, name)
        if found:
            return found
    if _mp3(head):
        return Sniffed("audio/mpeg")
    return _text(head, name, markup)


def _zip_type(source: BinaryIO) -> str | None:
    try:
        with zipfile.ZipFile(source) as archive:
            names = archive.namelist()
            if "mimetype" in names:
                declared = archive.read("mimetype").decode("ascii", "ignore").strip()
                return declared if declared in _ODF_TYPES else None
            if "[Content_Types].xml" in names:
                for folder, mime in _OOXML_BY_FOLDER.items():
                    if any(entry.startswith(folder) for entry in names):
                        return mime
    except zipfile.BadZipFile, OSError, ValueError:
        return None
    return None


def sniff_file(source: BinaryIO, name: str, *, markup: bool = False) -> Sniffed | None:
    """The type of a whole file (seekable); None when it is not allowed."""
    source.seek(0)
    found = sniff_head(source.read(HEAD_BYTES), name, markup=markup)
    if found is not None and found.mime == ZIP_FAMILY:
        source.seek(0)
        mime = _zip_type(source)
        found = Sniffed(mime) if mime else None
    source.seek(0)
    return found
