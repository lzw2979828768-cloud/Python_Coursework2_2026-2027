"""Summarise the local generation log with pandas; no Qt and no plotting."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import pandas as pd

DEFAULT_DAYS = 14
RECENT_ROWS = 8
MASK_IDS = tuple(range(8))


@dataclass(frozen=True)
class UsageSummary:
    """Plain numbers and short strings a view can render without pandas."""

    total: int = 0
    successes: int = 0
    failures: int = 0
    average_bytes: float = 0.0
    top_mask: int | None = None
    mask_counts: tuple[tuple[int, int], ...] = ()
    daily: tuple[tuple[str, int], ...] = ()
    recent: tuple[dict[str, Any], ...] = ()
    first_at: str = ""
    last_at: str = ""

    @property
    def success_rate(self) -> float:
        return self.successes / self.total if self.total else 0.0


def summarize(frame: pd.DataFrame, *, days: int = DEFAULT_DAYS,
              now: datetime | None = None) -> UsageSummary:
    """Count submissions, successes, bytes, masks and the last ``days`` days."""
    if type(days) is not int or days < 1:
        raise ValueError("days must be a positive integer")
    current = now if now is not None else datetime.now().astimezone()
    labels = [current.date() - timedelta(days=offset) for offset in range(days - 1, -1, -1)]
    empty_daily = tuple((day.isoformat(), 0) for day in labels)
    empty_masks = tuple((mask, 0) for mask in MASK_IDS)
    if frame is None or frame.empty:
        return UsageSummary(daily=empty_daily, mask_counts=empty_masks)

    data = frame.copy()
    success = _as_bool(data["success"])
    total = int(len(data))
    successes = int(success.sum())
    byte_values = pd.to_numeric(data["bytes"], errors="coerce").dropna()
    mask_values = pd.to_numeric(data["mask_id"], errors="coerce").dropna()
    mask_values = mask_values[mask_values.isin(MASK_IDS)].astype(int)
    mask_counts = tuple((mask, int((mask_values == mask).sum())) for mask in MASK_IDS)
    stamps = pd.to_datetime(data["timestamp"], errors="coerce", utc=True)
    local = stamps.dt.tz_convert(current.tzinfo)
    daily = _daily_counts(local.dropna(), labels)

    data["success_flag"] = success
    data["stamp_local"] = local
    recent = tuple(_recent_rows(data))
    valid = local.dropna()
    return UsageSummary(
        total=total,
        successes=successes,
        failures=total - successes,
        average_bytes=float(byte_values.mean()) if not byte_values.empty else 0.0,
        top_mask=_top_mask(mask_counts),
        mask_counts=mask_counts,
        daily=daily,
        recent=recent,
        first_at=_iso(valid.min()),
        last_at=_iso(valid.max()),
    )


def _as_bool(series) -> pd.Series:
    return series.astype("string").str.strip().str.lower().isin(("true", "1", "yes")).fillna(False)


def _daily_counts(stamps, labels) -> tuple[tuple[str, int], ...]:
    dates = stamps.dt.date
    counts = dates.value_counts()
    return tuple((day.isoformat(), int(counts.get(day, 0))) for day in labels)


def _top_mask(mask_counts) -> int | None:
    ranked = [(count, -mask, mask) for mask, count in mask_counts if count]
    return max(ranked)[2] if ranked else None


def _recent_rows(data: pd.DataFrame):
    for _, row in data.tail(RECENT_ROWS).iloc[::-1].iterrows():
        stamp = row["stamp_local"]
        yield {
            "time": "" if pd.isna(stamp) else stamp.strftime("%m-%d %H:%M"),
            "full_time": "" if pd.isna(stamp) else stamp.strftime("%Y-%m-%d %H:%M"),
            "text": _display_text(row["text"]),
            "mask": "" if str(row["mask_id"]) == "" else str(row["mask_id"]),
            "bytes": "" if str(row["bytes"]) == "" else str(row["bytes"]),
            "success": bool(row["success_flag"]),
        }


def _display_text(value) -> str:
    text = "" if pd.isna(value) else str(value)
    if not text:
        return "(empty)"
    return text.replace("\r", "\\r").replace("\n", "\\n").replace("\t", " ")


def _iso(value) -> str:
    if value is None or pd.isna(value):
        return ""
    return value.isoformat(timespec="seconds")
