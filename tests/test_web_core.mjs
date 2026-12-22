import assert from "node:assert/strict";
import test from "node:test";

import {
  BRUSH_PRESETS,
  MAX_UNDO_STEPS,
  PALETTE_COLORS,
  clampBrushSize,
  computeBoxBounds,
  computeExpandedSize,
  computeOpaqueBounds,
  computeTrianglePoints,
  createHistoryManager,
  encodeBmpFromRgba,
  normalizeFilename,
  normalizeHexColor,
} from "../web/drawing-core.js";

test("palette and brush presets match Python desktop app", () => {
  assert.equal(PALETTE_COLORS.length, 12);
  assert.deepEqual(BRUSH_PRESETS, [2, 5, 10, 20]);
  assert.equal(MAX_UNDO_STEPS, 30);
});

test("normalizeHexColor handles 3-digit, 6-digit, uppercase, and invalid values", () => {
  assert.equal(normalizeHexColor("#E53935"), "#e53935");
  assert.equal(normalizeHexColor("#0f0"), "#00ff00");
  assert.equal(normalizeHexColor("not-a-color", "#123456"), "#123456");
  assert.equal(normalizeHexColor(null, "#abcdef"), "#abcdef");
});

test("clampBrushSize rounds and clamps between 1 and 40", () => {
  assert.equal(clampBrushSize("15.7"), 16);
  assert.equal(clampBrushSize(99), 40);
  assert.equal(clampBrushSize(0), 1);
  assert.equal(clampBrushSize(-5), 1);
  assert.equal(clampBrushSize("invalid"), 3);
});

test("normalizeFilename sanitizes input and enforces target extension", () => {
  assert.equal(normalizeFilename("my sketch", "png"), "my sketch.png");
  assert.equal(normalizeFilename("artwork.png", "jpg"), "artwork.jpg");
  assert.equal(normalizeFilename("bad/name:file*", "bmp"), "bad-name-file-.bmp");
  assert.equal(normalizeFilename("   ", "png"), "drawing.png");
  assert.equal(normalizeFilename("photo.xyz", "png"), "photo.xyz.png");
  assert.equal(normalizeFilename(".png", "bmp"), "drawing.bmp");
});

test("computeBoxBounds and computeTrianglePoints match DrawingApp geometry", () => {
  assert.deepEqual(computeBoxBounds(100, 90, 40, 20), {
    x: 40,
    y: 20,
    width: 60,
    height: 70,
  });
  assert.deepEqual(computeTrianglePoints(10, 20, 50, 80), [
    { x: 10, y: 80 },
    { x: 30, y: 20 },
    { x: 50, y: 80 },
  ]);
});

test("computeExpandedSize expands by +400 only when needed", () => {
  assert.deepEqual(computeExpandedSize(1600, 1200, 1200, 900), {
    width: 1600,
    height: 1200,
    expanded: false,
  });
  assert.deepEqual(computeExpandedSize(1600, 1200, 1800, 1300), {
    width: 2200,
    height: 1700,
    expanded: true,
  });
});

test("computeOpaqueBounds finds tight alpha bounds or null for blank canvas", () => {
  const blank = new Uint8Array(4 * 4 * 4);
  assert.equal(computeOpaqueBounds(blank, 4, 4), null);

  const img = new Uint8Array(5 * 4 * 4);
  // Set pixels at (1, 1) and (3, 2)
  img[(1 * 5 + 1) * 4 + 3] = 255;
  img[(2 * 5 + 3) * 4 + 3] = 128;
  assert.deepEqual(computeOpaqueBounds(img, 5, 4), {
    x: 1,
    y: 1,
    width: 3,
    height: 2,
  });
});

test("encodeBmpFromRgba produces valid 24-bit BMP with 4-byte row padding and bottom-up BGR", () => {
  // 3x2 image -> 3*3 = 9 bytes/row, padded to 12 bytes/row -> 24 pixel bytes + 54 header = 78 bytes
  const rgba = new Uint8Array([
    // Top row (y=0): red, green, blue
    255, 0, 0, 255,   0, 255, 0, 255,   0, 0, 255, 255,
    // Bottom row (y=1): yellow, white, black
    255, 255, 0, 255, 255, 255, 255, 255, 0, 0, 0, 255,
  ]);
  const bmp = encodeBmpFromRgba(rgba, 3, 2);
  const view = new DataView(bmp.buffer);

  assert.equal(bmp.length, 78);
  assert.equal(String.fromCharCode(bmp[0], bmp[1]), "BM");
  assert.equal(view.getUint32(2, true), 78);
  assert.equal(view.getUint32(10, true), 54);
  assert.equal(view.getUint32(14, true), 40);
  assert.equal(view.getInt32(18, true), 3);
  assert.equal(view.getInt32(22, true), 2);
  assert.equal(view.getUint16(26, true), 1);
  assert.equal(view.getUint16(28, true), 24);
  assert.equal(view.getUint32(34, true), 24);

  // First stored scanline is bottom row (y=1): yellow (BGR 0,255,255), white, black, 3 pad bytes
  assert.deepEqual([...bmp.slice(54, 66)], [
    0, 255, 255,
    255, 255, 255,
    0, 0, 0,
    0, 0, 0,
  ]);

  // Second stored scanline is top row (y=0): red (BGR 0,0,255), green (0,255,0), blue (255,0,0), 3 pad bytes
  assert.deepEqual([...bmp.slice(66, 78)], [
    0, 0, 255,
    0, 255, 0,
    255, 0, 0,
    0, 0, 0,
  ]);

  assert.throws(() => encodeBmpFromRgba(rgba, 0, 2), RangeError);
  assert.throws(() => encodeBmpFromRgba(new Uint8Array(4), 2, 2), RangeError);
});

test("createHistoryManager caps at maxSteps, clears redo on push, and supports undo/redo", () => {
  const h = createHistoryManager(3);
  assert.equal(h.canUndo, false);
  assert.equal(h.canRedo, false);

  h.push("s0");
  h.push("s1");
  h.push("s2");
  h.push("s3"); // drops s0
  assert.equal(h.undoCount, 3);

  assert.equal(h.undo("current"), "s3");
  assert.equal(h.undo("s3"), "s2");
  assert.equal(h.redoCount, 2);
  assert.equal(h.redo("s2"), "s3");
  assert.equal(h.redoCount, 1);

  h.push("s3-new"); // clears redo
  assert.equal(h.canRedo, false);
  assert.equal(h.undoCount, 3);
  assert.equal(h.undo("after"), "s3-new");
  assert.equal(h.undo("s3-new"), "s2");
  assert.equal(h.undo("s2"), "s1");
  assert.equal(h.undo("s1"), null);
});
