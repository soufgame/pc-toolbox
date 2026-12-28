"""Infobulle Tkinter légère, sans dépendance externe, adaptée au thème actif."""

import tkinter as tk
from .theme import FONT_FAMILY, get_palette


class Tooltip:
    def __init__(self, widget: tk.Widget, text: str, delay_ms: int = 280) -> None:
        self.widget = widget
        self.text = text
        self.delay_ms = delay_ms
        self.window: tk.Toplevel | None = None
        self._after_id: str | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def _schedule(self, _event=None) -> None:
        self._cancel()
        if not self.text:
            return
        self._after_id = self.widget.after(self.delay_ms, self.show)

    def _cancel(self) -> None:
        if self._after_id is not None:
            try:
                self.widget.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def show(self, _event=None) -> None:
        self._after_id = None
        if self.window is not None or not self.text:
            return
        pal = get_palette()
        x = self.widget.winfo_rootx() + 14
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 8
        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)
        self.window.wm_geometry(f"+{x}+{y}")
        frame = tk.Frame(
            self.window,
            bg=pal.tooltip_bg,
            highlightbackground=pal.tooltip_border,
            highlightthickness=1,
        )
        frame.pack()
        tk.Label(
            frame,
            text=self.text,
            justify="left",
            wraplength=320,
            bg=pal.tooltip_bg,
            fg=pal.tooltip_fg,
            padx=14,
            pady=10,
            font=(FONT_FAMILY, 9),
        ).pack()

    def hide(self, _event=None) -> None:
        self._cancel()
        if self.window is not None:
            self.window.destroy()
            self.window = None
