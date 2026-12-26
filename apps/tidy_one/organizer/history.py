"""Atomic JSON history storage."""
import json
import os
import tempfile
from pathlib import Path
from .config import HISTORY_FILENAME

def history_path(root):
    return Path(root) / HISTORY_FILENAME

def load_history(root):
    path = history_path(root)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []

def save_history(root, sessions):
    path = history_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".tidyone-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(sessions, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

def delete_history(root):
    path = history_path(root)
    if path.exists():
        path.unlink()
        return True
    return False
