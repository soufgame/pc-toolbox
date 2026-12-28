"""Fenêtre principale (Tkinter / ttk).

Les threads ne touchent jamais aux widgets : ils déposent des messages
dans une file que l'interface lit périodiquement avec `after`.
"""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk
from tkinter import font as tkfont
from typing import Optional, Union

from ..converter import batch, engine

Window = Union[tk.Tk, tk.Toplevel, tk.Frame]


def format_size(size: float) -> str:
    for unit in ("o", "Ko", "Mo"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "o" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} Go"


def open_folder(path: Path) -> None:
    """Ouvre un dossier dans l'explorateur de fichiers."""
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


class ImgConvertWindow:
    """Interface du convertisseur, dans une fenêtre Tk ou Toplevel."""

    def __init__(self, root: Window, standalone: bool = True, on_back=None) -> None:
        self.root = root
        self.on_back = on_back
        self.files: dict[str, Path] = {}  # identifiant de ligne -> chemin
        self.queue: queue.Queue[tuple] = queue.Queue()
        self.cancel: Optional[threading.Event] = None
        self.busy = False
        self.background = (255, 255, 255)
        self.custom_dir: Optional[Path] = None

        self.format_var = tk.StringVar(root, "JPG")
        self.quality_var = tk.IntVar(root, 90)
        self.resize_var = tk.BooleanVar(root, False)
        self.width_var = tk.StringVar(root, "1920")
        self.recursive_var = tk.BooleanVar(root, False)
        self.dest_var = tk.StringVar(root, "source")
        self.dir_var = tk.StringVar(root, "Aucun dossier choisi")
        self.status_var = tk.StringVar(root, "Ajoutez des images pour commencer.")

        if isinstance(root, (tk.Tk, tk.Toplevel)):
            root.title("PicFlip — Convertisseur d'images")
            root.geometry("900x640")
            root.minsize(760, 560)
            root.protocol("WM_DELETE_WINDOW", self._close)
        self._setup_style(standalone)
        self._build()
        self._update_states()
        self._poll_id = root.after(80, self._poll)

    # ---------- Construction ----------
    def _setup_style(self, standalone: bool) -> None:
        style = ttk.Style(self.root)
        # En mode hub, on conserve le thème déjà choisi par PcToolBox.
        if standalone and "vista" in style.theme_names():
            style.theme_use("vista")
        line = tkfont.nametofont("TkDefaultFont").metrics("linespace")
        style.configure("ImgConvert.Treeview", rowheight=line + 8)

    def _build(self) -> None:
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)

        bar = ttk.Frame(main)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.input_widgets: list[ttk.Widget] = [
            ttk.Button(bar, text="Ajouter des images…", command=self._add_files),
            ttk.Button(bar, text="Ajouter un dossier…", command=self._add_folder),
            ttk.Checkbutton(bar, text="Inclure les sous-dossiers", variable=self.recursive_var),
            ttk.Button(bar, text="Vider la liste", command=self._clear),
        ]
        for widget in self.input_widgets[:3]:
            widget.pack(side="left", padx=(0, 8))
        self.input_widgets[3].pack(side="right")

        table = ttk.Frame(main)
        table.grid(row=1, column=0, sticky="nsew")
        self.tree = ttk.Treeview(
            table, columns=("name", "format", "dims", "size"), show="headings",
            style="ImgConvert.Treeview",
        )
        for key, title, width in (
            ("name", "Nom", 420), ("format", "Format", 80),
            ("dims", "Dimensions", 120), ("size", "Poids", 100),
        ):
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, stretch=key == "name")
        scroll = ttk.Scrollbar(table, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)

        opts = ttk.LabelFrame(main, text="Options de conversion", padding=10)
        opts.grid(row=2, column=0, sticky="ew", pady=10)
        opts.columnconfigure(3, weight=1)

        ttk.Label(opts, text="Format de sortie").grid(row=0, column=0, sticky="w")
        combo = ttk.Combobox(
            opts, textvariable=self.format_var, values=engine.OUTPUT_FORMATS,
            state="readonly", width=10,
        )
        combo.grid(row=0, column=1, sticky="w", padx=8)
        combo.bind("<<ComboboxSelected>>", lambda _e: self._update_states())
        ttk.Label(opts, text="Qualité").grid(row=0, column=2, sticky="e")
        self.scale = ttk.Scale(
            opts, from_=1, to=100, variable=self.quality_var,
            command=lambda v: self.quality_var.set(round(float(v))),
        )
        self.scale.grid(row=0, column=3, sticky="ew", padx=8)
        self.quality_label = ttk.Label(opts, textvariable=self.quality_var, width=4)
        self.quality_label.grid(row=0, column=4)

        ttk.Checkbutton(
            opts, text="Largeur max (px)", variable=self.resize_var, command=self._update_states
        ).grid(row=1, column=0, sticky="w", pady=6)
        self.width_entry = ttk.Entry(opts, textvariable=self.width_var, width=12)
        self.width_entry.grid(row=1, column=1, sticky="w", padx=8)
        ttk.Label(opts, text="Fond (JPG/BMP)").grid(row=1, column=2, sticky="e")
        color = ttk.Frame(opts)
        color.grid(row=1, column=3, sticky="w", padx=8)
        self.swatch = tk.Label(color, width=3, bg="#ffffff", relief="solid", borderwidth=1)
        self.swatch.pack(side="left", padx=(0, 6))
        self.color_button = ttk.Button(color, text="Choisir…", command=self._choose_color)
        self.color_button.pack(side="left")

        ttk.Radiobutton(
            opts, text="Sous-dossier converted/", value="source", variable=self.dest_var
        ).grid(row=2, column=0, columnspan=2, sticky="w")
        ttk.Radiobutton(
            opts, text="Dossier personnalisé", value="custom", variable=self.dest_var,
            command=lambda: self.custom_dir or self._choose_dir(),
        ).grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Button(opts, text="Parcourir…", command=self._choose_dir).grid(row=3, column=2)
        ttk.Label(opts, textvariable=self.dir_var).grid(row=3, column=3, sticky="w", padx=8)

        bottom = ttk.Frame(main)
        bottom.grid(row=3, column=0, sticky="ew")
        bottom.columnconfigure(0, weight=1)
        self.progress = ttk.Progressbar(bottom)
        self.progress.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.convert_button = ttk.Button(bottom, text="Convertir", command=self._convert)
        self.convert_button.grid(row=0, column=1, padx=(0, 8))
        self.cancel_button = ttk.Button(bottom, text="Annuler", command=self._cancel)
        self.cancel_button.grid(row=0, column=2)
        ttk.Label(bottom, textvariable=self.status_var).grid(row=1, column=0, sticky="w", pady=4)

    def _update_states(self) -> None:
        fmt = self.format_var.get()

        def enable(widget: ttk.Widget, on: bool) -> None:
            widget.state(["!disabled"] if on else ["disabled"])

        for widget in self.input_widgets:
            enable(widget, not self.busy)
        enable(self.scale, fmt in engine.QUALITY_FORMATS)
        enable(self.quality_label, fmt in engine.QUALITY_FORMATS)
        enable(self.color_button, fmt in ("JPG", "BMP"))
        enable(self.width_entry, self.resize_var.get())
        enable(self.convert_button, not self.busy and bool(self.files))
        enable(self.cancel_button, self.busy)

    # ---------- Sélection ----------
    def _add_files(self) -> None:
        pattern = " ".join(f"*{ext}" for ext in sorted(engine.INPUT_EXTENSIONS))
        names = filedialog.askopenfilenames(
            parent=self.root, title="Choisir des images",
            filetypes=[("Images", pattern), ("Tous les fichiers", "*.*")],
        )
        if names:
            self._load([Path(n) for n in names])

    def _add_folder(self) -> None:
        name = filedialog.askdirectory(parent=self.root, title="Choisir un dossier")
        if name:
            self._load(Path(name))

    def _load(self, source: Union[Path, list[Path]]) -> None:
        """Scanne et lit les images en arrière-plan."""
        cancel = self.cancel = threading.Event()
        known = set(self.files.values())
        recursive = self.recursive_var.get()
        self.busy = True
        self.status_var.set("Analyse des images…")
        self.progress.configure(mode="indeterminate")
        self.progress.start(12)
        self._update_states()

        def worker() -> None:
            rejected = 0
            try:
                paths = (
                    batch.scan_folder(source, recursive, cancel)
                    if isinstance(source, Path) else source
                )
                for path in paths:
                    if cancel.is_set():
                        break
                    path = path.resolve()
                    if path in known:
                        continue
                    known.add(path)
                    try:
                        self.queue.put(("info", engine.get_image_info(path)))
                    except Exception:
                        rejected += 1
            finally:
                self.queue.put(("loaded", rejected))

        threading.Thread(target=worker, daemon=True).start()

    def _clear(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self.files.clear()
        self.progress.configure(value=0)
        self.status_var.set("Liste vidée.")
        self._update_states()

    def _choose_color(self) -> None:
        rgb, hexa = colorchooser.askcolor(
            color=self.swatch.cget("bg"), parent=self.root, title="Couleur de fond"
        )
        if rgb:
            self.background = (int(rgb[0]), int(rgb[1]), int(rgb[2]))
            self.swatch.configure(bg=hexa)

    def _choose_dir(self) -> None:
        name = filedialog.askdirectory(parent=self.root, title="Dossier de sortie")
        if name:
            self.custom_dir = Path(name)
            self.dir_var.set(name)
            self.dest_var.set("custom")
        elif self.custom_dir is None:
            self.dest_var.set("source")

    # ---------- Conversion ----------
    def _convert(self) -> None:
        try:
            options = engine.ConvertOptions(
                output_format=self.format_var.get(),
                quality=self.quality_var.get(),
                background=self.background,
                max_width=int(self.width_var.get()) if self.resize_var.get() else None,
            )
        except ValueError:
            messagebox.showerror(
                "Option invalide", "La largeur maximale doit être un entier positif.",
                parent=self.root,
            )
            return
        self.busy = True
        self.progress.configure(mode="determinate", maximum=len(self.files), value=0)
        self.status_var.set("Conversion en cours…")
        self._update_states()
        _thread, self.cancel = batch.start_batch(
            self.files.values(),
            options,
            self.custom_dir if self.dest_var.get() == "custom" else None,
            on_progress=lambda *args: self.queue.put(("progress", *args)),
            on_done=lambda result: self.queue.put(("done", result)),
        )

    def _cancel(self) -> None:
        if self.cancel:
            self.cancel.set()
            self.status_var.set("Annulation après l'image en cours…")

    def _poll(self) -> None:
        # Nombre de messages limité par passage pour garder l'interface fluide.
        for _ in range(200):
            try:
                kind, *data = self.queue.get_nowait()
            except queue.Empty:
                break
            if kind == "info":
                info: engine.ImageInfo = data[0]
                row = self.tree.insert("", "end", values=(
                    info.path.name, info.format,
                    f"{info.width} × {info.height}", format_size(info.size),
                ))
                self.files[row] = info.path
            elif kind == "loaded":
                self.progress.stop()
                self.progress.configure(mode="determinate", value=0)
                self.busy = False
                extra = f" — {data[0]} fichier(s) illisible(s) ignoré(s)" if data[0] else ""
                self.status_var.set(f"{len(self.files)} image(s) dans la liste{extra}.")
                self._update_states()
            elif kind == "progress":
                done, total, path = data
                self.progress.configure(value=done)
                self.status_var.set(f"{done}/{total} — {path.name}")
            elif kind == "done":
                self.busy = False
                self._update_states()
                self._show_summary(data[0])
        self._poll_id = self.root.after(80, self._poll)

    def _show_summary(self, result: batch.BatchResult) -> None:
        title = "Conversion annulée" if result.cancelled else "Conversion terminée"
        text = f"{title} : {len(result.successes)} réussite(s), {len(result.errors)} erreur(s)"
        self.status_var.set(text)

        window = tk.Toplevel(self.root)
        window.title(title)
        window.transient(self.root)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=f"{text} sur {result.total} fichier(s).").pack(anchor="w")

        if result.errors:
            details = tk.Text(frame, width=80, height=12, wrap="word")
            details.insert("1.0", "\n\n".join(f"{p}\n  {msg}" for p, msg in result.errors))
            details.configure(state="disabled")
            details.pack(fill="both", expand=True, pady=8)

        dirs = [str(d) for d in result.output_dirs]
        if dirs:
            choice = ttk.Combobox(frame, values=dirs, state="readonly", width=70)
            choice.current(0)
            choice.pack(fill="x", pady=8)

            def show() -> None:
                try:
                    open_folder(Path(choice.get()))
                except OSError as exc:
                    messagebox.showerror("Erreur", str(exc), parent=window)

            ttk.Button(frame, text="Ouvrir le dossier de sortie", command=show).pack(side="left")
        ttk.Button(frame, text="Fermer", command=window.destroy).pack(side="right")

    def _close(self) -> None:
        if self.busy and not messagebox.askyesno(
            "Quitter", "Un traitement est en cours. L'interrompre et fermer ?", parent=self.root
        ):
            return
        if self.cancel:
            self.cancel.set()
        try:
            self.root.after_cancel(self._poll_id)
        except tk.TclError:
            pass
        if self.on_back is not None:
            self.on_back()
        elif isinstance(self.root, (tk.Tk, tk.Toplevel)):
            self.root.destroy()
