"""Tkinter interface embeddable in the PC Toolbox hub."""
import queue
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from ..organizer.worker import OrganizerWorker
from ..organizer.models import OrganizeReport, UndoReport

class TidyOneApp:
    def __init__(self, parent, on_back=None):
        self.parent = parent
        self.on_back = on_back
        self.root_path = tk.StringVar()
        self.status = tk.StringVar(value="Choisissez un dossier à organiser.")
        self.events = queue.Queue()
        self.worker = None
        self.plan = []
        self._build()
        self._poll()

    def _build(self):
        self.frame = ttk.Frame(self.parent, padding=18)
        self.frame.pack(fill="both", expand=True)
        header = ttk.Frame(self.frame)
        header.pack(fill="x", pady=(0, 14))
        if self.on_back:
            ttk.Button(header, text="← Retour", command=self.on_back).pack(side="left")
        ttk.Label(header, text="TidyOne", font=("Segoe UI", 22, "bold")).pack(side="left", padx=12)
        ttk.Label(self.frame, text="Rangez automatiquement vos fichiers par catégorie.",
                  font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 12))
        pathrow = ttk.Frame(self.frame)
        pathrow.pack(fill="x", pady=4)
        ttk.Entry(pathrow, textvariable=self.root_path).pack(side="left", fill="x", expand=True)
        ttk.Button(pathrow, text="Parcourir…", command=self._browse).pack(side="left", padx=(8, 0))
        actions = ttk.Frame(self.frame)
        actions.pack(fill="x", pady=10)
        self.preview_btn = ttk.Button(actions, text="Prévisualiser", command=lambda: self._start("preview"))
        self.preview_btn.pack(side="left")
        self.organize_btn = ttk.Button(actions, text="Organiser les fichiers", command=self._confirm_organize)
        self.organize_btn.pack(side="left", padx=8)
        self.undo_btn = ttk.Button(actions, text="Annuler le dernier rangement", command=self._confirm_undo)
        self.undo_btn.pack(side="left")
        self.progress = ttk.Progressbar(self.frame, mode="determinate")
        self.progress.pack(fill="x", pady=(4, 8))
        ttk.Label(self.frame, textvariable=self.status).pack(anchor="w", pady=(0, 6))
        columns = ("source", "category", "destination")
        self.tree = ttk.Treeview(self.frame, columns=columns, show="headings", height=15)
        for col, label, width in (("source", "Fichier source", 360),
                                  ("category", "Catégorie", 110),
                                  ("destination", "Destination prévue", 360)):
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True)
        ttk.Label(self.frame, text="Les fichiers inconnus, cachés et les dossiers système sont laissés intacts.",
                  style="Muted.TLabel").pack(anchor="w", pady=(8, 0))

    def _browse(self):
        selected = filedialog.askdirectory(title="Choisir le dossier à ranger")
        if selected:
            self.root_path.set(selected)
            self._clear_tree()
            self.plan = []

    def _clear_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def _start(self, operation):
        path = self.root_path.get().strip()
        if not path or not Path(path).is_dir():
            messagebox.showwarning("TidyOne", "Sélectionnez un dossier valide.")
            return
        if self.worker and self.worker.is_alive():
            return
        self.progress.configure(value=0, maximum=100)
        self.status.set("Opération en cours…")
        self._set_busy(True)
        self.worker = OrganizerWorker(operation, path, self.events)
        self.worker.start()

    def _confirm_organize(self):
        if messagebox.askyesno("Confirmer le rangement",
                "Les fichiers reconnus seront déplacés dans des sous-dossiers par catégorie. Continuer ?"):
            self._start("organize")

    def _confirm_undo(self):
        if messagebox.askyesno("Annuler le rangement",
                "TidyOne va restaurer les fichiers du dernier rangement enregistré. Continuer ?"):
            self._start("undo")

    def _set_busy(self, busy):
        state = "disabled" if busy else "normal"
        for button in (self.preview_btn, self.organize_btn, self.undo_btn):
            button.configure(state=state)

    def _poll(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event.total:
                    self.progress.configure(maximum=event.total, value=event.current)
                if event.phase == "preview":
                    pass
                elif event.phase == "done":
                    result = event.result
                    self._clear_tree()
                    if isinstance(result, list):
                        self.plan = result
                        for rec in result:
                            self.tree.insert("", "end", values=(rec.source, rec.category, rec.destination))
                        self.status.set(f"Prévisualisation terminée : {len(result)} fichier(s) à déplacer.")
                    elif isinstance(result, OrganizeReport):
                        for rec in result.moved:
                            self.tree.insert("", "end", values=(rec.source, rec.category, rec.destination))
                        self.status.set(f"Rangement terminé : {result.moved_count} déplacé(s), "
                                        f"{len(result.errors)} erreur(s), {len(result.skipped)} ignoré(s).")
                        if result.errors:
                            messagebox.showwarning("TidyOne", "\\n".join(result.errors[:8]))
                    elif isinstance(result, UndoReport):
                        self.status.set(f"Annulation terminée : {result.restored_count} restauré(s), "
                                        f"{len(result.errors)} erreur(s), {len(result.skipped)} ignoré(s).")
                elif event.phase == "error":
                    self.status.set(f"Erreur : {event.message}")
                    messagebox.showerror("TidyOne", event.message)
                elif event.message and event.phase not in ("preview", "organize", "undo"):
                    self.status.set(event.message)
                if event.phase in ("done", "error"):
                    self._set_busy(False)
        except queue.Empty:
            pass
        self.frame.after(100, self._poll)
