"""Filesystem safety helpers. Operations are restricted to the chosen root."""
import os
from pathlib import Path
from .config import IGNORED_DIRS, IGNORED_FILES

def is_safe_path(path, root):
    """Return True only when path resolves inside root (root itself is allowed)."""
    try:
        base = Path(root).resolve(strict=True)
        candidate = Path(path).resolve(strict=False)
        return os.path.commonpath((str(base), str(candidate))) == str(base)
    except (OSError, ValueError, RuntimeError):
        return False

def is_ignorable_file(path):
    p = Path(path)
    if p.name.lower() in {name.lower() for name in IGNORED_FILES}:
        return True
    # Hidden files are intentionally excluded to avoid moving app/config state.
    if p.name.startswith("."):
        return True
    return any(part in IGNORED_DIRS for part in p.parts)

def resolve_collision(destination):
    """Return destination if free, otherwise a deterministic ' (n)' variant."""
    destination = Path(destination)
    if not destination.exists():
        return destination
    stem, suffix = destination.stem, destination.suffix
    index = 1
    while True:
        candidate = destination.with_name(f"{stem} ({index}){suffix}")
        if not candidate.exists():
            return candidate
        index += 1
