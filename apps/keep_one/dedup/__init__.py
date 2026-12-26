"""Cœur logique de photo-dedup (100 % bibliothèque standard Python)."""

from .config import APP_NAME, APP_VERSION, BUFFER_SIZE, KEEP_NEWEST, KEEP_OLDEST
from .engine import (
    apply_keep_policy,
    clean_duplicates,
    override_group_keep,
    scan_duplicates,
    select_keep_path,
)
from .models import (
    CleanReport,
    DuplicateGroup,
    PhotoFile,
    ProgressEvent,
    ScanReport,
)
from .safety import ensure_at_least_one_copy_remains, filter_safe_deletions_for_group, is_safe_path
from .worker import DedupWorker

__all__ = [
    "APP_NAME",
    "APP_VERSION",
    "BUFFER_SIZE",
    "KEEP_NEWEST",
    "KEEP_OLDEST",
    "PhotoFile",
    "DuplicateGroup",
    "ScanReport",
    "CleanReport",
    "ProgressEvent",
    "DedupWorker",
    "scan_duplicates",
    "clean_duplicates",
    "select_keep_path",
    "apply_keep_policy",
    "override_group_keep",
    "is_safe_path",
    "filter_safe_deletions_for_group",
    "ensure_at_least_one_copy_remains",
]
