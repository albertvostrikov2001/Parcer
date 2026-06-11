"""Pydantic schemas for task creation."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class TaskCreateData(BaseModel):
    title: str = "Parsing task"
    keywords: list[str] = Field(default_factory=list)
    negative_keywords: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    period_days: int | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    speed_mode: str = "cautious"
    require_russian: bool = False
    russian_threshold: float = 0.3
    require_phone: bool = False
    require_username: bool = False
    source_types: list[str] = Field(default_factory=list)
    parse_comments: bool = True

    def filters_dict(self) -> dict:
        return {
            "require_russian": self.require_russian,
            "russian_threshold": self.russian_threshold,
            "require_phone": self.require_phone,
            "require_username": self.require_username,
            "source_types": self.source_types,
            "parse_comments": self.parse_comments,
        }
