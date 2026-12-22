import { CanvasEngine } from "./canvas-engine.js";
import {
  BRUSH_PRESETS,
  MAX_UNDO_STEPS,
  PALETTE_COLORS,
  normalizeFilename,
} from "./drawing-core.js";

const elements = {
  canvas: document.getElementById("drawing-canvas"),
  saveBtn: document.getElementById("save-btn"),
  undoBtn: document.getElementById("undo-btn"),
  redoBtn: document.getElementById("redo-btn"),
  clearBtn: document.getElementById("clear-btn"),
  toolsGroup: document.getElementById("tools-group"),
  paletteGrid: document.getElementById("palette-grid"),
  penSwatch: document.getElementById("pen-swatch"),
  penHex: document.getElementById("pen-hex"),
  penColorInput: document.getElementById("pen-color-input"),
  bgSwatch: document.getElementById("bg-swatch"),
  bgHex: document.getElementById("bg-hex"),
  bgColorInput: document.getElementById("bg-color-input"),
  sizeLabel: document.getElementById("size-label"),
  sizePreviewCanvas: document.getElementById("size-preview-canvas"),
  presetRow: document.getElementById("preset-row"),
  sizeSlider: document.getElementById("size-slider"),
  statusSummary: document.getElementById("status-summary"),
  coordsReadout: document.getElementById("coords-readout"),
  toast: document.getElementById("toast"),
  openShortcutsBtn: document.getElementById("open-shortcuts-btn"),
  saveDialog: document.getElementById("save-dialog"),
  saveForm: document.getElementById("save-form"),
  exportPreviewCanvas: document.getElementById("export-preview-canvas"),
  exportDimensions: document.getElementById("export-dimensions"),
  exportFilename: document.getElementById("export-filename"),
  exportFormat: document.getElementById("export-format"),
  exportFilenamePreview: document.getElementById("export-filename-preview"),
  clearDialog: document.getElementById("clear-dialog"),
  confirmClearBtn: document.getElementById("confirm-clear-btn"),
  shortcutsDialog: document.getElementById("shortcuts-dialog"),
};

let toastTimer = null;
let bgBeforePick = null;
let bgPickedViaChange = false;

const swatchButtons = new Map();
const presetButtons = new Map();
const toolButtons = [...elements.toolsGroup.querySelectorAll("[data-tool]")];

function showToast(message) {
  elements.toast.textContent = message;
  elements.toast.classList.add("is-visible");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => {
    elements.toast.classList.remove("is-visible");
  }, 2400);
}

