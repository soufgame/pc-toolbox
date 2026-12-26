"""Tests unitaires isolés utilisant uniquement des dossiers temporaires factices."""

from __future__ import annotations

import os
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from cleaner.config import SECONDS_PER_DAY
from cleaner.engine import CleanerEngine
from cleaner.models import ModuleCleanResult, ModuleScanResult, format_size
from cleaner.modules.base import CleanerModule
from cleaner.modules.old_installers import OldInstallersModule
from cleaner.modules.recycle_bin import RecycleBinModule
from cleaner.modules.temp_files import TempFilesModule
from cleaner.safety import (
    is_forbidden_path,
    is_safe_path,
    safe_remove_empty_dir,
    safe_remove_file,
)
from cleaner.system_info import get_disk_status
from cleaner.worker import CleanerWorker


def _create_file(path: Path, size: int = 128, age_days: float | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    if age_days is not None:
        ts = time.time() - (age_days * SECONDS_PER_DAY)
        os.utime(path, (ts, ts))
    return path


class SafetyTests(unittest.TestCase):
    def test_is_safe_path_accepts_children_and_rejects_escape(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            root = Path(base) / "allowed"
            sibling = Path(base) / "allowed_other"
            root.mkdir()
            sibling.mkdir()

            child = _create_file(root / "sub" / "a.tmp")
            escape = _create_file(sibling / "b.tmp")

            self.assertTrue(is_safe_path(child, root))
            self.assertFalse(is_safe_path(root, root))
            self.assertTrue(is_safe_path(root, root, allow_root=True))
            self.assertFalse(is_safe_path(root / ".." / "allowed_other" / "b.tmp", root))
            self.assertFalse(is_safe_path(escape, root))

    def test_is_safe_path_rejects_drive_root(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            target = Path(base)
            drive_root = Path(target.anchor)
            self.assertFalse(is_safe_path(target, drive_root))

    def test_is_safe_path_rejects_symlink_pointing_outside(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            allowed = Path(base) / "allowed"
            outside = Path(base) / "outside"
            allowed.mkdir()
            outside.mkdir()
            secret = _create_file(outside / "secret.txt")
            link = allowed / "sneaky_link.txt"

            try:
                os.symlink(secret, link)
            except (OSError, NotImplementedError):
                self.skipTest("Création de liens symboliques non autorisée sur ce compte.")

            self.assertFalse(is_safe_path(link, allowed))
            removed, freed = safe_remove_file(link, allowed)
            self.assertFalse(removed)
            self.assertEqual(freed, 0)
            self.assertTrue(secret.exists())

    def test_is_forbidden_path(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            docs = Path(base) / "Documents"
            temp = Path(base) / "Temp"
            doc_file = _create_file(docs / "notes.txt")
            temp_file = _create_file(temp / "a.tmp")

            self.assertTrue(is_forbidden_path(docs, [docs]))
            self.assertTrue(is_forbidden_path(doc_file, [docs]))
            self.assertFalse(is_forbidden_path(temp_file, [docs]))

    def test_safe_remove_file_ignores_permission_error(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            root = Path(base)
            f = _create_file(root / "locked.tmp", size=256)
            with mock.patch.object(Path, "unlink", side_effect=PermissionError("locked")):
                removed, freed = safe_remove_file(f, root)
            self.assertFalse(removed)
            self.assertEqual(freed, 0)
            self.assertTrue(f.exists())

    def test_safe_remove_empty_dir(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            root = Path(base)
            empty_sub = root / "empty"
            empty_sub.mkdir()
            non_empty_sub = root / "non_empty"
            _create_file(non_empty_sub / "keep.txt")

            self.assertFalse(safe_remove_empty_dir(root, root))
            self.assertTrue(safe_remove_empty_dir(empty_sub, root))
            self.assertFalse(empty_sub.exists())
            self.assertFalse(safe_remove_empty_dir(non_empty_sub, root))
            self.assertTrue(non_empty_sub.exists())


class TempFilesModuleTests(unittest.TestCase):
    def test_scan_and_clean_multiple_temp_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            t1 = Path(base) / "temp1"
            t2 = Path(base) / "temp2"
            _create_file(t1 / "a.tmp", size=100)
            _create_file(t1 / "nested" / "b.tmp", size=250)
            _create_file(t2 / "c.tmp", size=50)

            module = TempFilesModule(target_dirs=[t1, t2])
            scan_res = module.scan()
            self.assertEqual(scan_res.item_count, 3)
            self.assertEqual(scan_res.estimated_bytes, 400)

            clean_res = module.clean()
            self.assertEqual(clean_res.deleted_count, 3)
            self.assertEqual(clean_res.skipped_count, 0)
            self.assertEqual(clean_res.freed_bytes, 400)
            # Les racines autorisées ne doivent jamais être supprimées
            self.assertTrue(t1.exists())
            self.assertTrue(t2.exists())
            # Le sous-dossier vide a été retiré proprement
            self.assertFalse((t1 / "nested").exists())

    def test_clean_skips_locked_files_without_crashing(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            t1 = Path(base) / "temp"
            f_ok = _create_file(t1 / "ok.tmp", size=100)
            f_locked = _create_file(t1 / "locked.tmp", size=300)

            original_unlink = Path.unlink

            def fake_unlink(self_path: Path, *args, **kwargs):
                if self_path.name == "locked.tmp":
                    raise PermissionError("Utilisé par un autre processus")
                return original_unlink(self_path, *args, **kwargs)

            module = TempFilesModule(target_dirs=[t1])
            with mock.patch.object(Path, "unlink", fake_unlink):
                clean_res = module.clean()

            self.assertEqual(clean_res.deleted_count, 1)
            self.assertEqual(clean_res.skipped_count, 1)
            self.assertEqual(clean_res.freed_bytes, 100)
            self.assertFalse(f_ok.exists())
            self.assertTrue(f_locked.exists())

    def test_cancel_event_stops_scan(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            t1 = Path(base) / "temp"
            _create_file(t1 / "a.tmp", size=100)
            cancel = threading.Event()
            cancel.set()

            module = TempFilesModule(target_dirs=[t1])
            res = module.scan(cancel_event=cancel)
            self.assertEqual(res.item_count, 0)


class OldInstallersModuleTests(unittest.TestCase):
    def test_detects_only_old_exe_and_msi_at_top_level(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            dl = Path(base) / "Downloads"
            old_exe = _create_file(dl / "setup.exe", size=1000, age_days=35)
            old_msi = _create_file(dl / "app.MSI", size=2000, age_days=45)
            recent_exe = _create_file(dl / "new.exe", size=500, age_days=5)
            borderline_msi = _create_file(dl / "almost.msi", size=500, age_days=29)
            old_pdf = _create_file(dl / "facture.pdf", size=300, age_days=90)
            old_zip = _create_file(dl / "archive.zip", size=400, age_days=90)
            nested_exe = _create_file(dl / "portable" / "tool.exe", size=800, age_days=90)

            now = time.time()
            module = OldInstallersModule(downloads_dir=dl, max_age_days=30, now=now)

            scan_res = module.scan()
            self.assertEqual(scan_res.item_count, 2)
            self.assertEqual(scan_res.estimated_bytes, 3000)

            clean_res = module.clean()
            self.assertEqual(clean_res.deleted_count, 2)
            self.assertEqual(clean_res.freed_bytes, 3000)

            self.assertFalse(old_exe.exists())
            self.assertFalse(old_msi.exists())
            self.assertTrue(recent_exe.exists())
            self.assertTrue(borderline_msi.exists())
            self.assertTrue(old_pdf.exists())
            self.assertTrue(old_zip.exists())
            self.assertTrue(nested_exe.exists())


class RecycleBinModuleTests(unittest.TestCase):
    def test_scan_and_clean_with_mocked_backend(self) -> None:
        module = RecycleBinModule(
            query_fn=lambda _root: (4, 2048),
            empty_fn=lambda _root: 0,
        )
        scan_res = module.scan()
        self.assertEqual(scan_res.item_count, 4)
        self.assertEqual(scan_res.estimated_bytes, 2048)

        clean_res = module.clean()
        self.assertEqual(clean_res.deleted_count, 4)
        self.assertEqual(clean_res.freed_bytes, 2048)
        self.assertIsNone(clean_res.error)

    def test_already_empty_hresult_is_not_an_error(self) -> None:
        module = RecycleBinModule(
            query_fn=lambda _root: (1, 100),
            empty_fn=lambda _root: -2147418113,  # E_UNEXPECTED
        )
        clean_res = module.clean()
        self.assertEqual(clean_res.deleted_count, 0)
        self.assertIsNone(clean_res.error)

    def test_query_failure_returns_friendly_error(self) -> None:
        def fail(_root):
            raise OSError("boom")

        module = RecycleBinModule(query_fn=fail, empty_fn=lambda _root: 0)
        scan_res = module.scan()
        self.assertIsNotNone(scan_res.error)
        self.assertEqual(scan_res.item_count, 0)


class _BrokenModule(CleanerModule):
    module_id = "broken"
    display_name = "Module en panne"
    description = "Simule une erreur."

    def scan(self, progress_cb=None, cancel_event=None) -> ModuleScanResult:
        raise RuntimeError("crash")

    def clean(self, progress_cb=None, cancel_event=None) -> ModuleCleanResult:
        raise RuntimeError("crash")


class EngineSystemAndWorkerTests(unittest.TestCase):
    def test_format_size(self) -> None:
        self.assertEqual(format_size(0), "0 Ko")
        self.assertEqual(format_size(512), "1 Ko")
        self.assertEqual(format_size(5 * 1024), "5 Ko")
        self.assertEqual(format_size(int(1.5 * 1024 * 1024)), "1,5 Mo")
        self.assertEqual(format_size(int(2.4 * 1024 * 1024 * 1024)), "2,4 Go")

    def test_disk_status_levels(self) -> None:
        ntuple = shutil._ntuple_diskusage
        with mock.patch("cleaner.system_info.shutil.disk_usage", return_value=ntuple(100, 50, 50)):
            self.assertEqual(get_disk_status("C:\\").level, "ok")
        with mock.patch("cleaner.system_info.shutil.disk_usage", return_value=ntuple(100, 75, 25)):
            self.assertEqual(get_disk_status("C:\\").level, "warning")
        with mock.patch("cleaner.system_info.shutil.disk_usage", return_value=ntuple(100, 92, 8)):
            self.assertEqual(get_disk_status("C:\\").level, "critical")

    def test_engine_orchestration_and_fault_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            t1 = Path(base) / "temp"
            _create_file(t1 / "a.tmp", size=1024)
            dl = Path(base) / "Downloads"
            _create_file(dl / "old.exe", size=2048, age_days=40)

            engine = CleanerEngine(
                modules=[
                    TempFilesModule(target_dirs=[t1]),
                    OldInstallersModule(downloads_dir=dl, max_age_days=30),
                    _BrokenModule(),
                ],
                disk_drive=base,
            )

            scan_report = engine.scan_all()
            self.assertEqual(len(scan_report.modules), 3)
            self.assertEqual(scan_report.total_items, 2)
            self.assertEqual(scan_report.total_estimated_bytes, 3072)
            self.assertIsNotNone(scan_report.modules[2].error)

            # Ne nettoyer que temp_files
            clean_report = engine.clean_all(selected_module_ids=["temp_files"])
            self.assertEqual(len(clean_report.modules), 1)
            self.assertEqual(clean_report.total_deleted, 1)
            self.assertEqual(clean_report.reported_freed_bytes, 1024)
            self.assertTrue((dl / "old.exe").exists())

    def test_worker_runs_async_and_emits_events(self) -> None:
        with tempfile.TemporaryDirectory() as base:
            t1 = Path(base) / "temp"
            _create_file(t1 / "a.tmp", size=512)
            engine = CleanerEngine(modules=[TempFilesModule(target_dirs=[t1])], disk_drive=base)
            worker = CleanerWorker(engine)

            self.assertTrue(worker.start_scan())
            deadline = time.monotonic() + 5.0
            events = []
            while time.monotonic() < deadline:
                events.extend(worker.drain_events())
                if any(e.kind == "scan_done" for e in events):
                    break
                time.sleep(0.02)

            self.assertTrue(any(e.kind == "scan_done" for e in events))

            self.assertTrue(worker.start_clean(["temp_files"]))
            deadline = time.monotonic() + 5.0
            clean_events = []
            while time.monotonic() < deadline:
                clean_events.extend(worker.drain_events())
                if any(e.kind == "clean_done" for e in clean_events):
                    break
                time.sleep(0.02)

            self.assertTrue(any(e.kind == "clean_done" for e in clean_events))
            self.assertFalse((t1 / "a.tmp").exists())


class UxJargonCheckTest(unittest.TestCase):
    def test_ui_avoids_technical_jargon(self) -> None:
        ui_path = Path(__file__).resolve().parent.parent / "ui" / "app.py"
        content = ui_path.read_text(encoding="utf-8")
        forbidden_terms = [
            "SHA-256",
            "%TEMP%",
            "SHEmptyRecycleBinW",
            "SHQueryRecycleBinW",
            "API",
            "RAM",
        ]
        for term in forbidden_terms:
            self.assertNotIn(term, content)


if __name__ == "__main__":
    unittest.main()
