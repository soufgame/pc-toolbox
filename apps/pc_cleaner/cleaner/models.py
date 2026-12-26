"""Structures de données (dataclasses) partagées entre le moteur et l'interface."""

from __future__ import annotations

from dataclasses import dataclass, field


def format_size(num_bytes: int) -> str:
    """Formate une taille en Ko, Mo ou Go dans un français simple."""
    value = max(0, int(num_bytes))
    if value == 0:
        return "0 Ko"
    kb = value / 1024
    if kb < 1:
        return "1 Ko"
    if kb < 1024:
        return f"{kb:.0f} Ko"
    mb = kb / 1024
    if mb < 1024:
        formatted = f"{mb:.1f}" if mb < 10 else f"{mb:.0f}"
        return f"{formatted.replace('.', ',')} Mo"
    gb = mb / 1024
    return f"{gb:.1f}".replace(".", ",") + " Go"


@dataclass(frozen=True)
class DiskStatus:
    """État de l'espace de stockage principal de l'ordinateur."""

    drive: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    used_percent: float
    level: str  # "ok", "warning", "critical"
    label: str
    advice: str


@dataclass(frozen=True)
class ModuleScanResult:
    """Résultat de l'analyse d'une catégorie de nettoyage."""

    module_id: str
    display_name: str
    description: str
    item_count: int
    estimated_bytes: int
    reassuring_note: str = ""
    error: str | None = None
    selected_by_default: bool = True


@dataclass(frozen=True)
class ModuleCleanResult:
    """Résultat du nettoyage d'une catégorie."""

    module_id: str
    display_name: str
    deleted_count: int
    skipped_count: int
    freed_bytes: int
    error: str | None = None


@dataclass(frozen=True)
class ScanReport:
    """Rapport complet retourné après une analyse."""

    disk_status: DiskStatus
    modules: list[ModuleScanResult] = field(default_factory=list)
    total_items: int = 0
    total_estimated_bytes: int = 0
    duration_seconds: float = 0.0


@dataclass(frozen=True)
class CleanReport:
    """Rapport complet retourné après un nettoyage."""

    disk_before: DiskStatus
    disk_after: DiskStatus
    modules: list[ModuleCleanResult] = field(default_factory=list)
    total_deleted: int = 0
    total_skipped: int = 0
    reported_freed_bytes: int = 0
    real_disk_gain_bytes: int = 0
    duration_seconds: float = 0.0


@dataclass(frozen=True)
class ProgressEvent:
    """Événement envoyé par le thread de travail vers l'interface via queue.Queue."""

    kind: str  # "progress", "scan_done", "clean_done", "error"
    message: str
    current: int = 0
    total: int = 0
    module_id: str | None = None
    payload: object | None = None
