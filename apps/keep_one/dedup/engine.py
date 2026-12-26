"""Orchestrateur principal : détection, choix de la copie à garder et nettoyage."""

from __future__ import annotations

import threading
from collections import defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path

from .config import KEEP_NEWEST, KEEP_OLDEST, SUPPORTED_EXTENSIONS, VALID_KEEP_POLICIES
from .hasher import compute_sha256_streaming
from .models import CleanReport, DuplicateGroup, PhotoFile, ProgressEvent, ScanReport
from .recycle import send_to_recycle_bin
from .safety import (
    ensure_at_least_one_copy_remains,
    filter_safe_deletions_for_group,
    is_link_or_reparse_point,
    is_safe_path,
)
from .scanner import scan_and_group_by_size

EventCallback = Callable[[ProgressEvent], None]
FileDeleter = Callable[[Path, Path], bool]


def select_keep_path(
    files: Sequence[PhotoFile],
    keep_policy: str = KEEP_NEWEST,
) -> Path:
    """Choisit la copie originale à conserver dans un groupe.

    En cas d'égalité de date, le chemin alphabétique sert de départage stable
    afin de garantir un résultat prévisible.
    """
    if not files:
        raise ValueError("Impossible de choisir une copie dans un groupe vide.")
    if keep_policy not in VALID_KEEP_POLICIES:
        raise ValueError(f"Politique de conservation invalide : {keep_policy}")

    if keep_policy == KEEP_OLDEST:
        chosen = min(files, key=lambda item: (item.mtime, str(item.path).lower()))
    else:
        # KEEP_NEWEST par défaut
        chosen = max(files, key=lambda item: (item.mtime, str(item.path).lower()))
    return chosen.path


def apply_keep_policy(
    groups: Sequence[DuplicateGroup],
    keep_policy: str = KEEP_NEWEST,
) -> tuple[DuplicateGroup, ...]:
    """Met à jour la copie conservée de chaque groupe sans refaire d'analyse."""
    updated: list[DuplicateGroup] = []
    for group in groups:
        new_keep = select_keep_path(group.files, keep_policy=keep_policy)
        updated.append(
            DuplicateGroup(
                digest=group.digest,
                size_bytes=group.size_bytes,
                files=group.files,
                keep_path=new_keep,
            )
        )
    return tuple(updated)


def override_group_keep(group: DuplicateGroup, keep_path: Path) -> DuplicateGroup:
    """Permet de changer la copie conservée tout en vérifiant qu'elle appartient au groupe."""
    valid_paths = {f.path for f in group.files}
    if keep_path not in valid_paths:
        raise ValueError("Le fichier choisi ne fait pas partie de ce groupe.")
    return DuplicateGroup(
        digest=group.digest,
        size_bytes=group.size_bytes,
        files=group.files,
        keep_path=keep_path,
    )


def scan_duplicates(
    root_dir: Path,
    keep_policy: str = KEEP_NEWEST,
    extensions: frozenset[str] = SUPPORTED_EXTENSIONS,
    cancel_event: threading.Event | None = None,
    on_event: EventCallback | None = None,
) -> ScanReport:
    """Recherche les photos et vidéos strictement identiques dans ``root_dir``.

    Procède en deux étapes rapides et économes en mémoire :
    1. Parcours du dossier et pré-regroupement par taille exacte.
    2. Comparaison complète du contenu uniquement pour les fichiers de même taille.
    """
    if keep_policy not in VALID_KEEP_POLICIES:
        raise ValueError(f"Politique de conservation invalide : {keep_policy}")

    resolved_root = Path(root_dir).resolve(strict=False)
    if not resolved_root.exists() or not resolved_root.is_dir():
        raise FileNotFoundError(f"Dossier introuvable : {resolved_root}")

    if on_event is not None:
        on_event(ProgressEvent(kind="status", message="Recherche de vos photos et vidéos..."))

    def _on_scan_progress(count: int) -> None:
        if on_event is not None:
            on_event(
                ProgressEvent(
                    kind="status",
                    message=f"{count} fichiers repérés...",
                )
            )

    by_size, total_scanned, skipped_errors, cancelled = scan_and_group_by_size(
        root_dir=resolved_root,
        extensions=extensions,
        cancel_event=cancel_event,
        on_progress=_on_scan_progress,
    )

    if cancelled:
        return ScanReport(
            root_dir=resolved_root,
            groups=(),
            total_files_scanned=total_scanned,
            candidate_files_checked=0,
            skipped_errors=skipped_errors,
            cancelled=True,
        )

    candidates: list[PhotoFile] = []
    for files in by_size.values():
        candidates.extend(files)

    total_candidates = len(candidates)
    if total_candidates == 0:
        return ScanReport(
            root_dir=resolved_root,
            groups=(),
            total_files_scanned=total_scanned,
            candidate_files_checked=0,
            skipped_errors=skipped_errors,
            cancelled=False,
        )

    if on_event is not None:
        on_event(
            ProgressEvent(
                kind="status",
                message="Comparaison des fichiers qui se ressemblent...",
                current=0,
                total=total_candidates,
            )
        )

    by_size_and_digest: dict[tuple[int, str], list[PhotoFile]] = defaultdict(list)
    checked = 0

    for photo in candidates:
        if cancel_event is not None and cancel_event.is_set():
            cancelled = True
            break

        digest = compute_sha256_streaming(photo.path, cancel_event=cancel_event)
        checked += 1

        if on_event is not None and (checked % 5 == 0 or checked == total_candidates):
            on_event(
                ProgressEvent(
                    kind="progress",
                    message=f"Vérification en cours ({checked} sur {total_candidates})...",
                    current=checked,
                    total=total_candidates,
                )
            )

        if digest is None:
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                break
            skipped_errors += 1
            continue

        by_size_and_digest[(photo.size_bytes, digest)].append(photo.with_hash(digest))

    if cancelled:
        return ScanReport(
            root_dir=resolved_root,
            groups=(),
            total_files_scanned=total_scanned,
            candidate_files_checked=checked,
            skipped_errors=skipped_errors,
            cancelled=True,
        )

    groups: list[DuplicateGroup] = []
    for (size_bytes, digest), matched_files in by_size_and_digest.items():
        if len(matched_files) < 2:
            continue
        sorted_files = tuple(
            sorted(matched_files, key=lambda item: (item.mtime, str(item.path).lower()))
        )
        keep_path = select_keep_path(sorted_files, keep_policy=keep_policy)
        groups.append(
            DuplicateGroup(
                digest=digest,
                size_bytes=size_bytes,
                files=sorted_files,
                keep_path=keep_path,
            )
        )

    # Les groupes permettant de libérer le plus d'espace apparaissent en premier
    groups.sort(key=lambda g: g.reclaimable_bytes, reverse=True)

    return ScanReport(
        root_dir=resolved_root,
        groups=tuple(groups),
        total_files_scanned=total_scanned,
        candidate_files_checked=checked,
        skipped_errors=skipped_errors,
        cancelled=False,
    )


