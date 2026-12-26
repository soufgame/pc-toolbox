"""Configuration et constantes de l'application pc-cleaner."""

from __future__ import annotations

import ctypes
import os
import sys
import tempfile
from pathlib import Path

APP_NAME = "Mon PC propre"
APP_SUBTITLE = "Nettoyage simple et sans risque pour votre ordinateur"

OLD_INSTALLER_DAYS = 30
SECONDS_PER_DAY = 86_400
INSTALLER_EXTENSIONS: tuple[str, ...] = (".exe", ".msi")

DISK_TARGET_DRIVE = "C:\\"
DISK_OK_THRESHOLD_PCT = 70.0
DISK_WARN_THRESHOLD_PCT = 85.0

POLL_INTERVAL_MS = 100

WINDOWS_TEMP_DIR = Path(r"C:\Windows\Temp")

# GUID Windows des dossiers connus
_FOLDERID_DOWNLOADS = "{374DE290-123F-4565-9164-39C4925E467B}"
_KNOWN_PERSONAL_FOLDER_GUIDS: tuple[str, ...] = (
    "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",  # Documents
    "{33E28130-4E1E-4676-835A-98395C3BC3BB}",  # Pictures / Images
    "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",  # Desktop / Bureau
    "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}",  # Videos / Vidéos
    "{4BD8D571-6D19-48D3-BE97-422220080E43}",  # Music / Musique
)

_PERSONAL_FOLDER_NAMES: tuple[str, ...] = (
    "Documents",
    "Pictures",
    "Images",
    "Desktop",
    "Bureau",
    "Videos",
    "Vidéos",
    "Music",
    "Musique",
)


def _get_windows_known_folder(guid_str: str) -> Path | None:
    """Interroge SHGetKnownFolderPath sur Windows pour gérer les dossiers déplacés."""
    if sys.platform != "win32":
        return None
    try:
        from uuid import UUID

        class _GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", ctypes.c_uint32),
                ("Data2", ctypes.c_uint16),
                ("Data3", ctypes.c_uint16),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        guid_obj = UUID(guid_str)
        raw = guid_obj.bytes_le
        guid_struct = _GUID.from_buffer_copy(raw)

        path_ptr = ctypes.c_wchar_p()
        shell32 = ctypes.windll.shell32
        ole32 = ctypes.windll.ole32
        hr = shell32.SHGetKnownFolderPath(
            ctypes.byref(guid_struct),
            0,
            None,
            ctypes.byref(path_ptr),
        )
        try:
            if hr == 0 and path_ptr.value:
                return Path(path_ptr.value)
        finally:
            if path_ptr.value:
                ole32.CoTaskMemFree(path_ptr)
    except (OSError, AttributeError, ValueError):
        return None
    return None


def get_forbidden_dirs() -> list[Path]:
    """Retourne les dossiers personnels qu'il est strictement interdit de toucher."""
    candidates: list[Path] = []
    home = Path.home()
    for name in _PERSONAL_FOLDER_NAMES:
        candidates.append(home / name)
    for guid in _KNOWN_PERSONAL_FOLDER_GUIDS:
        known = _get_windows_known_folder(guid)
        if known is not None:
            candidates.append(known)

    seen: set[Path] = set()
    result: list[Path] = []
    for path in candidates:
        try:
            resolved = path.resolve()
        except (OSError, RuntimeError, ValueError):
            continue
        if resolved not in seen:
            seen.add(resolved)
            result.append(resolved)
    return result


def get_temp_dirs() -> list[Path]:
    """Retourne la liste blanche dédupliquée des dossiers temporaires autorisés."""
    raw_candidates: list[Path] = []
    env_temp = os.environ.get("TEMP")
    if env_temp:
        raw_candidates.append(Path(env_temp))
    else:
        raw_candidates.append(Path(tempfile.gettempdir()))

    raw_candidates.append(WINDOWS_TEMP_DIR)

    forbidden = get_forbidden_dirs()
    home = Path.home().resolve()
    system_root_raw = os.environ.get("SystemRoot") or r"C:\Windows"
    system_root = Path(system_root_raw).resolve()

    seen: set[Path] = set()
    allowed: list[Path] = []
    for candidate in raw_candidates:
        try:
            resolved = candidate.resolve()
        except (OSError, RuntimeError, ValueError):
            continue
        if resolved in seen:
            continue
        if not resolved.exists() or not resolved.is_dir():
            continue
        # Refuser les racines système critiques et le dossier utilisateur lui-même
        if resolved.parent == resolved or resolved == home or resolved == system_root:
            continue
        if any(resolved == f or resolved.is_relative_to(f) for f in forbidden):
            continue
        seen.add(resolved)
        allowed.append(resolved)
    return allowed


def get_downloads_dir() -> Path | None:
    """Retourne le dossier Téléchargements vérifié, ou None s'il est introuvable/invalide."""
    candidate = _get_windows_known_folder(_FOLDERID_DOWNLOADS) or (Path.home() / "Downloads")
    try:
        resolved = candidate.resolve()
        home = Path.home().resolve()
    except (OSError, RuntimeError, ValueError):
        return None
    if not resolved.exists() or not resolved.is_dir():
        return None
    if resolved.parent == resolved or resolved == home:
        return None
    for forbidden in get_forbidden_dirs():
        if resolved == forbidden or resolved.is_relative_to(forbidden):
            return None
    return resolved
