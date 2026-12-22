export const MAX_UNDO_STEPS = 30;
export const INITIAL_LAYER_WIDTH = 1600;
export const INITIAL_LAYER_HEIGHT = 1200;
export const LAYER_EXPAND_PADDING = 400;

export const PALETTE_COLORS = Object.freeze([
  "#000000", "#555555", "#e53935", "#fb8c00",
  "#fdd835", "#43a047", "#00acc1", "#1e88e5",
  "#8e24aa", "#d81b60", "#795548", "#ffffff",
]);

export const BRUSH_PRESETS = Object.freeze([2, 5, 10, 20]);

export const TOOLS = Object.freeze([
  "Pencil",
  "Eraser",
  "Line",
  "Rectangle",
  "Circle",
  "Triangle",
]);

export const EXPORT_FORMATS = Object.freeze({
  png: { extension: ".png", mimeType: "image/png", label: "PNG Image (*.png)" },
  jpg: { extension: ".jpg", mimeType: "image/jpeg", label: "JPEG Image (*.jpg)" },
  bmp: { extension: ".bmp", mimeType: "image/bmp", label: "BMP Image (*.bmp)" },
});

export const DEFAULT_STATE = Object.freeze({
  tool: "Pencil",
  color: "#000000",
  bgColor: "#ffffff",
  size: 3,
});

export function normalizeHexColor(value, fallback = "#000000") {
  if (typeof value !== "string") {
    return fallback;
  }
  const trimmed = value.trim().toLowerCase();
  if (/^#[0-9a-f]{6}$/.test(trimmed)) {
    return trimmed;
  }
  if (/^#[0-9a-f]{3}$/.test(trimmed)) {
    const r = trimmed[1];
    const g = trimmed[2];
    const b = trimmed[3];
    return `#${r}${r}${g}${g}${b}${b}`;
  }
  return fallback;
}

export function clampBrushSize(value) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return DEFAULT_STATE.size;
  }
  return Math.max(1, Math.min(40, Math.round(numeric)));
}

