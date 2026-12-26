import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from ..organizer.engine import classify_file, preview_organize, organize_folder, undo_last_organize
from ..organizer.config import HISTORY_FILENAME

class EngineTests(unittest.TestCase):
    def test_classification(self):
        self.assertEqual(classify_file("photo.JPG"), "Images")
        self.assertEqual(classify_file("notes.pdf"), "Documents")
        self.assertIsNone(classify_file("unknown.xyz"))

    def test_preview_does_not_move_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            item = root / "photo.jpg"
            item.write_bytes(b"image")
            plan = preview_organize(root)
            self.assertEqual(len(plan), 1)
            self.assertTrue(item.exists())
            self.assertEqual(plan[0].category, "Images")

    def test_organize_and_undo(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "photo.jpg").write_bytes(b"abc")
            (root / "report.pdf").write_bytes(b"pdf")
            (root / "unknown.xyz").write_bytes(b"keep")
            report = organize_folder(root)
            self.assertEqual(report.moved_count, 2)
            self.assertTrue((root / "Images" / "photo.jpg").exists())
            self.assertTrue((root / "unknown.xyz").exists())
            self.assertTrue((root / HISTORY_FILENAME).exists())
            undone = undo_last_organize(root)
            self.assertEqual(undone.restored_count, 2)
            self.assertTrue((root / "photo.jpg").exists())
            self.assertTrue((root / "report.pdf").exists())
            self.assertFalse((root / "Images" / "photo.jpg").exists())

    def test_collision_preserves_existing_file(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "photo.jpg").write_bytes(b"source")
            (root / "Images").mkdir()
            (root / "Images" / "photo.jpg").write_bytes(b"existing")
            report = organize_folder(root)
            self.assertEqual(report.moved_count, 1)
            self.assertEqual((root / "Images" / "photo.jpg").read_bytes(), b"existing")
            self.assertEqual((root / "Images" / "photo (1).jpg").read_bytes(), b"source")

    def test_symlink_is_not_moved(self):
        with TemporaryDirectory() as tmp, TemporaryDirectory() as outside:
            root, external = Path(tmp), Path(outside)
            target = external / "outside.pdf"
            target.write_text("safe")
            link = root / "linked.pdf"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink non autorisé sur cet environnement")
            self.assertEqual(preview_organize(root), [])
            self.assertTrue(target.exists())

if __name__ == "__main__":
    unittest.main()
