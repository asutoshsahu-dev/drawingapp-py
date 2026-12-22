import {
  DEFAULT_STATE,
  EXPORT_FORMATS,
  INITIAL_LAYER_HEIGHT,
  INITIAL_LAYER_WIDTH,
  MAX_UNDO_STEPS,
  clampBrushSize,
  computeBoxBounds,
  computeExpandedSize,
  computeOpaqueBounds,
  computeTrianglePoints,
  createHistoryManager,
  encodeBmpFromRgba,
  normalizeHexColor,
} from "./drawing-core.js";

export class CanvasEngine {
  constructor(displayCanvas, callbacks = {}) {
    this.displayCanvas = displayCanvas;
    this.displayCtx = displayCanvas.getContext("2d");
    this.callbacks = callbacks;

    this.tool = DEFAULT_STATE.tool;
    this.color = DEFAULT_STATE.color;
    this.bgColor = DEFAULT_STATE.bgColor;
    this.size = DEFAULT_STATE.size;

    // Offscreen transparent RGBA layer (matches DrawingApp.drawing_layer in Python)
    this.layerWidth = INITIAL_LAYER_WIDTH;
    this.layerHeight = INITIAL_LAYER_HEIGHT;
    this.drawingLayer = document.createElement("canvas");
    this.drawingLayer.width = this.layerWidth;
    this.drawingLayer.height = this.layerHeight;
    this.layerCtx = this.drawingLayer.getContext("2d", { willReadFrequently: true });

    this.viewWidth = 800;
    this.viewHeight = 600;
    this.dpr = Math.max(1, window.devicePixelRatio || 1);

    this.activePointerId = null;
    this.startX = null;
    this.startY = null;
    this.lastX = null;
    this.lastY = null;
    this.previewPoint = null;
    this.renderQueued = false;

    this.history = createHistoryManager(MAX_UNDO_STEPS);

    this._bindEvents();
    this._setupResizeObserver();
    this.syncViewportSize();
  }

  _bindEvents() {
    this._onPointerDown = (e) => this._handlePointerDown(e);
    this._onPointerMove = (e) => this._handlePointerMove(e);
    this._onPointerUp = (e) => this._handlePointerUp(e);
    this._onPointerCancel = (e) => this._handlePointerCancel(e);
    this._onPointerLeave = () => this.callbacks.onPointerCoords?.(null);

    this.displayCanvas.addEventListener("pointerdown", this._onPointerDown);
    this.displayCanvas.addEventListener("pointermove", this._onPointerMove);
    this.displayCanvas.addEventListener("pointerup", this._onPointerUp);
    this.displayCanvas.addEventListener("pointercancel", this._onPointerCancel);
    this.displayCanvas.addEventListener("pointerleave", this._onPointerLeave);
  }

  _setupResizeObserver() {
    if (typeof ResizeObserver !== "undefined") {
      this._resizeObserver = new ResizeObserver(() => this.syncViewportSize());
      this._resizeObserver.observe(this.displayCanvas.parentElement || this.displayCanvas);
    }
    this._onWindowResize = () => this.syncViewportSize();
    window.addEventListener("resize", this._onWindowResize);
  }

  destroy() {
    this.displayCanvas.removeEventListener("pointerdown", this._onPointerDown);
    this.displayCanvas.removeEventListener("pointermove", this._onPointerMove);
    this.displayCanvas.removeEventListener("pointerup", this._onPointerUp);
    this.displayCanvas.removeEventListener("pointercancel", this._onPointerCancel);
    this.displayCanvas.removeEventListener("pointerleave", this._onPointerLeave);
    window.removeEventListener("resize", this._onWindowResize);
    this._resizeObserver?.disconnect();
  }

  syncViewportSize() {
    const parent = this.displayCanvas.parentElement;
    if (!parent) return;

    const rect = parent.getBoundingClientRect();
    const cssW = Math.max(10, Math.floor(rect.width));
    const cssH = Math.max(10, Math.floor(rect.height));
    const nextDpr = Math.max(1, window.devicePixelRatio || 1);

    if (
      cssW === this.viewWidth &&
      cssH === this.viewHeight &&
      nextDpr === this.dpr &&
      this.displayCanvas.width === Math.round(cssW * nextDpr)
    ) {
      return;
    }

    this.viewWidth = cssW;
    this.viewHeight = cssH;
    this.dpr = nextDpr;

    this.displayCanvas.width = Math.round(cssW * nextDpr);
    this.displayCanvas.height = Math.round(cssH * nextDpr);
    this._ensureLayerSize(cssW, cssH);
    this.render();
  }

