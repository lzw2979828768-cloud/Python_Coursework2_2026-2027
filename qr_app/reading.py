"""Read a QR image; independent of generation and free of Qt or file writes.

Decoding is delegated to ZXing-C++ through the optional ``zxing-cpp`` package,
which is imported lazily: this module still imports when the reader is not
installed and callers get a readable status instead of an exception. The
imported image is never re-encoded, uploaded or turned into a new QR code, and
only safe, displayable metadata is returned.
"""

from dataclasses import dataclass
from enum import StrEnum
import logging
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

_LOGGER = logging.getLogger(__name__)
_LOGGER.addHandler(logging.NullHandler())

# A QR code stays readable after this resize and the limit bounds memory use.
MAX_IMAGE_SIDE = 6000


class ReadStatus(StrEnum):
    READ = "read"
    NO_CODE = "no_code"
    INVALID_IMAGE = "invalid_image"
    DECODER_MISSING = "decoder_missing"


@dataclass(frozen=True)
class ReadResult:
    """Outcome of one import: status plus the decoded content when present."""

    status: ReadStatus
    text: str = ""
    byte_length: int = 0
    ecc_level: str = ""
    corners: tuple[tuple[float, float], ...] = ()
    count: int = 0
    width: int = 0
    height: int = 0

    @property
    def ok(self) -> bool:
        return self.status is ReadStatus.READ


def decoder_available() -> bool:
    """Report whether the optional reader package can be imported."""
    return _zxing() is not None


def read_qr_image(source: str | Path) -> ReadResult:
    """Decode the first QR code found in an image file.

    Invalid paths, unreadable files and images without a QR code are normal
    results, not exceptions; only a non-path argument is a caller error.
    """
    if not isinstance(source, (str, Path)):
        raise TypeError("source must be a string or Path")
    pixels = _load_pixels(Path(source))
    if pixels is None:
        return ReadResult(ReadStatus.INVALID_IMAGE)
    height, width = pixels.shape
    zxing = _zxing()
    if zxing is None:
        return ReadResult(ReadStatus.DECODER_MISSING, width=width, height=height)
    try:
        barcodes = zxing.read_barcodes(pixels, formats=zxing.BarcodeFormat.QRCode)
    except Exception:
        # Detector failures on unusual images are reported as unreadable input.
        _LOGGER.debug("QR decoding failed", exc_info=True)
        return ReadResult(ReadStatus.INVALID_IMAGE, width=width, height=height)
    readable = [code for code in barcodes if code.valid and (code.text or code.bytes)]
    if not readable:
        return ReadResult(ReadStatus.NO_CODE, count=len(barcodes), width=width, height=height)
    first = readable[0]
    return ReadResult(
        ReadStatus.READ,
        text=first.text,
        byte_length=len(first.bytes or b""),
        ecc_level=str(first.ec_level or ""),
        corners=_corners(first),
        count=len(readable),
        width=width,
        height=height,
    )


def _load_pixels(path: Path):
    """Return a grayscale uint8 array, or None when the file is not an image."""
    try:
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image)
            # Composite transparency onto white so light modules stay light.
            if image.mode in ("RGBA", "LA", "P"):
                rgba = image.convert("RGBA")
                background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                image = Image.alpha_composite(background, rgba)
            image = image.convert("RGB")
            if max(image.size) > MAX_IMAGE_SIDE:
                image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE), Image.LANCZOS)
            return np.ascontiguousarray(np.asarray(image.convert("L"), dtype=np.uint8))
    except (OSError, ValueError, Image.DecompressionBombError):
        return None


def _corners(barcode):
    """Detected corner points in image pixels, clockwise from the top left."""
    position = getattr(barcode, "position", None)
    if position is None:
        return ()
    try:
        points = (position.top_left, position.top_right,
                  position.bottom_right, position.bottom_left)
        return tuple((float(point.x), float(point.y)) for point in points)
    except AttributeError:
        return ()


def _zxing():
    try:
        import zxingcpp
    except Exception:
        return None
    return zxingcpp
