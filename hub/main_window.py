"""Fenêtre principale et navigation intégrée du mini store."""

import tkinter as tk
from pathlib import Path
from .registry import APPS, AppDefinition
from .tooltip import Tooltip

BG = "#F3F6FB"
INK = "#172033"
MUTED = "#64748B"
ACCENT = "#2563EB"


class MainWindow:
    def __init__(self, root: tk.Tk, initial_app_id: str | None = None) -> None:
        self.root = root
        self.root.title("Mes Outils PC")
        self.root.configure(bg=BG)
        self.root.minsize(700, 500)
        self.root.geometry("840x590")
        self.page = tk.Frame(root, bg=BG)
        self.page.pack(fill="both", expand=True)
        self._show_home()
        if initial_app_id:
            app = next((item for item in APPS if item.id == initial_app_id), None)
            if app is not None:
                self._open_app(app)

    def _show_home(self) -> None:
        for child in self.page.winfo_children():
            child.destroy()
        body = tk.Frame(self.page, bg=BG, padx=48, pady=38)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="Mes Outils PC", bg=BG, fg=INK,
                 font=("Segoe UI", 25, "bold")).pack(anchor="w")
        tk.Label(body, text="Des outils simples pour prendre soin de votre ordinateur.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 11)).pack(anchor="w", pady=(7, 26))
        grid = tk.Frame(body, bg=BG)
        grid.pack(fill="x")
        for index, definition in enumerate(APPS):
            card = self._make_card(grid, definition)
            card.grid(row=index // 2, column=index % 2, sticky="nsew", padx=(0, 14), pady=(0, 14))
        for col in range(2):
            grid.columnconfigure(col, weight=1)
        self.explanation = tk.Label(body, text="Survolez un outil pour découvrir ce qu’il fait.",
                                    bg="#E8EEF8", fg="#334155", anchor="w", justify="left",
                                    padx=14, pady=12, font=("Segoe UI", 9), wraplength=650)
        self.explanation.pack(fill="x", side="bottom")

    def _make_card(self, parent: tk.Widget, definition: AppDefinition) -> tk.Frame:
        card = tk.Frame(parent, bg="#FFFFFF", highlightbackground="#DCE4F0",
                        highlightthickness=1, padx=18, pady=17, cursor="hand2")
        icon = tk.Label(card, text=definition.icon, bg="#FFFFFF", font=("Segoe UI Emoji", 23))
        icon.pack(anchor="w")
        title = tk.Label(card, text=definition.title, bg="#FFFFFF", fg=INK,
                         font=("Segoe UI", 12, "bold"), anchor="w")
        title.pack(fill="x", pady=(8, 3))
        subtitle = tk.Label(card, text=definition.short_desc, bg="#FFFFFF", fg=MUTED,
                            font=("Segoe UI", 9), anchor="w")
        subtitle.pack(fill="x")
        def enter(_event=None):
            card.configure(bg="#F8FAFF", highlightbackground=ACCENT)
            for item in (icon, title, subtitle): item.configure(bg="#F8FAFF")
            self.explanation.configure(text=definition.hover_description)
        def leave(_event=None):
            card.configure(bg="#FFFFFF", highlightbackground="#DCE4F0")
            for item in (icon, title, subtitle): item.configure(bg="#FFFFFF")
        for widget in (card, icon, title, subtitle):
            widget.bind("<Enter>", enter)
            widget.bind("<Leave>", leave)
            widget.bind("<Button-1>", lambda _e, app=definition: self._open_app(app))
        Tooltip(card, definition.hover_description)
        return card

    def _open_app(self, definition: AppDefinition) -> None:
        for child in self.page.winfo_children():
            child.destroy()
        host = tk.Frame(self.page, bg=BG)
        host.pack(fill="both", expand=True)
        definition.factory(host, self._show_home)


def run(initial_app_id: str | None = None, ready_file: Path | None = None) -> None:
    root = tk.Tk()
    MainWindow(root, initial_app_id=initial_app_id)
    if ready_file is not None:
        try:
            ready_file.write_text("ready", encoding="utf-8")
        except OSError:
            pass
    root.mainloop()
