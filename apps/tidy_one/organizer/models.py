"""Typed result objects shared by the engine, worker and UI."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

@dataclass
class MoveRecord:
    source: str
    destination: str
    category: str
    size: int = 0

    def to_dict(self):
        return {"source": self.source, "destination": self.destination,
                "category": self.category, "size": self.size}

    @classmethod
    def from_dict(cls, data):
        return cls(source=data["source"], destination=data["destination"],
                   category=data.get("category", ""), size=int(data.get("size", 0)))

@dataclass
class OrganizeReport:
    root: str
    moved: list[MoveRecord] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    dry_run: bool = False

    @property
    def moved_count(self):
        return len(self.moved)

@dataclass
class UndoReport:
    restored: list[MoveRecord] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def restored_count(self):
        return len(self.restored)

@dataclass
class ProgressEvent:
    phase: str
    current: int = 0
    total: int = 0
    message: str = ""
    result: Optional[object] = None
