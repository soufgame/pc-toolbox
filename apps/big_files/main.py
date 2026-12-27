"""Lancement autonome : `python main.py` ou `python -m big_files.main`."""
import sys
from pathlib import Path

if not __package__:  # exécuté comme simple script : rendre le paquet importable
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tkinter as tk

from big_files.ui.app_frame import BigFilesFrame


def main() -> None:
    root = tk.Tk()
    root.title("PcToolBox : gros fichiers")
    root.geometry("1050x600")
    root.minsize(760, 400)
    BigFilesFrame(root).pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    main()
