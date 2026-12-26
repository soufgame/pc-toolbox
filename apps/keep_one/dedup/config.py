"""Configuration centralisée pour photo-dedup."""

from __future__ import annotations

APP_NAME: str = "Libérer mes photos en double"
APP_VERSION: str = "1.0.0"

# Taille du tampon fixe utilisé pour la lecture en continu (8 Ko)
BUFFER_SIZE: int = 8192

# Fréquence de rafraîchissement de l'interface (en millisecondes)
UI_POLL_INTERVAL_MS: int = 100

# Extensions photo et vidéo courantes (en minuscules, avec le point)
SUPPORTED_EXTENSIONS: frozenset[str] = frozenset(
    {
        # Photos
        ".jpg",
        ".jpeg",
        ".jpe",
        ".jfif",
        ".png",
        ".gif",
        ".bmp",
        ".webp",
        ".tif",
        ".tiff",
        ".heic",
        ".heif",
        ".avif",
        ".raw",
        ".cr2",
        ".cr3",
        ".nef",
        ".arw",
        ".dng",
        ".orf",
        ".rw2",
        ".raf",
        ".srw",
        ".pef",
        # Vidéos
        ".mp4",
        ".mov",
        ".avi",
        ".mkv",
        ".wmv",
        ".m4v",
        ".3gp",
        ".3g2",
        ".mts",
        ".m2ts",
        ".mpg",
        ".mpeg",
        ".webm",
    }
)

# Dossiers système ou cachés à ignorer systématiquement (comparaison insensible à la casse)
IGNORED_DIRS: frozenset[str] = frozenset(
    {
        "$recycle.bin",
        "system volume information",
        "$windows.~bt",
        "$windows.~ws",
        "windows",
        "program files",
        "program files (x86)",
        "programdata",
        "appdata",
        "recovery",
        "perflogs",
        ".git",
        ".svn",
        ".hg",
        "__pycache__",
        "node_modules",
        ".thumbnails",
        ".trashes",
        "thumbs",
    }
)

# Politiques de conservation de la copie originale dans chaque groupe
KEEP_NEWEST: str = "newest"
KEEP_OLDEST: str = "oldest"
VALID_KEEP_POLICIES: frozenset[str] = frozenset({KEEP_NEWEST, KEEP_OLDEST})
