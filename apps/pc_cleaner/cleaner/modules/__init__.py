"""Modules de nettoyage spécialisés et sécurisés."""

from cleaner.modules.base import CleanerModule
from cleaner.modules.old_installers import OldInstallersModule
from cleaner.modules.recycle_bin import RecycleBinModule
from cleaner.modules.temp_files import TempFilesModule

__all__ = [
    "CleanerModule",
    "OldInstallersModule",
    "RecycleBinModule",
    "TempFilesModule",
]
