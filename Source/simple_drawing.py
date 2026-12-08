"""Interactive Tkinter desktop drawing application backed by CanvasDocument."""

from __future__ import annotations

import ctypes
import sys
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

from canvas_engine import (
    CanvasDocument,
    clamp_brush_size,
    dab_bounds,
    triangle_vertices,
)

try:
    from PIL import ImageTk
except ModuleNotFoundError:
    print("\n" + "=" * 60)
    print("[Error] 'Pillow' is not installed in your current Python environment.")
    print("=" * 60)
    print("Please install Pillow by running:")
    print("    pip install Pillow")
    print("=" * 60 + "\n")
    sys.exit(1)


def enable_windows_dpi_awareness() -> None:
    """Enable per-monitor/system DPI awareness on Windows when available."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


class DrawingApp:
    """Main desktop GUI application for freehand and shape drawing."""

    MAX_UNDO_STEPS = 30
    PALETTE_COLORS = [
        "#000000", "#555555", "#e53935", "#fb8c00",
        "#fdd835", "#43a047", "#00acc1", "#1e88e5",
        "#8e24aa", "#d81b60", "#795548", "#ffffff",
    ]

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Simple Drawing App")
        root.geometry("1060x700")
        min_h = min(650, max(540, root.winfo_screenheight() - 80))
        root.minsize(860, min_h)
        root.configure(bg="#f3f4f6")

        self.tool = "Pencil"
        self.color = "#000000"
        self.size = 3

        self.start_x = self.start_y = None
        self.last_x = self.last_y = None
        self.preview = None

        self.document = CanvasDocument(
            width=1600,
            height=1200,
            bg_color="#ffffff",
            max_undo_steps=self.MAX_UNDO_STEPS,
        )
        self.tk_canvas_img = None
        self.ui_font = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"

        self._init_styles()
        self._build_ui()
        self._bind_shortcuts()

    @property
    def width(self) -> int:
        return self.document.width

    @width.setter
    def width(self, value: int) -> None:
        self.document.width = value

    @property
    def height(self) -> int:
        return self.document.height

    @height.setter
    def height(self, value: int) -> None:
        self.document.height = value

    @property
    def bg_color(self) -> str:
        return self.document.bg_color

    @bg_color.setter
    def bg_color(self, value: str) -> None:
        self.document.bg_color = value

    @property
    def drawing_layer(self):
        return self.document.layer

    @drawing_layer.setter
    def drawing_layer(self, value) -> None:
        self.document.layer = value

    @property
    def draw(self):
        return self.document.draw

    @property
    def undo_stack(self):
        return self.document.undo_stack

    @property
    def redo_stack(self):
        return self.document.redo_stack

    def _init_styles(self) -> None:
        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass

        self.style.configure("TFrame", background="#f3f4f6")
        self.style.configure("TLabelframe", background="#f3f4f6")
        self.style.configure(
            "TLabelframe.Label",
            font=(self.ui_font, 9, "bold"),
            background="#f3f4f6",
            foreground="#1f2937",
        )
        self.style.configure("TButton", font=(self.ui_font, 9), padding=(5, 2))
        self.style.configure("Toolbutton", font=(self.ui_font, 9), padding=(4, 2))
        self.style.configure("Primary.TButton", font=(self.ui_font, 9, "bold"), foreground="#0d47a1", padding=(5, 2))
        self.style.configure("Danger.TButton", font=(self.ui_font, 9), foreground="#b71c1c", padding=(5, 2))
        self.style.configure("Horizontal.TScale", sliderthickness=18, sliderlength=18)

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill="both", expand=True)

        canvas_frame = ttk.Frame(main)
        canvas_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))

        self.canvas = tk.Canvas(
            canvas_frame,
            bg=self.bg_color,
            cursor="crosshair",
            highlightthickness=1,
            highlightbackground="#cbd5e1",
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        # Right side: Sidebar container sized to fit font metrics on any platform
        sidebar = ttk.Frame(main, width=250)
        sidebar.pack(side="right", fill="y")

        self.tool_var = tk.StringVar(value="Pencil")
        self.status = tk.StringVar()
        self.update_status()

        # 1. File & Actions
        actions_group = ttk.LabelFrame(sidebar, text=" File & Actions ", padding=4)
        actions_group.pack(fill="x", pady=(0, 4))

        ttk.Button(
            actions_group,
            text="Save Image (Ctrl+S)",
            style="Primary.TButton",
            command=self.save,
        ).pack(fill="x", pady=1)

        action_btn_row = ttk.Frame(actions_group)
        action_btn_row.pack(fill="x", pady=1)
        ttk.Button(action_btn_row, text="↺ Undo", command=self.undo).pack(
            side="left", fill="x", expand=True, padx=(0, 2)
        )
        ttk.Button(action_btn_row, text="↻ Redo", command=self.redo).pack(
            side="right", fill="x", expand=True, padx=(2, 0)
        )

        ttk.Button(
            actions_group,
            text="Clear Canvas (Ctrl+N)",
            style="Danger.TButton",
            command=self.clear,
        ).pack(fill="x", pady=1)

        # 2. Tools & Shapes
        tools_group = ttk.LabelFrame(sidebar, text=" Tools & Shapes ", padding=4)
        tools_group.pack(fill="x", pady=(0, 4))

        tools_grid = [
            ("Pencil", 0, 0),
            ("Eraser", 0, 1),
            ("Line", 1, 0),
            ("Rectangle", 1, 1),
            ("Circle", 2, 0),
            ("Triangle", 2, 1),
        ]
        for name, row, col in tools_grid:
            ttk.Radiobutton(
                tools_group,
                text=name,
                variable=self.tool_var,
                value=name,
                command=self._on_tool_change,
                style="Toolbutton",
            ).grid(row=row, column=col, padx=2, pady=1, sticky="ew")

        tools_group.columnconfigure(0, weight=1)
        tools_group.columnconfigure(1, weight=1)

        # 3. Quick Color Palette
        color_group = ttk.LabelFrame(sidebar, text=" Colors ", padding=4)
        color_group.pack(fill="x", pady=(0, 4))

        cur_color_frame = ttk.Frame(color_group)
        cur_color_frame.pack(fill="x", pady=(0, 2))
        ttk.Label(cur_color_frame, text="Active Pen:").pack(side="left")
        self.pen_swatch = tk.Label(cur_color_frame, width=3, height=1, bg=self.color, relief="solid", bd=1)
        self.pen_swatch.pack(side="left", padx=6)
        ttk.Button(cur_color_frame, text="More...", command=self.pick_color).pack(side="right")

        palette_frame = ttk.Frame(color_group)
        palette_frame.pack(fill="x", pady=1)
        self.swatch_buttons = {}

        for idx, hex_code in enumerate(self.PALETTE_COLORS):
            r, c = divmod(idx, 6)
            btn = tk.Button(
                palette_frame,
                bg=hex_code,
                activebackground=hex_code,
                relief="ridge",
                bd=2,
                width=2,
                height=1,
                cursor="hand2",
                command=lambda color=hex_code: self.select_color(color),
            )
            btn.grid(row=r, column=c, padx=2, pady=1, sticky="nsew")
            palette_frame.columnconfigure(c, weight=1)
            self.swatch_buttons[hex_code.lower()] = btn

        self._highlight_active_swatch()

        bg_frame = ttk.Frame(color_group)
        bg_frame.pack(fill="x", pady=(2, 0))
        ttk.Label(bg_frame, text="Canvas BG:").pack(side="left")
        self.bg_swatch = tk.Label(bg_frame, width=3, height=1, bg=self.bg_color, relief="solid", bd=1)
        self.bg_swatch.pack(side="left", padx=6)
        ttk.Button(bg_frame, text="Change BG", command=self.pick_bg_color).pack(side="right")

        # 4. Brush Size
        brush_group = ttk.LabelFrame(sidebar, text=" Brush Size ", padding=4)
        brush_group.pack(fill="x", pady=(0, 2))

        size_info = ttk.Frame(brush_group)
        size_info.pack(fill="x")
        self.size_label = ttk.Label(size_info, text=f"Size: {self.size}px")
        self.size_label.pack(side="left")

        # 44x44 preview fits up to max 40px brush without clipping
        self.size_preview = tk.Canvas(size_info, width=44, height=44, bg="#f3f4f6", highlightthickness=0)
        self.size_preview.pack(side="right")

        presets_frame = ttk.Frame(brush_group)
        presets_frame.pack(fill="x", pady=(2, 3))
        for p_size in (2, 5, 10, 20):
            ttk.Button(
                presets_frame,
                text=f"{p_size}px",
                width=4,
                command=lambda s=p_size: self.change_size(s),
            ).pack(side="left", expand=True, fill="x", padx=1)

        self.slider = ttk.Scale(
            brush_group,
            from_=1,
            to=40,
            orient="horizontal",
            command=self.change_size,
        )
        self.slider.set(self.size)
        self.slider.pack(fill="x", pady=1)
        self._update_size_preview()

        # Ensure sidebar never clips controls under cross-platform font metrics
        sidebar.update_idletasks()
        sidebar_req_w = max(250, sidebar.winfo_reqwidth())
        sidebar_req_h = sidebar.winfo_reqheight()
        sidebar.configure(width=sidebar_req_w)
        sidebar.pack_propagate(False)
        target_h = max(700, sidebar_req_h + 60)
        if target_h > 700:
            self.root.geometry(f"1060x{target_h}")

        # 5. Status Bar
        status_bar = ttk.Frame(self.root, relief="sunken", padding=(8, 4))
        status_bar.pack(fill="x", side="bottom")
        ttk.Label(status_bar, textvariable=self.status, font=(self.ui_font, 9)).pack(side="left")

        self.canvas.bind("<Button-1>", self.start)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.release)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-z>", self._handle_ctrl_z)
        self.root.bind("<Control-Z>", self._handle_ctrl_z)
        self.root.bind("<Control-y>", lambda e: self.redo())
        self.root.bind("<Control-Y>", lambda e: self.redo())
        self.root.bind("<Control-s>", lambda e: self.save())
        self.root.bind("<Control-S>", lambda e: self.save())
        self.root.bind("<Control-n>", lambda e: self.clear())
        self.root.bind("<Control-N>", lambda e: self.clear())
        self.root.bind("<Escape>", lambda e: self._reset_interaction())

    def _handle_ctrl_z(self, event) -> None:
        # Treat Ctrl+Shift+Z as Redo while preserving Ctrl+Z (even with CapsLock) as Undo
        if event.state & 0x1:
            self.redo()
        else:
            self.undo()

    def _reset_interaction(self) -> None:
        if self.preview is not None:
            self.canvas.delete(self.preview)
            self.preview = None
        self.start_x = self.start_y = None
        self.last_x = self.last_y = None

    def _ensure_layer_size(self, min_w: int, min_h: int) -> None:
        self.document.ensure_size(min_w, min_h)

    def _on_canvas_resize(self, event) -> None:
        self._ensure_layer_size(event.width, event.height)

    def _push_undo(self) -> None:
        self.document.push_undo()

    def _sync_after_document_restore(self) -> None:
        self.canvas.configure(bg=self.bg_color)
        self.bg_swatch.configure(bg=self.bg_color)
        self._refresh_canvas_display()
        self._update_size_preview()
        self.update_status()

    def undo(self) -> None:
        self._reset_interaction()
        if self.document.undo():
            self._sync_after_document_restore()

    def redo(self) -> None:
        self._reset_interaction()
        if self.document.redo():
            self._sync_after_document_restore()

    def _refresh_canvas_display(self) -> None:
        self.canvas.delete("all")
        composite = self.document.composite_rgb()
        self.tk_canvas_img = ImageTk.PhotoImage(composite)
        self.canvas.create_image(0, 0, image=self.tk_canvas_img, anchor="nw")

    def _on_tool_change(self) -> None:
        self._reset_interaction()
        self.tool = self.tool_var.get()
        self._update_size_preview()
        self.update_status()

    def _update_size_preview(self) -> None:
        self.size_preview.delete("all")
        cx, cy = 22, 22
        fill_col = self.bg_color if self.tool == "Eraser" else self.color
        if self.size == 1:
            self.size_preview.create_oval(cx, cy, cx + 1, cy + 1, fill=fill_col, outline="#475569")
        else:
            x0, y0, x1, y1 = dab_bounds(cx, cy, self.size)
            self.size_preview.create_oval(x0, y0, x1, y1, fill=fill_col, outline="#475569")

    def update_status(self) -> None:
        self.status.set(
            f"Tool: {self.tool}  |  Size: {self.size}px  |  Pen: {self.color}  |  Canvas: {self.bg_color}"
        )

    def _highlight_active_swatch(self) -> None:
        active_key = self.color.lower()
        for hex_key, btn in self.swatch_buttons.items():
            if hex_key == active_key:
                btn.configure(relief="sunken", bd=3)
            else:
                btn.configure(relief="ridge", bd=2)

    def select_color(self, hex_code: str) -> None:
        self.color = hex_code
        self.pen_swatch.configure(bg=hex_code)
        self._highlight_active_swatch()
        self._update_size_preview()
        self.update_status()

    def pick_color(self) -> None:
        c = colorchooser.askcolor(parent=self.root, title="Choose Pen Color", initialcolor=self.color)[1]
        if c:
            self.select_color(c)

    def pick_bg_color(self) -> None:
        c = colorchooser.askcolor(parent=self.root, title="Choose Canvas Background Color", initialcolor=self.bg_color)[1]
        if c and c.lower() != self.bg_color.lower():
            self._push_undo()
            self.document.bg_color = c
            self._sync_after_document_restore()

    def change_size(self, value) -> None:
        new_size = clamp_brush_size(value)
        self.size = new_size
        try:
            if abs(float(self.slider.get()) - new_size) >= 0.5:
                self.slider.set(new_size)
        except tk.TclError:
            pass
        self.size_label.configure(text=f"Size: {self.size}px")
        self._update_size_preview()
        self.update_status()

    def _active_stroke_colors(self):
        if self.tool == "Eraser":
            return self.bg_color, (0, 0, 0, 0)
        return self.color, self.color

    def _draw_dab(self, x: int, y: int, canvas_col: str, draw_col, draw_on_canvas: bool = True) -> None:
        if draw_on_canvas:
            if self.size <= 1:
                self.canvas.create_rectangle(x, y, x, y, fill=canvas_col, outline=canvas_col)
            else:
                x0, y0, x1, y1 = dab_bounds(x, y, self.size)
                self.canvas.create_oval(x0, y0, x1, y1, fill=canvas_col, outline=canvas_col)
        self.document.draw_dab(x, y, self.size, draw_col)

    def start(self, event) -> None:
        if self.preview is not None:
            self.canvas.delete(self.preview)
            self.preview = None

        self.start_x, self.start_y = event.x, event.y
        self.last_x, self.last_y = event.x, event.y

        if self.tool in ("Pencil", "Eraser"):
            self._push_undo()
            canvas_col, draw_col = self._active_stroke_colors()
            self._draw_dab(event.x, event.y, canvas_col, draw_col)

    def drag(self, event) -> None:
        if self.start_x is None or self.start_y is None or self.last_x is None or self.last_y is None:
            return

        if self.tool in ("Pencil", "Eraser"):
            canvas_col, draw_col = self._active_stroke_colors()
            self.canvas.create_line(
                self.last_x,
                self.last_y,
                event.x,
                event.y,
                fill=canvas_col,
                width=self.size,
                capstyle="round",
            )
            self.document.draw_stroke_segment(
                self.last_x,
                self.last_y,
                event.x,
                event.y,
                self.size,
                draw_col,
            )
            self.last_x, self.last_y = event.x, event.y
            return

        if self.preview is not None:
            self.canvas.delete(self.preview)
            self.preview = None

        if event.x == self.start_x and event.y == self.start_y:
            return

        if self.tool == "Line":
            self.preview = self.canvas.create_line(
                self.start_x, self.start_y, event.x, event.y,
                fill=self.color, width=self.size, capstyle="round",
            )
        elif self.tool == "Rectangle":
            self.preview = self.canvas.create_rectangle(
                self.start_x, self.start_y, event.x, event.y,
                outline=self.color, width=self.size,
            )
        elif self.tool == "Circle":
            self.preview = self.canvas.create_oval(
                self.start_x, self.start_y, event.x, event.y,
                outline=self.color, width=self.size,
            )
        elif self.tool == "Triangle":
            flat_pts = [coord for pt in triangle_vertices(self.start_x, self.start_y, event.x, event.y) for coord in pt]
            self.preview = self.canvas.create_polygon(
                flat_pts, outline=self.color, fill="", width=self.size, joinstyle="round",
            )

    def release(self, event) -> None:
        if self.start_x is None or self.start_y is None:
            self._reset_interaction()
            return

        start_x, start_y = self.start_x, self.start_y
        self._reset_interaction()

        if self.tool in ("Pencil", "Eraser"):
            # Periodically bake accumulated canvas items into a single raster image to keep Tk responsive
            if len(self.canvas.find_all()) > 500:
                self._refresh_canvas_display()
            return

        # Ignore zero-size click without drag for shape tools so undo/redo history stays clean
        if event.x == start_x and event.y == start_y:
            return

        shape_drawers = {
            "Line": self.document.draw_line,
            "Rectangle": self.document.draw_rectangle,
            "Circle": self.document.draw_circle,
            "Triangle": self.document.draw_triangle,
        }
        drawer = shape_drawers.get(self.tool)
        if drawer is None:
            return

        self._push_undo()
        drawer(start_x, start_y, event.x, event.y, self.size, self.color)
        self._refresh_canvas_display()

    def clear(self) -> None:
        has_artwork = self.drawing_layer.getbbox() is not None
        if has_artwork and not messagebox.askyesno(
            "Clear Canvas",
            "Are you sure you want to clear the canvas? All unsaved drawing will be lost.",
            parent=self.root,
        ):
            return

        self._reset_interaction()
        if has_artwork:
            self._push_undo()
        self.canvas.delete("all")
        self.tk_canvas_img = None
        self.document.clear_layer()

    def save(self) -> None:
        filepath = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save Drawing",
            defaultextension=".png",
            filetypes=[
                ("PNG Image (*.png)", "*.png"),
                ("JPEG Image (*.jpg;*.jpeg)", "*.jpg;*.jpeg"),
                ("BMP Image (*.bmp)", "*.bmp"),
                ("All Files (*.*)", "*.*"),
            ],
            confirmoverwrite=True,
        )

        if not filepath:
            return

        try:
            self.root.update_idletasks()
            w = max(10, self.canvas.winfo_width())
            h = max(10, self.canvas.winfo_height())
            norm_path = self.document.export_image(filepath, w, h)

            messagebox.showinfo(
                "Saved",
                f"Drawing saved successfully!\n\nSaved to: {norm_path}",
                parent=self.root,
            )
        except Exception as ex:
            messagebox.showerror(
                "Save Error",
                f"Could not save image:\n{ex}",
                parent=self.root,
            )


def main() -> None:
    enable_windows_dpi_awareness()
    root = tk.Tk()
    DrawingApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