function drawSizePreview(state) {
  const canvas = elements.sizePreviewCanvas;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  const cx = w / 2;
  const cy = h / 2;
  const fillCol = state.tool === "Eraser" ? state.bgColor : state.color;

  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = fillCol;
  ctx.strokeStyle = "#475569";
  ctx.lineWidth = 1;

  if (state.size <= 1) {
    ctx.fillRect(cx - 0.5, cy - 0.5, 1, 1);
    ctx.strokeRect(cx - 1.5, cy - 1.5, 3, 3);
    return;
  }

  ctx.beginPath();
  ctx.arc(cx, cy, state.size / 2, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
}

function syncUI(state) {
  for (const btn of toolButtons) {
    const active = btn.dataset.tool === state.tool;
    btn.setAttribute("aria-checked", String(active));
    btn.tabIndex = active ? 0 : -1;
  }

  elements.penSwatch.style.setProperty("--swatch-color", state.color);
  elements.penHex.textContent = state.color;
  elements.penColorInput.value = state.color;

  for (const [hex, btn] of swatchButtons.entries()) {
    btn.setAttribute("aria-pressed", String(hex === state.color.toLowerCase()));
  }

  elements.bgSwatch.style.setProperty("--swatch-color", state.bgColor);
  elements.bgHex.textContent = state.bgColor;
  elements.bgColorInput.value = state.bgColor;

  elements.sizeLabel.textContent = `Size: ${state.size}px`;
  elements.sizeSlider.value = String(state.size);
  for (const [preset, btn] of presetButtons.entries()) {
    btn.setAttribute("aria-pressed", String(preset === state.size));
  }

  elements.undoBtn.disabled = !state.canUndo;
  elements.redoBtn.disabled = !state.canRedo;
  elements.undoBtn.title = state.canUndo
    ? `Undo (Ctrl+Z) — ${state.undoCount}/${MAX_UNDO_STEPS} steps`
    : "Undo (Ctrl+Z)";
  elements.redoBtn.title = state.canRedo
    ? `Redo (Ctrl+Y) — ${state.redoCount} steps`
    : "Redo (Ctrl+Y)";

  elements.statusSummary.textContent =
    `Tool: ${state.tool}  |  Size: ${state.size}px  |  Pen: ${state.color}  |  Canvas: ${state.bgColor}`;

  drawSizePreview(state);
}

const engine = new CanvasEngine(elements.canvas, {
  onStateChange: syncUI,
  onPointerCoords: (point) => {
    elements.coordsReadout.textContent = point ? `${point.x}, ${point.y} px` : "";
  },
});

function buildPalette() {
  for (const hex of PALETTE_COLORS) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "swatch-btn";
    btn.style.setProperty("--swatch-color", hex);
    btn.setAttribute("aria-label", `Pen color ${hex}`);
    btn.setAttribute("aria-pressed", "false");
    btn.title = hex;
    btn.addEventListener("click", () => engine.setColor(hex));
    elements.paletteGrid.appendChild(btn);
    swatchButtons.set(hex.toLowerCase(), btn);
  }
}

function buildBrushPresets() {
  for (const size of BRUSH_PRESETS) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "preset-btn";
    btn.textContent = `${size}px`;
    btn.setAttribute("aria-label", `Set brush size to ${size} pixels`);
    btn.setAttribute("aria-pressed", "false");
    btn.addEventListener("click", () => engine.setSize(size));
    elements.presetRow.appendChild(btn);
    presetButtons.set(size, btn);
  }
}

function updateExportFilenamePreview() {
  const filename = normalizeFilename(elements.exportFilename.value, elements.exportFormat.value);
  elements.exportFilenamePreview.textContent = `Downloads as: ${filename}`;
}

function openSaveDialog() {
  engine.cancelInteraction();
  const dims = engine.renderExportPreview(elements.exportPreviewCanvas);
  elements.exportDimensions.textContent = `${dims.width} × ${dims.height} px`;
  updateExportFilenamePreview();
  elements.saveDialog.showModal();
  elements.exportFilename.select();
}

function triggerClearFlow() {
  engine.cancelInteraction();
  if (!engine.hasArtwork()) {
    showToast("Canvas is already empty.");
    return;
  }
  elements.clearDialog.showModal();
}

function wireDialogs() {
  document.querySelectorAll("[data-close-dialog]").forEach((btn) => {
    btn.addEventListener("click", () => {
      btn.closest("dialog")?.close();
    });
  });

  document.querySelectorAll("dialog.modal").forEach((dialog) => {
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) {
        dialog.close();
      }
    });
  });

  elements.exportFilename.addEventListener("input", updateExportFilenamePreview);
  elements.exportFormat.addEventListener("change", updateExportFilenamePreview);

  elements.saveForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const format = elements.exportFormat.value;
    const filename = normalizeFilename(elements.exportFilename.value, format);
    try {
      const blob = await engine.exportBlob(format);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      elements.saveDialog.close();
      showToast(`Saved ${filename}`);
    } catch (err) {
      showToast(`Could not save image: ${err.message}`);
    }
  });

  elements.confirmClearBtn.addEventListener("click", () => {
    engine.clear();
    elements.clearDialog.close();
    showToast("Canvas cleared. Press Ctrl+Z to undo.");
  });

  elements.openShortcutsBtn.addEventListener("click", () => {
    elements.shortcutsDialog.showModal();
  });
}

