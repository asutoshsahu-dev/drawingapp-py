# Simple Drawing App

A beginner-friendly **desktop drawing application built with Python, Tkinter, and Pillow (PIL)**. The application provides a digital canvas where users can draw freehand, erase to transparency, create basic geometric shapes, pick pen and background colors from a quick palette or custom color dialog, adjust brush size, undo/redo edits, clear the canvas, and save artwork as PNG, JPEG, or BMP images.

> **Project type:** Python GUI / Desktop Application  
> **Primary platform:** Windows 10 / Windows 11  
> **Main file:** `Source/simple_drawing.py`

---

## 1. Project Overview

The **Simple Drawing App** is a graphical desktop application designed to demonstrate practical Python GUI programming, event-driven programming, mouse-event handling, canvas graphics, file handling, and layered image processing.

The application uses **Tkinter** for the graphical user interface and live interactive canvas, while **Pillow (PIL)** maintains an in-memory RGBA drawing layer (`self.drawing_layer`) composited over the canvas background color (`self.bg_color`) for clean undo/redo history, non-destructive background color changes, and lossless image export.

### Main features currently implemented

- Freehand **Pencil** drawing
- **Eraser** tool (erases strokes to transparency on the drawing layer and matches the active canvas background)
- Geometric shape tools: **Line**, **Rectangle**, **Circle**, and **Triangle**
- Live shape preview while dragging
- **Quick 12-color swatch grid** with active swatch highlight, plus **Custom Pen Color** picker (`More...`)
- **Canvas Background Color** picker (`Change BG`) that preserves existing strokes
- Adjustable **Brush Size: 1–40 pixels** with preset buttons (`2px`, `5px`, `10px`, `20px`) and a live size preview dot
- **Undo** (`Ctrl+Z`, up to 30 steps) and **Redo** (`Ctrl+Y` / `Ctrl+Shift+Z`)
- **Clear Canvas** (`Ctrl+N`) with confirmation prompt when artwork exists
- **Save Image** (`Ctrl+S`) to **PNG**, **JPEG** (`.jpg` / `.jpeg`), or **BMP**
- Responsive canvas expansion on window resize (`<Configure>`)
- Status bar showing active tool, brush size, pen color, and canvas background color
- Windows DPI-awareness handling for sharp high-DPI rendering

---

## 2. Technology Stack

| Technology / Module | Purpose |
|---|---|
| **Python 3.x** | Main programming language |
| **Tkinter** | GUI window, buttons, canvas, dialogs, status bar |
| **ttk** | Themed/modern Tkinter widgets (`clam` theme) |
| **colorchooser** | Select custom pen and canvas background colors |
| **filedialog** | Select save location, filename, and export format |
| **messagebox** | Show confirmation, save success, and error dialogs |
| **Pillow (PIL)** | `Image`, `ImageDraw`, and `ImageTk` for layered drawing, undo/redo, and export |
| **ctypes** | Enable Windows DPI awareness |
| **os / sys** | Path normalization, extension checks, and startup error handling |

### Imports used by the project

```python
import ctypes
import os
import sys
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk
from PIL import Image, ImageDraw, ImageTk
```

---

## 3. System Requirements

### Software

- Windows 10 or Windows 11 (also runs cross-platform where Python + Tkinter + Pillow are installed)
- Python 3.x (tested with Python 3.15)
- Visual Studio Code, PyCharm, or IDLE
- Pillow (`Pillow>=13.0.0`, see `requirements.txt`)
- Tkinter (bundled with standard Windows Python installations)

### Hardware

- Intel Core i3 or equivalent processor (or above)
- Minimum 4 GB RAM
- Around 100 MB free storage
- Display resolution of 1366 × 768 or higher
- Keyboard and mouse/touchpad

---

## 4. Installation & Running

### Option A: Using the included virtual environment (`.venv`)

From the project root (`Simple Drawing App`):

```powershell
# Run directly using the project's virtual environment
.venv\Scripts\python.exe Source\simple_drawing.py
```

Or activate `.venv` first:

```powershell
.venv\Scripts\Activate.ps1
python Source\simple_drawing.py
```

