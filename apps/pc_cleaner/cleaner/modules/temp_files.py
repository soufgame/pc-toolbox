"""Module de nettoyage sécurisé des fichiers temporaires autorisés."""

from __future__ import annotations

import os
import stat
import threading
import time
from pathlib import Path
from typing import Sequence

from cleaner.config import get_temp_dirs
from cleaner.models import ModuleCleanResult, ModuleScanResult
from cleaner.modules.base import CleanerModule, ProgressCallback
from cleaner.safety import is_reparse_point, is_safe_path, safe_remove_empty_dir

_PROGRESS_INTERVAL_SECONDS = 0.12


class TempFilesModule(CleanerModule):
    """Analyse et supprime sans risque les fichiers temporaires non verrouillés."""

    module_id = "temp_files"
    display_name = "Fichiers temporaires"
    description = "Petits fichiers inutiles laissés par vos programmes après utilisation."
    reassuring_note = "Les fichiers encore utiles à l'ordinateur sont ignorés automatiquement."
    selected_by_default = True

    def __init__(self, target_dirs: Sequence[Path] | None = None) -> None:
        self._explicit_dirs = list(target_dirs) if target_dirs is not None else None

    def _get_roots(self) -> list[Path]:
        candidates = (
            self._explicit_dirs if self._explicit_dirs is not None else get_temp_dirs()
        )
        seen: set[Path] = set()
        roots: list[Path] = []
        for candidate in candidates:
            try:
                resolved = Path(candidate).resolve()
            except (OSError, RuntimeError, ValueError):
                continue
            if resolved in seen or not resolved.exists() or not resolved.is_dir():
                continue
            if resolved.parent == resolved:
                continue
            seen.add(resolved)
            roots.append(resolved)
        return roots

    def scan(
        self,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ModuleScanResult:
        item_count = 0
        total_bytes = 0
        last_report = 0.0

        if progress_cb:
            progress_cb("Recherche des fichiers temporaires inutiles…")

        for root in self._get_roots():
            if cancel_event and cancel_event.is_set():
                break

            for dirpath, dirnames, filenames in os.walk(
                root, topdown=True, followlinks=False, onerror=lambda _err: None
            ):
                if cancel_event and cancel_event.is_set():
                    break

                current_dir = Path(dirpath)
                # Ne jamais descendre dans un lien symbolique ou une jonction
                dirnames[:] = [
                    d
                    for d in dirnames
                    if is_safe_path(current_dir / d, root)
                    and not is_reparse_point(current_dir / d)
                ]

                for name in filenames:
                    if cancel_event and cancel_event.is_set():
                        break

                    file_path = current_dir / name
                    if not is_safe_path(file_path, root) or is_reparse_point(file_path):
                        continue

                    try:
                        st = os.lstat(file_path)
                        if not stat.S_ISREG(st.st_mode):
                            continue
                        item_count += 1
                        total_bytes += int(st.st_size)
                    except (PermissionError, OSError):
                        continue

                    now = time.monotonic()
                    if progress_cb and now - last_report >= _PROGRESS_INTERVAL_SECONDS:
                        progress_cb(
                            f"Analyse des fichiers temporaires… ({item_count} trouvés)"
                        )
                        last_report = now

        return ModuleScanResult(
            module_id=self.module_id,
            display_name=self.display_name,
            description=self.description,
            item_count=item_count,
            estimated_bytes=total_bytes,
            reassuring_note=self.reassuring_note,
            selected_by_default=self.selected_by_default,
        )

    def clean(
        self,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ModuleCleanResult:
        deleted_count = 0
        skipped_count = 0
        freed_bytes = 0
        last_report = 0.0

        if progress_cb:
            progress_cb("Nettoyage des fichiers temporaires…")

        for root in self._get_roots():
            if cancel_event and cancel_event.is_set():
                break

            # Parcours topdown d'abord pour élaguer les liens/jonctions en sécurité
            safe_dirs_postorder: list[Path] = []
            for dirpath, dirnames, filenames in os.walk(
                root, topdown=True, followlinks=False, onerror=lambda _err: None
            ):
                if cancel_event and cancel_event.is_set():
                    break

                current_dir = Path(dirpath)
                dirnames[:] = [
                    d
                    for d in dirnames
                    if is_safe_path(current_dir / d, root)
                    and not is_reparse_point(current_dir / d)
                ]
                if current_dir != root and is_safe_path(current_dir, root):
                    safe_dirs_postorder.append(current_dir)

                for name in filenames:
                    if cancel_event and cancel_event.is_set():
                        break

                    file_path = current_dir / name
                    if not is_safe_path(file_path, root) or is_reparse_point(file_path):
                        continue

                    try:
                        st = os.lstat(file_path)
                        if not stat.S_ISREG(st.st_mode):
                            continue
                        file_size = int(st.st_size)
                    except (PermissionError, OSError):
                        skipped_count += 1
                        continue

                    try:
                        file_path.unlink()
                        deleted_count += 1
                        freed_bytes += file_size
                    except (PermissionError, OSError):
                        # Fichier verrouillé par Windows ou un programme actif : ignoré
                        skipped_count += 1

                    now = time.monotonic()
                    if progress_cb and now - last_report >= _PROGRESS_INTERVAL_SECONDS:
                        progress_cb(
                            f"Nettoyage des fichiers temporaires… ({deleted_count} supprimés)"
                        )
                        last_report = now

            # Supprimer les sous-dossiers devenus vides (du plus profond vers la racine)
            for subdir in reversed(safe_dirs_postorder):
                if cancel_event and cancel_event.is_set():
                    break
                safe_remove_empty_dir(subdir, root)

        return ModuleCleanResult(
            module_id=self.module_id,
            display_name=self.display_name,
            deleted_count=deleted_count,
            skipped_count=skipped_count,
            freed_bytes=freed_bytes,
        )
