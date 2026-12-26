"""Garde-fous de sécurité absolue pour protéger les fichiers de l'utilisateur."""

from __future__ import annotations

import os
import stat
from collections.abc import Iterable
from pathlib import Path

from .models import DuplicateGroup

# Attribut Windows désignant un point de réanalyse (lien symbolique, jonction NTFS, etc.)
_FILE_ATTRIBUTE_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)


def is_link_or_reparse_point(path: Path) -> bool:
    """Retourne True si le chemin est un lien symbolique ou une jonction NTFS."""
    try:
        if path.is_symlink():
            return True
        if os.name == "nt":
            st = os.lstat(path)
            attrs = getattr(st, "st_file_attributes", 0)
            if attrs & _FILE_ATTRIBUTE_REPARSE_POINT:
                return True
        else:
            if os.path.islink(path):
                return True
    except (PermissionError, OSError):
        # Par prudence, si on ne peut pas vérifier, on considère le chemin non sûr.
        return True
    return False


def is_safe_path(target: Path, allowed_root: Path) -> bool:
    """Vérifie qu'un chemin cible est strictement contenu dans ``allowed_root``.

    Règles appliquées :
    - Refuse tout lien symbolique ou point de réanalyse (sur la cible et ses parents
      situés sous ``allowed_root``).
    - Refuse tout chemin qui, après résolution, sort de ``allowed_root``
      (protection contre ``..``, jonctions, liens symboliques détournés).
    - Refuse de cibler ``allowed_root`` lui-même.
    """
    try:
        target_path = Path(target)
        root_path = Path(allowed_root)

        if is_link_or_reparse_point(target_path):
            return False

        resolved_root = root_path.resolve(strict=False)
        resolved_target = target_path.resolve(strict=False)

        if resolved_target == resolved_root:
            return False

        if not resolved_target.is_relative_to(resolved_root):
            return False

        # Vérifie également qu'aucun dossier parent intermédiaire sous allowed_root
        # n'est un lien symbolique ou une jonction.
        try:
            rel_parts = target_path.relative_to(root_path).parts
        except ValueError:
            rel_parts = resolved_target.relative_to(resolved_root).parts
            current = resolved_root
            for part in rel_parts[:-1]:
                current = current / part
                if is_link_or_reparse_point(current):
                    return False
        else:
            current = root_path
            for part in rel_parts[:-1]:
                current = current / part
                if is_link_or_reparse_point(current):
                    return False

        return True
    except (PermissionError, OSError, ValueError):
        return False


def filter_safe_deletions_for_group(
    group: DuplicateGroup,
    requested_paths: Iterable[Path] | None = None,
    allowed_root: Path | None = None,
) -> tuple[list[Path], int]:
    """Garantit la règle d'or inviolable : toujours conserver au moins 1 copie.

    Args:
        group: Le groupe de doublons à nettoyer.
        requested_paths: Sous-ensemble optionnel de chemins demandés à supprimer.
            Si None, tous les chemins autres que ``group.keep_path`` sont candidats.
        allowed_root: Si fourni, chaque chemin doit en plus passer ``is_safe_path``.

    Returns:
        Un tuple ``(chemins_autorisés, nombre_refusés_pour_protection)``.
    """
    if len(group.files) < 2:
        return [], 0

    group_paths = [f.path for f in group.files]
    group_path_set = set(group_paths)

    if requested_paths is None:
        candidates = [p for p in group_paths if p != group.keep_path]
    else:
        seen: set[Path] = set()
        candidates = []
        for p in requested_paths:
            if p in group_path_set and p not in seen:
                seen.add(p)
                candidates.append(p)

    # Protection absolue de la copie désignée comme originale si elle fait partie du groupe
    protected_refusals = 0
    filtered: list[Path] = []
    for path in candidates:
        if path == group.keep_path:
            protected_refusals += 1
            continue
        if allowed_root is not None and not is_safe_path(path, allowed_root):
            protected_refusals += 1
            continue
        filtered.append(path)

    # Double verrou indépendant : quoi qu'il arrive, le nombre de fichiers restants
    # dans ce groupe doit être strictement supérieur ou égal à 1.
    max_deletable = max(0, len(group.files) - 1)
    if len(filtered) > max_deletable:
        excess = len(filtered) - max_deletable
        protected_refusals += excess
        filtered = filtered[:max_deletable]

    return filtered, protected_refusals


def ensure_at_least_one_copy_remains(
    group: DuplicateGroup,
    paths_to_delete: Iterable[Path],
) -> bool:
    """Vérifie qu'après suppression de ``paths_to_delete``, au moins 1 copie subsiste."""
    delete_set = set(paths_to_delete)
    remaining = [f for f in group.files if f.path not in delete_set]
    return len(remaining) >= 1
