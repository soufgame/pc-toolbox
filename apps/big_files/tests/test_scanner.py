"""Tests de la logique métier (bibliothèque standard uniquement)."""
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

try:
    from ..scanner import actions, engine, models
except ImportError:  # lancé depuis l'intérieur du dossier big_files
    from scanner import actions, engine, models


class ScannerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "sous").mkdir()
        (self.root / "prive").mkdir()
        for name, size in (("a.txt", 10), ("sous/film.MKV", 300), ("sous/setup.exe", 200),
                           ("image.iso", 100), ("prive/secret.bin", 999)):
            (self.root / name).write_bytes(b"x" * size)

    def test_scan_et_tri(self):
        result = engine.scan(self.root)
        self.assertEqual([e.size for e in result.entries], [999, 300, 200, 100, 10])
        self.assertEqual((result.count, result.total_size), (5, 1609))
        names = [e.name for e in engine.sort_entries(result.entries, "name")]
        self.assertEqual(names, sorted(names, key=str.casefold))

    def test_filtres_et_top(self):
        entries = engine.scan(self.root).entries
        for category, name in ((models.VIDEO, "film.MKV"), (models.INSTALLER, "setup.exe"),
                               (models.ARCHIVE, "image.iso")):
            self.assertEqual([e.name for e in engine.top_files(entries, category)], [name])
        self.assertEqual(len(engine.top_files(entries, limit=2)), 2)

    def test_limite_par_categorie(self):
        (self.root / "petit.txt").write_bytes(b"x")
        entries = engine.scan(self.root, max_top=1).entries
        self.assertEqual({e.size for e in entries}, {999, 300, 200, 100})

    def test_formatage(self):
        self.assertEqual(models.format_size(0), "0 o")
        self.assertEqual(models.format_size(1536), "1,50 Ko")
        self.assertEqual(models.format_size(5 * 1024**2), "5,00 Mo")
        self.assertEqual(models.format_size(3 * 1024**3), "3,00 Go")

    def test_acces_refuse(self):
        real = os.scandir

        def fake(path):
            if str(path).endswith("prive"):
                raise PermissionError("refusé")
            return real(path)

        with mock.patch.object(engine.os, "scandir", fake):
            result = engine.scan(self.root)
        self.assertEqual((result.count, result.errors), (4, 1))

    def test_dossier_inexistant(self):
        self.assertEqual(engine.scan(self.root / "absent").errors, 1)

    def test_annulation(self):
        stop = threading.Event()
        stop.set()
        result = engine.scan(self.root, stop)
        self.assertTrue(result.cancelled)
        self.assertEqual(result.count, 0)

    def test_sans_send2trash_rien_n_est_supprime(self):
        target = self.root / "a.txt"
        with mock.patch.object(actions, "send2trash", None):
            with self.assertRaises(actions.ActionError):
                actions.move_to_trash(str(target))
        self.assertTrue(target.exists())


if __name__ == "__main__":
    unittest.main()
