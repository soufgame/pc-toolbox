"""Tests du moteur et du traitement par lot."""
from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path

from PIL import Image

from ..converter import batch, engine


class ConverterTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def make(self, name: str, size=(40, 20), mode="RGBA", color=(0, 0, 0, 0), **kw) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new(mode, size, color).save(path, **kw)
        return path

    def convert(self, source: Path, fmt: str, **kw) -> Image.Image:
        dest = self.dir / f"out_{fmt}{engine.extension_for(fmt)}"
        engine.convert_image(source, dest, engine.ConvertOptions(fmt, **kw))
        with Image.open(dest) as img:
            img.load()
            return img

    def test_all_formats(self) -> None:
        source = self.make("a.png")
        for fmt in ("JPG", "PNG", "WEBP", "BMP", "TIFF", "ICO"):
            with self.subTest(fmt=fmt):
                self.assertIsNotNone(self.convert(source, fmt).size)

    def test_alpha_flattened_on_white(self) -> None:
        out = self.convert(self.make("a.png"), "BMP")
        self.assertEqual((out.mode, out.getpixel((0, 0))), ("RGB", (255, 255, 255)))

    def test_custom_background_and_palette_transparency(self) -> None:
        source = self.make("p.png", mode="P", color=0, transparency=0)
        out = self.convert(source, "BMP", background=(10, 20, 30))
        self.assertEqual(out.getpixel((0, 0)), (10, 20, 30))

    def test_resize_keeps_ratio_without_upscaling(self) -> None:
        source = self.make("a.png")
        self.assertEqual(self.convert(source, "PNG", max_width=20).size, (20, 10))
        self.assertEqual(self.convert(source, "BMP", max_width=999).size, (40, 20))

    def test_exif_orientation(self) -> None:
        exif = Image.Exif()
        exif[274] = 6  # rotation de 90°
        source = self.make("r.jpg", mode="RGB", color="red", exif=exif.tobytes())
        self.assertEqual(engine.get_image_info(source).width, 20)
        out = self.convert(source, "PNG")
        self.assertEqual(out.size, (20, 40))
        self.assertNotIn(274, out.getexif())

    def test_icon_is_square(self) -> None:
        out = self.convert(self.make("big.png", size=(600, 300)), "ICO")
        self.assertEqual(out.size, (256, 256))

    def test_never_overwrites(self) -> None:
        source = self.make("a.png")
        before = source.read_bytes()
        with self.assertRaises(FileExistsError):
            engine.convert_image(source, source, engine.ConvertOptions("PNG"))
        self.assertEqual(source.read_bytes(), before)

    def test_batch_suffixes_and_errors(self) -> None:
        source = self.make("a.png")
        broken = self.dir / "broken.png"
        broken.write_bytes(b"pas une image")
        options = engine.ConvertOptions("JPG")
        first = batch.run_batch([source, broken], options)
        second = batch.run_batch([source], options)
        self.assertEqual(first.successes[0][1].name, "a.jpg")
        self.assertEqual(second.successes[0][1].name, "a_1.jpg")
        self.assertEqual(len(first.errors), 1)
        self.assertFalse((self.dir / "converted" / "broken.jpg").exists())

    def test_scan_folder(self) -> None:
        for name in ("a.png", "sub/b.png", "converted/c.png"):
            self.make(name)
        self.assertEqual([p.name for p in batch.scan_folder(self.dir)], ["a.png"])
        names = [p.name for p in batch.scan_folder(self.dir, recursive=True)]
        self.assertEqual(names, ["a.png", "b.png"])

    def test_threaded_batch_and_cancel(self) -> None:
        source = self.make("a.png")
        results: list[batch.BatchResult] = []
        thread, _ = batch.start_batch(
            [source], engine.ConvertOptions("PNG"), self.dir / "out",
            lambda *_: None, results.append,
        )
        thread.join(10)
        self.assertEqual(len(results[0].successes), 1)
        cancel = threading.Event()
        cancel.set()
        stopped = batch.run_batch([source], engine.ConvertOptions(), cancel=cancel)
        self.assertTrue(stopped.cancelled)
        self.assertEqual(stopped.successes, [])


if __name__ == "__main__":
    unittest.main()
