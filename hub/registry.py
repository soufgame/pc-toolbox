"""Registre central des applications proposées par le mini store."""

import importlib
import sys
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


BASE = Path(__file__).resolve().parents[1]


def _load_ui(source: Path):
    source_text = str(source)
    sys.path[:] = [source_text] + [entry for entry in sys.path if entry != source_text]
    sys.modules.pop("ui.app", None)
    sys.modules.pop("ui", None)
    return importlib.import_module("ui.app")


def _mount_tidy_one(parent: tk.Frame, on_back: Callable[[], None]) -> object:
    from apps.tidy_one.ui.app import TidyOneApp
    return TidyOneApp(parent, on_back=on_back)


def _mount_win_repair(parent: tk.Frame, on_back: Callable[[], None]) -> object:
    from apps.win_repair.main import launch as launch_win_repair

    shell = tk.Frame(parent, bg="#111827")
    shell.pack(fill="both", expand=True)

    back = tk.Button(
        shell,
        text="← Retour aux outils",
        font=("Segoe UI", 9),
        relief="flat",
        cursor="hand2",
        bg="#111827",
        fg="#60A5FA",
        activebackground="#111827",
        activeforeground="#93C5FD",
        command=on_back,
    )
    back.pack(anchor="w", padx=18, pady=(12, 0))

    container = tk.Frame(shell, bg="#111827")
    container.pack(expand=True)

    tk.Label(
        container,
        text="🛠️",
        font=("Segoe UI Emoji", 36),
        bg="#111827",
        fg="#F9FAFB",
    ).pack(pady=(0, 8))

    tk.Label(
        container,
        text="Win Repair — Réparation Windows",
        font=("Segoe UI", 16, "bold"),
        bg="#111827",
        fg="#F9FAFB",
    ).pack(pady=(0, 6))

    tk.Label(
        container,
        text="DISM, SFC et CHKDSK sans redémarrage forcé.\nL'outil s'ouvre dans une fenêtre dédiée.",
        font=("Segoe UI", 10),
        bg="#111827",
        fg="#9CA3AF",
        justify="center",
    ).pack(pady=(0, 18))

    win_ref = {"window": None}

    def open_tool() -> None:
        win = win_ref["window"]
        if win is not None and win.winfo_exists():
            win.lift()
            win.focus_force()
            return
        win_ref["window"] = launch_win_repair(parent.winfo_toplevel())

    tk.Button(
        container,
        text="▶ Ouvrir Win Repair",
        font=("Segoe UI", 10, "bold"),
        bg="#10B981",
        fg="#06281E",
        activebackground="#059669",
        activeforeground="#FFFFFF",
        relief="flat",
        padx=18,
        pady=9,
        cursor="hand2",
        command=open_tool,
    ).pack()

    open_tool()
    return shell


@dataclass(frozen=True)
class AppDefinition:
    id: str
    title: str
    icon: str
    short_desc: str
    hover_description: str
    factory: Callable[[tk.Frame, Callable[[], None]], object]


def _mount_cleaner(parent: tk.Frame, on_back: Callable[[], None]) -> object:
    app_module = _load_ui(BASE / "apps" / "pc_cleaner")

    shell = tk.Frame(parent, bg="#F5F7FA")
    shell.pack(fill="both", expand=True)
    back = tk.Button(
        shell, text="← Retour aux outils", font=("Segoe UI", 9),
        relief="flat", cursor="hand2", bg="#F5F7FA", fg="#2563EB",
    )
    back.pack(anchor="w", padx=18, pady=(12, 0))
    app = app_module.CleanerApp(shell, on_back=on_back)
    back.configure(command=app._on_close)
    return app


def _mount_keep_one(parent: tk.Frame, on_back: Callable[[], None]) -> object:
    app_module = _load_ui(BASE / "apps" / "keep_one")

    shell = tk.Frame(parent, bg="#F4F6FA")
    shell.pack(fill="both", expand=True)
    back = tk.Button(
        shell, text="← Retour aux outils", font=("Segoe UI", 9),
        relief="flat", cursor="hand2", bg="#F4F6FA", fg="#2563EB",
    )
    back.pack(anchor="w", padx=18, pady=(12, 0))
    app = app_module.PhotoDedupApp(shell, on_back=on_back)
    back.configure(command=app._on_close)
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
        id="win-repair",
        title="Win Repair — Réparation Windows",
        icon="🛠️",
        short_desc="DISM, SFC et CHKDSK",
        hover_description=(
            "Exécute les commandes de diagnostic et de réparation Windows "
            "(DISM, SFC, CHKDSK) avec suivi en temps réel et sans redémarrage forcé."
        ),
        factory=_mount_win_repair,
    ),
)
