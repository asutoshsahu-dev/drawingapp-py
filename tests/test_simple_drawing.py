import pathlib
import sys
import tempfile
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE_DIR = PROJECT_ROOT / "Source"
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from simple_drawing import DrawingApp  # noqa: E402


class TestDrawingApp(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.app = DrawingApp(self.root)
        self.root.update()

    def tearDown(self):
        if self.root.winfo_exists():
            self.root.destroy()

    def _event(self, x, y, state=0):
        return SimpleNamespace(x=x, y=y, state=state)

    def test_no_non_bmp_characters_in_widgets(self):
        def check_widgets(widget):
            try:
                text = widget.cget("text")
                if isinstance(text, str):
                    for ch in text:
                        self.assertLessEqual(
                            ord(ch),
                            0xFFFF,
                            f"Non-BMP character {ch!r} breaks Tcl/Tk 8.6 compatibility",
                        )
            except tk.TclError:
                pass
            for child in widget.winfo_children():
                check_widgets(child)

        check_widgets(self.root)

    def test_default_layout_has_no_clipped_sidebar_controls(self):
        main = self.root.winfo_children()[0]
        sidebar = main.winfo_children()[1]
        for group in sidebar.winfo_children():
            self.assertGreaterEqual(group.winfo_width(), group.winfo_reqwidth())
            self.assertGreaterEqual(group.winfo_height(), group.winfo_reqheight())
        self.assertGreaterEqual(self.app.slider.winfo_height(), 15)

    def test_size_preview_fits_max_brush_without_clipping(self):
        self.app.change_size(40)
        self.root.update_idletasks()
        items = self.app.size_preview.find_all()
        self.assertEqual(len(items), 1)
        x0, y0, x1, y1 = self.app.size_preview.coords(items[0])
        pw = int(self.app.size_preview["width"])
        ph = int(self.app.size_preview["height"])
        self.assertGreaterEqual(x0, 0)
        self.assertGreaterEqual(y0, 0)
        self.assertLessEqual(x1, pw)
        self.assertLessEqual(y1, ph)

    def test_drag_and_release_without_start_are_safe(self):
        self.app.drag(self._event(50, 50))
        self.app.release(self._event(60, 60))
        self.assertIsNone(self.app.drawing_layer.getbbox())

    def test_zero_drag_shape_click_does_not_push_undo_or_clear_redo(self):
        self.app.tool = "Pencil"
        self.app.start(self._event(10, 10))
        self.app.drag(self._event(20, 20))
        self.app.release(self._event(20, 20))
        self.app.undo()
        self.assertEqual(len(self.app.redo_stack), 1)
        self.assertEqual(len(self.app.undo_stack), 0)

        for shape in ("Line", "Rectangle", "Circle", "Triangle"):
            with self.subTest(shape=shape):
                self.app.tool = shape
                self.app.start(self._event(40, 40))
                self.app.release(self._event(40, 40))
                self.assertEqual(len(self.app.undo_stack), 0)
                self.assertEqual(len(self.app.redo_stack), 1)
                self.assertIsNone(self.app.start_x)

    def test_pencil_1px_draws_single_pixel_and_eraser_restores_transparency(self):
        self.app.change_size(1)
        self.app.tool = "Pencil"
        self.app.start(self._event(30, 30))
        self.app.release(self._event(30, 30))
        self.assertEqual(self.app.drawing_layer.getbbox(), (30, 30, 31, 31))
        self.assertEqual(self.app.drawing_layer.getpixel((30, 30)), (0, 0, 0, 255))

        self.app.change_size(6)
        self.app.tool = "Eraser"
        self.app.start(self._event(30, 30))
        self.app.release(self._event(30, 30))
        self.assertEqual(self.app.drawing_layer.getpixel((30, 30)), (0, 0, 0, 0))

    def test_shapes_commit_to_drawing_layer_and_undo_redo_work(self):
        self.app.change_size(8)
        for tool_name, p0, p1 in (
            ("Line", (20, 20), (80, 40)),
            ("Rectangle", (100, 30), (160, 90)),
            ("Circle", (180, 30), (240, 90)),
            ("Triangle", (260, 30), (320, 90)),
        ):
            self.app.tool = tool_name
            self.app.start(self._event(*p0))
            self.app.drag(self._event(*p1))
            self.assertIsNotNone(self.app.preview)
            self.app.release(self._event(*p1))
            self.assertIsNone(self.app.preview)
            self.assertIsNone(self.app.start_x)

        self.assertEqual(len(self.app.undo_stack), 4)
        self.assertIsNotNone(self.app.drawing_layer.getbbox())

        self.app.undo()
        self.assertEqual(len(self.app.undo_stack), 3)
        self.assertEqual(len(self.app.redo_stack), 1)

        self.app.redo()
        self.assertEqual(len(self.app.undo_stack), 4)
        self.assertEqual(len(self.app.redo_stack), 0)

    def test_undo_after_canvas_resize_preserves_expanded_layer_size(self):
        self.app.tool = "Pencil"
        self.app.start(self._event(50, 50))
        self.app.release(self._event(50, 50))

        self.app._on_canvas_resize(SimpleNamespace(width=1800, height=1300))
        expanded_size = (self.app.width, self.app.height)
        self.assertGreaterEqual(expanded_size[0], 2200)
        self.assertGreaterEqual(expanded_size[1], 1700)

        self.app.start(self._event(1750, 1250))
        self.app.release(self._event(1750, 1250))
        self.assertNotEqual(self.app.drawing_layer.getpixel((1750, 1250))[3], 0)

        # Undoing back to pre-resize snapshot must keep expanded dimensions
        self.app.undo()
        self.assertEqual(self.app.drawing_layer.size, expanded_size)
        self.assertEqual((self.app.width, self.app.height), expanded_size)

        # Drawing again in the expanded region must still persist
        self.app.start(self._event(1760, 1260))
        self.app.release(self._event(1760, 1260))
        self.assertNotEqual(self.app.drawing_layer.getpixel((1760, 1260))[3], 0)

    def test_ctrl_z_and_ctrl_shift_z_shortcuts(self):
        self.app.tool = "Pencil"
        self.app.start(self._event(25, 25))
        self.app.release(self._event(25, 25))
        self.assertIsNotNone(self.app.drawing_layer.getbbox())

        # Ctrl+Z (no Shift) -> Undo
        self.app._handle_ctrl_z(self._event(0, 0, state=0x4))
        self.assertIsNone(self.app.drawing_layer.getbbox())
        self.assertEqual(len(self.app.redo_stack), 1)

        # Ctrl+Shift+Z (Shift bit 0x1 set) -> Redo
        self.app._handle_ctrl_z(self._event(0, 0, state=0x5))
        self.assertIsNotNone(self.app.drawing_layer.getbbox())
        self.assertEqual(len(self.app.redo_stack), 0)

    def test_palette_highlight_and_size_rounding(self):
        self.app.select_color("#e53935")
        self.assertEqual(self.app.swatch_buttons["#e53935"].cget("relief"), "sunken")
        self.assertEqual(self.app.swatch_buttons["#000000"].cget("relief"), "ridge")

        self.app.select_color("#123456")
        for btn in self.app.swatch_buttons.values():
            self.assertEqual(btn.cget("relief"), "ridge")

        self.app.change_size("15.7")
        self.assertEqual(self.app.size, 16)
        self.app.change_size(99)
        self.assertEqual(self.app.size, 40)
        self.app.change_size(0)
        self.assertEqual(self.app.size, 1)

    def test_clear_empty_canvas_is_noop_and_clear_artwork_is_undoable(self):
        with patch("simple_drawing.messagebox.askyesno") as ask:
            self.app.clear()
            ask.assert_not_called()

        self.app.tool = "Pencil"
        self.app.start(self._event(40, 40))
        self.app.release(self._event(40, 40))
        self.assertIsNotNone(self.app.drawing_layer.getbbox())

        with patch("simple_drawing.messagebox.askyesno", return_value=True) as ask:
            self.app.clear()
            ask.assert_called_once()
        self.assertIsNone(self.app.drawing_layer.getbbox())

        self.app.undo()
        self.assertIsNotNone(self.app.drawing_layer.getbbox())

    def test_save_exports_png_jpg_bmp_with_background_color(self):
        with patch("simple_drawing.colorchooser.askcolor", return_value=((255, 0, 0), "#ff0000")):
            self.app.pick_bg_color()
        self.app.select_color("#00ff00")
        self.app.change_size(6)
        self.app.tool = "Rectangle"
        self.app.start(self._event(20, 20))
        self.app.release(self._event(60, 60))

        with tempfile.TemporaryDirectory() as tmp:
            for ext in (".png", ".jpg", ".bmp"):
                out_path = pathlib.Path(tmp) / f"artwork{ext}"
                with (
                    patch("simple_drawing.filedialog.asksaveasfilename", return_value=str(out_path)),
                    patch("simple_drawing.messagebox.showinfo") as info,
                ):
                    self.app.save()
                    info.assert_called_once()
                self.assertTrue(out_path.exists())
                with Image.open(out_path) as saved:
                    self.assertGreaterEqual(saved.width, 10)
                    self.assertGreaterEqual(saved.height, 10)
                    if ext == ".png":
                        self.assertEqual(saved.getpixel((5, 5)), (255, 0, 0))
                        self.assertEqual(saved.getpixel((20, 20)), (0, 255, 0))

            # Unknown extension falls back to .png
            weird = pathlib.Path(tmp) / "artwork.xyz"
            expected = pathlib.Path(tmp) / "artwork.xyz.png"
            with (
                patch("simple_drawing.filedialog.asksaveasfilename", return_value=str(weird)),
                patch("simple_drawing.messagebox.showinfo"),
            ):
                self.app.save()
            self.assertTrue(expected.exists())

    def test_escape_cancels_active_shape_preview_without_pushing_undo(self):
        self.app.tool = "Rectangle"
        self.app.start(self._event(15, 15))
        self.app.drag(self._event(80, 80))
        self.assertIsNotNone(self.app.preview)

        self.app._reset_interaction()
        self.assertIsNone(self.app.preview)
        self.assertIsNone(self.app.start_x)
        self.assertEqual(len(self.app.undo_stack), 0)
        self.assertIsNone(self.app.drawing_layer.getbbox())

    def test_save_error_shows_error_dialog_without_crashing(self):
        self.app.tool = "Pencil"
        self.app.start(self._event(20, 20))
        self.app.release(self._event(20, 20))

        with tempfile.TemporaryDirectory() as tmp:
            out_path = pathlib.Path(tmp) / "broken.png"
            with (
                patch("simple_drawing.filedialog.asksaveasfilename", return_value=str(out_path)),
                patch.object(self.app.document, "export_image", side_effect=OSError("permission denied")),
                patch("simple_drawing.messagebox.showerror") as err_box,
            ):
                self.app.save()
                err_box.assert_called_once()
            self.assertFalse(out_path.exists())


if __name__ == "__main__":
    unittest.main()
