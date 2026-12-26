"""Tests unitaires isolés pour le moteur photo-dedup (dossiers temporaires factices)."""

from __future__ import annotations

import hashlib
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from dedup.config import BUFFER_SIZE, KEEP_NEWEST, KEEP_OLDEST
from dedup.engine import (
    apply_keep_policy,
    clean_duplicates,
    override_group_keep,
    scan_duplicates,
)
from dedup.hasher import compute_sha256_streaming
from dedup.models import DuplicateGroup, PhotoFile
from dedup.recycle import (
    FOF_ALLOWUNDO,
    FOF_NOCONFIRMATION,
    FOF_NOERRORUI,
    FOF_SILENT,
    _DEFAULT_RECYCLE_FLAGS,
    send_to_recycle_bin,
)
from dedup.safety import (
    ensure_at_least_one_copy_remains,
    filter_safe_deletions_for_group,
    is_safe_path,
)
from dedup.scanner import scan_and_group_by_size
from dedup.worker import DedupWorker
from ui.app import format_size


def _write_file(path: Path, data: bytes, mtime: float | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


class TestSafetyGuards(unittest.TestCase):
    """Vérifie les garde-fous absolus anti-perte et anti-évasion de chemin."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.root = self.base / "photos"
        self.root.mkdir()
        self.outside_sibling = self.base / "photos_secret"
        self.outside_sibling.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_valid_nested_path_is_safe(self) -> None:
        target = _write_file(self.root / "2025" / "vacances.jpg", b"img")
        self.assertTrue(is_safe_path(target, self.root))

    def test_root_itself_is_refused(self) -> None:
        self.assertFalse(is_safe_path(self.root, self.root))

    def test_traversal_outside_root_is_refused(self) -> None:
        outside = _write_file(self.base / "outside.jpg", b"img")
        traversal = self.root / ".." / "outside.jpg"
        self.assertFalse(is_safe_path(traversal, self.root))
        self.assertFalse(is_safe_path(outside, self.root))

    def test_prefix_collision_sibling_is_refused(self) -> None:
        sibling_file = _write_file(self.outside_sibling / "secret.jpg", b"img")
        self.assertFalse(is_safe_path(sibling_file, self.root))

    def test_symlink_is_refused_via_mock(self) -> None:
        target = _write_file(self.root / "link.jpg", b"img")
        with mock.patch.object(Path, "is_symlink", return_value=True):
            self.assertFalse(is_safe_path(target, self.root))

    def test_real_symlink_is_refused_if_supported(self) -> None:
        outside = _write_file(self.base / "real_outside.jpg", b"img")
        link = self.root / "symlink_photo.jpg"
        try:
            os.symlink(outside, link)
        except (OSError, NotImplementedError):
            self.skipTest("Création de lien symbolique non autorisée sur cet environnement.")
        self.assertFalse(is_safe_path(link, self.root))

    def test_golden_rule_never_deletes_all_copies(self) -> None:
        f1 = _write_file(self.root / "a.jpg", b"same")
        f2 = _write_file(self.root / "b.jpg", b"same")
        f3 = _write_file(self.root / "c.jpg", b"same")

        photos = (
            PhotoFile(path=f1, size_bytes=4, mtime=100.0, sha256="abc"),
            PhotoFile(path=f2, size_bytes=4, mtime=200.0, sha256="abc"),
            PhotoFile(path=f3, size_bytes=4, mtime=300.0, sha256="abc"),
        )
        group = DuplicateGroup(digest="abc", size_bytes=4, files=photos, keep_path=f3)

        # Même si un appelant maladroit demande la suppression des 3 fichiers,
        # la copie désignée keep_path est absolument protégée.
        safe_paths, refused = filter_safe_deletions_for_group(
            group=group,
            requested_paths=[f1, f2, f3],
            allowed_root=self.root,
        )
        self.assertEqual(safe_paths, [f1, f2])
        self.assertEqual(refused, 1)
        self.assertTrue(ensure_at_least_one_copy_remains(group, safe_paths))
        self.assertFalse(ensure_at_least_one_copy_remains(group, [f1, f2, f3]))

    def test_single_file_group_deletes_nothing(self) -> None:
        f1 = _write_file(self.root / "unique.jpg", b"only")
        group = DuplicateGroup(
            digest="xyz",
            size_bytes=4,
            files=(PhotoFile(path=f1, size_bytes=4, mtime=10.0, sha256="xyz"),),
            keep_path=f1,
        )
        safe_paths, _ = filter_safe_deletions_for_group(group, allowed_root=self.root)
        self.assertEqual(safe_paths, [])


class TestStreamingHasherAndScanner(unittest.TestCase):
    """Vérifie la lecture streaming 8 Ko et le pré-filtrage non récursif."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_streaming_sha256_matches_stdlib_on_multibuffer_file(self) -> None:
        payload = os.urandom(BUFFER_SIZE * 3 + 137)
        target = _write_file(self.root / "video.mp4", payload)
        expected = hashlib.sha256(payload).hexdigest()
        actual = compute_sha256_streaming(target, buffer_size=BUFFER_SIZE)
        self.assertEqual(actual, expected)

    def test_streaming_sha256_missing_file_returns_none(self) -> None:
        self.assertIsNone(compute_sha256_streaming(self.root / "inexistant.jpg"))

    def test_streaming_sha256_cancel_event(self) -> None:
        target = _write_file(self.root / "big.mov", b"x" * (BUFFER_SIZE * 4))
        cancel = threading.Event()
        cancel.set()
        self.assertIsNone(compute_sha256_streaming(target, cancel_event=cancel))

    def test_scanner_filters_extensions_empty_ignored_dirs_and_unique_sizes(self) -> None:
        _write_file(self.root / "dup1.jpg", b"123456")
        _write_file(self.root / "sub" / "dup2.JPG", b"123456")
        _write_file(self.root / "unique.png", b"123456789")
        _write_file(self.root / "empty1.jpg", b"")
        _write_file(self.root / "empty2.jpg", b"")
        _write_file(self.root / "note1.txt", b"123456")
        _write_file(self.root / "note2.txt", b"123456")
        _write_file(self.root / "$RECYCLE.BIN" / "trashed.jpg", b"123456")
        _write_file(self.root / ".git" / "internal.jpg", b"123456")

        by_size, total_scanned, skipped, cancelled = scan_and_group_by_size(self.root)
        self.assertFalse(cancelled)
        self.assertEqual(skipped, 0)
        # dup1.jpg, dup2.JPG, unique.png, empty1.jpg, empty2.jpg -> 5 fichiers photo repérés
        self.assertEqual(total_scanned, 5)
        self.assertEqual(list(by_size.keys()), [6])
        self.assertEqual(len(by_size[6]), 2)


class TestEngineAndClean(unittest.TestCase):
    """Vérifie la détection complète, les politiques de conservation et le nettoyage."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.root = self.base / "MesPhotos"
        self.root.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_scan_distinguishes_same_size_different_content(self) -> None:
        old_copy = _write_file(self.root / "vacances.jpg", b"AAAA1111", mtime=1_600_000_000)
        new_copy = _write_file(
            self.root / "Album" / "vacances_copie.jpg", b"AAAA1111", mtime=1_700_000_000
        )
        # Même taille (8 octets) mais contenu différent : NE DOIT PAS être regroupé
        _write_file(self.root / "autre.jpg", b"BBBB2222", mtime=1_700_000_500)

        report = scan_duplicates(self.root, keep_policy=KEEP_NEWEST)
        self.assertEqual(len(report.groups), 1)
        group = report.groups[0]
        self.assertEqual(group.copy_count, 2)
        self.assertEqual(group.keep_path, new_copy.resolve())
        self.assertEqual(group.duplicate_paths, (old_copy.resolve(),))

        # Changement de politique sans relancer de scan
        updated = apply_keep_policy(report.groups, keep_policy=KEEP_OLDEST)
        self.assertEqual(updated[0].keep_path, old_copy.resolve())
        self.assertEqual(updated[0].duplicate_paths, (new_copy.resolve(),))

        # Remplacement manuel validé
        overridden = override_group_keep(updated[0], new_copy.resolve())
        self.assertEqual(overridden.keep_path, new_copy.resolve())
        with self.assertRaises(ValueError):
            override_group_keep(updated[0], self.root / "inconnu.jpg")

    def test_clean_keeps_original_and_handles_locked_file(self) -> None:
        f_old = _write_file(self.root / "p_old.jpg", b"IDENTIQUE", mtime=100.0)
        f_mid = _write_file(self.root / "p_mid.jpg", b"IDENTIQUE", mtime=200.0)
        f_new = _write_file(self.root / "p_new.jpg", b"IDENTIQUE", mtime=300.0)

        report = scan_duplicates(self.root, keep_policy=KEEP_NEWEST)
        moved: list[Path] = []

        def fake_deleter(target: Path, allowed_root: Path) -> bool:
            if target.name == "p_mid.jpg":
                raise PermissionError("Fichier verrouillé par un autre programme")
            moved.append(target)
            return True

        clean_report = clean_duplicates(
            groups=report.groups,
            allowed_root=self.root,
            deleter=fake_deleter,
        )
        self.assertEqual(clean_report.moved_count, 1)
        self.assertEqual(clean_report.reclaimed_bytes, len(b"IDENTIQUE"))
        self.assertEqual(clean_report.skipped_errors, 1)
        self.assertEqual(moved, [f_old.resolve()])
        self.assertNotIn(f_new.resolve(), moved)
        self.assertNotIn(f_mid.resolve(), moved)

    def test_clean_aborts_group_if_original_disappeared(self) -> None:
        dup = _write_file(self.root / "copie.jpg", b"SOUVENIR", mtime=100.0)
        original = _write_file(self.root / "original.jpg", b"SOUVENIR", mtime=200.0)

        report = scan_duplicates(self.root, keep_policy=KEEP_NEWEST)
        # Simule la suppression externe de la copie originale entre l'analyse et le nettoyage
        original.unlink()

        moved: list[Path] = []
        clean_report = clean_duplicates(
            groups=report.groups,
            allowed_root=self.root,
            deleter=lambda target, _root: (moved.append(target) or True),
        )
        self.assertEqual(clean_report.moved_count, 0)
        self.assertEqual(moved, [])
        self.assertTrue(dup.exists())

    def test_clean_refuses_outside_target(self) -> None:
        outside = _write_file(self.base / "hors_dossier.jpg", b"DANGER", mtime=100.0)
        inside = _write_file(self.root / "dedans.jpg", b"DANGER", mtime=200.0)

        group = DuplicateGroup(
            digest="d",
            size_bytes=6,
            files=(
                PhotoFile(path=outside, size_bytes=6, mtime=100.0, sha256="d"),
                PhotoFile(path=inside, size_bytes=6, mtime=200.0, sha256="d"),
            ),
            keep_path=inside,
        )

        moved: list[Path] = []
        clean_report = clean_duplicates(
            groups=[group],
            allowed_root=self.root,
            deleter=lambda target, _root: (moved.append(target) or True),
        )
        self.assertEqual(clean_report.moved_count, 0)
        self.assertEqual(clean_report.skipped_unsafe, 1)
        self.assertEqual(moved, [])
        self.assertTrue(outside.exists())


class TestRecycleAndWorker(unittest.TestCase):
    """Vérifie le contrat de la Corbeille Windows, le worker asynchrone et l'UI."""

    def test_recycle_flags_include_required_safety_flags(self) -> None:
        self.assertTrue(_DEFAULT_RECYCLE_FLAGS & FOF_ALLOWUNDO)
        self.assertTrue(_DEFAULT_RECYCLE_FLAGS & FOF_NOCONFIRMATION)
        self.assertTrue(_DEFAULT_RECYCLE_FLAGS & FOF_SILENT)
        self.assertTrue(_DEFAULT_RECYCLE_FLAGS & FOF_NOERRORUI)

    def test_send_to_recycle_bin_refuses_outside_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "allowed"
            root.mkdir()
            outside = _write_file(base / "outside.jpg", b"keep-me")
            self.assertFalse(send_to_recycle_bin(outside, root))
            self.assertTrue(outside.exists())

    def test_worker_runs_scan_in_background_and_emits_done(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_file(root / "a.jpg", b"PHOTO123", mtime=100.0)
            _write_file(root / "b.jpg", b"PHOTO123", mtime=200.0)

            worker = DedupWorker()
            self.assertTrue(worker.start_scan(root))

            deadline = time.monotonic() + 5.0
            scan_done = None
            while time.monotonic() < deadline:
                for event in worker.drain_events():
                    if event.kind == "scan_done":
                        scan_done = event.scan_report
                if scan_done is not None:
                    break
                time.sleep(0.05)

            self.assertIsNotNone(scan_done)
            assert scan_done is not None
            self.assertEqual(len(scan_done.groups), 1)

    def test_format_size_friendly_french(self) -> None:
        self.assertEqual(format_size(512), "moins de 1 Ko")
        self.assertEqual(format_size(2048), "2 Ko")
        self.assertEqual(format_size(5 * 1024 * 1024 + 512 * 1024), "5,5 Mo")
        self.assertEqual(format_size(2 * 1024 * 1024 * 1024), "2,00 Go")

    def test_ui_has_no_technical_jargon_in_labels(self) -> None:
        ui_source = (Path(__file__).resolve().parent.parent / "ui" / "app.py").read_text(
            encoding="utf-8"
        )
        # Vérifie que les termes techniques ne apparaissent dans aucun libellé utilisateur
        for forbidden in ("SHA-256", "sha-256", "hash", "buffer", "thread"):
            self.assertNotIn(f'text="{forbidden}', ui_source)
            self.assertNotIn(forbidden, ui_source.split("class PhotoDedupApp")[1].replace("_thread", ""))


if __name__ == "__main__":
    unittest.main()
