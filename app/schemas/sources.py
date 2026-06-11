"""Pydantic schemas for source ingestion results."""

from __future__ import annotations

from pydantic import BaseModel


class SourceParseSummary(BaseModel):
    valid_count: int
    invalid_count: int
    invalid_lines: list[str] = []