### Option B: Fresh environment setup

1. Verify Python and Tkinter:

```bash
python --version
python -m tkinter
```

2. Create a virtual environment and install dependencies:

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. Run the application:

```bash
.venv\Scripts\python.exe Source\simple_drawing.py
```

---

## 5. How to Use the Application

### 5.1 Pencil & Eraser

1. Select **Pencil** or **Eraser** in **Tools & Shapes**.
2. Hold the left mouse button on the canvas and drag to draw or erase.
3. Release the mouse button to finish the stroke.

Because strokes live on a transparent RGBA layer (`self.drawing_layer`), **Eraser** clears pixels to `(0, 0, 0, 0)` on the image layer and paints `self.bg_color` on the live canvas—so changing the canvas background color later never leaves old eraser marks behind.

### 5.2 Shapes

Select **Line**, **Rectangle**, **Circle**, or **Triangle** in **Tools & Shapes**:

1. Press the left mouse button at the starting point.
2. Drag to preview the shape live on the canvas.
3. Release the mouse button to commit the shape to the drawing layer.

### 5.3 Colors

- Click any color in the **6 × 2 Quick Color Palette** to switch pen color immediately.
- Click **More...** to open the full color picker dialog.
- Click **Change BG** to change the canvas background color without erasing your existing artwork.

### 5.4 Brush Size

- Use the **Brush Size** slider (**1–40 px**) or click preset buttons (**2px**, **5px**, **10px**, **20px**).
- The circular preview updates immediately to reflect the active size and color (or background color when Eraser is selected).

### 5.5 Undo, Redo, Clear, and Save

| Action | Button / Shortcut | Behavior |
|---|---|---|
| **Undo** | `↺ Undo` / `Ctrl+Z` | Reverts up to 30 recent strokes, shapes, clears, or background changes |
| **Redo** | `↻ Redo` / `Ctrl+Y` or `Ctrl+Shift+Z` | Re-applies undone actions |
| **Clear Canvas** | `Clear Canvas (Ctrl+N)` / `Ctrl+N` | Prompts for confirmation when artwork exists, pushes an undo step, and clears the layer |
| **Save Image** | `Save Image (Ctrl+S)` / `Ctrl+S` | Composites the drawing layer onto the canvas background and saves as PNG, JPEG, or BMP |

---

## 6. Interface Layout

```text
+-----------------------------------------------------------------------+
|                           Drawing Canvas                              |
|                                               +---------------------+ |
|                                               | File & Actions      | |
|                                               |  Save Image (Ctrl+S)| |
|                                               |  Undo | Redo        | |
|                                               |  Clear Canvas       | |
|                                               +---------------------+ |
|                                               | Tools & Shapes      | |
|                                               |  Pencil | Eraser    | |
|                                               |  Line   | Rectangle | |
|                                               |  Circle | Triangle  | |
|                                               +---------------------+ |
|                                               | Colors              | |
|                                               |  Active Pen | More  | |
|                                               |  [6x2 Color Grid]   | |
|                                               |  Canvas BG | Change | |
|                                               +---------------------+ |
|                                               | Brush Size          | |
|                                               |  Size: 3px  (dot)   | |
|                                               |  [2px][5px][10][20] | |
|                                               |  [====Slider 1-40=] | |
|                                               +---------------------+ |
+-----------------------------------------------------------------------+
| Tool: Pencil  |  Size: 3px  |  Pen: #000000  |  Canvas: #ffffff       |
+-----------------------------------------------------------------------+
```

The default window opens at **1060 × 700** pixels with a flexible drawing canvas on the left, a fixed **250 px** sidebar on the right, and a bottom status bar.

---

## 7. Architecture & How the Code Works

The application is implemented in [`Source/simple_drawing.py`](Source/simple_drawing.py) via `DrawingApp`:

