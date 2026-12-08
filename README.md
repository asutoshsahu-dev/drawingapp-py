# Simple Drawing App

[![CI](https://github.com/asutoshsahu-dev/drawingapp-py/actions/workflows/ci.yml/badge.svg)](https://github.com/asutoshsahu-dev/drawingapp-py/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)](#technology-stack)
[![Pillow](https://img.shields.io/badge/Pillow-RGBA%20Layering-blue)](#architecture--dual-surface-design)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A lightweight, layered **Python desktop raster-drawing application (`Tkinter` + `Pillow`)** built around a **headless document/compositing core (`Source/canvas_engine.py`)** and a dual-surface `Tkinter` GUI (`Source/simple_drawing.py`), featuring non-destructive background switching, bounded `deque` undo/redo history, periodic canvas baking, and crash-safe atomic file exports.

---

## Table of Contents

1. [Architecture & Dual-Surface Design](#architecture--dual-surface-design)
2. [Engineering Trade-offs & Design Decisions](#engineering-trade-offs--design-decisions)
3. [Repository Map](#repository-map)
4. [Technology Stack](#technology-stack)
5. [Setup, Test & Run](#setup-test--run)
6. [Features & Keyboard Shortcuts](#features--keyboard-shortcuts)
7. [Known Limitations & Roadmap](#known-limitations--roadmap)
8. [License](#license)

---

## Architecture & Dual-Surface Design

```mermaid
flowchart LR
    UI["DrawingApp (Tkinter Canvas + Sidebar)"]
    Engine["CanvasDocument (canvas_engine.py - Pure Python + Pillow)"]
    Layer[("RGBA Transparent Layer (1600x1200+ Auto-Expanding)")]
    History["Bounded History (deque maxlen=30 Undo/Redo)"]
    Exporter["Atomic Exporter (mkstemp + os.replace)"]

    UI -->|"Pointer Events / Shapes / Shortcuts"| Engine
    Engine --> Layer
    Engine --> History
    Layer -->|"Composite over bg_color -> ImageTk"| UI
    Engine -->|"PNG / JPEG / BMP"| Exporter
```

```mermaid
sequenceDiagram
    participant User
    participant TkCanvas as Tkinter Canvas
    participant Doc as CanvasDocument (RGBA)
    participant Disk as Filesystem

    User->>TkCanvas: Drag with Pencil / Eraser
    TkCanvas->>Doc: push_undo() -> snapshot (layer.copy(), bg_color)
    loop Every pointer motion
        TkCanvas->>TkCanvas: Draw immediate segment / preview
        TkCanvas->>Doc: draw_stroke_segment() on transparent RGBA layer
    end
    alt Canvas items > 500
        TkCanvas->>Doc: composite_rgb()
        Doc-->>TkCanvas: Bake single ImageTk raster onto Canvas
    end
    User->>TkCanvas: Ctrl+S (Save Image)
    TkCanvas->>Doc: export_image(path, view_w, view_h)
    Doc->>Disk: Write temp file -> os.replace() atomic swap
```

---

## Engineering Trade-offs & Design Decisions

| Subsystem | Design Choice | Rejected Alternative | Concrete Engineering Rationale |
| :--- | :--- | :--- | :--- |
| **Domain / UI Separation** | Extracted `CanvasDocument` and geometry helpers into headless `Source/canvas_engine.py` | Keeping Pillow math, undo state, and file I/O coupled inside `DrawingApp` | Allows pure unit testing (`test_canvas_engine.py`) without an X11 display while keeping `DrawingApp` focused strictly on Tk event binding and rendering. |
| **Dual-Surface Rendering** | Live `tk.Canvas` strokes paired with a transparent Pillow `RGBA` layer composited over `bg_color` | Drawing directly onto an opaque `RGB` buffer or Tk canvas items alone | Enables true transparent erasing (`alpha = 0`), non-destructive canvas background changes without redrawing strokes, and pixel-accurate export. |
| **Canvas Item Baking** | Periodic `_refresh_canvas_display()` bake when `len(canvas.find_all()) > 500` | Leaving thousands of vector stroke segments live on `tk.Canvas` | Prevents Tcl/Tk display-list frame drops during long freehand sessions while keeping drag latency instantaneous. |
| **Bounded Undo / Redo** | `collections.deque(maxlen=30)` storing `(layer.copy(), bg_color)` snapshots | Unbounded snapshot lists or `list.pop(0)` | `O(1)` oldest-snapshot eviction caps memory usage cleanly on both `push_undo()` and `redo()` without stale canvas artifacts. |
| **Crash-Safe Image Export** | Same-directory `tempfile.mkstemp` + explicit Pillow format + `os.replace()` swap | Direct `Image.save(target_path)` overwrite | Guarantees a failed write (e.g., disk full or permission error) never truncates an existing artwork file, and cleans up temporary files automatically. |

---

## Repository Map

```text
drawingapp-py/
├── .github/workflows/ci.yml      # Ubuntu CI: bytecode check, headless engine tests, Xvfb UI tests
├── Source/
│   ├── canvas_engine.py          # Pure Python/Pillow layer engine, geometry math & atomic save
│   └── simple_drawing.py         # Tkinter + ttk Desktop GUI & event bindings
├── tests/
│   ├── test_canvas_engine.py     # Headless unit tests (no display required)
│   └── test_simple_drawing.py    # Tkinter widget, layout, shortcut & save integration tests
├── .gitignore
├── LICENSE                       # MIT License
├── README.md
└── requirements.txt              # Pillow >= 11.0.0
```

---

## Technology Stack

- **Language:** Python 3.11+ (`collections.deque`, `dataclasses`, `pathlib`, `ctypes` DPI guard on Windows)
- **GUI Toolkit:** `Tkinter` + `ttk` (`clam` theme, cross-platform canvas & dialogs)
- **Imaging:** `Pillow` (`Image`, `ImageDraw`, `ImageTk`)
- **Testing & CI:** Standard-library `unittest` + `unittest.mock`, GitHub Actions (`ubuntu-latest` + `xvfb-run` + `python3-tk`)

---

## Setup, Test & Run

### 1. Linux / macOS

```bash
python3 -m venv .venv --system-site-packages
.venv/bin/pip install -r requirements.txt

# Run all 18 tests (4 headless engine + 14 Tkinter UI integration tests)
.venv/bin/python -m unittest discover -s tests -v
# On headless Linux servers without a display:
xvfb-run -a .venv/bin/python -m unittest discover -s tests -v

# Launch GUI
.venv/bin/python Source/simple_drawing.py
```

### 2. Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt

# Run all 18 tests
.venv\Scripts\python.exe -m unittest discover -s tests -v

# Launch GUI
.venv\Scripts\python.exe Source\simple_drawing.py
```

---

## Features & Keyboard Shortcuts

- **Tools:** Freehand `Pencil`, transparency `Eraser`, and live-preview `Line`, `Rectangle`, `Circle`, and `Triangle`.
- **Palette & Canvas:** 12-swatch quick grid with active sink highlight, custom pen color dialog (`More...`), non-destructive `Canvas BG` color switcher (`Change BG`), and `1–40 px` brush slider + presets (`2px`, `5px`, `10px`, `20px`) with live preview.
- **Responsive Buffer:** Automatic `RGBA` backing expansion (`+400 px` padding) when resizing the window so expanded strokes and undo snapshots never crop.
- **Shortcuts:**

| Action | Button / Shortcut | Behavior |
| :--- | :--- | :--- |
| **Save Image** | `Save Image (Ctrl+S)` / `Ctrl+S` | Composites transparent layer over `bg_color` and saves atomically as `.png`, `.jpg`/`.jpeg`, or `.bmp` (`.png` fallback for unknown extensions) |
| **Undo** | `↺ Undo` / `Ctrl+Z` | Restores prior layer & background snapshot (up to `30` steps) |
| **Redo** | `↻ Redo` / `Ctrl+Y` or `Ctrl+Shift+Z` | Re-applies undone snapshot cleanly |
| **Cancel Shape** | `Esc` | Cancels an active shape drag preview without polluting undo history |
| **Clear Canvas** | `Clear Canvas (Ctrl+N)` / `Ctrl+N` | Prompts confirmation only when artwork exists, pushes undo snapshot, and clears |

---

## Known Limitations & Roadmap

- **Snapshot Memory Footprint:** Each `RGBA` snapshot at `1600×1200` uses ~`7.7 MiB` (~`230 MiB` at full `30`-step history); a future optimization would store dirty-region diffs or command-log deltas instead of full-frame copies.
- **Single Drawing Layer:** Currently maintains one active foreground `RGBA` layer plus `bg_color`; multi-layer visibility/blending is left for future work.
- **Save-Only Workflow:** Supports lossless/compressed export (`PNG`, `JPEG`, `BMP`), while opening existing images into the canvas is not yet implemented.

---

## License

Licensed under the [MIT License](LICENSE).
