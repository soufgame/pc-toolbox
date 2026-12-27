"""Scan itératif (pile + os.scandir), annulable, exécutable dans un thread."""
import heapq
import os
import queue
import stat
import threading
import time
from dataclasses import dataclass, field

from .models import FileEntry, categorize

MAX_TOP = 100
# Liens symboliques et jonctions NTFS (les dossiers OneDrive, eux, restent parcourus)
_LINK_TAGS = {0xA000000C, 0xA0000003}


@dataclass
class ScanResult:
    entries: list = field(default_factory=list)  # meilleurs de chaque catégorie
    count: int = 0
    total_size: int = 0
    errors: int = 0
    cancelled: bool = False


def scan(root, stop_event=None, on_progress=None, max_top=MAX_TOP) -> ScanResult:
    """Parcourt `root` en gardant les `max_top` plus gros fichiers PAR catégorie.

    La mémoire reste bornée et chaque filtre dispose de son Top N sans rescanner.
    """
    stop_event = stop_event or threading.Event()
    result = ScanResult()
    heaps = {}  # catégorie -> tas min de (taille, rang, FileEntry)
    stack = [os.fspath(root)]
    last_report = time.monotonic()

    while stack and not stop_event.is_set():
        try:
            with os.scandir(stack.pop()) as iterator:
                for item in iterator:
                    if stop_event.is_set():
                        break
                    try:
                        if item.is_symlink():
                            continue
                        info = item.stat(follow_symlinks=False)
                        if getattr(info, "st_reparse_tag", 0) in _LINK_TAGS:
                            continue
                        if stat.S_ISDIR(info.st_mode):
                            stack.append(item.path)
                            continue
                        if not stat.S_ISREG(info.st_mode):
                            continue
                    except OSError:  # PermissionError en fait partie
                        result.errors += 1
                        continue

                    result.count += 1
                    result.total_size += info.st_size
                    ext = os.path.splitext(item.name)[1].lower()
                    category = categorize(ext)
                    heap = heaps.setdefault(category, [])
                    if len(heap) < max_top or info.st_size > heap[0][0]:
                        entry = FileEntry(item.path, item.name, info.st_size,
                                          ext, info.st_mtime, category)
                        push = heapq.heappush if len(heap) < max_top else heapq.heapreplace
                        push(heap, (info.st_size, result.count, entry))

                    if on_progress and time.monotonic() - last_report >= 0.2:
                        last_report = time.monotonic()
                        on_progress(result.count, result.total_size)
        except OSError:
            result.errors += 1

    result.cancelled = stop_event.is_set()
    result.entries = sorted((t[2] for h in heaps.values() for t in h),
                            key=lambda e: e.size, reverse=True)
    return result


def top_files(entries, category=None, limit=50) -> list:
    """Les `limit` plus gros fichiers, éventuellement d'une seule catégorie."""
    selected = (e for e in entries if category is None or e.category == category)
    return heapq.nlargest(limit, selected, key=lambda e: e.size)


def sort_entries(entries, column, reverse=False) -> list:
    """Tri sur la valeur brute (et non sur le texte affiché)."""
    keys = {
        "name": lambda e: e.name.casefold(),
        "size": lambda e: e.size,
        "category": lambda e: e.category.casefold(),
        "mtime": lambda e: e.mtime,
        "path": lambda e: os.path.dirname(e.path).casefold(),
    }
    return sorted(entries, key=keys[column], reverse=reverse)


class ScanThread(threading.Thread):
    """Thread daemon ; communique uniquement par la file `messages`."""

    def __init__(self, root):
        super().__init__(daemon=True)
        self.root_path = root
        self.stop_event = threading.Event()
        self.messages = queue.Queue()

    def run(self):
        try:
            result = scan(self.root_path, self.stop_event,
                          lambda c, s: self.messages.put(("progress", (c, s))))
            self.messages.put(("done", result))
        except Exception as exc:  # ne jamais laisser l'interface en attente
            self.messages.put(("error", str(exc)))

    def stop(self):
        self.stop_event.set()