- **Dual-Surface Design (Tkinter Canvas + Pillow RGBA Layer)**:
  - Interactive previews and freehand drag segments render immediately on `tk.Canvas` for responsive feedback.
  - Every committed stroke and shape is also drawn onto `self.drawing_layer` (`Image.new("RGBA", (self.width, self.height), (0, 0, 0, 0))`) via `ImageDraw.Draw`.
  - `_refresh_canvas_display()` composites `self.drawing_layer` onto `self.bg_color` and displays the result as an `ImageTk.PhotoImage`, keeping screen output and exported files consistent.
- **Undo / Redo Stack**:
  - `_push_undo()` snapshots `(self.drawing_layer.copy(), self.bg_color)` up to `MAX_UNDO_STEPS = 30`.
  - `_restore_snapshot()` restores both the transparent layer (preserving expanded canvas dimensions if resized) and `self.bg_color`.
- **Mouse Event Lifecycle**:
  - `<Button-1>` -> `start()`: records `start_x`, `start_y`, `last_x`, `last_y` and starts freehand drawing if Pencil/Eraser is active.
  - `<B1-Motion>` -> `drag()`: draws continuous segments for Pencil/Eraser or updates temporary `self.preview` items for shapes.
  - `<ButtonRelease-1>` -> `release()`: commits finished shapes onto `self.drawing_layer`, refreshes the canvas display, and resets interaction coordinates.
- **Dynamic Resize Handling**:
  - `<Configure>` -> `_on_canvas_resize()` calls `_ensure_layer_size()` to expand `self.drawing_layer` cleanly whenever the window grows beyond the current buffer dimensions.

---

## 8. Project File Structure

```text
Simple Drawing App/
├── .vscode/
│   └── settings.json          # VS Code workspace settings (interpreter + spellcheck)
├── Docs/                      # Academic project report, synopsis, and slides
├── Notice/                    # Academic notices and grouping PDFs
├── Source/
│   └── simple_drawing.py      # Main application source code
├── tests/
│   └── test_simple_drawing.py # Automated unit and UI regression tests
├── .gitignore
├── cspell.json                # Project-wide Code Spell Checker configuration
├── README.md                  # Root project documentation
└── requirements.txt           # Python package dependencies
```

---

## 9. Testing

Run the automated test suite using the project's virtual environment:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## 10. Troubleshooting

- **`[Error] 'Pillow' is not installed`**: Run `.venv\Scripts\python.exe -m pip install -r requirements.txt` (or `python -m pip install Pillow`).
- **`python` is not recognized**: Use `py Source\simple_drawing.py` or `.venv\Scripts\python.exe Source\simple_drawing.py`.
- **Tkinter does not open**: Run `python -m tkinter` to confirm your Python installation includes Tk GUI support.
- **VS Code shows spellcheck notices (`cSpell`)**: `cspell.json` at the repository root and `.vscode/settings.json` configure the project's Tkinter/Pillow/Windows dictionary words automatically.

---

## 11. Interview / Viva Quick Reference

- **GUI Toolkit**: `Tkinter` + `ttk` (`clam` theme) for cross-platform controls and interactive `Canvas`.
- **Image Processing**: `Pillow` (`Image`, `ImageDraw`, `ImageTk`) for the transparent RGBA drawing layer, compositing, and exporting PNG/JPEG/BMP files.
- **Event-Driven Model**: Mouse events (`<Button-1>`, `<B1-Motion>`, `<ButtonRelease-1>`), resize event (`<Configure>`), and keyboard shortcuts (`Ctrl+S`, `Ctrl+Z`, `Ctrl+Y`, `Ctrl+Shift+Z`, `Ctrl+N`).
- **Undo/Redo**: Snapshot stack storing copies of the transparent drawing layer and background color (up to 30 steps).
- **DPI Awareness**: `ctypes.windll.shcore.SetProcessDpiAwareness(1)` (with `SetProcessDPIAware()` fallback) prevents blurry Windows DPI scaling.

---

## 12. Academic Project Information

The supplied documents under `Docs/` and `Notice/` identify the project as **Simple Drawing App**, a BCA project developed using Python, Tkinter, and Pillow, with **Mr. Saumya Ranjan Pradhan** and **Mr. Swastik Ranjan Sahoo** listed as guides.

## License

No explicit software license is specified in the supplied project documents. Add a license file before distributing the project publicly if one is required.
