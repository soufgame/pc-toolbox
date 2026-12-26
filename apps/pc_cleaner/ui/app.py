"""Interface graphique Tkinter compacte, épurée et rassurante pour débutants."""

from __future__ import annotations

import ctypes
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from cleaner.config import APP_NAME, POLL_INTERVAL_MS
from cleaner.engine import CleanerEngine
from cleaner.models import (
    CleanReport,
    DiskStatus,
    ModuleScanResult,
    ProgressEvent,
    ScanReport,
    format_size,
)
from cleaner.worker import CleanerWorker

# Palette claire, douce et moderne
BG_APP = "#F5F7FA"
BG_CARD = "#FFFFFF"
BORDER_CARD = "#E3E8EF"
DIVIDER = "#F0F3F7"
TEXT_PRIMARY = "#182230"
TEXT_SECONDARY = "#667085"
TEXT_MUTED = "#8A94A6"

COLOR_OK = "#16A34A"
COLOR_OK_BG = "#ECFDF3"
COLOR_OK_TEXT = "#14532D"
COLOR_OK_HOVER = "#15803D"

COLOR_WARN = "#EA580C"
COLOR_CRIT = "#DC2626"

COLOR_BTN_DISABLED_BG = "#D0D7E2"
COLOR_BTN_DISABLED_FG = "#667085"
COLOR_TRACK = "#E5E9F0"

FONT_FAMILY = "Segoe UI" if sys.platform == "win32" else "TkDefaultFont"

_SHORT_SUBTITLES: dict[str, str] = {
    "recycle_bin": "Éléments déjà supprimés",
    "temp_files": "Fichiers devenus inutiles",
    "old_installers": "Installateurs de plus de 30 jours",
}