  _ensureLayerSize(minW, minH) {
    const next = computeExpandedSize(this.layerWidth, this.layerHeight, minW, minH);
    if (!next.expanded) return;

    const expanded = document.createElement("canvas");
    expanded.width = next.width;
    expanded.height = next.height;
    const expandedCtx = expanded.getContext("2d", { willReadFrequently: true });
    expandedCtx.drawImage(this.drawingLayer, 0, 0);

    this.drawingLayer = expanded;
    this.layerCtx = expandedCtx;
    this.layerWidth = next.width;
    this.layerHeight = next.height;
  }

  _getCanvasPoint(event) {
    const rect = this.displayCanvas.getBoundingClientRect();
    return {
      x: Math.round(event.clientX - rect.left),
      y: Math.round(event.clientY - rect.top),
    };
  }

  _isFreehandTool() {
    return this.tool === "Pencil" || this.tool === "Eraser";
  }

  _captureSnapshot() {
    const fullData = this.layerCtx.getImageData(0, 0, this.layerWidth, this.layerHeight);
    const bounds = computeOpaqueBounds(fullData.data, this.layerWidth, this.layerHeight);
    if (!bounds) {
      return { layer: null, bgColor: this.bgColor };
    }

    const crop = this.layerCtx.getImageData(bounds.x, bounds.y, bounds.width, bounds.height);
    return {
      layer: {
        x: bounds.x,
        y: bounds.y,
        imageData: crop,
      },
      bgColor: this.bgColor,
    };
  }

  _restoreSnapshot(snapshot) {
    this.layerCtx.save();
    this.layerCtx.globalCompositeOperation = "source-over";
    this.layerCtx.clearRect(0, 0, this.layerWidth, this.layerHeight);
    if (snapshot.layer) {
      this._ensureLayerSize(
        snapshot.layer.x + snapshot.layer.imageData.width,
        snapshot.layer.y + snapshot.layer.imageData.height,
      );
      this.layerCtx.putImageData(snapshot.layer.imageData, snapshot.layer.x, snapshot.layer.y);
    }
    this.layerCtx.restore();

    this.bgColor = snapshot.bgColor;
    this.requestRender();
    this._emitStateChange();
  }

  _pushUndo() {
    this.history.push(this._captureSnapshot());
  }

  _emitStateChange() {
    this.callbacks.onStateChange?.({
      tool: this.tool,
      color: this.color,
      bgColor: this.bgColor,
      size: this.size,
      canUndo: this.history.canUndo,
      canRedo: this.history.canRedo,
      undoCount: this.history.undoCount,
      redoCount: this.history.redoCount,
    });
  }

  setTool(tool) {
    this.cancelInteraction();
    this.tool = tool;
    this._emitStateChange();
  }

  setColor(hexColor) {
    this.color = normalizeHexColor(hexColor, this.color);
    this._emitStateChange();
  }

  setSize(value) {
    this.size = clampBrushSize(value);
    this._emitStateChange();
  }

  previewBgColor(hexColor) {
    this.bgColor = normalizeHexColor(hexColor, this.bgColor);
    this.requestRender();
    this._emitStateChange();
  }

  commitBgColor(previousBgColor, nextBgColor) {
    const prev = normalizeHexColor(previousBgColor, this.bgColor);
    const next = normalizeHexColor(nextBgColor, this.bgColor);
    if (prev === next) {
      this.bgColor = next;
      this.requestRender();
      this._emitStateChange();
      return false;
    }

    // Snapshot with the previous background color before committing the new one
    this.bgColor = prev;
    this._pushUndo();
    this.bgColor = next;
    this.requestRender();
    this._emitStateChange();
    return true;
  }

  undo() {
    if (!this.history.canUndo) return false;
    this.cancelInteraction();
    const target = this.history.undo(this._captureSnapshot());
    if (!target) return false;
    this._restoreSnapshot(target);
    return true;
  }

  redo() {
    if (!this.history.canRedo) return false;
    this.cancelInteraction();
    const target = this.history.redo(this._captureSnapshot());
    if (!target) return false;
    this._restoreSnapshot(target);
    return true;
  }

