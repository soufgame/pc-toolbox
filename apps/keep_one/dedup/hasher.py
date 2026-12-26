"""Calcul d'empreinte SHA-256 en streaming avec tampon fixe de 8 Ko."""

from __future__ import annotations

import hashlib
import threading
from pathlib import Path

from .config import BUFFER_SIZE


def compute_sha256_streaming(
    file_path: Path,
    buffer_size: int = BUFFER_SIZE,
    cancel_event: threading.Event | None = None,
) -> str | None:
    """Calcule le SHA-256 d'un fichier en lecture continue à faible empreinte RAM.

    Utilise un ``bytearray`` fixe enveloppé dans un ``memoryview`` et ``readinto()``
    afin d'éviter toute allocation répétée même pour des vidéos volumineuses.

    Returns:
        L'empreinte hexadécimale en minuscules, ou ``None`` si le fichier est
        inaccessible, verrouillé ou si l'opération a été annulée.
    """
    hasher = hashlib.sha256()
    buffer = bytearray(buffer_size)
    view = memoryview(buffer)

    try:
        with open(file_path, "rb", buffering=0) as stream:
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    return None
                bytes_read = stream.readinto(view)
                if bytes_read == 0:
                    break
                hasher.update(view[:bytes_read])
    except (PermissionError, OSError):
        return None

    return hasher.hexdigest()
