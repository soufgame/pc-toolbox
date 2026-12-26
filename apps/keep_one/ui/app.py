"""Interface graphique Tkinter simple et rassurante pour débutants."""

from __future__ import annotations

import datetime
import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from dedup.config import (
    APP_NAME,
    KEEP_NEWEST,
    KEEP_OLDEST,
    UI_POLL_INTERVAL_MS,
)
from dedup.engine import apply_keep_policy, override_group_keep
from dedup.models import CleanReport, DuplicateGroup, ProgressEvent, ScanReport
from dedup.safety import is_safe_path
from dedup.worker import DedupWorker

# Palette douce et lisible
BG_APP = "#F4F6FA"
BG_CARD = "#FFFFFF"
BORDER = "#DCE2EE"
TEXT_MAIN = "#1E293B"
TEXT_MUTED = "#64748B"
ACCENT = "#2563EB"
ACCENT_HOVER = "#1D4ED8"
ACCENT_DISABLED = "#93B4F5"
SAFE_GREEN = "#15803D"
SAFE_GREEN_HOVER = "#166534"
SAFE_GREEN_BG = "#ECFDF5"
RECYCLE_AMBER = "#B45309"
RECYCLE_AMBER_BG = "#FFFBEB"
NEUTRAL_BTN = "#E2E8F0"
NEUTRAL_BTN_HOVER = "#CBD5E1"


def format_size(num_bytes: int) -> str:
    """Formate une taille de fichier de façon claire en français (sans jargon)."""
    if num_bytes < 1024:
        return "moins de 1 Ko"
    if num_bytes < 1024 * 1024:
        kb = num_bytes / 1024
        return f"{kb:.0f} Ko"
    if num_bytes < 1024 * 1024 * 1024:
        mb = num_bytes / (1024 * 1024)
        return f"{mb:.1f} Mo".replace(".", ",")
    gb = num_bytes / (1024 * 1024 * 1024)
    return f"{gb:.2f} Go".replace(".", ",")


def format_date(timestamp: float) -> str:
    """Formate une date de fichier simplement pour l'utilisateur."""
    try:
        dt = datetime.datetime.fromtimestamp(timestamp)
        return dt.strftime("%d/%m/%Y à %H:%M")
    except (OSError, OverflowError, ValueError):
        return "Date inconnue"


