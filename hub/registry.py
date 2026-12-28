"""Registre central des applications proposées par le mini store."""

import importlib
import sys
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from .theme import LIGHT_PALETTE, PillButton, get_palette


BASE = Path(__file__).resolve().parents[1]


def _load_ui(source: Path):
    source_text = str(source)
    sys.path[:] = [source_text] + [entry for entry in sys.path if entry != source_text]
    sys.modules.pop("ui.app", None)
    sys.modules.pop("ui", None)
    return importlib.import_module("ui.app")


@dataclass(frozen=True)
class AppDefinition:
    id: str
    title: str
    icon: str
    short_desc: str
    hover_description: str
    factory: Callable[[tk.Frame, Callable[[], None]], object]


def _mount_big_files(parent: tk.Frame, on_back: Callable[[], None]) -> object:
    from apps.big_files.ui.app_frame import BigFilesFrame

    frame = BigFilesFrame(parent, on_back=on_back)
    frame.pack(fill="both", expand=True)
    return frame


def _mount_tidy_one(parent: tk.Frame, on_back: Callable[[], None]) -> object:
    from apps.tidy_one.ui.app import TidyOneApp

    return TidyOneApp(parent, on_back=on_back)


def _mount_img_convert(parent: tk.Frame, on_back: Callable[[], None]) -> object:
    from apps.pix_shift.ui.app_window import ImgConvertWindow

    pal = get_palette()
    shell = tk.Frame(parent, bg=pal.bg)
    shell.pack(fill="both", expand=True)
    top_bar = tk.Frame(shell, bg=pal.bg)
    top_bar.pack(fill="x", padx=18, pady=(12, 0))
    back = PillButton(
        top_bar,
        text="← Retour aux outils",
        palette=pal,
        bg_override=pal.bg,
        height=32,
        padx=14,
    )
    back.pack(anchor="w")

    app = ImgConvertWindow(shell, standalone=False, on_back=on_back)
    back._command = app._close
    return app


def _mount_cleaner(parent: tk.Frame, on_back: Callable[[], None]) -> object:
    app_module = _load_ui(BASE / "apps" / "pc_cleaner")

    shell = tk.Frame(parent, bg="#F5F7FA")
    shell.pack(fill="both", expand=True)
    top_bar = tk.Frame(shell, bg="#F5F7FA")
    top_bar.pack(fill="x", padx=18, pady=(12, 0))
    back = PillButton(
        top_bar,
        text="← Retour aux outils",
        palette=LIGHT_PALETTE,
        bg_override="#F5F7FA",
        height=32,
        padx=14,
    )
    back.pack(anchor="w")
    app = app_module.CleanerApp(shell, on_back=on_back)
    back._command = app._on_close
    return app


def _mount_keep_one(parent: tk.Frame, on_back: Callable[[], None]) -> object:
    app_module = _load_ui(BASE / "apps" / "keep_one")

    shell = tk.Frame(parent, bg="#F4F6FA")
    shell.pack(fill="both", expand=True)
    top_bar = tk.Frame(shell, bg="#F4F6FA")
    top_bar.pack(fill="x", padx=18, pady=(12, 0))
    back = PillButton(
        top_bar,
        text="← Retour aux outils",
        palette=LIGHT_PALETTE,
        bg_override="#F4F6FA",
        height=32,
        padx=14,
    )
    back.pack(anchor="w")
    app = app_module.PhotoDedupApp(shell, on_back=on_back)
    back._command = app._on_close
    return app


APPS: tuple[AppDefinition, ...] = (
    AppDefinition(
        id="pc-cleaner",
        title="Nettoyer mon PC",
        icon="🧹",
        short_desc="Fichiers inutiles",
        hover_description=(
            "Repère les fichiers temporaires et éléments inutiles. "
            "Vos photos, documents et musiques restent intacts."
        ),
        factory=_mount_cleaner,
    ),
    AppDefinition(
        id="keep-one",
        title="KeepOne — Photos en double",
        icon="🖼️",
        short_desc="Retrouver les doublons",
        hover_description=(
            "Compare les fichiers identiques et garde toujours une copie. "
            "Les doublons choisis vont dans la Corbeille Windows."
        ),
        factory=_mount_keep_one,
    ),
    AppDefinition(
        id="tidy-one",
        title="TidyOne — Ranger mon dossier",
        icon="🗂️",
        short_desc="Trie vos fichiers en 1 clic",
        hover_description=(
            "Classe automatiquement vos photos, documents, vidéos et musiques "
            "dans des dossiers clairs. Rien n'est supprimé et vous pouvez tout "
            "annuler en un clic."
        ),
        factory=_mount_tidy_one,
    ),
    AppDefinition(
        id="big-files",
        title="BigFiles — Gros fichiers",
        icon="📦",
        short_desc="Repérer ce qui prend de la place",
        hover_description=(
            "Scanne un dossier ou un disque pour afficher les fichiers les plus "
            "lourds. Permet d'ouvrir leur emplacement ou de les envoyer dans la "
            "Corbeille Windows."
        ),
        factory=_mount_big_files,
    ),
    AppDefinition(
        id="pic-flip",
        title="PicFlip — Convertisseur d'images",
        icon="🔄",
        short_desc="Convertir vos images en lot",
        hover_description=(
            "Convertit une ou plusieurs images entre plusieurs formats (JPG, PNG, "
            "WEBP, BMP, TIFF, ICO) avec gestion de la qualité, de la transparence "
            "et du redimensionnement."
        ),
        factory=_mount_img_convert,
    ),
)
