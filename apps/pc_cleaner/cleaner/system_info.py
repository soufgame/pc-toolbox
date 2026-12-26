"""Diagnostic simple de l'espace de stockage principal (C:\\)."""

from __future__ import annotations

import shutil
from pathlib import Path

from cleaner.config import (
    DISK_OK_THRESHOLD_PCT,
    DISK_TARGET_DRIVE,
    DISK_WARN_THRESHOLD_PCT,
)
from cleaner.models import DiskStatus


def get_disk_status(drive: str = DISK_TARGET_DRIVE) -> DiskStatus:
    """Lit l'espace libre/utilisé via shutil.disk_usage() et le classe en 3 niveaux."""
    selected_drive = drive
    try:
        usage = shutil.disk_usage(selected_drive)
    except OSError:
        fallback = Path.home().anchor or "/"
        selected_drive = fallback
        try:
            usage = shutil.disk_usage(selected_drive)
        except OSError:
            return DiskStatus(
                drive=selected_drive,
                total_bytes=0,
                used_bytes=0,
                free_bytes=0,
                used_percent=0.0,
                level="ok",
                label="Impossible de lire l'espace disponible",
                advice="Vous pouvez quand même lancer une analyse sans risque.",
            )

    total = int(usage.total)
    used = int(usage.used)
    free = int(usage.free)
    used_percent = (used / total * 100.0) if total > 0 else 0.0

    if used_percent < DISK_OK_THRESHOLD_PCT:
        level = "ok"
        label = "Votre ordinateur a encore beaucoup de place"
        advice = "Tout va bien. Un petit nettoyage aide à le garder fluide."
    elif used_percent < DISK_WARN_THRESHOLD_PCT:
        level = "warning"
        label = "L'espace de votre ordinateur commence à se remplir"
        advice = "Un nettoyage simple est conseillé pour éviter les ralentissements."
    else:
        level = "critical"
        label = "Votre ordinateur est presque plein"
        advice = "Faire de la place maintenant va l'aider à mieux fonctionner."

    return DiskStatus(
        drive=selected_drive,
        total_bytes=total,
        used_bytes=used,
        free_bytes=free,
        used_percent=used_percent,
        level=level,
        label=label,
        advice=advice,
    )
