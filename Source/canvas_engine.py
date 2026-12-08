"""Headless image layer, geometry, undo/redo, and atomic export engine."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import os
import tempfile
from typing import Deque, Iterable, List, Optional, Tuple, Union

from PIL import Image, ImageDraw

VALID_EXPORT_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp"}
FORMAT_BY_EXTENSION = {
    ".png": "PNG",
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".bmp": "BMP",
}

Point = Tuple[int, int]
Bounds = Tuple[int, int, int, int]
LayerSnapshot = Tuple[Image.Image, str]


def clamp_brush_size(value: Union[int, float, str], min_size: int = 1, max_size: int = 40) -> int:
    """Round a numeric brush size input and clamp it into [min_size, max_size]."""
    rounded = round(float(value))
    return max(min_size, min(max_size, rounded))


def dab_bounds(x: int, y: int, size: int) -> Bounds:
    """Compute inclusive bounding coordinates for a circular stroke dab."""
    r0 = (size - 1) // 2
    r1 = size // 2
    return (x - r0, y - r0, x + r1, y + r1)


def normalize_shape_bounds(x0: int, y0: int, x1: int, y1: int, size: int) -> Bounds:
    """Compute outer Pillow shape bounds matching Tkinter outline expansion."""
    left, right = min(x0, x1), max(x0, x1)
    top, bottom = min(y0, y1), max(y0, y1)
    r0 = (size - 1) // 2
    r1 = size // 2
    return (left - r0, top - r0, right + r1, bottom + r1)


def triangle_vertices(start_x: int, start_y: int, end_x: int, end_y: int) -> List[Point]:
    """Compute isosceles triangle vertices (bottom-left, apex, bottom-right)."""
    return [
        (int(start_x), int(end_y)),
        (int(round((start_x + end_x) / 2)), int(start_y)),
        (int(end_x), int(end_y)),
    ]


def resolve_export_path(filepath: str) -> Tuple[str, str]:
    """Normalize target file path and return (normalized_path, pillow_format).

    Unsupported or missing extensions safely fall back to appending `.png`.
    """
    norm_path = os.path.abspath(os.path.normpath(filepath))
    _, ext = os.path.splitext(norm_path.lower())
    if ext not in VALID_EXPORT_EXTENSIONS:
        norm_path += ".png"
        ext = ".png"
    return norm_path, FORMAT_BY_EXTENSION[ext]


def atomic_save_image(image: Image.Image, target_path: str, image_format: str) -> None:
    """Write an image to a same-directory temp file and replace target atomically."""
    parent_dir = os.path.dirname(target_path) or "."
    fd, temp_path = tempfile.mkstemp(prefix=".drawing_tmp_", suffix=".img", dir=parent_dir)
    os.close(fd)
    try:
        save_img = image
        if image_format == "JPEG" and save_img.mode != "RGB":
            save_img = save_img.convert("RGB")
        if image_format == "JPEG":
            save_img.save(temp_path, image_format, quality=95)
        else:
            save_img.save(temp_path, image_format)
        os.replace(temp_path, target_path)
    except Exception:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
        raise


@dataclass
class CanvasDocument:
    """Headless transparent RGBA layer with bounded undo/redo and compositing."""

    width: int = 1600
    height: int = 1200
    bg_color: str = "#ffffff"
    max_undo_steps: int = 30
    resize_padding: int = 400

    def __post_init__(self) -> None:
        self.layer: Image.Image = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))
        self.draw: ImageDraw.ImageDraw = ImageDraw.Draw(self.layer)
        self.undo_stack: Deque[LayerSnapshot] = deque(maxlen=self.max_undo_steps)
        self.redo_stack: Deque[LayerSnapshot] = deque(maxlen=self.max_undo_steps)

    def _reset_draw(self) -> None:
        self.draw = ImageDraw.Draw(self.layer)

    def ensure_size(self, min_w: int, min_h: int) -> bool:
        """Expand the backing RGBA layer cleanly without clipping existing strokes."""
        if min_w <= self.width and min_h <= self.height:
            return False
        new_w = max(self.width, int(min_w) + self.resize_padding)
        new_h = max(self.height, int(min_h) + self.resize_padding)
        new_layer = Image.new("RGBA", (new_w, new_h), (0, 0, 0, 0))
        new_layer.paste(self.layer, (0, 0))
        self.layer = new_layer
        self.width, self.height = new_w, new_h
        self._reset_draw()
        return True

    def push_undo(self) -> None:
        """Capture current layer and background color snapshot before a mutation."""
        self.undo_stack.append((self.layer.copy(), self.bg_color))
        self.redo_stack.clear()

    def _restore_snapshot(self, layer: Image.Image, bg_color: str) -> None:
        target_w = max(self.width, layer.width)
        target_h = max(self.height, layer.height)
        if layer.size != (target_w, target_h):
            expanded = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            expanded.paste(layer, (0, 0))
            self.layer = expanded
        else:
            self.layer = layer
        self.width, self.height = self.layer.size
        self.bg_color = bg_color
        self._reset_draw()

    def undo(self) -> bool:
        """Revert to the most recent undo snapshot, pushing current state to redo."""
        if not self.undo_stack:
            return False
        self.redo_stack.append((self.layer.copy(), self.bg_color))
        layer, bg_color = self.undo_stack.pop()
        self._restore_snapshot(layer, bg_color)
        return True

    def redo(self) -> bool:
        """Re-apply the most recently undone snapshot."""
        if not self.redo_stack:
            return False
        self.undo_stack.append((self.layer.copy(), self.bg_color))
        layer, bg_color = self.redo_stack.pop()
        self._restore_snapshot(layer, bg_color)
        return True

    def clear_layer(self) -> None:
        """Replace drawing layer with a fresh transparent buffer of the same size."""
        self.layer = Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))
        self._reset_draw()

    def draw_dab(self, x: int, y: int, size: int, color: Union[str, Tuple[int, int, int, int]]) -> None:
        """Render a single circular stroke dab onto the transparent layer."""
        if size <= 1:
            self.draw.point([(x, y)], fill=color)
            return
        bounds = list(dab_bounds(x, y, size))
        self.draw.ellipse(bounds, fill=color, outline=color)

    def draw_stroke_segment(
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        size: int,
        color: Union[str, Tuple[int, int, int, int]],
    ) -> None:
        """Render a rounded stroke segment with end-cap dab onto the layer."""
        self.draw.line([(x0, y0), (x1, y1)], fill=color, width=size)
        if size > 1:
            self.draw_dab(x1, y1, size, color)

    def draw_line(self, x0: int, y0: int, x1: int, y1: int, size: int, color: str) -> None:
        """Commit a straight line segment with rounded endpoints onto the layer."""
        self.draw.line([(x0, y0), (x1, y1)], fill=color, width=size)
        if size > 1:
            self.draw_dab(x0, y0, size, color)
            self.draw_dab(x1, y1, size, color)

    def draw_rectangle(self, x0: int, y0: int, x1: int, y1: int, size: int, color: str) -> None:
        """Commit an axis-aligned rectangle outline onto the layer."""
        bounds = list(normalize_shape_bounds(x0, y0, x1, y1, size))
        self.draw.rectangle(bounds, outline=color, width=size)

    def draw_circle(self, x0: int, y0: int, x1: int, y1: int, size: int, color: str) -> None:
        """Commit an ellipse outline inscribed within the drag bounding box."""
        bounds = list(normalize_shape_bounds(x0, y0, x1, y1, size))
        self.draw.ellipse(bounds, outline=color, width=size)

    def draw_triangle(self, start_x: int, start_y: int, end_x: int, end_y: int, size: int, color: str) -> None:
        """Commit an isosceles triangle outline onto the layer."""
        pts: Iterable[Point] = triangle_vertices(start_x, start_y, end_x, end_y)
        pts_list = list(pts)
        if size <= 1:
            self.draw.polygon(pts_list, outline=color, width=1)
        else:
            self.draw.line(
                [pts_list[0], pts_list[1], pts_list[2], pts_list[0]],
                fill=color,
                width=size,
                joint="curve",
            )

    def composite_rgb(self, crop_width: Optional[int] = None, crop_height: Optional[int] = None) -> Image.Image:
        """Composite transparent drawing layer onto bg_color as an RGB image."""
        composite = Image.new("RGB", (self.width, self.height), self.bg_color)
        composite.paste(self.layer, (0, 0), self.layer)
        if crop_width is not None and crop_height is not None:
            crop_w = max(1, min(crop_width, self.width))
            crop_h = max(1, min(crop_height, self.height))
            return composite.crop((0, 0, crop_w, crop_h))
        return composite

    def export_image(self, filepath: str, view_width: int, view_height: int) -> str:
        """Composite and atomically save the visible canvas region; return final path."""
        w = max(10, int(view_width))
        h = max(10, int(view_height))
        self.ensure_size(w, h)
        norm_path, image_format = resolve_export_path(filepath)
        export_img = self.composite_rgb(crop_width=w, crop_height=h)
        atomic_save_image(export_img, norm_path, image_format)
        return norm_path