def _is_original_still_present(keep_path: Path, allowed_root: Path) -> bool:
    """Vérifie que la copie originale à garder est toujours présente et saine."""
    try:
        if not is_safe_path(keep_path, allowed_root):
            return False
        if is_link_or_reparse_point(keep_path):
            return False
        return keep_path.exists() and keep_path.is_file()
    except (PermissionError, OSError):
        return False


def clean_duplicates(
    groups: Sequence[DuplicateGroup],
    allowed_root: Path,
    requested_deletions: dict[str, Sequence[Path]] | None = None,
    cancel_event: threading.Event | None = None,
    on_event: EventCallback | None = None,
    deleter: FileDeleter | None = None,
) -> CleanReport:
    """Envoie les copies en double à la Corbeille Windows en toute sécurité.

    Garanties inviolables :
    - Au moins 1 copie originale est toujours conservée par groupe.
    - Chaque fichier est validé par ``is_safe_path(target, allowed_root)``.
    - Si la copie originale n'est plus présente sur le disque, le groupe entier
      est laissé intact.
    - Les erreurs de permission ou fichiers verrouillés sont ignorés silencieusement.
    """
    resolved_root = Path(allowed_root).resolve(strict=False)
    move_fn: FileDeleter = deleter if deleter is not None else send_to_recycle_bin

    # Pré-calcul du plan de nettoyage vérifié
    planned: list[tuple[DuplicateGroup, list[Path]]] = []
    skipped_unsafe = 0
    kept_protected = 0

    for group in groups:
        if len(group.files) < 2:
            continue

        requested = (
            requested_deletions.get(group.digest)
            if requested_deletions is not None
            else None
        )

        if not _is_original_still_present(group.keep_path, resolved_root):
            kept_protected += len(group.files)
            continue

        safe_paths, refused = filter_safe_deletions_for_group(
            group=group,
            requested_paths=requested,
            allowed_root=resolved_root,
        )
        skipped_unsafe += refused

        if not ensure_at_least_one_copy_remains(group, safe_paths):
            kept_protected += 1
            continue

        if safe_paths:
            planned.append((group, safe_paths))

    total_to_move = sum(len(paths) for _, paths in planned)
    moved_count = 0
    reclaimed_bytes = 0
    skipped_errors = 0
    cancelled = False
    moved_paths: list[Path] = []
    processed = 0

    if on_event is not None:
        on_event(
            ProgressEvent(
                kind="status",
                message="Envoi des doubles vers la Corbeille...",
                current=0,
                total=total_to_move,
            )
        )

    for group, paths in planned:
        if cancel_event is not None and cancel_event.is_set():
            cancelled = True
            break

        for target in paths:
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                break

            processed += 1

            # Dernière ligne de défense juste avant l'appel système
            if target == group.keep_path or not _is_original_still_present(
                group.keep_path, resolved_root
            ):
                kept_protected += 1
                continue

            if not is_safe_path(target, resolved_root):
                skipped_unsafe += 1
                continue

            try:
                success = bool(move_fn(target, resolved_root))
            except (PermissionError, OSError):
                success = False

            if success:
                moved_count += 1
                reclaimed_bytes += group.size_bytes
                moved_paths.append(target)
            else:
                skipped_errors += 1

            if on_event is not None:
                on_event(
                    ProgressEvent(
                        kind="progress",
                        message=f"Déplacement vers la Corbeille ({processed} sur {total_to_move})...",
                        current=processed,
                        total=total_to_move,
                    )
                )

    return CleanReport(
        moved_count=moved_count,
        reclaimed_bytes=reclaimed_bytes,
        skipped_unsafe=skipped_unsafe,
        skipped_errors=skipped_errors,
        kept_protected=kept_protected,
        cancelled=cancelled,
        moved_paths=tuple(moved_paths),
    )
