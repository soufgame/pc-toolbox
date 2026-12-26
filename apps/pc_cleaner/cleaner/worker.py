"""Exécution asynchrone (thread daemon + queue.Queue) pour garder l'interface fluide."""

from __future__ import annotations

import queue
import threading
from typing import Iterable

from cleaner.engine import CleanerEngine
from cleaner.models import ProgressEvent


class CleanerWorker:
    """Lance l'analyse et le nettoyage dans un thread daemon sans bloquer Tkinter."""

    def __init__(self, engine: CleanerEngine | None = None) -> None:
        self._engine = engine or CleanerEngine()
        self.event_queue: queue.Queue[ProgressEvent] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._cancel_event = threading.Event()
        self._lock = threading.Lock()

    @property
    def is_busy(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def start_scan(self) -> bool:
        """Démarre une analyse complète en arrière-plan. Retourne False si déjà occupé."""
        return self._start_task(self._run_scan, name="pc-cleaner-scan")

    def start_clean(self, selected_module_ids: Iterable[str]) -> bool:
        """Démarre un nettoyage des catégories choisies en arrière-plan."""
        selected = list(selected_module_ids)
        return self._start_task(
            lambda cancel: self._run_clean(selected, cancel),
            name="pc-cleaner-clean",
        )

    def cancel(self) -> None:
        """Demande l'arrêt propre de la tâche en cours."""
        self._cancel_event.set()

    def drain_events(self) -> list[ProgressEvent]:
        """Récupère sans bloquer tous les événements en attente dans la file."""
        events: list[ProgressEvent] = []
        while True:
            try:
                events.append(self.event_queue.get_nowait())
            except queue.Empty:
                break
        return events

    def _start_task(self, target_fn, name: str) -> bool:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            self._cancel_event = threading.Event()
            cancel_event = self._cancel_event
            self._thread = threading.Thread(
                target=target_fn,
                args=(cancel_event,),
                name=name,
                daemon=True,
            )
            self._thread.start()
            return True

    def _run_scan(self, cancel_event: threading.Event) -> None:
        try:
            report = self._engine.scan_all(
                progress_cb=self.event_queue.put,
                cancel_event=cancel_event,
            )
            self.event_queue.put(
                ProgressEvent(
                    kind="scan_done",
                    message="Analyse terminée.",
                    current=len(report.modules),
                    total=max(1, len(report.modules)),
                    payload=report,
                )
            )
        except Exception:
            self.event_queue.put(
                ProgressEvent(
                    kind="error",
                    message="Une erreur inattendue est survenue pendant l'analyse.",
                )
            )

    def _run_clean(
        self,
        selected_module_ids: list[str],
        cancel_event: threading.Event,
    ) -> None:
        try:
            report = self._engine.clean_all(
                selected_module_ids=selected_module_ids,
                progress_cb=self.event_queue.put,
                cancel_event=cancel_event,
            )
            self.event_queue.put(
                ProgressEvent(
                    kind="clean_done",
                    message="Nettoyage terminé.",
                    current=len(report.modules),
                    total=max(1, len(report.modules)),
                    payload=report,
                )
            )
        except Exception:
            self.event_queue.put(
                ProgressEvent(
                    kind="error",
                    message="Une erreur inattendue est survenue pendant le nettoyage.",
                )
            )
