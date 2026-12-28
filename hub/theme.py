"""Système de thème moderne 2026 pour Tkinter (100 % natif, zéro dépendance)."""

from __future__ import annotations

import ctypes
import sys
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
from typing import Callable


FONT_FAMILY = "Segoe UI" if sys.platform == "win32" else "TkDefaultFont"


@dataclass(frozen=True)
class ThemePalette:
    name: str
    is_dark: bool
    bg: str
    surface: str
    surface_hover: str
    surface_alt: str
    border: str
    border_hover: str
    accent: str
    accent_hover: str
    accent_soft: str
    accent_fg: str
    ink: str
    muted: str
    subtle: str
    tooltip_bg: str
    tooltip_fg: str
    tooltip_border: str


DARK_PALETTE = ThemePalette(
    name="dark",
    is_dark=True,
    bg="#0B0F19",
    surface="#131B2E",
    surface_hover="#1A2540",
    surface_alt="#0F1524",
    border="#232E47",
    border_hover="#3B82F6",
    accent="#3B82F6",
    accent_hover="#2563EB",
    accent_soft="#172554",
    accent_fg="#93C5FD",
    ink="#F1F5F9",
    muted="#94A3B8",
    subtle="#64748B",
    tooltip_bg="#1E293B",
    tooltip_fg="#F8FAFC",
    tooltip_border="#334155",
)

LIGHT_PALETTE = ThemePalette(
    name="light",
    is_dark=False,
    bg="#F4F7FB",
    surface="#FFFFFF",
    surface_hover="#F8FAFF",
    surface_alt="#E9EFF8",
    border="#DCE4F0",
    border_hover="#2563EB",
    accent="#2563EB",
    accent_hover="#1D4ED8",
    accent_soft="#DBEAFE",
    accent_fg="#1D4ED8",
    ink="#0F172A",
    muted="#475569",
    subtle="#64748B",
    tooltip_bg="#0F172A",
    tooltip_fg="#F8FAFC",
    tooltip_border="#1E293B",
)

_CURRENT_PALETTE: ThemePalette = DARK_PALETTE


def get_palette() -> ThemePalette:
    return _CURRENT_PALETTE


def set_palette(mode: str) -> ThemePalette:
    global _CURRENT_PALETTE
    _CURRENT_PALETTE = DARK_PALETTE if mode == "dark" else LIGHT_PALETTE
    return _CURRENT_PALETTE


def toggle_palette() -> ThemePalette:
    return set_palette("light" if _CURRENT_PALETTE.is_dark else "dark")


def enable_high_dpi() -> None:
    """Active le rendu High-DPI sur Windows pour des polices et tracés nets."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (OSError, AttributeError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (OSError, AttributeError):
            pass


def _hex_to_colorref(hex_color: str) -> int:
    """Convertit #RRGGBB en COLORREF Windows (0x00BBGGRR)."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def apply_windows_titlebar(window: tk.Misc, palette: ThemePalette | None = None) -> None:
    """Applique le thème sombre/clair et les coins arrondis Windows 11 à la barre de titre."""
    if sys.platform != "win32":
        return
    pal = palette or _CURRENT_PALETTE
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            hwnd = window.winfo_id()
        dwmapi = ctypes.windll.dwmapi

        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20 (fallback 19 sur anciennes builds Win10)
        dark_val = ctypes.c_int(1 if pal.is_dark else 0)
        res = dwmapi.DwmSetWindowAttribute(
            hwnd, 20, ctypes.byref(dark_val), ctypes.sizeof(dark_val)
        )
        if res != 0:
            dwmapi.DwmSetWindowAttribute(
                hwnd, 19, ctypes.byref(dark_val), ctypes.sizeof(dark_val)
            )

        # DWMWA_WINDOW_CORNER_PREFERENCE = 33 -> DWMWCP_ROUND = 2
        corner_pref = ctypes.c_int(2)
        dwmapi.DwmSetWindowAttribute(
            hwnd, 33, ctypes.byref(corner_pref), ctypes.sizeof(corner_pref)
        )

        # DWMWA_CAPTION_COLOR = 35 -> harmonise la barre de titre avec le fond
        caption_color = ctypes.c_int(_hex_to_colorref(pal.bg))
        dwmapi.DwmSetWindowAttribute(
            hwnd, 35, ctypes.byref(caption_color), ctypes.sizeof(caption_color)
        )
    except (OSError, AttributeError, ValueError):
        pass


