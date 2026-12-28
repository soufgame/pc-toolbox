"""Fenêtre principale et navigation intégrée du mini store."""

import tkinter as tk
from pathlib import Path
from .registry import APPS, AppDefinition
from .theme import (
    FONT_FAMILY,
    ModernCard,
    PillButton,
    apply_windows_titlebar,
    configure_ttk_styles,
    draw_rounded_rect,
    enable_high_dpi,
    get_palette,
    toggle_palette,
)
from .tooltip import Tooltip


class MainWindow:
    def __init__(self, root: tk.Tk, initial_app_id: str | None = None) -> None:
        self.root = root
        self.root.title("Mes Outils PC")
        self.root.minsize(780, 620)
        self.root.geometry("920x700")

        self._apply_theme_to_root()

        self.page = tk.Frame(root, bg=get_palette().bg)
        self.page.pack(fill="both", expand=True)
        self._current_app: AppDefinition | None = None

        self._show_home()
        if initial_app_id:
            app = next((item for item in APPS if item.id == initial_app_id), None)
            if app is not None:
                self._open_app(app)

    def _apply_theme_to_root(self) -> None:
        pal = get_palette()
        self.root.configure(bg=pal.bg)
        configure_ttk_styles(self.root, pal)
        apply_windows_titlebar(self.root, pal)

    def _toggle_theme(self) -> None:
        toggle_palette()
        self._apply_theme_to_root()
        self.page.configure(bg=get_palette().bg)
        if self._current_app is None:
            self._show_home()
        else:
            self._open_app(self._current_app)

    def _show_home(self) -> None:
        self._current_app = None
        pal = get_palette()
        for child in self.page.winfo_children():
            child.destroy()

        body = tk.Frame(self.page, bg=pal.bg, padx=40, pady=24)
        body.pack(fill="both", expand=True)

        # En-tête moderne avec bouton de bascule Sombre / Clair
        header = tk.Frame(body, bg=pal.bg)
        header.pack(fill="x", pady=(0, 20))

        title_col = tk.Frame(header, bg=pal.bg)
        title_col.pack(side="left", fill="x", expand=True)
        tk.Label(
            title_col,
            text="Mes Outils PC",
            bg=pal.bg,
            fg=pal.ink,
            font=(FONT_FAMILY, 24, "bold"),
        ).pack(anchor="w")
        tk.Label(
            title_col,
            text="Des utilitaires locaux, simples et sûrs pour entretenir votre ordinateur.",
            bg=pal.bg,
            fg=pal.muted,
            font=(FONT_FAMILY, 10),
        ).pack(anchor="w", pady=(5, 0))

        toggle_label = "☀️ Mode clair" if pal.is_dark else "🌙 Mode sombre"
        PillButton(
            header,
            text=toggle_label,
            command=self._toggle_theme,
            palette=pal,
            height=36,
            padx=16,
        ).pack(side="right", anchor="n", pady=(4, 0))

        # Grille 2x2 de cartes arrondies
        grid = tk.Frame(body, bg=pal.bg)
        grid.pack(fill="x")
        for index, definition in enumerate(APPS):
            card = ModernCard(
                grid,
                icon=definition.icon,
                title=definition.title,
                subtitle=definition.short_desc,
                on_click=lambda app=definition: self._open_app(app),
                on_hover=lambda text=definition.hover_description: self._set_explanation(text),
                palette=pal,
                height=134,
            )
            pad_right = 14 if index % 2 == 0 else 0
            card.grid(
                row=index // 2,
                column=index % 2,
                sticky="nsew",
                padx=(0, pad_right),
                pady=(0, 12),
            )
            Tooltip(card, definition.hover_description)

        for col in range(2):
            grid.columnconfigure(col, weight=1)

        # Barre d'information arrondie en bas
        self._explanation_text = "Survolez un outil pour découvrir ce qu’il fait."
        self._info_bar = tk.Canvas(
            body, height=58, bg=pal.bg, highlightthickness=0, bd=0
        )
        self._info_bar.pack(fill="x", side="bottom", pady=(14, 0))
        self._info_bar.bind("<Configure>", lambda _e: self._draw_info_bar())
        self._draw_info_bar()

    def _set_explanation(self, text: str) -> None:
        self._explanation_text = text
        self._draw_info_bar()

    def _draw_info_bar(self) -> None:
        if not hasattr(self, "_info_bar") or not self._info_bar.winfo_exists():
            return
        pal = get_palette()
        c = self._info_bar
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 40:
            return
        draw_rounded_rect(
            c, 1, 1, w - 2, h - 2, radius=14, fill=pal.surface_alt, outline=pal.border, width=1
        )
        c.create_text(
            18,
            h / 2,
            text=f"💡  {self._explanation_text}",
            anchor="w",
            fill=pal.muted,
            font=(FONT_FAMILY, 9),
            width=max(200, w - 180),
        )
        c.create_text(
            w - 18,
            h / 2,
            text="100 % local",
            anchor="e",
            fill=pal.subtle,
            font=(FONT_FAMILY, 8, "bold"),
        )

    def _open_app(self, definition: AppDefinition) -> None:
        self._current_app = definition
        pal = get_palette()
        for child in self.page.winfo_children():
            child.destroy()
        host = tk.Frame(self.page, bg=pal.bg)
        host.pack(fill="both", expand=True)
        definition.factory(host, self._show_home)


def run(initial_app_id: str | None = None, ready_file: Path | None = None) -> None:
    enable_high_dpi()
    root = tk.Tk()
    MainWindow(root, initial_app_id=initial_app_id)
    if ready_file is not None:
        try:
            ready_file.write_text("ready", encoding="utf-8")
        except OSError:
            pass
    root.mainloop()
