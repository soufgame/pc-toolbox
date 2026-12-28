"""Point d'entrée : exécution autonome ou depuis le hub PcToolBox."""
from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from typing import Optional

if __package__ in (None, ""):  # lancé via « python img_convert/main.py »
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pix_shift.ui.app_window import ImgConvertWindow


def _enable_dpi_awareness() -> None:
    """Évite un affichage flou sur les écrans Windows à haute densité."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


def main(parent: Optional[tk.Misc] = None) -> Optional[tk.Toplevel]:
    """Ouvre l'outil.

    Sans parent : crée la fenêtre racine et bloque jusqu'à sa fermeture.
    Avec parent (hub) : ouvre une fenêtre fille et rend la main aussitôt.
    """
    if parent is None and tk._default_root is None:  # type: ignore[attr-defined]
        _enable_dpi_awareness()
        root = tk.Tk()
        ImgConvertWindow(root, standalone=True)
        root.mainloop()
        return None
    window = tk.Toplevel(parent)
    ImgConvertWindow(window, standalone=False)
    return window


if __name__ == "__main__":
    main()