def configure_ttk_styles(root: tk.Misc, palette: ThemePalette | None = None) -> None:
    """Configure les styles ttk globaux pour moderniser les sous-applications."""
    pal = palette or _CURRENT_PALETTE
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", background=pal.bg, foreground=pal.ink, font=(FONT_FAMILY, 10))
    style.configure("TFrame", background=pal.bg)
    style.configure("TLabel", background=pal.bg, foreground=pal.ink, font=(FONT_FAMILY, 10))
    style.configure(
        "Muted.TLabel", background=pal.bg, foreground=pal.muted, font=(FONT_FAMILY, 9)
    )

    style.configure(
        "TButton",
        background=pal.surface,
        foreground=pal.ink,
        bordercolor=pal.border,
        lightcolor=pal.surface,
        darkcolor=pal.surface,
        borderwidth=1,
        focusthickness=0,
        padding=(12, 7),
        font=(FONT_FAMILY, 9, "bold"),
    )
    style.map(
        "TButton",
        background=[
            ("disabled", pal.surface_alt),
            ("pressed", pal.accent_soft),
            ("active", pal.surface_hover),
        ],
        foreground=[("disabled", pal.subtle), ("active", pal.ink)],
        bordercolor=[("active", pal.border_hover)],
    )

    style.configure(
        "TEntry",
        fieldbackground=pal.surface,
        foreground=pal.ink,
        insertcolor=pal.ink,
        bordercolor=pal.border,
        lightcolor=pal.border,
        darkcolor=pal.border,
        padding=(8, 6),
    )
    style.map("TEntry", bordercolor=[("focus", pal.accent)])

    style.configure(
        "TCombobox",
        fieldbackground=pal.surface,
        background=pal.surface,
        foreground=pal.ink,
        arrowcolor=pal.muted,
        bordercolor=pal.border,
        padding=(6, 4),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", pal.surface)],
        foreground=[("readonly", pal.ink)],
        bordercolor=[("focus", pal.accent)],
    )

    style.configure(
        "TRadiobutton",
        background=pal.bg,
        foreground=pal.ink,
        indicatorcolor=pal.surface,
        font=(FONT_FAMILY, 9),
    )
    style.map(
        "TRadiobutton",
        background=[("active", pal.bg)],
        indicatorcolor=[("selected", pal.accent)],
    )

    style.configure(
        "TCheckbutton",
        background=pal.bg,
        foreground=pal.ink,
        indicatorcolor=pal.surface,
        font=(FONT_FAMILY, 9),
    )
    style.map(
        "TCheckbutton",
        background=[("active", pal.bg)],
        indicatorcolor=[("selected", pal.accent)],
    )

    style.configure(
        "TLabelframe",
        background=pal.bg,
        bordercolor=pal.border,
        lightcolor=pal.border,
        darkcolor=pal.border,
    )
    style.configure(
        "TLabelframe.Label",
        background=pal.bg,
        foreground=pal.muted,
        font=(FONT_FAMILY, 9, "bold"),
    )

    style.configure(
        "Horizontal.TScale",
        background=pal.bg,
        troughcolor=pal.surface_alt,
        bordercolor=pal.border,
    )

    style.configure(
        "Horizontal.TProgressbar",
        troughcolor=pal.surface_alt,
        background=pal.accent,
        bordercolor=pal.border,
        lightcolor=pal.accent,
        darkcolor=pal.accent,
        thickness=8,
    )

    style.configure(
        "Treeview",
        background=pal.surface,
        fieldbackground=pal.surface,
        foreground=pal.ink,
        bordercolor=pal.border,
        rowheight=28,
        font=(FONT_FAMILY, 9),
    )
    style.map(
        "Treeview",
        background=[("selected", pal.accent_soft)],
        foreground=[("selected", pal.ink)],
    )
    style.configure(
        "Treeview.Heading",
        background=pal.surface_alt,
        foreground=pal.muted,
        bordercolor=pal.border,
        relief="flat",
        padding=(8, 6),
        font=(FONT_FAMILY, 9, "bold"),
    )
    style.map(
        "Treeview.Heading",
        background=[("active", pal.surface_hover)],
        foreground=[("active", pal.ink)],
    )

    style.configure(
        "TScrollbar",
        background=pal.surface_hover,
        troughcolor=pal.bg,
        bordercolor=pal.bg,
        arrowcolor=pal.muted,
    )


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float,
    **kwargs,
) -> int:
    """Dessine un rectangle à coins arrondis lissés sur un Canvas Tkinter."""
    w = max(0.0, x2 - x1)
    h = max(0.0, y2 - y1)
    r = min(radius, w / 2.0, h / 2.0)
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
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)


