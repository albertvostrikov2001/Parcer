"""Small filesystem helpers."""

from __future__ import annotations

import csv
import io


def read_text_lines(content: bytes | str) -> list[str]:
    """Decode uploaded bytes and split into stripped, non-empty lines."""
    text = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else content
    return [line.strip() for line in text.splitlines() if line.strip()]


def read_csv_first_column(content: bytes | str) -> list[str]:
    """Read the first column of a CSV file (header tolerated)."""
    text = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else content
    rows: list[str] = []
    reader = csv.reader(io.StringIO(text))
    for row in reader:
        if not row:
            continue
        value = row[0].strip()
        if value:
            rows.append(value)
    return rows


def human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"
