"""Garde-fous de sécurité empêchant toute suppression hors de la liste blanche."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Iterable


def is_reparse_point(path: Path) -> bool:
    """Détecte les liens symboliques et jonctions NTFS pour éviter de les suivre."""
    try:
        if path.is_symlink():
            return True
        st = os.lstat(path)
        attrs = getattr(st, "st_file_attributes", 0)
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
        return bool(attrs & reparse_flag)
    except (PermissionError, OSError):
        # En cas de doute ou d'accès refusé, ne pas traiter comme sûr.
        return True


def is_safe_path(
    target: Path | str,
    allowed_root: Path | str,
    *,
    allow_root: bool = False,
) -> bool:
    """Vérifie strictement que `target` se trouve à l'intérieur de `allowed_root`.

    Empêche la traversée de répertoire (`..`), les attaques de préfixe de chemin
    et les liens pointant hors de la zone autorisée.
    """
    try:
        resolved_root = Path(allowed_root).resolve()
        resolved_target = Path(target).resolve()
    except (OSError, RuntimeError, ValueError):
        return False

    # Refuser toute racine de lecteur (ex: C:\)
    if resolved_root.parent == resolved_root:
        return False

    if not allow_root and resolved_target == resolved_root:
        return False

    return resolved_target.is_relative_to(resolved_root)


def is_forbidden_path(target: Path | str, forbidden_dirs: Iterable[Path]) -> bool:
    """Retourne True si `target` correspond à ou se trouve dans un dossier interdit."""
    try:
        resolved_target = Path(target).resolve()
    except (OSError, RuntimeError, ValueError):
        return True

    for forbidden in forbidden_dirs:
        try:
            resolved_forbidden = Path(forbidden).resolve()
        except (OSError, RuntimeError, ValueError):
            continue
        if resolved_target == resolved_forbidden or resolved_target.is_relative_to(
            resolved_forbidden
        ):
            return True
    return False


def safe_remove_file(target: Path, allowed_root: Path) -> tuple[bool, int]:
    """Supprime un fichier uniquement s'il passe tous les garde-fous.

    Retourne `(supprimé, taille_en_octets)`. Les erreurs de permission ou de
    verrouillage Windows sont ignorées silencieusement.
    """
    if not is_safe_path(target, allowed_root):
        return False, 0
    if is_reparse_point(target):
        return False, 0

    try:
        st = os.lstat(target)
        if not stat.S_ISREG(st.st_mode):
            return False, 0
        file_size = int(st.st_size)
        target.unlink()
        return True, file_size
    except (PermissionError, OSError):
        return False, 0


def safe_remove_empty_dir(target: Path, allowed_root: Path) -> bool:
    """Supprime un sous-dossier vide uniquement s'il est dans `allowed_root`."""
    if not is_safe_path(target, allowed_root):
        return False
    if is_reparse_point(target):
        return False

    try:
        target.rmdir()
        return True
    except (PermissionError, OSError):
        return False
