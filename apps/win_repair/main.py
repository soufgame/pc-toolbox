"""Point d'entrée : hub PcToolBox ou exécution autonome."""
import sys
import tkinter as tk
from pathlib import Path

if not __package__:  # lancé par chemin (relance en administrateur)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "win_repair"

from .ui.app_window import WinRepairApp


def launch(parent=None):
    """Ouvre l'outil. Avec un parent, retourne la fenêtre sans bloquer."""
    if parent is not None:
        return WinRepairApp(parent)
    root = tk.Tk()
    root.withdraw()
    WinRepairApp(root, standalone=True)
    root.mainloop()
    return None


if __name__ == "__main__":
    launch()
