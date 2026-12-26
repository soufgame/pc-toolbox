"""Parcours non récursif (pile explicite) et pré-filtrage par taille exacte."""

from __future__ import annotations

import os
import threading
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

from .config import IGNORED_DIRS, SUPPORTED_EXTENSIONS
from .models import PhotoFile
from .safety import is_link_or_reparse_point

ScanProgressCallback = Callable[[int], None]


def scan_and_group_by_size(
    root_dir: Path,
    extensions: frozenset[str] = SUPPORTED_EXTENSIONS,
    ignored_dirs: frozenset[str] = IGNORED_DIRS,
    cancel_event: threading.Event | None = None,
    on_progress: ScanProgressCallback | None = None,
    progress_every: int = 100,
) -> tuple[dict[int, list[PhotoFile]], int, int, bool]:
    """Parcourt ``root_dir`` avec ``os.scandir()`` et une pile explicite.

    Seuls les fichiers dont la taille exacte est partagée par au moins 2 fichiers
    sont retournés afin d'éviter des lectures inutiles.

    Returns:
        Un tuple ``(groupes_par_taille, total_scannés, erreurs_ignorées, annulé)``.
    """
    root_path = Path(root_dir).resolve(strict=False)
    by_size: dict[int, list[PhotoFile]] = defaultdict(list)

    stack: list[Path] = [root_path]
    visited_dirs: set[Path] = set()
    total_scanned = 0
    skipped_errors = 0
    cancelled = False

    while stack:
        if cancel_event is not None and cancel_event.is_set():
            cancelled = True
            break

        current_dir = stack.pop()
        if current_dir in visited_dirs:
            continue
        visited_dirs.add(current_dir)

        try:
            with os.scandir(current_dir) as entries:
                for entry in entries:
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled = True
                        break

                    try:
                        entry_path = Path(entry.path)
                        if entry.is_symlink() or is_link_or_reparse_point(entry_path):
                            continue

                        if entry.is_dir(follow_symlinks=False):
                            if entry.name.lower() in ignored_dirs:
                                continue
                            stack.append(entry_path)
                            continue

                        if not entry.is_file(follow_symlinks=False):
                            continue

                        ext = os.path.splitext(entry.name)[1].lower()
                        if ext not in extensions:
                            continue

                        stat_info = entry.stat(follow_symlinks=False)
                        size_bytes = stat_info.st_size
                        total_scanned += 1

                        if on_progress is not None and total_scanned % progress_every == 0:
                            on_progress(total_scanned)

                        # Les fichiers vides (0 octet) ne sont pas des photos valides
                        if size_bytes <= 0:
                            continue

                        by_size[size_bytes].append(
                            PhotoFile(
                                path=entry_path,
                                size_bytes=size_bytes,
                                mtime=stat_info.st_mtime,
                            )
                        )
                    except (PermissionError, OSError):
                        skipped_errors += 1
                        continue
        except (PermissionError, OSError):
            skipped_errors += 1
            continue

    if on_progress is not None:
        on_progress(total_scanned)

    # Pré-filtrage intelligent : on ne conserve que les tailles présentes au moins 2 fois
    candidates: dict[int, list[PhotoFile]] = {
        size: files for size, files in by_size.items() if len(files) >= 2
    }
    return candidates, total_scanned, skipped_errors, cancelled
