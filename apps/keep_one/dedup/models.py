"""Modèles de données (dataclasses) pour photo-dedup."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


@dataclass(frozen=True, slots=True)
class PhotoFile:
    """Représente un fichier photo ou vidéo analysé."""

    path: Path
    size_bytes: int
    mtime: float
    sha256: str = ""

    def with_hash(self, digest: str) -> PhotoFile:
        """Retourne une copie enrichie de l'empreinte calculée."""
        return PhotoFile(
            path=self.path,
            size_bytes=self.size_bytes,
            mtime=self.mtime,
            sha256=digest,
        )


@dataclass(frozen=True, slots=True)
class DuplicateGroup:
    """Groupe de fichiers strictement identiques."""

    digest: str
    size_bytes: int
    files: tuple[PhotoFile, ...]
    keep_path: Path

    @property
    def copy_count(self) -> int:
        return len(self.files)

    @property
    def duplicate_paths(self) -> tuple[Path, ...]:
        """Chemins des copies pouvant être envoyées à la corbeille."""
        return tuple(f.path for f in self.files if f.path != self.keep_path)

    @property
    def reclaimable_bytes(self) -> int:
        """Espace disque récupérable si l'on ne garde que la copie choisie."""
        return self.size_bytes * len(self.duplicate_paths)


@dataclass(frozen=True, slots=True)
class ScanReport:
    """Résultat d'une analyse de dossier."""

    root_dir: Path
    groups: tuple[DuplicateGroup, ...]
    total_files_scanned: int
    candidate_files_checked: int
    skipped_errors: int = 0
    cancelled: bool = False

    @property
    def total_duplicates(self) -> int:
        return sum(len(group.duplicate_paths) for group in self.groups)

    @property
    def total_reclaimable_bytes(self) -> int:
        return sum(group.reclaimable_bytes for group in self.groups)


@dataclass(frozen=True, slots=True)
class CleanReport:
    """Résultat d'une opération de nettoyage (envoi vers la corbeille)."""

    moved_count: int
    reclaimed_bytes: int
    skipped_unsafe: int = 0
    skipped_errors: int = 0
    kept_protected: int = 0
    cancelled: bool = False
    moved_paths: tuple[Path, ...] = field(default_factory=tuple)


EventKind = Literal[
    "status",
    "progress",
    "scan_done",
    "clean_done",
    "error",
]


@dataclass(frozen=True, slots=True)
class ProgressEvent:
    """Message léger envoyé du thread de travail vers l'interface Tkinter."""

    kind: EventKind
    message: str = ""
    current: int = 0
    total: int = 0
    scan_report: ScanReport | None = None
    clean_report: CleanReport | None = None
