"""Local generation history stored as a pandas CSV; no Qt and no network.

Each accepted request produces one row. The file lives under the ignored
``data/usage`` folder beside the package, so it is never committed and can be
deleted at any time. Writing never changes a generation result: a failure is
reported as a ``LogStatus`` and the caller keeps its QR code.
"""

from datetime import timezone
import logging
import os
from pathlib import Path
import tempfile

import pandas as pd

from .errors import ErrorCode, UsageReadError
from .models import LogState, LogStatus, QRRequest, QRResult

_LOGGER = logging.getLogger(__name__)
_LOGGER.addHandler(logging.NullHandler())

COLUMNS = (
    "timestamp", "request_id", "source", "success", "text", "characters",
    "bytes", "version", "ecc_level", "mask_id", "penalty_total", "error_code",
)

_TEXT_COLUMNS = ("timestamp", "request_id", "source", "text", "ecc_level", "error_code")


def default_log_path() -> Path:
    """Path of the CSV inside the ignored ``data/usage`` folder at repository root."""
    return Path(__file__).resolve().parents[1] / "data" / "usage" / "generations.csv"


class GenerationLog:
    """Append-only CSV history; one attempt per request ID."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path is not None else default_log_path()

    def append_attempt(self, request: QRRequest, result: QRResult) -> LogStatus:
        """Record one attempt; duplicate request IDs are not appended twice."""
        try:
            frame = self.load()
            if not frame.empty and (frame["request_id"] == request.request_id).any():
                return LogStatus(LogState.ALREADY_RECORDED)
            row = pd.DataFrame([_row(request, result)], columns=list(COLUMNS))
            self._write(pd.concat([frame, row], ignore_index=True))
            return LogStatus(LogState.WRITTEN)
        except Exception:
            # Includes unreadable/legacy CSV files: never lose the QR result.
            _LOGGER.debug("usage log write failed", exc_info=True)
            return LogStatus(LogState.FAILED, ErrorCode.LOG_WRITE_FAILED,
                             "The usage record could not be saved.")

    def load(self) -> pd.DataFrame:
        """Return the stored rows; a corrupt file raises ``UsageReadError``."""
        if not self.path.is_file():
            return pd.DataFrame({name: pd.Series(dtype="object") for name in COLUMNS})
        try:
            frame = pd.read_csv(
                self.path, dtype={column: "string" for column in _TEXT_COLUMNS},
                keep_default_na=False,
            )
        except Exception as error:
            raise UsageReadError() from error
        missing = [column for column in COLUMNS if column not in frame.columns]
        if missing:
            raise UsageReadError()
        return frame[list(COLUMNS)]

    def _write(self, frame: pd.DataFrame) -> None:
        """Stage the whole file beside the destination, then replace it."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=self.path.parent,
                                             prefix=".generations-", suffix=".tmp")
        os.close(handle)
        try:
            frame.to_csv(temporary, index=False, encoding="utf-8")
            os.replace(temporary, self.path)
        finally:
            if os.path.exists(temporary):
                try:
                    os.unlink(temporary)
                except OSError:
                    pass


def _row(request: QRRequest, result: QRResult) -> dict:
    plan = result.plan
    mask = result.mask_id
    score = result.penalty_scores.get(mask) if result.penalty_scores else None
    return {
        "timestamp": request.timestamp.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "request_id": request.request_id,
        "source": str(request.source),
        "success": bool(result.generation_success),
        "text": request.text,
        "characters": len(request.text),
        "bytes": result.byte_length if result.byte_length is not None else "",
        "version": plan.version if plan is not None else "",
        "ecc_level": str(plan.ecc_level) if plan is not None else "",
        "mask_id": mask if mask is not None else "",
        "penalty_total": score.total if score is not None else "",
        "error_code": result.error_code or "",
    }
