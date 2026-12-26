"""Module de gestion de la Corbeille Windows via ctypes (SHQueryRecycleBinW / SHEmptyRecycleBinW)."""

from __future__ import annotations

import ctypes
import sys
import threading
from ctypes import wintypes
from typing import Callable

from cleaner.models import ModuleCleanResult, ModuleScanResult
from cleaner.modules.base import CleanerModule, ProgressCallback

# Drapeaux Windows pour vider la Corbeille silencieusement (sans double boîte système)
SHERB_NOCONFIRMATION = 0x00000001
SHERB_NOPROGRESSUI = 0x00000002
SHERB_NOSOUND = 0x00000004

_S_OK = 0
# E_UNEXPECTED (0x8000FFFF) retourné par Windows quand la Corbeille est déjà vide
_E_UNEXPECTED = -2147418113


class SHQUERYRBINFO(ctypes.Structure):
    """Structure Windows attendue par SHQueryRecycleBinW."""

    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("i64Size", ctypes.c_int64),
        ("i64NumItems", ctypes.c_int64),
    ]


def _default_query_recycle_bin(root_path: str | None) -> tuple[int, int]:
    """Interroge la Corbeille via shell32.SHQueryRecycleBinW."""
    if sys.platform != "win32":
        return 0, 0

    shell32 = ctypes.windll.shell32
    query_fn = shell32.SHQueryRecycleBinW
    query_fn.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(SHQUERYRBINFO)]
    query_fn.restype = ctypes.c_long

    info = SHQUERYRBINFO()
    info.cbSize = ctypes.sizeof(SHQUERYRBINFO)

    hr = int(query_fn(root_path, ctypes.byref(info)))
    if hr != _S_OK:
        raise OSError(f"Impossible de lire la Corbeille (code {hr:#x}).")
    return max(0, int(info.i64NumItems)), max(0, int(info.i64Size))


def _default_empty_recycle_bin(root_path: str | None) -> int:
    """Vide la Corbeille via shell32.SHEmptyRecycleBinW et retourne le code HRESULT."""
    if sys.platform != "win32":
        return _S_OK

    shell32 = ctypes.windll.shell32
    empty_fn = shell32.SHEmptyRecycleBinW
    empty_fn.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.DWORD]
    empty_fn.restype = ctypes.c_long

    flags = SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND
    return int(empty_fn(None, root_path, flags))


class RecycleBinModule(CleanerModule):
    """Analyse et vide les éléments déjà placés dans la Corbeille."""

    module_id = "recycle_bin"
    display_name = "Corbeille"
    description = "Éléments que vous avez déjà supprimés mais qui prennent encore de la place."
    reassuring_note = "Vous avez déjà choisi de mettre ces fichiers de côté."
    selected_by_default = True

    def __init__(
        self,
        root_path: str | None = None,
        query_fn: Callable[[str | None], tuple[int, int]] | None = None,
        empty_fn: Callable[[str | None], int] | None = None,
    ) -> None:
        self._root_path = root_path
        self._query_fn = query_fn or _default_query_recycle_bin
        self._empty_fn = empty_fn or _default_empty_recycle_bin

    def scan(
        self,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ModuleScanResult:
        if cancel_event and cancel_event.is_set():
            return self._empty_scan_result()

        if progress_cb:
            progress_cb("Vérification de la Corbeille…")

        try:
            item_count, total_size = self._query_fn(self._root_path)
            return ModuleScanResult(
                module_id=self.module_id,
                display_name=self.display_name,
                description=self.description,
                item_count=max(0, int(item_count)),
                estimated_bytes=max(0, int(total_size)),
                reassuring_note=self.reassuring_note,
                selected_by_default=self.selected_by_default,
            )
        except (PermissionError, OSError):
            return ModuleScanResult(
                module_id=self.module_id,
                display_name=self.display_name,
                description=self.description,
                item_count=0,
                estimated_bytes=0,
                reassuring_note=self.reassuring_note,
                error="La Corbeille n'a pas pu être vérifiée pour le moment.",
                selected_by_default=False,
            )

    def clean(
        self,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ModuleCleanResult:
        if cancel_event and cancel_event.is_set():
            return ModuleCleanResult(
                module_id=self.module_id,
                display_name=self.display_name,
                deleted_count=0,
                skipped_count=0,
                freed_bytes=0,
            )

        if progress_cb:
            progress_cb("Vidage de la Corbeille…")

        try:
            before_count, before_size = self._query_fn(self._root_path)
        except (PermissionError, OSError):
            return ModuleCleanResult(
                module_id=self.module_id,
                display_name=self.display_name,
                deleted_count=0,
                skipped_count=0,
                freed_bytes=0,
                error="La Corbeille n'a pas pu être lue pour le moment.",
            )

        if before_count <= 0 and before_size <= 0:
            return ModuleCleanResult(
                module_id=self.module_id,
                display_name=self.display_name,
                deleted_count=0,
                skipped_count=0,
                freed_bytes=0,
            )

        try:
            hr = self._empty_fn(self._root_path)
        except (PermissionError, OSError):
            return ModuleCleanResult(
                module_id=self.module_id,
                display_name=self.display_name,
                deleted_count=0,
                skipped_count=before_count,
                freed_bytes=0,
                error="Certains éléments de la Corbeille n'ont pas pu être supprimés.",
            )

        if hr == _E_UNEXPECTED:
            return ModuleCleanResult(
                module_id=self.module_id,
                display_name=self.display_name,
                deleted_count=0,
                skipped_count=0,
                freed_bytes=0,
            )

        if hr != _S_OK:
            return ModuleCleanResult(
                module_id=self.module_id,
                display_name=self.display_name,
                deleted_count=0,
                skipped_count=before_count,
                freed_bytes=0,
                error="La Corbeille n'a pas pu être vidée complètement.",
            )

        return ModuleCleanResult(
            module_id=self.module_id,
            display_name=self.display_name,
            deleted_count=before_count,
            skipped_count=0,
            freed_bytes=before_size,
        )

    def _empty_scan_result(self) -> ModuleScanResult:
        return ModuleScanResult(
            module_id=self.module_id,
            display_name=self.display_name,
            description=self.description,
            item_count=0,
            estimated_bytes=0,
            reassuring_note=self.reassuring_note,
            selected_by_default=self.selected_by_default,
        )
