"""Scan de dossiers, noms sans collision et conversion par lot."""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional, Sequence

from .engine import ConvertOptions, convert_image, extension_for, is_supported

OUTPUT_SUBDIR = "converted"
ProgressCallback = Callable[[int, int, Path], None]


@dataclass
class BatchResult:
    """Bilan d'un lot."""

    total: int
    successes: list[tuple[Path, Path]] = field(default_factory=list)
    errors: list[tuple[Path, str]] = field(default_factory=list)
    cancelled: bool = False

    @property
    def output_dirs(self) -> list[Path]:
        return sorted({destination.parent for _, destination in self.successes})


def scan_folder(
    folder: Path, recursive: bool = False, cancel: Optional[threading.Event] = None
) -> list[Path]:
    """Liste les images d'un dossier. Les sous-dossiers « converted » sont ignorés."""
    found: list[Path] = []
    for root, dirs, files in os.walk(folder):
        if cancel is not None and cancel.is_set():
            break
        if recursive:
            dirs[:] = [d for d in dirs if d.lower() != OUTPUT_SUBDIR]
        else:
            dirs.clear()
        found.extend(p for p in (Path(root, name) for name in files) if is_supported(p))
    return sorted(found, key=lambda p: str(p).lower())


def unique_path(directory: Path, stem: str, extension: str) -> Path:
    """Renvoie un chemin libre en ajoutant _1, _2, etc. si nécessaire."""
    candidate = directory / f"{stem}{extension}"
    index = 1
    while candidate.exists():
        candidate = directory / f"{stem}_{index}{extension}"
        index += 1
    return candidate


def _convert_one(source: Path, directory: Path, options: ConvertOptions) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    while True:
        destination = unique_path(directory, source.stem, extension_for(options.output_format))
        try:
            convert_image(source, destination, options)
            return destination
        except FileExistsError:  # créé entre-temps par un autre programme
            continue


def run_batch(
    files: Sequence[Path],
    options: ConvertOptions,
    output_dir: Optional[Path] = None,
    on_progress: Optional[ProgressCallback] = None,
    cancel: Optional[threading.Event] = None,
) -> BatchResult:
    """Convertit les fichiers un à un. `output_dir=None` : sous-dossier converted/."""
    result = BatchResult(total=len(files))
    for done, source in enumerate(files, start=1):
        if cancel is not None and cancel.is_set():
            result.cancelled = True
            break
        try:
            directory = output_dir or source.parent / OUTPUT_SUBDIR
            result.successes.append((source, _convert_one(source, directory, options)))
        except Exception as exc:  # une image défectueuse n'arrête pas le lot
            result.errors.append((source, f"{type(exc).__name__} : {exc}"))
        if on_progress is not None:
            on_progress(done, result.total, source)
    return result


def start_batch(
    files: Iterable[Path],
    options: ConvertOptions,
    output_dir: Optional[Path],
    on_progress: ProgressCallback,
    on_done: Callable[[BatchResult], None],
) -> tuple[threading.Thread, threading.Event]:
    """Lance le lot dans un thread. Les callbacks sont appelés depuis ce thread.

    Renvoie le thread et l'événement d'annulation (effective entre deux images).
    """
    items = list(files)
    cancel = threading.Event()

    def worker() -> None:
        on_done(run_batch(items, options, output_dir, on_progress, cancel))

    thread = threading.Thread(target=worker, name="img_convert-batch")
    thread.start()
    return thread, cancel