class PillButton(tk.Canvas):
    """Bouton pilule arrondi moderne avec état de survol."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None] | None = None,
        palette: ThemePalette | None = None,
        bg_override: str | None = None,
        height: int = 34,
        padx: int = 16,
        font_size: int = 9,
        bold: bool = True,
        accent: bool = False,
    ) -> None:
        self.pal = palette or _CURRENT_PALETTE
        self._parent_bg = bg_override or self.pal.bg
        self._text = text
        self._command = command
        self._accent = accent
        self._hovered = False

        weight = "bold" if bold else "normal"
        self._font = (FONT_FAMILY, font_size, weight)
        est_width = max(84, len(text) * (font_size - 1) + padx * 2 + 12)

        super().__init__(
            parent,
            width=est_width,
            height=height,
            bg=self._parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._height = height
        self._redraw()

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def set_text(self, text: str) -> None:
        self._text = text
        self._redraw()

    def _redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), int(self["width"]))
        h = self._height
        if self._accent:
            fill = self.pal.accent_hover if self._hovered else self.pal.accent
            outline = fill
            fg = "#FFFFFF"
        else:
            fill = self.pal.surface_hover if self._hovered else self.pal.surface
            outline = self.pal.border_hover if self._hovered else self.pal.border
            fg = self.pal.ink

        draw_rounded_rect(
            self, 1, 1, w - 2, h - 2, radius=h / 2, fill=fill, outline=outline, width=1
        )
        self.create_text(
            w / 2, h / 2, text=self._text, fill=fg, font=self._font, anchor="center"
        )

    def _on_enter(self, _event=None) -> None:
        self._hovered = True
        self._redraw()

    def _on_leave(self, _event=None) -> None:
        self._hovered = False
        self._redraw()

    def _on_click(self, _event=None) -> None:
        if self._command is not None:
            self._command()


class ModernCard(tk.Canvas):
    """Carte interactive à coins arrondis avec badge d'icône et micro-interaction."""

    def __init__(
        self,
        parent: tk.Misc,
        icon: str,
        title: str,
        subtitle: str,
        on_click: Callable[[], None],
        on_hover: Callable[[], None] | None = None,
        palette: ThemePalette | None = None,
        height: int = 166,
    ) -> None:
        self.pal = palette or _CURRENT_PALETTE
        self._icon = icon
        self._title = title
        self._subtitle = subtitle
        self._on_click_cb = on_click
        self._on_hover_cb = on_hover
        self._hovered = False

        super().__init__(
            parent,
            height=height,
            bg=self.pal.bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _redraw(self) -> None:
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 40 or h < 40:
            return

        pal = self.pal
        fill = pal.surface_hover if self._hovered else pal.surface
        border = pal.border_hover if self._hovered else pal.border
        border_w = 2 if self._hovered else 1

        # Fond arrondi de la carte
        draw_rounded_rect(
            self, 2, 2, w - 3, h - 3, radius=18, fill=fill, outline=border, width=border_w
        )

        # Badge d'icône arrondi en haut à gauche
        badge_x, badge_y, badge_s = 20, 16, 44
        badge_bg = pal.accent if self._hovered else pal.accent_soft
        draw_rounded_rect(
            self,
            badge_x,
            badge_y,
            badge_x + badge_s,
            badge_y + badge_s,
            radius=12,
            fill=badge_bg,
            outline="",
        )
        self.create_text(
            badge_x + badge_s / 2,
            badge_y + badge_s / 2,
            text=self._icon,
            font=("Segoe UI Emoji", 18),
            fill="#FFFFFF" if self._hovered else pal.ink,
        )

        # Pilule "Ouvrir →" en haut à droite
        pill_w, pill_h = 78, 26
        px1, py1 = w - 20 - pill_w, 20
        pill_fill = pal.accent_soft if self._hovered else pal.surface_alt
        pill_fg = pal.accent_fg if self._hovered else pal.muted
        draw_rounded_rect(
            self,
            px1,
            py1,
            px1 + pill_w,
            py1 + pill_h,
            radius=13,
            fill=pill_fill,
            outline="",
        )
        self.create_text(
            px1 + pill_w / 2,
            py1 + pill_h / 2,
            text="Ouvrir →",
            font=(FONT_FAMILY, 8, "bold"),
            fill=pill_fg,
        )

        # Titre & sous-titre
        self.create_text(
            20,
            72,
            text=self._title,
            anchor="nw",
            font=(FONT_FAMILY, 11, "bold"),
            fill=pal.ink,
            width=w - 40,
        )
        self.create_text(
            20,
            99,
            text=self._subtitle,
            anchor="nw",
            font=(FONT_FAMILY, 9),
            fill=pal.muted,
            width=w - 40,
        )

    def _on_enter(self, _event=None) -> None:
        self._hovered = True
        self._redraw()
        if self._on_hover_cb is not None:
            self._on_hover_cb()

    def _on_leave(self, _event=None) -> None:
        self._hovered = False
        self._redraw()

    def _on_click(self, _event=None) -> None:
        self._on_click_cb()