function wireControls() {
  for (const [idx, btn] of toolButtons.entries()) {
    btn.addEventListener("click", () => engine.setTool(btn.dataset.tool));
    btn.addEventListener("keydown", (event) => {
      let nextIdx = null;
      if (event.key === "ArrowRight" || event.key === "ArrowDown") {
        nextIdx = (idx + 1) % toolButtons.length;
      } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
        nextIdx = (idx - 1 + toolButtons.length) % toolButtons.length;
      } else if (event.key === "Home") {
        nextIdx = 0;
      } else if (event.key === "End") {
        nextIdx = toolButtons.length - 1;
      }
      if (nextIdx !== null) {
        event.preventDefault();
        const targetBtn = toolButtons[nextIdx];
        engine.setTool(targetBtn.dataset.tool);
        targetBtn.focus();
      }
    });
  }

  elements.saveBtn.addEventListener("click", openSaveDialog);
  elements.undoBtn.addEventListener("click", () => {
    if (engine.undo()) showToast("Undid last action.");
  });
  elements.redoBtn.addEventListener("click", () => {
    if (engine.redo()) showToast("Redid action.");
  });
  elements.clearBtn.addEventListener("click", triggerClearFlow);

  elements.penColorInput.addEventListener("input", (e) => engine.setColor(e.target.value));
  elements.penColorInput.addEventListener("change", (e) => engine.setColor(e.target.value));

  // Preview background live while dragging picker, but push only one undo step on commit
  const captureBgStart = () => {
    if (bgBeforePick === null) {
      bgBeforePick = engine.bgColor;
      bgPickedViaChange = false;
    }
  };
  elements.bgColorInput.addEventListener("pointerdown", captureBgStart);
  elements.bgColorInput.addEventListener("focus", captureBgStart);
  elements.bgColorInput.addEventListener("input", (e) => {
    captureBgStart();
    engine.previewBgColor(e.target.value);
  });
  elements.bgColorInput.addEventListener("change", (e) => {
    const startColor = bgBeforePick ?? engine.bgColor;
    bgPickedViaChange = true;
    bgBeforePick = null;
    if (engine.commitBgColor(startColor, e.target.value)) {
      showToast(`Canvas background set to ${engine.bgColor}`);
    }
  });
  elements.bgColorInput.addEventListener("blur", () => {
    if (!bgPickedViaChange && bgBeforePick !== null) {
      if (engine.bgColor !== bgBeforePick) {
        engine.commitBgColor(bgBeforePick, engine.bgColor);
      }
      bgBeforePick = null;
    }
  });

  elements.sizeSlider.addEventListener("input", (e) => engine.setSize(e.target.value));
}

function wireShortcuts() {
  window.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (!document.querySelector("dialog[open]") && engine.cancelInteraction()) {
        showToast("Cancelled active shape.");
      }
      return;
    }

    if (document.querySelector("dialog[open]")) return;
    const tag = event.target?.tagName?.toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") return;

    const mod = event.ctrlKey || event.metaKey;
    if (!mod) return;

    const key = event.key.toLowerCase();
    if (key === "z") {
      event.preventDefault();
      if (event.shiftKey) {
        if (engine.redo()) showToast("Redid action.");
      } else if (engine.undo()) {
        showToast("Undid last action.");
      }
    } else if (key === "y") {
      event.preventDefault();
      if (engine.redo()) showToast("Redid action.");
    } else if (key === "s") {
      event.preventDefault();
      openSaveDialog();
    } else if (key === "n") {
      event.preventDefault();
      triggerClearFlow();
    }
  });
}

buildPalette();
buildBrushPresets();
wireDialogs();
wireControls();
wireShortcuts();
syncUI({
  tool: engine.tool,
  color: engine.color,
  bgColor: engine.bgColor,
  size: engine.size,
  canUndo: engine.history.canUndo,
  canRedo: engine.history.canRedo,
  undoCount: engine.history.undoCount,
  redoCount: engine.history.redoCount,
});
