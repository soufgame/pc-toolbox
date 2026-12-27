"""Interface principale : un tk.Frame utilisable dans le hub ou seul."""
import os
import queue
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..scanner import actions, engine
from ..scanner.models import ARCHIVE, INSTALLER, VIDEO, format_size

FILTERS = {"Tout": None, "Vidéos": VIDEO, "Archives / ISO": ARCHIVE, "Installateurs": INSTALLER}
COLUMNS = {  # identifiant : (titre, largeur, alignement)
    "name": ("Nom", 250, "w"),
    "size": ("Taille", 90, "e"),
    "category": ("Type", 100, "w"),
    "mtime": ("Modifié le", 120, "w"),
    "path": ("Emplacement", 420, "w"),
}


def downloads_dir() -> str:
    """Dossier Téléchargements réel (même s'il a été déplacé)."""
    try:
        import winreg

        key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            value = winreg.QueryValueEx(handle, "{374DE290-123F-4565-9164-39C4925E467B}")[0]
        return os.path.expandvars(value)
    except (ImportError, OSError):
        return str(Path.home() / "Downloads")


def _date(timestamp: float) -> str:
    try:
        return datetime.fromtimestamp(timestamp).strftime("%d/%m/%Y %H:%M")
    except (OverflowError, OSError, ValueError):  # dates aberrantes sous Windows
        return "?"


