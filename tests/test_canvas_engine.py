"""Headless unit tests for Source/canvas_engine.py (no display server required)."""

import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE_DIR = PROJECT_ROOT / "Source"
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from canvas_engine import (  # noqa: E402
    CanvasDocument,
    atomic_save_image,
    clamp_brush_size,
    dab_bounds,
    normalize_shape_bounds,
    resolve_export_path,
    triangle_vertices,
)


class TestCanvasEngine(unittest.TestCase):
    def test_geometry_and_brush_helpers(self):
        self.assertEqual(clamp_brush_size("15.7"), 16)
        self.assertEqual(clamp_brush_size(0), 1)
        self.assertEqual(clamp_brush_size(99), 40)

        self.assertEqual(dab_bounds(10, 10, 1), (10, 10, 10, 10))
        self.assertEqual(dab_bounds(10, 10, 5), (8, 8, 12, 12))
        self.assertEqual(dab_bounds(10, 10, 6), (8, 8, 13, 13))

        self.assertEqual(normalize_shape_bounds(60, 50, 20, 10, 6), (18, 8, 63, 53))
        self.assertEqual(triangle_vertices(10, 20, 31, 50), [(10, 50), (20, 20), (31, 50)])

    def test_export_path_resolution_and_fallback(self):
        path_png, fmt_png = resolve_export_path("art/drawing.PNG")
        self.assertTrue(path_png.endswith("drawing.PNG"))
        self.assertEqual(fmt_png, "PNG")

        path_jpg, fmt_jpg = resolve_export_path("photo.jpeg")
        self.assertEqual(fmt_jpg, "JPEG")
        self.assertTrue(path_jpg.endswith("photo.jpeg"))

        path_bmp, fmt_bmp = resolve_export_path("bitmap.bmp")
        self.assertEqual(fmt_bmp, "BMP")

        path_fallback, fmt_fallback = resolve_export_path("sketch.unknown")
        self.assertEqual(fmt_fallback, "PNG")
        self.assertTrue(path_fallback.endswith("sketch.unknown.png"))

    def test_undo_redo_stacks_are_strictly_bounded(self):
        doc = CanvasDocument(width=64, height=64, max_undo_steps=3)
        for i in range(6):
            doc.push_undo()
            doc.draw_dab(i, i, 1, "#ff0000")

        self.assertEqual(len(doc.undo_stack), 3)
        self.assertTrue(doc.undo())
        self.assertTrue(doc.undo())
        self.assertTrue(doc.undo())
        self.assertFalse(doc.undo())
        self.assertEqual(len(doc.redo_stack), 3)

        self.assertTrue(doc.redo())
        self.assertEqual(len(doc.undo_stack), 1)
        self.assertEqual(len(doc.redo_stack), 2)

    def test_atomic_save_failure_preserves_existing_file_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = pathlib.Path(tmp)
            target = tmp_dir / "existing.png"
            original = Image.new("RGB", (16, 16), (10, 20, 30))
            atomic_save_image(original, str(target), "PNG")
            original_bytes = target.read_bytes()

            replacement = Image.new("RGB", (16, 16), (200, 200, 200))
            with patch.object(Image.Image, "save", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    atomic_save_image(replacement, str(target), "PNG")

            self.assertEqual(target.read_bytes(), original_bytes)
            leftover_temps = [p.name for p in tmp_dir.iterdir() if p.name.startswith(".drawing_tmp_")]
            self.assertEqual(leftover_temps, [])


if __name__ == "__main__":
    unittest.main()
