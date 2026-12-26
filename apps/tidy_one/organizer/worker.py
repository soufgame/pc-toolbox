"""Background worker. UI consumers poll the thread-safe event queue."""
from threading import Thread
from queue import Queue
from .models import ProgressEvent
from .engine import preview_organize, organize_folder, undo_last_organize

class OrganizerWorker(Thread):
    def __init__(self, operation, root, events=None):
        super().__init__(daemon=True, name="TidyOneWorker")
        self.operation = operation
        self.root = root
        self.events = events if events is not None else Queue()

    def _progress(self, event):
        self.events.put(event)

    def run(self):
        try:
            if self.operation == "preview":
                result = preview_organize(self.root, self._progress)
            elif self.operation == "organize":
                result = organize_folder(self.root, self._progress)
            elif self.operation == "undo":
                result = undo_last_organize(self.root, self._progress)
            else:
                raise ValueError(f"Opération inconnue : {self.operation}")
            self.events.put(ProgressEvent("done", result=result, message="Terminé"))
        except Exception as exc:
            self.events.put(ProgressEvent("error", message=str(exc), result=exc))