class BigFilesFrame(tk.Frame):
    def __init__(self, parent, on_back=None):
        super().__init__(parent, padx=10, pady=10)
        self.on_back = on_back
        self.folder = tk.StringVar()
        self.filter_name = tk.StringVar(value="Tout")
        self.limit = tk.IntVar(value=50)
        self.status = tk.StringVar(value="Choisissez un dossier pour lancer l'analyse.")
        self.entries = []          # résultats du dernier scan
        self.rows = {}             # identifiant de ligne -> FileEntry
        self.sort_column, self.sort_reverse = "size", True
        self.worker = None
        self._after_id = None
        self._build()
        self.bind("<Destroy>", self._on_destroy)

    # ---------- construction ----------
    def _build(self):
        top = tk.Frame(self)
        top.pack(fill="x")
        if self.on_back:
            ttk.Button(top, text="← Retour au Hub", command=self._back).pack(side="left", padx=(0, 10))
        for text, command in (("Choisir un dossier…", self._choose),
                              ("Disque C:", lambda: self.start_scan("C:\\")),
                              ("Téléchargements", lambda: self.start_scan(downloads_dir()))):
            ttk.Button(top, text=text, command=command).pack(side="left", padx=(0, 5))
        self.stop_button = ttk.Button(top, text="Arrêter", command=self.stop_scan, state="disabled")
        self.stop_button.pack(side="right")
        ttk.Label(self, textvariable=self.folder).pack(fill="x", pady=(8, 4))

        bar = tk.Frame(self)
        bar.pack(fill="x", pady=(0, 6))
        for name in FILTERS:
            ttk.Radiobutton(bar, text=name, value=name, variable=self.filter_name,
                            command=self.refresh).pack(side="left", padx=(0, 10))
        combo = ttk.Combobox(bar, textvariable=self.limit, values=(20, 50, 100),
                             width=5, state="readonly")
        combo.pack(side="right")
        combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        ttk.Label(bar, text="Nombre de fichiers affichés").pack(side="right", padx=5)

        # Les barres du bas sont placées avant le tableau pour rester visibles
        ttk.Label(self, textvariable=self.status, anchor="w").pack(side="bottom", fill="x")
        buttons = tk.Frame(self)
        buttons.pack(side="bottom", fill="x", pady=6)
        ttk.Button(buttons, text="Ouvrir l'emplacement", command=self._open).pack(side="left")
        ttk.Button(buttons, text="Mettre à la corbeille", command=self._trash).pack(side="left", padx=5)

        table = tk.Frame(self)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=tuple(COLUMNS), show="headings", selectmode="browse")
        for column, (_title, width, anchor) in COLUMNS.items():
            self.tree.heading(column, command=lambda c=column: self._sort_by(c))
            self.tree.column(column, width=width, anchor=anchor, stretch=column == "path")
        scroll_y = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(table, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(side="bottom", fill="x")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", self._double_click)
        self.tree.bind("<Delete>", lambda _e: self._trash())
        self.refresh()

    # ---------- scan ----------
    def _choose(self):
        folder = filedialog.askdirectory(parent=self, title="Dossier à analyser")
        if folder:
            self.start_scan(folder)

    def start_scan(self, folder):
        folder = os.path.normpath(folder)
        if not os.path.isdir(folder):
            messagebox.showerror("Dossier introuvable", folder, parent=self)
            return
        self._cancel_worker()
        self.entries = []
        self.refresh()
        self.folder.set(f"Dossier : {folder}")
        self.status.set("Analyse en cours…")
        self.stop_button.configure(state="normal")
        self.worker = engine.ScanThread(folder)
        self.worker.start()
        self._poll()

    def stop_scan(self):
        if self.worker:
            self.worker.stop()
            self.status.set("Arrêt en cours…")

    def _poll(self):
        """Lit la file du thread depuis la boucle Tk (seul ce thread touche l'interface)."""
        self._after_id = None
        try:
            while True:
                kind, data = self.worker.messages.get_nowait()
                if kind == "progress":
                    self.status.set(f"Analyse… {self._summary(*data)}")
                    continue
                self.stop_button.configure(state="disabled")
                self.worker = None
                if kind == "error":
                    self.status.set(f"Erreur : {data}")
                    return
                self.entries = data.entries
                self.refresh()
                state = "Arrêtée (résultats partiels)" if data.cancelled else "Terminée"
                self.status.set(f"{state} : {self._summary(data.count, data.total_size)}, "
                                f"{data.errors} élément(s) inaccessible(s)")
                return
        except queue.Empty:
            self._after_id = self.after(100, self._poll)

    @staticmethod
    def _summary(count, size):
        return f"{count:,}".replace(",", " ") + f" fichiers scannés, {format_size(size)} analysés"

    def _cancel_worker(self):
        if self._after_id:
            self.after_cancel(self._after_id)
            self._after_id = None
        if self.worker:
            self.worker.stop()
            self.worker = None

    # ---------- affichage ----------
    def refresh(self):
        shown = engine.top_files(self.entries, FILTERS[self.filter_name.get()], self.limit.get())
        shown = engine.sort_entries(shown, self.sort_column, self.sort_reverse)
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        for e in shown:
            values = (e.name, format_size(e.size), e.category, _date(e.mtime), os.path.dirname(e.path))
            self.rows[self.tree.insert("", "end", values=values)] = e
        for column, (title, _w, _a) in COLUMNS.items():
            arrow = (" ▼" if self.sort_reverse else " ▲") if column == self.sort_column else ""
            self.tree.heading(column, text=title + arrow)

    def _sort_by(self, column):
        if column == self.sort_column:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column, self.sort_reverse = column, column in ("size", "mtime")
        self.refresh()

    # ---------- actions ----------
    def _selected(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Aucun fichier", "Sélectionnez d'abord un fichier.", parent=self)
            return None
        return self.rows[selection[0]]

    def _double_click(self, event):
        if self.tree.identify_region(event.x, event.y) == "cell":
            self._open()

    def _open(self):
        entry = self._selected()
        if entry:
            try:
                actions.open_location(entry.path)
            except (actions.ActionError, OSError) as exc:
                messagebox.showerror("Ouverture impossible", str(exc), parent=self)

    def _trash(self):
        entry = self._selected()
        if not entry or not messagebox.askyesno(
                "Confirmer",
                f"Mettre ce fichier à la corbeille ?\n\n{entry.path}\n{format_size(entry.size)}\n\n"
                "Attention : un fichier plus gros que la capacité de la corbeille peut être "
                "supprimé définitivement par Windows.",
                icon="warning", default="no", parent=self):
            return
        try:
            actions.move_to_trash(entry.path)
        except actions.ActionError as exc:
            messagebox.showwarning("Corbeille", str(exc), parent=self)
            return
        self.entries = [e for e in self.entries if e.path != entry.path]
        self.refresh()
        self.status.set(f"« {entry.name} » mis à la corbeille.")

    # ---------- fermeture ----------
    def _back(self):
        self._cancel_worker()
        self.stop_button.configure(state="disabled")
        self.status.set("Analyse interrompue.")
        self.on_back()

    def _on_destroy(self, event):
        if event.widget is self:
            self._cancel_worker()