def _enable_high_dpi() -> None:
    """Améliore la netteté du texte sur les écrans Windows modernes."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (OSError, AttributeError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (OSError, AttributeError):
            pass


def _level_color(level: str) -> str:
    if level == "critical":
        return COLOR_CRIT
    if level == "warning":
        return COLOR_WARN
    return COLOR_OK


def _short_disk_headline(status: DiskStatus) -> str:
    if status.total_bytes <= 0:
        return "Espace indisponible"
    if status.level == "critical":
        return "Ordinateur presque plein"
    if status.level == "warning":
        return "Espace bientôt plein"
    return "Espace confortable"


def _draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float,
    **kwargs,
) -> int:
    """Dessine un rectangle à coins arrondis sur un Canvas Tkinter."""
    r = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


class CleanerApp:
    """Petite fenêtre simple et guidée, jamais en plein écran."""

    def __init__(
        self,
        root: tk.Misc,
        engine: CleanerEngine | None = None,
        on_back=None,
    ) -> None:
        self.parent = root
        self.root = root.winfo_toplevel()
        self.on_back = on_back
        self.engine = engine or CleanerEngine()
        self.worker = CleanerWorker(self.engine)

        self._closing = False
        self._after_id: str | None = None
        self._is_busy = False
        self._last_scan: ScanReport | None = None

        self._module_vars: dict[str, tk.BooleanVar] = {}
        self._module_size_labels: dict[str, tk.Label] = {}
        self._module_checks: dict[str, tk.Checkbutton] = {}
        self._module_results: dict[str, ModuleScanResult] = {}

        self._configure_styles()
        self._build_ui()
        self._configure_window()

        if isinstance(self.parent, tk.Tk):
            self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._schedule_poll()
        self.root.after(180, self._start_scan)

    def _configure_window(self) -> None:
        if not isinstance(self.parent, tk.Tk):
            return
        self.root.title(APP_NAME)
        self.root.configure(bg=BG_APP)
        self.root.resizable(False, False)  # Petite fenêtre fixe, jamais plein écran

        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        try:
            scale = float(self.root.tk.call("tk", "scaling"))
        except (tk.TclError, ValueError):
            scale = 1.33
        preferred_w = int(round(220 * scale))
        width = min(max(self.root.winfo_reqwidth(), preferred_w), screen_w - 40)
        self._info_label.configure(wraplength=max(220, width - 52))
        self.root.update_idletasks()
        height = min(self.root.winfo_reqheight(), screen_h - 80)

        pos_x = max(0, (screen_w - width) // 2)
        pos_y = max(0, (screen_h - height) // 2 - 20)
        self.root.geometry(f"{width}x{height}+{pos_x}+{pos_y}")

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Clean.Horizontal.TProgressbar",
            troughcolor=COLOR_TRACK,
            background=COLOR_OK,
            bordercolor=COLOR_TRACK,
            lightcolor=COLOR_OK,
            darkcolor=COLOR_OK,
            thickness=4,
        )

    def _build_ui(self) -> None:
        container = tk.Frame(self.parent, bg=BG_APP, padx=14, pady=12)
        container.pack(fill="both", expand=True)

        # --- En-tête minimaliste ---
        header = tk.Frame(container, bg=BG_APP)
        header.pack(fill="x", pady=(0, 8))

        icon_canvas = tk.Canvas(
            header, width=30, height=30, bg=BG_APP, highlightthickness=0
        )
        icon_canvas.pack(side="left", padx=(0, 8))
        _draw_rounded_rect(icon_canvas, 1, 1, 29, 29, 8, fill=COLOR_OK, outline="")
        icon_canvas.create_polygon(
            15, 6, 23, 10, 22, 18, 15, 24, 8, 18, 7, 10,
            fill="#FFFFFF", outline=""
        )
        icon_canvas.create_line(
            11, 15, 14, 18, 19, 12,
            fill=COLOR_OK, width=2.2, capstyle="round", joinstyle="round"
        )

        title_col = tk.Frame(header, bg=BG_APP)
        title_col.pack(side="left", fill="x", expand=True)
        tk.Label(
            title_col,
            text=APP_NAME,
            bg=BG_APP,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 12, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            title_col,
            text="Nettoyage simple et sans risque",
            bg=BG_APP,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 8),
            anchor="w",
        ).pack(fill="x")

        # --- Carte compacte de la jauge ---
        disk_card = tk.Frame(
            container,
            bg=BG_CARD,
            highlightbackground=BORDER_CARD,
            highlightthickness=1,
            padx=12,
            pady=9,
        )
        disk_card.pack(fill="x", pady=(0, 8))

        disk_top = tk.Frame(disk_card, bg=BG_CARD)
        disk_top.pack(fill="x")

        self._status_dot = tk.Canvas(
            disk_top, width=10, height=10, bg=BG_CARD, highlightthickness=0
        )
        self._status_dot.pack(side="left", padx=(0, 6))
        self._dot_item = self._status_dot.create_oval(
            1, 1, 9, 9, fill=COLOR_TRACK, outline=""
        )

        self._disk_title_label = tk.Label(
            disk_top,
            text="Analyse de l'espace…",
            bg=BG_CARD,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        )
        self._disk_title_label.pack(side="left", fill="x", expand=True)

        self._disk_pct_label = tk.Label(
            disk_top,
            text="-- %",
            bg=BG_CARD,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9, "bold"),
        )
        self._disk_pct_label.pack(side="right")

        self._gauge_canvas = tk.Canvas(
            disk_card, width=1, height=10, bg=BG_CARD, highlightthickness=0
        )
        self._gauge_canvas.pack(fill="x", pady=(6, 4))
        self._gauge_canvas.bind("<Configure>", lambda _e: self._redraw_gauge())
        self._gauge_percent = 0.0
        self._gauge_color = COLOR_OK

        self._disk_detail_label = tk.Label(
            disk_card,
            text="Un instant…",
            bg=BG_CARD,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 8),
            anchor="w",
        )
        self._disk_detail_label.pack(fill="x")

        # --- Carte épurée des 3 catégories ---
        modules_card = tk.Frame(
            container,
            bg=BG_CARD,
            highlightbackground=BORDER_CARD,
            highlightthickness=1,
            padx=12,
            pady=8,
        )
        modules_card.pack(fill="x", pady=(0, 8))

        for idx, mod in enumerate(self.engine.modules):
            if idx > 0:
                tk.Frame(modules_card, bg=DIVIDER, height=1).pack(fill="x", pady=5)

            row = tk.Frame(modules_card, bg=BG_CARD)
            row.pack(fill="x")

            var = tk.BooleanVar(value=mod.selected_by_default)
            self._module_vars[mod.module_id] = var

            chk = tk.Checkbutton(
                row,
                variable=var,
                bg=BG_CARD,
                activebackground=BG_CARD,
                selectcolor=BG_CARD,
                bd=0,
                highlightthickness=0,
                cursor="hand2",
                command=self._update_summary_and_button,
            )
            chk.pack(side="left", padx=(0, 4))
            self._module_checks[mod.module_id] = chk

            text_col = tk.Frame(row, bg=BG_CARD, cursor="hand2")
            text_col.pack(side="left", fill="x", expand=True)

            title_lbl = tk.Label(
                text_col,
                text=mod.display_name,
                bg=BG_CARD,
                fg=TEXT_PRIMARY,
                font=(FONT_FAMILY, 9, "bold"),
                anchor="w",
            )
            title_lbl.pack(fill="x")

            subtitle_text = _SHORT_SUBTITLES.get(mod.module_id, mod.description)
            sub_lbl = tk.Label(
                text_col,
                text=subtitle_text,
                bg=BG_CARD,
                fg=TEXT_SECONDARY,
                font=(FONT_FAMILY, 7),
                anchor="w",
            )
            sub_lbl.pack(fill="x")

            # Rendre toute la ligne cliquable pour cocher/décocher facilement
            def _toggle_row(_event, m_id: str = mod.module_id) -> None:
                if self._is_busy:
                    return
                v = self._module_vars[m_id]
                v.set(not v.get())
                self._update_summary_and_button()

            for w in (text_col, title_lbl, sub_lbl):
                w.bind("<Button-1>", _toggle_row)

            size_lbl = tk.Label(
                row,
                text="…",
                bg=BG_CARD,
                fg=TEXT_MUTED,
                font=(FONT_FAMILY, 8, "bold"),
                anchor="e",
            )
            size_lbl.pack(side="right", padx=(10, 0))
            self._module_size_labels[mod.module_id] = size_lbl

        tk.Frame(modules_card, bg=DIVIDER, height=1).pack(fill="x", pady=(6, 5))
        self._total_label = tk.Label(
            modules_card,
            text="Calcul de l'espace récupérable…",
            bg=BG_CARD,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 8, "bold"),
            anchor="w",
        )
        self._total_label.pack(fill="x")

        # --- Bandeau unique (rassurant par défaut, résumé vert après nettoyage) ---
        self._info_banner = tk.Frame(
            container,
            bg=COLOR_OK_BG,
            highlightbackground="#BBF7D0",
            highlightthickness=1,
            padx=10,
            pady=5,
        )
        self._info_banner.pack(fill="x", pady=(0, 6))
        self._info_label = tk.Label(
            self._info_banner,
            text="Photos, documents et musiques jamais touchés.",
            bg=COLOR_OK_BG,
            fg=COLOR_OK_TEXT,
            font=(FONT_FAMILY, 8),
            anchor="w",
            justify="left",
        )
        self._info_label.pack(fill="x")

        # --- Zone de progression discrète ---
        status_frame = tk.Frame(container, bg=BG_APP, height=26)
        status_frame.pack(fill="x", pady=(0, 6))
        status_frame.pack_propagate(False)

        self._status_label = tk.Label(
            status_frame,
            text="Préparation…",
            bg=BG_APP,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 8),
            anchor="w",
        )
        self._status_label.pack(fill="x")

        self._progress_bar = ttk.Progressbar(
            status_frame,
            style="Clean.Horizontal.TProgressbar",
            mode="indeterminate",
        )

        # --- Actions principales ---
        actions = tk.Frame(container, bg=BG_APP)
        actions.pack(side="bottom", fill="x")

        self._clean_btn = tk.Button(
            actions,
            text="Nettoyer sans risque",
            font=(FONT_FAMILY, 10, "bold"),
            bg=COLOR_BTN_DISABLED_BG,
            fg=COLOR_BTN_DISABLED_FG,
            activebackground=COLOR_OK_HOVER,
            activeforeground="#FFFFFF",
            disabledforeground=COLOR_BTN_DISABLED_FG,
            relief="flat",
            bd=0,
            padx=12,
            pady=8,
            cursor="hand2",
            state="disabled",
            command=self._on_clean_clicked,
        )
        self._clean_btn.pack(fill="x")
        self._clean_btn.bind("<Enter>", self._on_clean_btn_enter)
        self._clean_btn.bind("<Leave>", self._on_clean_btn_leave)

        self._rescan_btn = tk.Button(
            actions,
            text="Réanalyser",
            font=(FONT_FAMILY, 8),
            bg=BG_APP,
            fg=TEXT_SECONDARY,
            activebackground=BG_APP,
            activeforeground=TEXT_PRIMARY,
            relief="flat",
            bd=0,
            pady=4,
            cursor="hand2",
            command=self._start_scan,
        )
        self._rescan_btn.pack(pady=(3, 0))

    # --- Survol du bouton principal ---

    def _on_clean_btn_enter(self, _event) -> None:
        if str(self._clean_btn.cget("state")) == "normal":
            self._clean_btn.configure(bg=COLOR_OK_HOVER)

    def _on_clean_btn_leave(self, _event) -> None:
        if str(self._clean_btn.cget("state")) == "normal":
            self._clean_btn.configure(bg=COLOR_OK)

    # --- Jauge arrondie ---

    def _redraw_gauge(self) -> None:
        canvas = self._gauge_canvas
        canvas.delete("all")
        width = max(40, canvas.winfo_width())
        y1, y2 = 1, 9

        _draw_rounded_rect(canvas, 0, y1, width, y2, 4, fill=COLOR_TRACK, outline="")

        pct = max(0.0, min(100.0, self._gauge_percent))
        if pct > 0:
            fill_w = max(8.0, min(float(width), width * (pct / 100.0)))
            _draw_rounded_rect(
                canvas, 0, y1, fill_w, y2, 4, fill=self._gauge_color, outline=""
            )

    def _apply_disk_status(self, status: DiskStatus) -> None:
        color = _level_color(status.level)
        self._gauge_percent = status.used_percent
        self._gauge_color = color

        self._status_dot.itemconfigure(self._dot_item, fill=color)
        self._disk_title_label.configure(text=_short_disk_headline(status))
        self._disk_pct_label.configure(text=f"{status.used_percent:.0f} %", fg=color)

        if status.total_bytes > 0:
            detail = f"{format_size(status.free_bytes)} libres sur {format_size(status.total_bytes)}"
        else:
            detail = status.advice
        self._disk_detail_label.configure(text=detail)
        self._redraw_gauge()

    # --- Actions utilisateur ---

    def _start_scan(self) -> None:
        if self._is_busy or self._closing:
            return
        self._set_default_banner()
        if not self.worker.start_scan():
            return
        self._set_busy(True, "Analyse en cours…")
        for lbl in self._module_size_labels.values():
            lbl.configure(text="…", fg=TEXT_MUTED)
        self._total_label.configure(text="Calcul de l'espace récupérable…")

    def _on_clean_clicked(self) -> None:
        if self._is_busy or self._closing:
            return
        selected_ids = self._get_selected_module_ids()
        if not selected_ids:
            return

        selected_bytes = sum(
            self._module_results[mid].estimated_bytes
            for mid in selected_ids
            if mid in self._module_results
        )
        confirmed = messagebox.askyesno(
            APP_NAME,
            f"Nettoyer environ {format_size(selected_bytes)} maintenant ?\n\n"
            f"Vos photos, documents et musiques ne seront pas touchés.",
            parent=self.root,
        )
        if not confirmed:
            return

        self._set_default_banner()
        if not self.worker.start_clean(selected_ids):
            return
        self._set_busy(True, "Nettoyage en cours…")

    def _get_selected_module_ids(self) -> list[str]:
        selected: list[str] = []
        for mid, var in self._module_vars.items():
            res = self._module_results.get(mid)
            if var.get() and res is not None and (res.item_count > 0 or res.estimated_bytes > 0):
                selected.append(mid)
        return selected

    def _set_busy(self, busy: bool, status_message: str) -> None:
        self._is_busy = busy
        self._status_label.configure(text=status_message)

        if busy:
            if not self._progress_bar.winfo_ismapped():
                self._progress_bar.pack(fill="x", pady=(3, 0))
            self._progress_bar.start(14)
            self._rescan_btn.configure(state="disabled")
            for chk in self._module_checks.values():
                chk.configure(state="disabled")
            self._clean_btn.configure(
                state="disabled",
                bg=COLOR_BTN_DISABLED_BG,
                fg=COLOR_BTN_DISABLED_FG,
            )
        else:
            self._progress_bar.stop()
            if self._progress_bar.winfo_ismapped():
                self._progress_bar.pack_forget()
            self._rescan_btn.configure(state="normal")
            for chk in self._module_checks.values():
                chk.configure(state="normal")
            self._update_summary_and_button()

    def _update_summary_and_button(self) -> None:
        if self._is_busy:
            return

        if self._last_scan is None:
            self._clean_btn.configure(
                state="disabled",
                bg=COLOR_BTN_DISABLED_BG,
                fg=COLOR_BTN_DISABLED_FG,
            )
            return

        selected_ids = self._get_selected_module_ids()
        selected_bytes = sum(
            self._module_results[mid].estimated_bytes
            for mid in selected_ids
            if mid in self._module_results
        )
        selected_items = sum(
            self._module_results[mid].item_count
            for mid in selected_ids
            if mid in self._module_results
        )

        if selected_ids and (selected_bytes > 0 or selected_items > 0):
            if selected_bytes > 0:
                self._total_label.configure(
                    text=f"Récupérable : environ {format_size(selected_bytes)}"
                )
            else:
                self._total_label.configure(
                    text=f"{selected_items} éléments à nettoyer"
                )
            self._clean_btn.configure(
                state="normal",
                bg=COLOR_OK,
                fg="#FFFFFF",
            )
        else:
            if self._last_scan.total_items == 0:
                self._total_label.configure(text="Tout est déjà propre.")
            else:
                self._total_label.configure(text="Cochez au moins une catégorie.")
            self._clean_btn.configure(
                state="disabled",
                bg=COLOR_BTN_DISABLED_BG,
                fg=COLOR_BTN_DISABLED_FG,
            )

    def _set_default_banner(self) -> None:
        self._info_banner.configure(highlightbackground="#BBF7D0")
        self._info_label.configure(
            text="Photos, documents et musiques jamais touchés."
        )

    def _set_result_banner(self, message: str) -> None:
        self._info_banner.configure(highlightbackground="#86EFAC")
        self._info_label.configure(text=message)

    # --- Boucle de réception asynchrone (root.after 100 ms) ---

    def _schedule_poll(self) -> None:
        if self._closing:
            return
        self._after_id = self.root.after(POLL_INTERVAL_MS, self._poll_events)

    def _poll_events(self) -> None:
        self._after_id = None
        if self._closing:
            return

        for event in self.worker.drain_events():
            self._handle_event(event)

        self._schedule_poll()

    def _handle_event(self, event: ProgressEvent) -> None:
        if event.kind == "progress":
            self._status_label.configure(text=event.message)
        elif event.kind == "scan_done" and isinstance(event.payload, ScanReport):
            self._apply_scan_report(event.payload)
        elif event.kind == "clean_done" and isinstance(event.payload, CleanReport):
            self._apply_clean_report(event.payload)
        elif event.kind == "error":
            self._set_busy(False, event.message)
            messagebox.showwarning(APP_NAME, event.message, parent=self.root)

    def _apply_scan_report(self, report: ScanReport) -> None:
        self._last_scan = report
        self._apply_disk_status(report.disk_status)

        self._module_results.clear()
        for res in report.modules:
            self._module_results[res.module_id] = res
            lbl = self._module_size_labels.get(res.module_id)
            var = self._module_vars.get(res.module_id)
            if lbl is None or var is None:
                continue

            if res.error:
                lbl.configure(text="Indisponible", fg=TEXT_MUTED)
                var.set(False)
            elif res.item_count == 0 and res.estimated_bytes == 0:
                lbl.configure(text="Propre", fg=COLOR_OK)
                var.set(False)
            else:
                if res.estimated_bytes > 0:
                    size_text = format_size(res.estimated_bytes)
                elif res.item_count == 1:
                    size_text = "1 élément"
                else:
                    size_text = f"{res.item_count} éléments"
                lbl.configure(text=size_text, fg=TEXT_PRIMARY)
                if not var.get():
                    var.set(res.selected_by_default)

        msg = "Prêt." if report.total_items > 0 else "Aucun fichier inutile trouvé."
        self._set_busy(False, msg)

    def _apply_clean_report(self, report: CleanReport) -> None:
        self._apply_disk_status(report.disk_after)

        cleaned_map = {r.module_id: r for r in report.modules}
        for mod_id, clean_res in cleaned_map.items():
            lbl = self._module_size_labels.get(mod_id)
            var = self._module_vars.get(mod_id)
            if lbl is not None:
                if clean_res.error:
                    lbl.configure(text="Partiel", fg=COLOR_WARN)
                else:
                    lbl.configure(text="Nettoyé", fg=COLOR_OK)
            if var is not None:
                var.set(False)
            if mod_id in self._module_results:
                old = self._module_results[mod_id]
                self._module_results[mod_id] = ModuleScanResult(
                    module_id=old.module_id,
                    display_name=old.display_name,
                    description=old.description,
                    item_count=0,
                    estimated_bytes=0,
                    reassuring_note=old.reassuring_note,
                    error=clean_res.error,
                    selected_by_default=old.selected_by_default,
                )

        displayed_gain = (
            report.real_disk_gain_bytes
            if report.real_disk_gain_bytes > 0
            else report.reported_freed_bytes
        )

        if displayed_gain > 0:
            summary = f"Terminé ! {format_size(displayed_gain)} libérés."
        elif report.total_deleted > 0:
            summary = f"Terminé ! {report.total_deleted} éléments retirés."
        else:
            summary = "Terminé : votre ordinateur était déjà propre."

        if report.total_skipped > 0:
            summary += f" ({report.total_skipped} en cours d'utilisation ignorés)"

        self._set_result_banner(summary)
        self._last_scan = ScanReport(
            disk_status=report.disk_after,
            modules=list(self._module_results.values()),
            total_items=sum(r.item_count for r in self._module_results.values()),
            total_estimated_bytes=sum(
                r.estimated_bytes for r in self._module_results.values()
            ),
            duration_seconds=report.duration_seconds,
        )
        self._set_busy(False, "Tout est propre.")

    def _on_close(self) -> None:
        self._closing = True
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        self.worker.cancel()
        if self.on_back:
            self.on_back()
        else:
            self.root.destroy()


def launch_app() -> None:
    """Point d'entrée GUI de l'application."""
    _enable_high_dpi()
    root = tk.Tk()
    CleanerApp(root)
    root.mainloop()
