"""Safe preview, organization and undo operations."""
from pathlib import Path
from datetime import datetime, timezone
import os
from .config import CATEGORIES, IGNORED_DIRS, APP_FOLDER_NAME
from .models import MoveRecord, OrganizeReport, UndoReport, ProgressEvent
from .safety import is_safe_path, is_ignorable_file, resolve_collision
from .history import load_history, save_history

def classify_file(path):
    """Return category for a known extension, otherwise None."""
    suffix = Path(path).suffix.lower()
    for category, extensions in CATEGORIES.items():
        if suffix in extensions:
            return category
    return None

def _iter_candidates(root):
    base = Path(root).resolve(strict=True)
    for current, dirs, filenames in os.walk(base, topdown=True, followlinks=False):
        current_path = Path(current)
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS
                   and not (current_path / d).is_symlink()]
        # Do not recurse into the generated category folders.
        dirs[:] = [d for d in dirs if d not in CATEGORIES]
        for filename in filenames:
            path = current_path / filename
            if path.is_symlink() or is_ignorable_file(path):
                continue
            if not is_safe_path(path, base):
                continue
            category = classify_file(path)
            if category:
                yield path, category

def preview_organize(root, progress_callback=None):
    base = Path(root).resolve(strict=True)
    if not base.is_dir():
        raise NotADirectoryError(str(base))
    candidates = list(_iter_candidates(base))
    planned = []
    reserved = set()
    for source, category in candidates:
        target_dir = base / category
        target = target_dir / source.name
        index = 1
        while target.exists() or str(target).casefold() in reserved:
            target = target_dir / f"{source.stem} ({index}){source.suffix}"
            index += 1
        reserved.add(str(target).casefold())
        planned.append(MoveRecord(str(source), str(target), category, source.stat().st_size))
        if progress_callback:
            progress_callback(ProgressEvent("preview", len(planned), len(candidates),
                                            f"Analyse : {source.name}"))
    return planned

def organize_folder(root, progress_callback=None):
    base = Path(root).resolve(strict=True)
    report = OrganizeReport(root=str(base))
    planned = preview_organize(base)
    total = len(planned)
    for number, item in enumerate(planned, 1):
        source, intended = Path(item.source), Path(item.destination)
        try:
            if not is_safe_path(source, base) or not is_safe_path(intended, base):
                raise ValueError("Chemin hors du dossier sélectionné")
            if not source.is_file() or source.is_symlink():
                report.skipped.append(f"{source}: fichier absent ou lien symbolique")
                continue
            intended.parent.mkdir(parents=True, exist_ok=True)
            destination = resolve_collision(intended)
            if not is_safe_path(destination, base):
                raise ValueError("Destination non autorisée")
            os.replace(source, destination)
            report.moved.append(MoveRecord(str(source), str(destination), item.category, item.size))
        except (OSError, ValueError) as exc:
            report.errors.append(f"{source}: {exc}")
        if progress_callback:
            progress_callback(ProgressEvent("organize", number, total,
                                            f"Classement : {source.name}"))
    if report.moved:
        sessions = load_history(base)
        sessions.append({
            "created_at": datetime.now(timezone.utc).isoformat(),
            "moves": [record.to_dict() for record in report.moved],
        })
        save_history(base, sessions)
    return report

def undo_last_organize(root, progress_callback=None):
    base = Path(root).resolve(strict=True)
    report = UndoReport()
    sessions = load_history(base)
    if not sessions:
        return report
    session = sessions[-1]
    moves = session.get("moves", [])
    total = len(moves)
    for number, raw in enumerate(reversed(moves), 1):
        try:
            record = MoveRecord.from_dict(raw)
            source, destination = Path(record.source), Path(record.destination)
            if not is_safe_path(source, base) or not is_safe_path(destination, base):
                raise ValueError("Chemin hors du dossier sélectionné")
            if not destination.is_file() or destination.is_symlink():
                report.skipped.append(f"{destination}: fichier déplacé introuvable")
            elif source.exists():
                report.skipped.append(f"{source}: le chemin d'origine est déjà occupé")
            else:
                source.parent.mkdir(parents=True, exist_ok=True)
                os.replace(destination, source)
                report.restored.append(record)
        except (OSError, ValueError, KeyError) as exc:
            report.errors.append(str(exc))
        if progress_callback:
            progress_callback(ProgressEvent("undo", number, total,
                                            f"Restauration : {Path(raw.get('source', '')).name}"))
    # Retain only records that could not be restored, so another undo can retry safely.
    remaining = []
    for raw in moves:
        dest = Path(raw.get("destination", ""))
        if dest.exists():
            remaining.append(raw)
    if remaining:
        session["moves"] = remaining
        sessions[-1] = session
    else:
        sessions.pop()
    save_history(base, sessions)
    return report
