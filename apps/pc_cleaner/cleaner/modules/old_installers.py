"""Module de détection et suppression des anciens fichiers d'installation."""

from __future__ import annotations

import os
import stat
import threading
import time
from pathlib import Path
from typing import Sequence

from cleaner.config import (
    INSTALLER_EXTENSIONS,
    OLD_INSTALLER_DAYS,
    SECONDS_PER_DAY,
    get_downloads_dir,
)
from cleaner.models import ModuleCleanResult, ModuleScanResult
from cleaner.modules.base import CleanerModule, ProgressCallback
from cleaner.safety import is_reparse_point, is_safe_path


class OldInstallersModule(CleanerModule):
    """Repère les fichiers d'installation (.exe/.msi) de plus de 30 jours dans Téléchargements."""

    module_id = "old_installers"
    display_name = "Anciens installateurs"
    description = "Fichiers d'installation téléchargés il y a plus de 30 jours."
    reassuring_note = "Vos documents, photos, vidéos et musiques ne sont jamais touchés."
    selected_by_default = True

    def __init__(
        self,
        downloads_dir: Path | None = None,
        max_age_days: int = OLD_INSTALLER_DAYS,
        extensions: Sequence[str] = INSTALLER_EXTENSIONS,
        now: float | None = None,
    ) -> None:
        self._explicit_dir = Path(downloads_dir) if downloads_dir is not None else None
        self._max_age_days = max(1, int(max_age_days))
        self._extensions = tuple(ext.lower() for ext in extensions)
        self._now = now

    def _get_root(self) -> Path | None:
        candidate = (
            self._explicit_dir if self._explicit_dir is not None else get_downloads_dir()
        )
        if candidate is None:
            return None
        try:
            resolved = candidate.resolve()
        except (OSError, RuntimeError, ValueError):
            return None
        if not resolved.exists() or not resolved.is_dir():
            return None
        if resolved.parent == resolved:
            return None
        return resolved

    def _collect_eligible_files(self, root: Path) -> list[tuple[Path, int]]:
        """Liste uniquement les fichiers directs de `root` correspondant aux critères."""
        now_ts = self._now if self._now is not None else time.time()
        min_age_seconds = self._max_age_days * SECONDS_PER_DAY
        eligible: list[tuple[Path, int]] = []

        try:
            with os.scandir(root) as entries:
                for entry in entries:
                    file_path = Path(entry.path)
                    if not is_safe_path(file_path, root) or is_reparse_point(file_path):
                        continue

                    try:
                        # Ne jamais entrer dans les sous-dossiers pour protéger
                        # les programmes portables extraits par l'utilisateur.
                        st = os.lstat(file_path)
                        if not stat.S_ISREG(st.st_mode):
                            continue
                    except (PermissionError, OSError):
                        continue

                    if file_path.suffix.lower() not in self._extensions:
                        continue

                    age_seconds = now_ts - float(st.st_mtime)
                    if age_seconds >= min_age_seconds:
                        eligible.append((file_path, int(st.st_size)))
        except (PermissionError, OSError):
            return []

        return eligible

    def scan(
        self,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ModuleScanResult:
        if cancel_event and cancel_event.is_set():
            return self._build_scan_result(0, 0)

        if progress_cb:
            progress_cb("Recherche des anciens fichiers d'installation…")

        root = self._get_root()
        if root is None:
            return self._build_scan_result(0, 0)

        eligible = self._collect_eligible_files(root)
        total_bytes = sum(size for _, size in eligible)
        return self._build_scan_result(len(eligible), total_bytes)

    def clean(
        self,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ModuleCleanResult:
        deleted_count = 0
        skipped_count = 0
        freed_bytes = 0

        if progress_cb:
            progress_cb("Suppression des anciens fichiers d'installation…")

        root = self._get_root()
        if root is None:
            return ModuleCleanResult(
                module_id=self.module_id,
                display_name=self.display_name,
                deleted_count=0,
                skipped_count=0,
                freed_bytes=0,
            )

        for file_path, file_size in self._collect_eligible_files(root):
            if cancel_event and cancel_event.is_set():
                break
            if not is_safe_path(file_path, root) or is_reparse_point(file_path):
                continue

            try:
                file_path.unlink()
                deleted_count += 1
                freed_bytes += file_size
            except (PermissionError, OSError):
                skipped_count += 1

        return ModuleCleanResult(
            module_id=self.module_id,
            display_name=self.display_name,
            deleted_count=deleted_count,
            skipped_count=skipped_count,
            freed_bytes=freed_bytes,
        )

    def _build_scan_result(self, item_count: int, total_bytes: int) -> ModuleScanResult:
        return ModuleScanResult(
            module_id=self.module_id,
            display_name=self.display_name,
            description=self.description,
            item_count=item_count,
            estimated_bytes=total_bytes,
            reassuring_note=self.reassuring_note,
            selected_by_default=self.selected_by_default,
        )