class PhotoDedupApp:
    """Fenêtre principale de « Libérer mes photos en double »."""

    def __init__(self, root: tk.Misc, on_back=None) -> None:
        self.parent = root
        self.root = root.winfo_toplevel()
        self.on_back = on_back
        if isinstance(root, tk.Tk):
            self.root.title(APP_NAME)
            self.root.configure(bg=BG_APP)
            self.root.minsize(820, 610)
            self.root.geometry("920x680")

        self._worker = DedupWorker()
        self._selected_dir: Path | None = None
        self._groups: list[DuplicateGroup] = []
        self._last_scan_root: Path | None = None
        self._current_mode: str = ""  # "scan" | "clean" | ""
        self._poll_job: str | None = None

        # Association item_id de la liste -> (index_groupe, chemin_fichier)
        self._row_file_map: dict[str, tuple[int, Path]] = {}

        self._folder_var = tk.StringVar(value="Aucun dossier choisi pour le moment")
        self._keep_policy_var = tk.StringVar(value=KEEP_NEWEST)
        self._status_var = tk.StringVar(
            value="Choisissez un dossier de photos pour commencer."
        )
        self._summary_var = tk.StringVar(value="")

        self._configure_styles()
        self._build_layout()
        self._update_buttons()

        if isinstance(root, tk.Tk):
            self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "App.Horizontal.TProgressbar",
            troughcolor="#E2E8F0",
            background=ACCENT,
            bordercolor="#E2E8F0",
            lightcolor=ACCENT,
            darkcolor=ACCENT,
            thickness=10,
        )
        style.configure(
            "Results.Treeview",
            background=BG_CARD,
            fieldbackground=BG_CARD,
            foreground=TEXT_MAIN,
            rowheight=28,
            font=("Segoe UI", 9),
            borderwidth=0,
        )
        style.configure(
            "Results.Treeview.Heading",
            background="#EEF2F9",
            foreground=TEXT_MAIN,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padding=(6, 6),
        )
        style.map(
            "Results.Treeview",
            background=[("selected", "#DBEAFE")],
            foreground=[("selected", "#0F172A")],
        )
        style.configure(
            "Policy.TRadiobutton",
            background=BG_CARD,
            foreground=TEXT_MAIN,
            font=("Segoe UI", 10),
        )

    def _build_layout(self) -> None:
        container = tk.Frame(self.parent, bg=BG_APP, padx=24, pady=20)
        container.pack(fill="both", expand=True)

        # En-tête rassurant
        header = tk.Frame(container, bg=BG_APP)
        header.pack(fill="x", pady=(0, 14))

        tk.Label(
            header,
            text=APP_NAME,
            font=("Segoe UI", 20, "bold"),
            fg=TEXT_MAIN,
            bg=BG_APP,
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            header,
            text=(
                "Retrouvez facilement les photos et vidéos copiées plusieurs fois "
                "et récupérez de la place sans rien perdre."
            ),
            font=("Segoe UI", 10),
            fg=TEXT_MUTED,
            bg=BG_APP,
            anchor="w",
        ).pack(fill="x", pady=(3, 0))

        # Carte 1 : Choix du dossier et options simples
        setup_card = tk.Frame(
            container,
            bg=BG_CARD,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=18,
            pady=14,
        )
        setup_card.pack(fill="x", pady=(0, 12))

        folder_row = tk.Frame(setup_card, bg=BG_CARD)
        folder_row.pack(fill="x")

        self._choose_btn = tk.Button(
            folder_row,
            text="Choisir un dossier",
            command=self._on_choose_folder,
            font=("Segoe UI", 10, "bold"),
            bg=NEUTRAL_BTN,
            fg=TEXT_MAIN,
            activebackground=NEUTRAL_BTN_HOVER,
            activeforeground=TEXT_MAIN,
            relief="flat",
            bd=0,
            padx=16,
            pady=8,
            cursor="hand2",
        )
        self._choose_btn.pack(side="left")

        tk.Label(
            folder_row,
            textvariable=self._folder_var,
            font=("Segoe UI", 10),
            fg=TEXT_MUTED,
            bg=BG_CARD,
            anchor="w",
            padx=14,
        ).pack(side="left", fill="x", expand=True)

        # Choix de la copie à garder
        policy_row = tk.Frame(setup_card, bg=BG_CARD)
        policy_row.pack(fill="x", pady=(12, 0))

        tk.Label(
            policy_row,
            text="Pour chaque groupe identique :",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_MAIN,
            bg=BG_CARD,
        ).pack(side="left", padx=(0, 12))

        ttk.Radiobutton(
            policy_row,
            text="Garder la plus récente",
            value=KEEP_NEWEST,
            variable=self._keep_policy_var,
            command=self._on_policy_change,
            style="Policy.TRadiobutton",
        ).pack(side="left", padx=(0, 16))

        ttk.Radiobutton(
            policy_row,
            text="Garder la plus ancienne",
            value=KEEP_OLDEST,
            variable=self._keep_policy_var,
            command=self._on_policy_change,
            style="Policy.TRadiobutton",
        ).pack(side="left")

        # Bouton principal proéminent + Arrêter
        action_row = tk.Frame(container, bg=BG_APP)
        action_row.pack(fill="x", pady=(0, 12))

        self._scan_btn = tk.Button(
            action_row,
            text="Trouver les photos identiques",
            command=self._on_start_scan,
            font=("Segoe UI", 12, "bold"),
            bg=ACCENT,
            fg="#FFFFFF",
            activebackground=ACCENT_HOVER,
            activeforeground="#FFFFFF",
            disabledforeground="#E2E8F0",
            relief="flat",
            bd=0,
            padx=26,
            pady=12,
            cursor="hand2",
        )
        self._scan_btn.pack(side="left", fill="x", expand=True)

        self._stop_btn = tk.Button(
            action_row,
            text="Arrêter",
            command=self._on_cancel,
            font=("Segoe UI", 10, "bold"),
            bg=NEUTRAL_BTN,
            fg=TEXT_MAIN,
            activebackground=NEUTRAL_BTN_HOVER,
            relief="flat",
            bd=0,
            padx=18,
            pady=12,
            cursor="hand2",
        )
        self._stop_btn.pack(side="left", padx=(10, 0))

        # Barre de statut et progression
        status_frame = tk.Frame(container, bg=BG_APP)
        status_frame.pack(fill="x", pady=(0, 10))

        tk.Label(
            status_frame,
            textvariable=self._status_var,
            font=("Segoe UI", 10),
            fg=TEXT_MAIN,
            bg=BG_APP,
            anchor="w",
        ).pack(fill="x")

        self._progress = ttk.Progressbar(
            status_frame,
            mode="determinate",
            maximum=100,
            value=0,
            style="App.Horizontal.TProgressbar",
        )
        self._progress.pack(fill="x", pady=(6, 0))

        # Carte 2 : Liste claire des doublons trouvés
        results_card = tk.Frame(
            container,
            bg=BG_CARD,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        results_card.pack(fill="both", expand=True, pady=(0, 12))

        summary_row = tk.Frame(results_card, bg=BG_CARD)
        summary_row.pack(fill="x", pady=(0, 8))

        self._summary_label = tk.Label(
            summary_row,
            textvariable=self._summary_var,
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_MAIN,
            bg=BG_CARD,
            anchor="w",
        )
        self._summary_label.pack(side="left", fill="x", expand=True)

        self._keep_selected_btn = tk.Button(
            summary_row,
            text="Garder ce fichier",
            command=self._on_keep_selected,
            font=("Segoe UI", 9),
            bg=NEUTRAL_BTN,
            fg=TEXT_MAIN,
            activebackground=NEUTRAL_BTN_HOVER,
            relief="flat",
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
        )
        self._keep_selected_btn.pack(side="left", padx=(8, 6))

        self._open_folder_btn = tk.Button(
            summary_row,
            text="Ouvrir son dossier",
            command=self._on_open_selected_folder,
            font=("Segoe UI", 9),
            bg=NEUTRAL_BTN,
            fg=TEXT_MAIN,
            activebackground=NEUTRAL_BTN_HOVER,
            relief="flat",
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
        )
        self._open_folder_btn.pack(side="left")

        tree_container = tk.Frame(results_card, bg=BG_CARD)
        tree_container.pack(fill="both", expand=True)

        columns = ("action", "date", "size", "location")
        self._tree = ttk.Treeview(
            tree_container,
            columns=columns,
            show="tree headings",
            selectmode="browse",
            style="Results.Treeview",
        )
        self._tree.heading("#0", text="Photo ou vidéo", anchor="w")
        self._tree.heading("action", text="Ce qui va se passer", anchor="w")
        self._tree.heading("date", text="Date", anchor="w")
        self._tree.heading("size", text="Taille", anchor="e")
        self._tree.heading("location", text="Dossier", anchor="w")

        self._tree.column("#0", width=230, minwidth=150)
        self._tree.column("action", width=165, minwidth=130)
        self._tree.column("date", width=130, minwidth=110)
        self._tree.column("size", width=90, minwidth=70, anchor="e")
        self._tree.column("location", width=220, minwidth=120)

        self._tree.tag_configure(
            "group",
            background="#EEF2F9",
            foreground=TEXT_MAIN,
            font=("Segoe UI", 9, "bold"),
        )
        self._tree.tag_configure("keep", background=SAFE_GREEN_BG, foreground=SAFE_GREEN)
        self._tree.tag_configure(
            "recycle", background=RECYCLE_AMBER_BG, foreground=RECYCLE_AMBER
        )

        scrollbar = ttk.Scrollbar(
            tree_container, orient="vertical", command=self._tree.yview
        )
        self._tree.configure(yscrollcommand=scrollbar.set)
        self._tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self._tree.bind("<<TreeviewSelect>>", lambda _e: self._update_buttons())
        self._tree.bind("<Double-1>", self._on_double_click_row)

        # Pied de page : bouton de nettoyage + phrase rassurante
        footer = tk.Frame(container, bg=BG_APP)
        footer.pack(fill="x")

        tk.Label(
            footer,
            text=(
                "Sécurité : au moins 1 copie est toujours gardée. "
                "Les doubles vont dans la Corbeille Windows : vous pouvez les récupérer à tout moment."
            ),
            font=("Segoe UI", 9),
            fg=TEXT_MUTED,
            bg=BG_APP,
            anchor="w",
        ).pack(side="left", fill="x", expand=True, padx=(0, 12))

        self._clean_btn = tk.Button(
            footer,
            text="Nettoyer les doubles",
            command=self._on_start_clean,
            font=("Segoe UI", 11, "bold"),
            bg=SAFE_GREEN,
            fg="#FFFFFF",
            activebackground=SAFE_GREEN_HOVER,
            activeforeground="#FFFFFF",
            disabledforeground="#E2E8F0",
            relief="flat",
            bd=0,
            padx=22,
            pady=10,
            cursor="hand2",
        )
        self._clean_btn.pack(side="right")

    # ------------------------------------------------------------------ Actions

    def _on_choose_folder(self) -> None:
        if self._worker.is_running:
            return

        initial = self._selected_dir or (Path.home() / "Pictures")
        if not initial.exists():
            initial = Path.home()

        chosen = filedialog.askdirectory(
            title="Choisissez le dossier contenant vos photos",
            initialdir=str(initial),
        )
        if not chosen:
            return

        self._selected_dir = Path(chosen)
        self._folder_var.set(str(self._selected_dir))
        self._groups.clear()
        self._last_scan_root = None
        self._clear_tree()
        self._summary_var.set("")
        self._progress.stop()
        self._progress.configure(mode="determinate", value=0)
        self._status_var.set(
            "Dossier prêt. Cliquez sur « Trouver les photos identiques »."
        )
        self._update_buttons()

    def _on_policy_change(self) -> None:
        if not self._groups or self._worker.is_running:
            return
        self._groups = list(apply_keep_policy(self._groups, self._keep_policy_var.get()))
        self._populate_results()

    def _on_start_scan(self) -> None:
        if self._worker.is_running:
            return
        if self._selected_dir is None:
            self._on_choose_folder()
            if self._selected_dir is None:
                return

        self._groups.clear()
        self._last_scan_root = self._selected_dir
        self._clear_tree()
        self._summary_var.set("")
        self._current_mode = "scan"
        self._status_var.set("Recherche de vos photos et vidéos...")
        self._progress.configure(mode="indeterminate")
        self._progress.start(15)

        started = self._worker.start_scan(
            root_dir=self._selected_dir,
            keep_policy=self._keep_policy_var.get(),
        )
        if started:
            self._update_buttons()
            self._schedule_poll()
        else:
            self._progress.stop()
            self._current_mode = ""

    def _on_start_clean(self) -> None:
        if self._worker.is_running or not self._groups or self._last_scan_root is None:
            return

        total_duplicates = sum(len(g.duplicate_paths) for g in self._groups)
        total_bytes = sum(g.reclaimable_bytes for g in self._groups)
        if total_duplicates <= 0:
            return

        confirmed = messagebox.askyesno(
            title="Envoyer les doubles à la Corbeille",
            message=(
                f"{total_duplicates} copie(s) en double vont être envoyées dans la Corbeille Windows "
                f"(environ {format_size(total_bytes)} à libérer).\n\n"
                "Une copie originale est toujours gardée dans chaque groupe.\n"
                "Vous pourrez récupérer vos fichiers depuis la Corbeille si vous changez d'avis.\n\n"
                "Continuer ?"
            ),
            icon="question",
            parent=self.root,
        )
        if not confirmed:
            return

        self._current_mode = "clean"
        self._status_var.set("Envoi des doubles vers la Corbeille...")
        self._progress.configure(mode="determinate", maximum=max(1, total_duplicates), value=0)

        started = self._worker.start_clean(
            groups=self._groups,
            allowed_root=self._last_scan_root,
        )
        if started:
            self._update_buttons()
            self._schedule_poll()
        else:
            self._current_mode = ""

    def _on_cancel(self) -> None:
        if self._worker.is_running:
            self._status_var.set("Arrêt en cours...")
            self._worker.cancel()

    def _on_keep_selected(self) -> None:
        if self._worker.is_running:
            return
        row_info = self._get_selected_file_info()
        if row_info is None:
            return
        group_index, chosen_path = row_info
        group = self._groups[group_index]
        if chosen_path == group.keep_path:
            return
        self._groups[group_index] = override_group_keep(group, chosen_path)
        self._populate_results()

    def _on_open_selected_folder(self) -> None:
        row_info = self._get_selected_file_info()
        if row_info is None or self._last_scan_root is None:
            return
        _, file_path = row_info
        if not is_safe_path(file_path, self._last_scan_root):
            return
        folder = file_path.parent
        try:
            if os.name == "nt" and folder.exists():
                os.startfile(str(folder))  # type: ignore[attr-defined]
        except (PermissionError, OSError):
            messagebox.showinfo(
                title="Dossier inaccessible",
                message="Impossible d'ouvrir ce dossier pour le moment.",
                parent=self.root,
            )

    def _on_double_click_row(self, _event: tk.Event) -> None:
        row_info = self._get_selected_file_info()
        if row_info is None or self._last_scan_root is None:
            return
        _, file_path = row_info
        if not is_safe_path(file_path, self._last_scan_root):
            return
        try:
            if os.name == "nt" and file_path.exists() and file_path.is_file():
                os.startfile(str(file_path))  # type: ignore[attr-defined]
        except (PermissionError, OSError):
            pass

    def _on_close(self) -> None:
        if self._worker.is_running:
            if not messagebox.askyesno(
                title="Opération en cours",
                message=(
                    "Une opération est encore en cours.\n"
                    "Voulez-vous vraiment l'arrêter et fermer la fenêtre ?"
                ),
                parent=self.root,
            ):
                return
            self._worker.cancel()
        if self._poll_job is not None:
            self.root.after_cancel(self._poll_job)
            self._poll_job = None
        if self.on_back:
            self.on_back()
        else:
            self.root.destroy()

    # ------------------------------------------------------------ Polling Queue

    def _schedule_poll(self) -> None:
        if self._poll_job is not None:
            self.root.after_cancel(self._poll_job)
        self._poll_job = self.root.after(UI_POLL_INTERVAL_MS, self._poll_worker)

    def _poll_worker(self) -> None:
        self._poll_job = None
        events = self._worker.drain_events()
        for event in events:
            self._handle_event(event)

        if self._worker.is_running:
            self._schedule_poll()
        else:
            self._progress.stop()
            self._current_mode = ""
            self._update_buttons()

    def _handle_event(self, event: ProgressEvent) -> None:
        if event.kind == "status":
            self._status_var.set(event.message)
            if event.total > 0:
                self._progress.stop()
                self._progress.configure(
                    mode="determinate", maximum=event.total, value=event.current
                )
        elif event.kind == "progress":
            self._status_var.set(event.message)
            if event.total > 0:
                self._progress.stop()
                self._progress.configure(
                    mode="determinate", maximum=event.total, value=event.current
                )
        elif event.kind == "scan_done" and event.scan_report is not None:
            self._handle_scan_done(event.scan_report)
        elif event.kind == "clean_done" and event.clean_report is not None:
            self._handle_clean_done(event.clean_report)
        elif event.kind == "error":
            self._progress.stop()
            self._progress.configure(mode="determinate", value=0)
            self._status_var.set(event.message)
            messagebox.showwarning(
                title="Attention",
                message=event.message,
                parent=self.root,
            )

    def _handle_scan_done(self, report: ScanReport) -> None:
        self._progress.stop()
        self._progress.configure(mode="determinate", maximum=100, value=100)

        if report.cancelled:
            self._groups = []
            self._clear_tree()
            self._progress.configure(value=0)
            self._status_var.set("Recherche arrêtée. Aucun fichier n'a été touché.")
            self._summary_var.set("")
            return

        self._groups = list(report.groups)
        self._last_scan_root = report.root_dir
        self._populate_results()

        if not self._groups:
            self._status_var.set(
                f"Bonne nouvelle : aucune photo en double trouvée "
                f"sur {report.total_files_scanned} fichiers vérifiés."
            )
            self._summary_var.set("Votre dossier est déjà bien rangé !")
        else:
            count = report.total_duplicates
            space = format_size(report.total_reclaimable_bytes)
            extra = ""
            if report.skipped_errors > 0:
                extra = f" ({report.skipped_errors} fichier(s) inaccessible(s) ignoré(s))"
            self._status_var.set(
                f"Analyse terminée : {count} copie(s) en double trouvée(s), "
                f"jusqu'à {space} à libérer.{extra}"
            )

    def _handle_clean_done(self, report: CleanReport) -> None:
        self._progress.stop()
        self._progress.configure(mode="determinate", maximum=100, value=100)

        space = format_size(report.reclaimed_bytes)
        if report.cancelled:
            self._status_var.set(
                f"Nettoyage arrêté : {report.moved_count} copie(s) envoyée(s) à la Corbeille ({space})."
            )
        elif report.moved_count > 0:
            msg = (
                f"Terminé ! {report.moved_count} copie(s) envoyée(s) dans la Corbeille Windows "
                f"(environ {space} libérés)."
            )
            if report.skipped_errors > 0 or report.skipped_unsafe > 0:
                ignored = report.skipped_errors + report.skipped_unsafe
                msg += f" {ignored} fichier(s) protégé(s) ou utilisé(s) ont été laissés en place."
            self._status_var.set(msg)
            messagebox.showinfo(
                title="Nettoyage terminé",
                message=(
                    f"{report.moved_count} copie(s) en double ont été placées dans la Corbeille Windows.\n"
                    f"Espace récupérable : environ {space}.\n\n"
                    "Vos originaux sont intacts."
                ),
                parent=self.root,
            )
        else:
            self._status_var.set(
                "Aucun fichier n'a été déplacé. Tous vos originaux restent intacts."
            )

        # Rafraîchit la liste en retirant les fichiers déjà déplacés
        moved_set = set(report.moved_paths)
        updated_groups: list[DuplicateGroup] = []
        for group in self._groups:
            remaining = tuple(f for f in group.files if f.path not in moved_set)
            if len(remaining) >= 2:
                updated_groups.append(
                    DuplicateGroup(
                        digest=group.digest,
                        size_bytes=group.size_bytes,
                        files=remaining,
                        keep_path=group.keep_path,
                    )
                )
        self._groups = updated_groups
        self._populate_results()

    # --------------------------------------------------------------- Helpers UI

    def _clear_tree(self) -> None:
        self._row_file_map.clear()
        for item in self._tree.get_children():
            self._tree.delete(item)

    def _populate_results(self) -> None:
        self._clear_tree()
        if not self._groups:
            self._summary_var.set("")
            self._update_buttons()
            return

        total_duplicates = sum(len(g.duplicate_paths) for g in self._groups)
        total_bytes = sum(g.reclaimable_bytes for g in self._groups)
        self._summary_var.set(
            f"{len(self._groups)} groupe(s) · {total_duplicates} double(s) · "
            f"{format_size(total_bytes)} à récupérer"
        )

        root_dir = self._last_scan_root

        for idx, group in enumerate(self._groups):
            sample_name = group.keep_path.name
            group_label = f"{sample_name} ({group.copy_count} copies identiques)"
            group_id = self._tree.insert(
                "",
                "end",
                text=group_label,
                values=(
                    f"{len(group.duplicate_paths)} vers Corbeille",
                    "",
                    format_size(group.reclaimable_bytes),
                    "",
                ),
                open=idx < 25,
                tags=("group",),
            )

            for photo in group.files:
                is_kept = photo.path == group.keep_path
                action_text = "✓ Gardée" if is_kept else "→ Corbeille"
                tag = "keep" if is_kept else "recycle"
                location = self._format_location(photo.path.parent, root_dir)

                row_id = self._tree.insert(
                    group_id,
                    "end",
                    text=photo.path.name,
                    values=(
                        action_text,
                        format_date(photo.mtime),
                        format_size(photo.size_bytes),
                        location,
                    ),
                    tags=(tag,),
                )
                self._row_file_map[row_id] = (idx, photo.path)

        self._update_buttons()

    @staticmethod
    def _format_location(folder: Path, root_dir: Path | None) -> str:
        if root_dir is not None:
            try:
                rel = folder.relative_to(root_dir)
                return "Dossier choisi" if str(rel) == "." else str(rel)
            except ValueError:
                pass
        return str(folder)

    def _get_selected_file_info(self) -> tuple[int, Path] | None:
        selection = self._tree.selection()
        if not selection:
            return None
        return self._row_file_map.get(selection[0])

    def _update_buttons(self) -> None:
        busy = self._worker.is_running
        has_duplicates = any(len(g.duplicate_paths) > 0 for g in self._groups)
        row_info = self._get_selected_file_info()
        can_swap_keep = False
        if row_info is not None and not busy:
            group_idx, chosen_path = row_info
            if 0 <= group_idx < len(self._groups):
                can_swap_keep = chosen_path != self._groups[group_idx].keep_path

        self._choose_btn.configure(state="disabled" if busy else "normal")
        self._scan_btn.configure(
            state="disabled" if busy else "normal",
            bg=ACCENT_DISABLED if busy else ACCENT,
        )
        self._stop_btn.configure(state="normal" if busy else "disabled")
        self._clean_btn.configure(
            state="normal" if (has_duplicates and not busy) else "disabled",
            bg=SAFE_GREEN if (has_duplicates and not busy) else "#94A3B8",
        )
        self._keep_selected_btn.configure(
            state="normal" if can_swap_keep else "disabled"
        )
        self._open_folder_btn.configure(
            state="normal" if (row_info is not None and not busy) else "disabled"
        )


def enable_windows_dpi_awareness() -> None:
    """Améliore la netteté du texte sur les écrans haute densité Windows 10/11."""
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def run_app() -> None:
    """Démarre la boucle principale de l'interface graphique."""
    enable_windows_dpi_awareness()
    root = tk.Tk()
    PhotoDedupApp(root)
    root.mainloop()
