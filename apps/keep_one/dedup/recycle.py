"""Envoi sécurisé des fichiers vers la Corbeille Windows via ctypes."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path

from .safety import is_safe_path

# Constantes Win32 SHFileOperationW
FO_DELETE = 0x0003
FOF_SILENT = 0x0004
FOF_NOCONFIRMATION = 0x0010
FOF_ALLOWUNDO = 0x0040
FOF_NOERRORUI = 0x0400

_DEFAULT_RECYCLE_FLAGS = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI


class _SHFILEOPSTRUCTW_64(ctypes.Structure):
    """Structure SHFILEOPSTRUCTW avec alignement natif pour Windows 64 bits."""

    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", wintypes.WORD),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]


class _SHFILEOPSTRUCTW_32(ctypes.Structure):
    """Structure SHFILEOPSTRUCTW alignée sur 1 octet pour Windows 32 bits."""

    _pack_ = 1
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR),
        ("fFlags", wintypes.WORD),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", wintypes.LPCWSTR),
    ]


_SHFILEOPSTRUCTW = (
    _SHFILEOPSTRUCTW_32 if ctypes.sizeof(ctypes.c_void_p) == 4 else _SHFILEOPSTRUCTW_64
)


def _normalize_windows_path(path: Path) -> str:
    """Prépare un chemin absolu propre compatible avec SHFileOperationW."""
    raw = str(path.resolve(strict=False))
    if raw.startswith("\\\\?\\UNC\\"):
        return "\\\\" + raw[8:]
    if raw.startswith("\\\\?\\"):
        return raw[4:]
    return raw


def send_to_recycle_bin(target: Path, allowed_root: Path) -> bool:
    """Envoie un fichier unique dans la Corbeille Windows sans suppression définitive.

    Par sécurité absolue :
    - Vérifie à nouveau ``is_safe_path(target, allowed_root)``.
    - Refuse les dossiers et les fichiers inexistants.
    - Utilise exclusivement ``SHFileOperationW`` avec ``FOF_ALLOWUNDO``
      (aucun repli vers ``os.remove`` / ``os.unlink``).
    - Ignore silencieusement les fichiers verrouillés (``PermissionError``, ``OSError``).

    Returns:
        ``True`` si le fichier a bien été déplacé vers la Corbeille, ``False`` sinon.
    """
    if os.name != "nt":
        return False

    try:
        target_path = Path(target)
        root_path = Path(allowed_root)

        if not is_safe_path(target_path, root_path):
            return False

        if not target_path.exists() or not target_path.is_file():
            return False

        normalized = _normalize_windows_path(target_path)
        # SHFileOperationW exige une chaîne terminée par un double caractère nul.
        double_null_path = f"{normalized}\0\0"

        operation = _SHFILEOPSTRUCTW()
        operation.hwnd = None
        operation.wFunc = FO_DELETE
        operation.pFrom = double_null_path
        operation.pTo = None
        operation.fFlags = _DEFAULT_RECYCLE_FLAGS
        operation.fAnyOperationsAborted = False
        operation.hNameMappings = None
        operation.lpszProgressTitle = None

        shell32 = ctypes.windll.shell32
        shell32.SHFileOperationW.argtypes = [ctypes.POINTER(_SHFILEOPSTRUCTW)]
        shell32.SHFileOperationW.restype = ctypes.c_int

        result = shell32.SHFileOperationW(ctypes.byref(operation))
        if result != 0 or operation.fAnyOperationsAborted:
            return False

        return True
    except (PermissionError, OSError):
        return False