  hasArtwork() {
    const fullData = this.layerCtx.getImageData(0, 0, this.layerWidth, this.layerHeight);
    return computeOpaqueBounds(fullData.data, this.layerWidth, this.layerHeight) !== null;
  }

  clear({ force = false } = {}) {
    const artworkExists = this.hasArtwork();
    if (!artworkExists && !force) {
      return false;
    }

    this.cancelInteraction();
    if (artworkExists) {
      this._pushUndo();
    }
    this.layerCtx.save();
    this.layerCtx.globalCompositeOperation = "source-over";
    this.layerCtx.clearRect(0, 0, this.layerWidth, this.layerHeight);
    this.layerCtx.restore();
    this.requestRender();
    this._emitStateChange();
    return artworkExists;
  }

  cancelInteraction() {
    const hadInteraction = this.activePointerId !== null || this.previewPoint !== null;
    if (this.activePointerId !== null && this.displayCanvas.hasPointerCapture?.(this.activePointerId)) {
      try {
        this.displayCanvas.releasePointerCapture(this.activePointerId);
      } catch {
        // Ignore if capture was already released by the browser
      }
    }
    this.activePointerId = null;
    this.startX = null;
    this.startY = null;
    this.lastX = null;
    this.lastY = null;
    this.previewPoint = null;
    if (hadInteraction) {
      this.requestRender();
    }
    return hadInteraction;
  }

  _configureStroke(ctx, { erase = false } = {}) {
    ctx.globalCompositeOperation = erase ? "destination-out" : "source-over";
    ctx.strokeStyle = erase ? "rgba(0, 0, 0, 1)" : this.color;
    ctx.fillStyle = erase ? "rgba(0, 0, 0, 1)" : this.color;
    ctx.lineWidth = this.size;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
  }

