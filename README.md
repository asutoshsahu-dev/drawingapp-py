# Simple Drawing App

[![Live Web Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?logo=vercel)](https://python-drawing-app.vercel.app)
[![CI](https://github.com/asutoshsahu-dev/drawingapp-py/actions/workflows/ci.yml/badge.svg)](https://github.com/asutoshsahu-dev/drawingapp-py/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)](#technology-stack)
[![Pillow](https://img.shields.io/badge/Pillow-RGBA%20Layering-blue)](#architecture--dual-surface-design)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A lightweight, layered **Python desktop raster-drawing application (`Tkinter` + `Pillow`)** built around a **headless document/compositing core ([`Source/canvas_engine.py`](Source/canvas_engine.py))** and a dual-surface `Tkinter` GUI ([`Source/simple_drawing.py`](Source/simple_drawing.py)), featuring non-destructive background switching, bounded `deque` undo/redo history, periodic canvas baking, and crash-safe atomic file exports.

A zero-build **browser mirror ([`web/`](web/index.html))** is also deployed on Vercel so anyone (including recruiters/HR) can test the app instantly with no installation:

**Live Web Demo:** https://python-drawing-app.vercel.app

---

## Table of Contents

1. [Live Web Demo (Vercel)](#live-web-demo-vercel)
2. [Architecture & Dual-Surface Design](#architecture--dual-surface-design)
3. [Engineering Trade-offs & Design Decisions](#engineering-trade-offs--design-decisions)
4. [Repository Map](#repository-map)
5. [Technology Stack](#technology-stack)
6. [Setup, Test & Run (Fresh Git Clone)](#setup-test--run-fresh-git-clone)
7. [Features & Keyboard Shortcuts](#features--keyboard-shortcuts)
8. [Troubleshooting](#troubleshooting)
9. [Known Limitations & Roadmap](#known-limitations--roadmap)
10. [License](#license)

---

## Live Web Demo (Vercel)

- **URL:** https://python-drawing-app.vercel.app (publicly accessible, zero login required)
- **Feature Parity:** Freehand `Pencil`, transparent `Eraser` (`destination-out`), live-preview `Line`, `Rectangle`, `Circle`, and `Triangle`, 12-swatch palette + custom pen picker, non-destructive `Canvas BG` switcher, `1–40 px` brush slider + presets (`2px`, `5px`, `10px`, `20px`) + preview dot, 30-step Undo/Redo (using cropped tight-bounds snapshots), Clear confirmation dialog, keyboard shortcuts (`Ctrl`/`Cmd` + `Z`/`Y`/`Shift+Z`/`S`/`N`, `Esc`), and client-side **PNG / JPEG / BMP** export with live preview thumbnail.
- **How the web demo is structured:**
  - [`web/drawing-core.js`](web/drawing-core.js) — pure, DOM-free helpers (palette/presets, color normalization, brush clamping, filename sanitization, shape bounds & triangle geometry, `+400 px` expansion math, opaque alpha bounding-box detection, 30-step history manager, and a 24-bit uncompressed Windows BMP encoder with bottom-up BGR scanlines and 4-byte row padding).
  - [`web/canvas-engine.js`](web/canvas-engine.js) — dual-layer HTML5 `<canvas>` engine (offscreen `1600×1200+` transparent RGBA layer + DPR-scaled display canvas), Pointer Events (mouse/touch/stylus with pointer capture), synchronous resize repaint, and PNG/JPEG/BMP Blob export.
  - [`web/app.js`](web/app.js), [`web/index.html`](web/index.html), [`web/styles.css`](web/styles.css) — accessible UI controls, roving-`tabindex` arrow-key radiogroup navigation, native `<dialog>` modals, zero external CDN dependencies, inline SVG icons/favicon, `1280×720` fit with no sidebar scrollbar, and responsive mobile layout.

### Redeploying to Vercel

[`vercel.json`](vercel.json) sets `"framework": null`, `"buildCommand": null`, and `"outputDirectory": "web"` (plus security headers), overriding Vercel's Python auto-detection caused by [`requirements.txt`](requirements.txt). [`.vercelignore`](.vercelignore) excludes `.github/`, `.venv/`, `Source/`, `tests/`, `LICENSE`, `requirements.txt`, and `README.md` during CLI uploads.

- **GitHub auto-deploy (recommended):** Push to `main`, or import `asutoshsahu-dev/drawingapp-py` in the Vercel Dashboard. No build command or environment variables are required.
- **Vercel CLI (optional):**

```powershell
npm install -g vercel
vercel login
vercel link --yes --project simple-drawing-app
vercel deploy --prod --yes
```

*(Never commit `.vercel/` or `.env.local` created by `vercel link` — both are ignored by [`.gitignore`](.gitignore).)*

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
| **Bounded Undo / Redo** | `collections.deque(maxlen=30)` storing `(layer.copy(), bg_color)` snapshots (web demo crops to opaque alpha bounds) | Unbounded snapshot lists or `list.pop(0)` | `O(1)` oldest-snapshot eviction caps memory usage cleanly on both `push_undo()` and `redo()` without stale canvas artifacts. |
| **Crash-Safe Image Export** | Same-directory `tempfile.mkstemp` + explicit Pillow format + `os.replace()` swap | Direct `Image.save(target_path)` overwrite | Guarantees a failed write (e.g., disk full or permission error) never truncates an existing artwork file, and cleans up temporary files automatically. |
| **Browser Demo Strategy** | Zero-build HTML5 `<canvas>` mirror in `web/` with custom 24-bit BMP encoder | Attempting to run Tkinter on serverless functions | Vercel functions are headless HTTP runtimes without Tcl/Tk or a display server; a static browser mirror gives recruiters instant zero-latency testing. |

---

## Repository Map

```text
drawingapp-py/
├── .github/workflows/ci.yml      # Ubuntu CI: Python bytecode/engine/Xvfb UI tests + Node web tests
├── Source/
│   ├── canvas_engine.py          # Pure Python/Pillow layer engine, geometry math & atomic save
│   └── simple_drawing.py         # Tkinter + ttk Desktop GUI & event bindings
├── tests/
│   ├── test_canvas_engine.py     # Headless unit tests (no display required)
│   ├── test_simple_drawing.py    # Tkinter widget, layout, shortcut & save integration tests
│   └── test_web_core.mjs         # Node.js unit tests for web core logic & 24-bit BMP encoder
├── web/
│   ├── index.html                # Live browser demo entry page (zero-build static)
│   ├── styles.css                # Responsive styling and accessible design tokens
│   ├── app.js                    # UI controls, dialogs, and keyboard shortcuts
│   ├── canvas-engine.js          # Dual-layer HTML5 Canvas engine and exports
│   └── drawing-core.js           # Pure geometry, history, filename, and BMP helpers
├── .gitignore                    # Ignores .venv/, __pycache__/, .vercel/, .env*, local docs/IDE files
├── .vercelignore                 # Excludes non-web files during Vercel CLI uploads
├── LICENSE                       # MIT License
├── README.md
├── requirements.txt              # Pillow >= 11.0.0
└── vercel.json                   # Static Vercel deployment config (serves web/)
```

---

## Technology Stack

- **Desktop Language:** Python 3.11+ (`collections.deque`, `dataclasses`, `pathlib`, `ctypes` DPI guard on Windows)
- **GUI Toolkit:** `Tkinter` + `ttk` (`clam` theme, cross-platform canvas & dialogs)
- **Imaging:** `Pillow` (`Image`, `ImageDraw`, `ImageTk`) — `Pillow>=11.0.0` in [`requirements.txt`](requirements.txt)
- **Desktop Testing & CI:** Standard-library `unittest` + `unittest.mock`, GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml): `ubuntu-latest` + `xvfb-run` + `python3-tk`)
- **Web Demo:** Zero-build HTML5 `<canvas>`, CSS3 custom properties, JavaScript ES modules, hosted on Vercel
- **Web Core Tests:** Node.js 20+ built-in test runner (`node:test` + `node:assert/strict`, run in [CI](.github/workflows/ci.yml))

---

## Setup, Test & Run (Fresh Git Clone)

Use these steps if you are a beginner setting up the project for the first time **or rebuilding from scratch after losing your local files**.

### 1. Clone the repository

```bash
git clone https://github.com/asutoshsahu-dev/drawingapp-py.git
cd drawingapp-py
```

*(Note: `.venv/`, `.vercel/`, `.env.local`, and `__pycache__/` are intentionally ignored by [`.gitignore`](.gitignore) and are **not** stored in Git — recreate `.venv/` below.)*

### 2. Run the desktop app & tests

#### Linux / macOS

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

#### Windows (PowerShell)

```powershell
# Confirm Python and Tkinter are installed
python --version
python -m tkinter

# Create virtual environment and install Pillow
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt

# Run all 18 tests
.venv\Scripts\python.exe -m unittest discover -s tests -v

# Launch GUI
.venv\Scripts\python.exe Source\simple_drawing.py
```

### 3. Run the web demo & web unit tests locally

Because [`web/app.js`](web/app.js) uses browser ES modules (`<script type="module">`), serve `web/` over HTTP instead of double-clicking `web/index.html`:

```bash
python3 -m http.server 4173 --directory web   # macOS / Linux
# Windows PowerShell:
# python -m http.server 4173 --directory web
```

Then open http://localhost:4173 in your browser. Press `Ctrl+C` to stop the server.

To run the **9** web core unit tests (requires Node.js 20+):

```bash
node --test tests/test_web_core.mjs
```

---

## Features & Keyboard Shortcuts

- **Tools:** Freehand `Pencil`, transparency `Eraser`, and live-preview `Line`, `Rectangle`, `Circle`, and `Triangle`.
- **Palette & Canvas:** 12-swatch quick grid with active highlight, custom pen color dialog (`More...`), non-destructive `Canvas BG` color switcher (`Change BG`), and `1–40 px` brush slider + presets (`2px`, `5px`, `10px`, `20px`) with live `44×44` preview.
- **Responsive Buffer:** Automatic `RGBA` backing expansion (`+400 px` padding) when resizing the window so expanded strokes and undo snapshots never crop.
- **Shortcuts:** *(On macOS in the web demo, use `Cmd` in place of `Ctrl`.)*

| Action | Button / Shortcut | Behavior |
| :--- | :--- | :--- |
| **Save Image** | `Save Image (Ctrl+S)` / `Ctrl+S` | Composites transparent layer over `bg_color` and saves as `.png`, `.jpg`/`.jpeg`, or `.bmp` (atomic write on desktop; live preview modal on web) |
| **Undo** | `↺ Undo` / `Ctrl+Z` | Restores prior layer & background snapshot (up to `30` steps) |
| **Redo** | `↻ Redo` / `Ctrl+Y` or `Ctrl+Shift+Z` | Re-applies undone snapshot cleanly |
| **Cancel Shape** | `Esc` | Cancels an active shape drag preview without polluting undo history |
| **Clear Canvas** | `Clear Canvas (Ctrl+N)` / `Ctrl+N` | Prompts confirmation only when artwork exists, pushes undo snapshot, and clears *(some browsers reserve `Ctrl+N` for a new window)* |

---

## Troubleshooting

- **`[Error] 'Pillow' is not installed`:** Activate `.venv` or run `.venv\Scripts\python.exe -m pip install -r requirements.txt` (Linux/macOS: `.venv/bin/pip install -r requirements.txt`).
- **`.venv` not found after cloning:** `.venv/` is excluded by [`.gitignore`](.gitignore); follow [Setup, Test & Run](#setup-test--run-fresh-git-clone) to recreate it.
- **`python` is not recognized:** Use `py Source\simple_drawing.py` on Windows or `python3` on macOS/Linux.
- **Tkinter does not open:** Run `python -m tkinter` to confirm Tk support (on Debian/Ubuntu, run `sudo apt-get install python3-tk`).
- **Web demo shows a blank page from `file://`:** ES modules require an HTTP server — run `python -m http.server 4173 --directory web` and open http://localhost:4173.

---

## Known Limitations & Roadmap

- **Desktop Snapshot Memory Footprint:** Each `RGBA` snapshot at `1600×1200` uses ~`7.7 MiB` (~`230 MiB` at full `30`-step history); a future optimization would store dirty-region diffs or command-log deltas (the web demo already crops snapshots to opaque alpha bounds).
- **Single Drawing Layer:** Currently maintains one active foreground `RGBA` layer plus `bg_color`; multi-layer visibility/blending is left for future work.
- **Save-Only Workflow:** Supports lossless/compressed export (`PNG`, `JPEG`, `BMP`), while opening existing images into the canvas is not yet implemented.

---

## License

Licensed under the [MIT License](LICENSE).
