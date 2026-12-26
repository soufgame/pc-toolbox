"""Central configuration for file classification and safety exclusions."""
from pathlib import Path

HISTORY_FILENAME = ".tidyone_history.json"
APP_FOLDER_NAME = ".tidyone"
CATEGORIES = {
    "Images": {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".svg", ".heic"},
    "Documents": {".pdf", ".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".xls", ".xlsx", ".csv", ".ppt", ".pptx"},
    "Videos": {".mp4", ".mkv", ".mov", ".avi", ".wmv", ".webm", ".m4v"},
    "Audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"},
    "Code": {".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".h", ".cs", ".php", ".html", ".css", ".json", ".xml", ".yml", ".yaml", ".toml", ".sql", ".sh", ".bat", ".ps1"},
    "Installers": {".exe", ".msi", ".msix", ".apk", ".appx"},
}
IGNORED_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", "node_modules", ".venv", "venv",
    "env", ".idea", ".vscode", ".tidyone", "System Volume Information",
    "$Recycle.Bin",
}
IGNORED_FILES = {
    HISTORY_FILENAME, "desktop.ini", "thumbs.db", ".ds_store",
}
# Files without a known extension and unknown extensions are left untouched.
