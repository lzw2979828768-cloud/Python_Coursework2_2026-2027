"""Independent decoder-based validation of an exported styled PNG.

Zhang Yuehan (2026-12-26). Visual accessibility and machine scannability are
checked separately. Validation reads the saved PNG file with zxing-cpp and
compares its decoded text with the submitted input.
"""

from dataclasses import dataclass
from pathlib import Path

from ..reading import ReadStatus, decoder_available, read_qr_image


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of decoding one exported PNG and comparing it to the input."""

    status: str
    matches: bool
    decoded_text: str
    decoder: str
    note: str

    @property
    def passed(self) -> bool:
        return self.status == "passed" and self.matches


def validate_styled_png(path: str | Path, expected_text: str) -> ValidationResult:
    """Decode a saved PNG and compare its content with the original submission."""
    if not isinstance(path, (str, Path)):
        raise TypeError("path must be a string or Path")
    if not isinstance(expected_text, str):
        raise TypeError("expected_text must be a string")
    if not decoder_available():
        return ValidationResult(
            "unavailable", False, "", "zxing-cpp",
            "Decoder is not installed. Scan the saved PNG with a real phone.")
    read = read_qr_image(path)
    if read.status is ReadStatus.NO_CODE:
        return ValidationResult(
            "failed", False, "", "zxing-cpp",
            "Decoder check failed. The saved PNG could not be decoded. Scan it with a real phone.")
    if read.status is not ReadStatus.READ:
        return ValidationResult(
            "failed", False, "", "zxing-cpp",
            "Decoder check failed. The saved PNG is not a readable image.")
    matches = read.text == expected_text
    if matches:
        note = "Decoder check passed. The saved PNG decoded back to the submitted text."
        return ValidationResult("passed", True, read.text, "zxing-cpp", note)
    return ValidationResult(
        "mismatch", False, read.text, "zxing-cpp",
        "Decoder check mismatch. The saved PNG decoded to different text.")