  _drawDab(ctx, x, y, erase = false) {
    ctx.save();
    this._configureStroke(ctx, { erase });
    if (this.size <= 1) {
      ctx.fillRect(Math.floor(x), Math.floor(y), 1, 1);
    } else {
      ctx.beginPath();
      ctx.arc(x, y, this.size / 2, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  _drawFreehandSegment(ctx, x0, y0, x1, y1, erase = false) {
    ctx.save();
    this._configureStroke(ctx, { erase });
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1, y1);
    ctx.stroke();
    ctx.restore();
  }

  _drawShape(ctx, tool, x0, y0, x1, y1) {
    ctx.save();
    this._configureStroke(ctx, { erase: false });
    ctx.beginPath();

    if (tool === "Line") {
      ctx.moveTo(x0, y0);
      ctx.lineTo(x1, y1);
    } else if (tool === "Rectangle") {
      const box = computeBoxBounds(x0, y0, x1, y1);
      ctx.lineJoin = "miter";
      ctx.rect(box.x, box.y, box.width, box.height);
    } else if (tool === "Circle") {
      const box = computeBoxBounds(x0, y0, x1, y1);
      ctx.ellipse(
        box.x + box.width / 2,
        box.y + box.height / 2,
        box.width / 2,
        box.height / 2,
        0,
        0,
        Math.PI * 2,
      );
    } else if (tool === "Triangle") {
      const [p0, p1, p2] = computeTrianglePoints(x0, y0, x1, y1);
      ctx.moveTo(p0.x, p0.y);
      ctx.lineTo(p1.x, p1.y);
      ctx.lineTo(p2.x, p2.y);
      ctx.closePath();
    }

    ctx.stroke();
    ctx.restore();
  }

  _handlePointerDown(event) {
    if (event.pointerType === "mouse" && event.button !== 0) return;
    if (this.activePointerId !== null) return;

    event.preventDefault();
    const point = this._getCanvasPoint(event);
    this.activePointerId = event.pointerId;
    this.displayCanvas.setPointerCapture?.(event.pointerId);

    this.startX = point.x;
    this.startY = point.y;
    this.lastX = point.x;
    this.lastY = point.y;
    this.previewPoint = null;

    if (this._isFreehandTool()) {
      this._pushUndo();
      this._drawDab(this.layerCtx, point.x, point.y, this.tool === "Eraser");
      this.requestRender();
      this._emitStateChange();
    }

    this.callbacks.onPointerCoords?.(point);
  }

  _handlePointerMove(event) {
    const point = this._getCanvasPoint(event);
    this.callbacks.onPointerCoords?.(point);

    if (this.activePointerId !== event.pointerId || this.startX === null) {
      return;
    }

    event.preventDefault();
    if (this._isFreehandTool()) {
      this._drawFreehandSegment(
        this.layerCtx,
        this.lastX,
        this.lastY,
        point.x,
        point.y,
        this.tool === "Eraser",
      );
      this.lastX = point.x;
      this.lastY = point.y;
      this.requestRender();
      return;
    }

    this.previewPoint = point.x === this.startX && point.y === this.startY ? null : point;
    this.requestRender();
  }

  _handlePointerUp(event) {
    if (this.activePointerId !== event.pointerId || this.startX === null) {
      return;
    }

    const point = this._getCanvasPoint(event);
    const startX = this.startX;
    const startY = this.startY;
    const isFreehand = this._isFreehandTool();
    const tool = this.tool;

    this.cancelInteraction();

    if (isFreehand) {
      return;
    }

    if (point.x === startX && point.y === startY) {
      return;
    }

    this._pushUndo();
    this._drawShape(this.layerCtx, tool, startX, startY, point.x, point.y);
    this.requestRender();
    this._emitStateChange();
  }

  _handlePointerCancel(event) {
    if (this.activePointerId === event.pointerId) {
      this.cancelInteraction();
    }
  }

  requestRender() {
    if (this.renderQueued) return;
    this.renderQueued = true;
    requestAnimationFrame(() => {
      this.renderQueued = false;
      this.render();
    });
  }

  render() {
    const ctx = this.displayCtx;
    ctx.save();
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);

    // Fill active canvas background (non-destructive)
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = this.bgColor;
    ctx.fillRect(0, 0, this.viewWidth, this.viewHeight);

    // Composite transparent drawing layer over background
    ctx.drawImage(this.drawingLayer, 0, 0);

    // Render live shape preview overlay while dragging
    if (this.previewPoint && this.startX !== null && this.startY !== null) {
      this._drawShape(
        ctx,
        this.tool,
        this.startX,
        this.startY,
        this.previewPoint.x,
        this.previewPoint.y,
      );
    }

    ctx.restore();
  }

  getExportSize() {
    return {
      width: Math.max(10, Math.min(this.viewWidth, this.layerWidth)),
      height: Math.max(10, Math.min(this.viewHeight, this.layerHeight)),
    };
  }

  _renderCompositeCanvas() {
    const { width, height } = this.getExportSize();
    const out = document.createElement("canvas");
    out.width = width;
    out.height = height;
    const ctx = out.getContext("2d");
    ctx.fillStyle = this.bgColor;
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(this.drawingLayer, 0, 0);
    return out;
  }

  renderExportPreview(targetCanvas) {
    const composite = this._renderCompositeCanvas();
    const maxW = 360;
    const maxH = 180;
    const scale = Math.min(maxW / composite.width, maxH / composite.height, 1);
    const w = Math.max(1, Math.round(composite.width * scale));
    const h = Math.max(1, Math.round(composite.height * scale));
    targetCanvas.width = w;
    targetCanvas.height = h;
    const ctx = targetCanvas.getContext("2d");
    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(composite, 0, 0, w, h);
    return { width: composite.width, height: composite.height };
  }

  exportBlob(format = "png") {
    const safeFormat = Object.hasOwn(EXPORT_FORMATS, format) ? format : "png";
    const meta = EXPORT_FORMATS[safeFormat];
    const composite = this._renderCompositeCanvas();

    if (safeFormat === "bmp") {
      const ctx = composite.getContext("2d");
      const imageData = ctx.getImageData(0, 0, composite.width, composite.height);
      const bmpBytes = encodeBmpFromRgba(imageData.data, composite.width, composite.height);
      return Promise.resolve(new Blob([bmpBytes], { type: meta.mimeType }));
    }

    return new Promise((resolve, reject) => {
      const quality = safeFormat === "jpg" ? 0.95 : undefined;
      composite.toBlob(
        (blob) => {
          if (blob) {
            resolve(blob);
          } else {
            reject(new Error(`Failed to encode ${safeFormat.toUpperCase()} image.`));
          }
        },
        meta.mimeType,
        quality,
      );
    });
  }
}
