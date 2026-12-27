"""big_files : détecteur de gros fichiers pour PcToolBox."""

APP_INFO = {
    "id": "big_files",
    "name": "Gros fichiers",
    "description": "Repère les fichiers qui occupent le plus d'espace.",
}


def create_frame(parent, on_back=None):
    """Point d'entrée du hub : renvoie un tk.Frame (à placer avec pack/grid)."""
    from .ui.app_frame import BigFilesFrame  # import tardif : tkinter seulement si besoin

    return BigFilesFrame(parent, on_back=on_back)


__all__ = ["APP_INFO", "create_frame"]
