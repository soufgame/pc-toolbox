"""Exécution asynchrone (thread daemon + queue.Queue) pour garder l'interface fluide."""

from __future__ import annotations

import queue
import threading
from collections.abc import Sequence
from pathlib import Path

from .config import KEEP_NEWEST
from .engine import clean_duplicates, scan_duplicates
from .models import DuplicateGroup, ProgressEvent


class DedupWorker:
    """Pilote les opérations longues hors du thread principal de Tkinter."""

    def __init__(self) -> None:
        self._events: queue.Queue[ProgressEvent] = queue.Queue()
        self._cancel_event: threading.Event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def cancel(self) -> None:
        """Demande l'arrêt en douceur de la tâche en cours."""
        self._cancel_event.set()

    def drain_events(self) -> list[ProgressEvent]:
        """Récupère sans bloquer tous les messages en attente."""
        collected: list[ProgressEvent] = []
        while True:
            try:
                collected.append(self._events.get_nowait())
            except queue.Empty:
                break
        return collected

    def start_scan(self, root_dir: Path, keep_policy: str = KEEP_NEWEST) -> bool:
        """Lance l'analyse dans un thread daemon."""
        if self.is_running:
            return False

        self._cancel_event = threading.Event()
        self._clear_queue()

        def _runner() -> None:
            try:
                report = scan_duplicates(
                    root_dir=root_dir,
                    keep_policy=keep_policy,
                    cancel_event=self._cancel_event,
                    on_event=self._events.put,
                )
                self._events.put(ProgressEvent(kind="scan_done", scan_report=report))
            except (PermissionError, OSError, FileNotFoundError, ValueError) as exc:
                self._events.put(
                    ProgressEvent(
                        kind="error",
                        message=f"Impossible d'analyser ce dossier : {exc}",
                    )
                )
            except Exception:
                self._events.put(
                    ProgressEvent(
                        kind="error",
                        message="Une erreur inattendue est survenue pendant la recherche.",
                    )
                )

        self._thread = threading.Thread(
            target=_runner,
            name="photo-dedup-scan",
            daemon=True,
        )
        self._thread.start()
        return True

    def start_clean(
        self,
        groups: Sequence[DuplicateGroup],
        allowed_root: Path,
    ) -> bool:
        """Lance l'envoi vers la Corbeille dans un thread daemon."""
        if self.is_running:
            return False

        self._cancel_event = threading.Event()
        self._clear_queue()
        groups_snapshot = tuple(groups)

        def _runner() -> None:
            try:
                report = clean_duplicates(
                    groups=groups_snapshot,
                    allowed_root=allowed_root,
                    cancel_event=self._cancel_event,
                    on_event=self._events.put,
                )
                self._events.put(ProgressEvent(kind="clean_done", clean_report=report))
            except (PermissionError, OSError, ValueError):
                self._events.put(
                    ProgressEvent(
                        kind="error",
                        message="Le nettoyage n'a pas pu aller jusqu'au bout. Vos fichiers sont protégés.",
                    )
                )
            except Exception:
                self._events.put(
                    ProgressEvent(
                        kind="error",
                        message="Une erreur inattendue est survenue pendant le nettoyage.",
                    )
                )

        self._thread = threading.Thread(
            target=_runner,
            name="photo-dedup-clean",
            daemon=True,
        )
        self._thread.start()
        return True

    def _clear_queue(self) -> None:
        while True:
            try:
                self._events.get_nowait()
            except queue.Empty:
                break
