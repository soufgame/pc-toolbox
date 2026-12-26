"""Orchestrateur du diagnostic, de l'analyse et du nettoyage complet."""

from __future__ import annotations

import threading
import time
from typing import Callable, Iterable, Sequence

from cleaner.config import DISK_TARGET_DRIVE
from cleaner.models import (
    CleanReport,
    ModuleCleanResult,
    ModuleScanResult,
    ProgressEvent,
    ScanReport,
)
from cleaner.modules import (
    CleanerModule,
    OldInstallersModule,
    RecycleBinModule,
    TempFilesModule,
)
from cleaner.system_info import get_disk_status

EventCallback = Callable[[ProgressEvent], None]


def build_default_modules() -> list[CleanerModule]:
    """Construit la liste par défaut des modules de nettoyage sûrs."""
    return [
        RecycleBinModule(),
        TempFilesModule(),
        OldInstallersModule(),
    ]


class CleanerEngine:
    """Coordonne l'analyse et le nettoyage des modules et mesure le gain réel."""

    def __init__(
        self,
        modules: Sequence[CleanerModule] | None = None,
        disk_drive: str = DISK_TARGET_DRIVE,
    ) -> None:
        self._modules: list[CleanerModule] = (
            list(modules) if modules is not None else build_default_modules()
        )
        self._disk_drive = disk_drive

    @property
    def modules(self) -> list[CleanerModule]:
        return list(self._modules)

    def scan_all(
        self,
        progress_cb: EventCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ScanReport:
        start = time.monotonic()
        disk_status = get_disk_status(self._disk_drive)
        results: list[ModuleScanResult] = []
        total_steps = max(1, len(self._modules))

        for index, module in enumerate(self._modules):
            if cancel_event and cancel_event.is_set():
                break

            def _emit_module_msg(msg: str, mod_id: str = module.module_id, idx: int = index) -> None:
                if progress_cb:
                    progress_cb(
                        ProgressEvent(
                            kind="progress",
                            message=msg,
                            current=idx,
                            total=total_steps,
                            module_id=mod_id,
                        )
                    )

            _emit_module_msg(f"Vérification : {module.display_name}…")
            try:
                res = module.scan(
                    progress_cb=_emit_module_msg,
                    cancel_event=cancel_event,
                )
            except Exception:
                res = ModuleScanResult(
                    module_id=module.module_id,
                    display_name=module.display_name,
                    description=module.description,
                    item_count=0,
                    estimated_bytes=0,
                    reassuring_note=module.reassuring_note,
                    error="Cette catégorie n'a pas pu être vérifiée.",
                    selected_by_default=False,
                )
            results.append(res)

            if progress_cb:
                progress_cb(
                    ProgressEvent(
                        kind="progress",
                        message=f"Vérification terminée : {module.display_name}",
                        current=index + 1,
                        total=total_steps,
                        module_id=module.module_id,
                    )
                )

        total_items = sum(r.item_count for r in results)
        total_bytes = sum(r.estimated_bytes for r in results)
        return ScanReport(
            disk_status=disk_status,
            modules=results,
            total_items=total_items,
            total_estimated_bytes=total_bytes,
            duration_seconds=max(0.0, time.monotonic() - start),
        )

    def clean_all(
        self,
        selected_module_ids: Iterable[str] | None = None,
        progress_cb: EventCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> CleanReport:
        start = time.monotonic()
        disk_before = get_disk_status(self._disk_drive)

        if selected_module_ids is None:
            targets = list(self._modules)
        else:
            selected_set = set(selected_module_ids)
            targets = [m for m in self._modules if m.module_id in selected_set]

        results: list[ModuleCleanResult] = []
        total_steps = max(1, len(targets))

        for index, module in enumerate(targets):
            if cancel_event and cancel_event.is_set():
                break

            def _emit_module_msg(msg: str, mod_id: str = module.module_id, idx: int = index) -> None:
                if progress_cb:
                    progress_cb(
                        ProgressEvent(
                            kind="progress",
                            message=msg,
                            current=idx,
                            total=total_steps,
                            module_id=mod_id,
                        )
                    )

            _emit_module_msg(f"Nettoyage : {module.display_name}…")
            try:
                res = module.clean(
                    progress_cb=_emit_module_msg,
                    cancel_event=cancel_event,
                )
            except Exception:
                res = ModuleCleanResult(
                    module_id=module.module_id,
                    display_name=module.display_name,
                    deleted_count=0,
                    skipped_count=0,
                    freed_bytes=0,
                    error="Cette catégorie n'a pas pu être nettoyée complètement.",
                )
            results.append(res)

            if progress_cb:
                progress_cb(
                    ProgressEvent(
                        kind="progress",
                        message=f"Terminé : {module.display_name}",
                        current=index + 1,
                        total=total_steps,
                        module_id=module.module_id,
                    )
                )

        disk_after = get_disk_status(self._disk_drive)
        total_deleted = sum(r.deleted_count for r in results)
        total_skipped = sum(r.skipped_count for r in results)
        reported_freed = sum(r.freed_bytes for r in results)
        real_gain = max(0, disk_after.free_bytes - disk_before.free_bytes)

        return CleanReport(
            disk_before=disk_before,
            disk_after=disk_after,
            modules=results,
            total_deleted=total_deleted,
            total_skipped=total_skipped,
            reported_freed_bytes=reported_freed,
            real_disk_gain_bytes=real_gain,
            duration_seconds=max(0.0, time.monotonic() - start),
        )
