"""Modèle de données, catégories et formatage."""
from dataclasses import dataclass

VIDEO, ARCHIVE, INSTALLER, OTHER = "Vidéo", "Archive / ISO", "Installateur", "Autre"

_EXTENSIONS = {
    VIDEO: ".mp4 .mkv .avi .mov .wmv .flv .webm .m4v .mpg .mpeg .ts .m2ts .vob",
    ARCHIVE: ".zip .rar .7z .tar .gz .bz2 .xz .zst .tgz .iso .img .cab",
    INSTALLER: ".exe .msi .msix .msixbundle .appx .appxbundle .msu .msp",
}
CATEGORY_BY_EXT = {ext: cat for cat, exts in _EXTENSIONS.items() for ext in exts.split()}


@dataclass(frozen=True)
class FileEntry:
    path: str
    name: str
    size: int
    ext: str
    mtime: float
    category: str


def categorize(ext: str) -> str:
    return CATEGORY_BY_EXT.get(ext.lower(), OTHER)


def format_size(size: int) -> str:
    """Taille lisible (base 1024, comme l'Explorateur Windows)."""
    for unit, factor in (("To", 1024**4), ("Go", 1024**3), ("Mo", 1024**2), ("Ko", 1024)):
        if size >= factor:
            return f"{size / factor:.2f} {unit}".replace(".", ",")
    return f"{size} o"