export function normalizeFilename(rawName, format = "png") {
  const safeFormat = Object.hasOwn(EXPORT_FORMATS, format) ? format : "png";
  const targetExt = EXPORT_FORMATS[safeFormat].extension;

  const cleaned = (typeof rawName === "string" ? rawName : "")
    .trim()
    .replace(/[<>:"/\\|?*\u0000-\u001f]/g, "-")
    .replace(/\.+$/g, "");

  const baseInput = cleaned || "drawing";
  const lower = baseInput.toLowerCase();
  const knownExts = [".png", ".jpg", ".jpeg", ".bmp"];
  const matchedExt = knownExts.find((ext) => lower.endsWith(ext));

  if (matchedExt) {
    const stem = baseInput.slice(0, -matchedExt.length).trim() || "drawing";
    return `${stem}${targetExt}`;
  }

  return `${baseInput}${targetExt}`;
}

export function computeBoxBounds(x0, y0, x1, y1) {
  const left = Math.min(x0, x1);
  const top = Math.min(y0, y1);
  return {
    x: left,
    y: top,
    width: Math.abs(x1 - x0),
    height: Math.abs(y1 - y0),
  };
}

export function computeTrianglePoints(x0, y0, x1, y1) {
  return [
    { x: x0, y: y1 },
    { x: (x0 + x1) / 2, y: y0 },
    { x: x1, y: y1 },
  ];
}

export function computeExpandedSize(currentW, currentH, minW, minH, padding = LAYER_EXPAND_PADDING) {
  if (minW <= currentW && minH <= currentH) {
    return { width: currentW, height: currentH, expanded: false };
  }
  return {
    width: Math.max(currentW, Math.ceil(minW) + padding),
    height: Math.max(currentH, Math.ceil(minH) + padding),
    expanded: true,
  };
}

export function computeOpaqueBounds(data, width, height) {
  if (!data || width <= 0 || height <= 0 || data.length < width * height * 4) {
    return null;
  }

  let minX = width;
  let minY = height;
  let maxX = -1;
  let maxY = -1;

  for (let y = 0; y < height; y += 1) {
    const rowOffset = y * width * 4;
    for (let x = 0; x < width; x += 1) {
      if (data[rowOffset + x * 4 + 3] !== 0) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
  }

  if (maxX === -1) {
    return null;
  }

  return {
    x: minX,
    y: minY,
    width: maxX - minX + 1,
    height: maxY - minY + 1,
  };
}

export function encodeBmpFromRgba(rgba, width, height) {
  if (!Number.isInteger(width) || !Number.isInteger(height) || width <= 0 || height <= 0) {
    throw new RangeError("BMP dimensions must be positive integers.");
  }
  const expectedLength = width * height * 4;
  if (!rgba || rgba.length < expectedLength) {
    throw new RangeError("RGBA pixel buffer is smaller than expected for the given dimensions.");
  }

  const rowStride = Math.ceil((width * 3) / 4) * 4;
  const pixelArraySize = rowStride * height;
  const headerSize = 54;
  const fileSize = headerSize + pixelArraySize;
  const buffer = new ArrayBuffer(fileSize);
  const view = new DataView(buffer);
  const bytes = new Uint8Array(buffer);

  // BITMAPFILEHEADER (14 bytes)
  bytes[0] = 0x42; // 'B'
  bytes[1] = 0x4d; // 'M'
  view.setUint32(2, fileSize, true);
  view.setUint16(6, 0, true);
  view.setUint16(8, 0, true);
  view.setUint32(10, headerSize, true);

  // BITMAPINFOHEADER (40 bytes)
  view.setUint32(14, 40, true);
  view.setInt32(18, width, true);
  view.setInt32(22, height, true); // positive height = bottom-up scanlines
  view.setUint16(26, 1, true); // planes
  view.setUint16(28, 24, true); // 24-bit RGB (BGR order)
  view.setUint32(30, 0, true); // BI_RGB (uncompressed)
  view.setUint32(34, pixelArraySize, true);
  view.setInt32(38, 2835, true); // ~72 DPI horizontal
  view.setInt32(42, 2835, true); // ~72 DPI vertical
  view.setUint32(46, 0, true);
  view.setUint32(50, 0, true);

  // Write pixel data bottom-to-top in BGR order with 4-byte row padding
  for (let y = 0; y < height; y += 1) {
    const srcRow = (height - 1 - y) * width * 4;
    const dstRow = headerSize + y * rowStride;
    for (let x = 0; x < width; x += 1) {
      const srcIdx = srcRow + x * 4;
      const dstIdx = dstRow + x * 3;
      bytes[dstIdx] = rgba[srcIdx + 2]; // B
      bytes[dstIdx + 1] = rgba[srcIdx + 1]; // G
      bytes[dstIdx + 2] = rgba[srcIdx]; // R
    }
  }

  return bytes;
}

export function createHistoryManager(maxSteps = MAX_UNDO_STEPS) {
  const undoStack = [];
  const redoStack = [];

  return {
    push(snapshot) {
      undoStack.push(snapshot);
      if (undoStack.length > maxSteps) {
        undoStack.shift();
      }
      redoStack.length = 0;
    },
    undo(currentSnapshot) {
      if (undoStack.length === 0) {
        return null;
      }
      redoStack.push(currentSnapshot);
      return undoStack.pop();
    },
    redo(currentSnapshot) {
      if (redoStack.length === 0) {
        return null;
      }
      undoStack.push(currentSnapshot);
      return redoStack.pop();
    },
    clear() {
      undoStack.length = 0;
      redoStack.length = 0;
    },
    get canUndo() {
      return undoStack.length > 0;
    },
    get canRedo() {
      return redoStack.length > 0;
    },
    get undoCount() {
      return undoStack.length;
    },
    get redoCount() {
      return redoStack.length;
    },
  };
}
