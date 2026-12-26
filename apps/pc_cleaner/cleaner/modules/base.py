"""Classe abstraite commune à tous les modules de nettoyage."""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from typing import Callable

from cleaner.models import ModuleCleanResult, ModuleScanResult

ProgressCallback = Callable[[str], None]


class CleanerModule(ABC):
    """Contrat commun pour analyser puis nettoyer une catégorie sans risque."""

    module_id: str
    display_name: str
    description: str
    reassuring_note: str = ""
    selected_by_default: bool = True

    @abstractmethod
    def scan(
        self,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ModuleScanResult:
        """Analyse la catégorie sans rien supprimer."""

    @abstractmethod
    def clean(
        self,
        progress_cb: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ModuleCleanResult:
        """Nettoie la catégorie en ignorant les éléments verrouillés."""
