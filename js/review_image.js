/** Review Image node: preview, pass/pause/stop, continue, and file load. */

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { hideWidget, stopNodeDrag } from "./picker_ui.js";

const NODE_CLASS = "ArtsyStages_ReviewImage";
const STYLE_ID = "artsy-stages-review-image-css";
const REVIEW_MODES = ["pass", "pause", "stop"];
const attachedNodes = new Map();

function clearLoadedImage(node, { clearHeld = true } = {}) {
  const widget = widgetByName(node, "loaded_image");
  const ui = node._artsyReview;
  if (widget) {
    widget.value = "(from input)";
    widget.callback?.("(from input)");
  }
  if (clearHeld) {
    api.fetchApi("/artsy_stages/review/clear", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ node_id: String(node.id) }),
    }).catch(() => {});
  }
  if (ui) {
    ui.hasPreview = false;
    setPreview(ui, node, "");
    setComparePreview(ui, node, "");
    setStatus(ui, "Using the connected image input.", false, false);
  }
  node.setDirtyCanvas?.(true, true);
}

function loadStyles() {
  if (document.getElementById(STYLE_ID)) {
    return;
  }
  const link = document.createElement("link");
  link.id = STYLE_ID;
  link.rel = "stylesheet";
  link.href = new URL("./review_image.css", import.meta.url).href;
  document.head.appendChild(link);
}

function nodeClassName(node) {
  return node?.comfyClass || node?.type || node?.constructor?.comfyClass || "";
}

function isReviewNode(node) {
  return nodeClassName(node) === NODE_CLASS || nodeClassName(node) === "ReviewImage";
}

function widgetByName(node, name) {
  return node.widgets?.find((widget) => widget.name === name);
}

function normalizeMode(value) {
  if (value === true || value === "true" || value === 1 || value === "1") {
    return "pause";
  }
  if (value === false || value === "false" || value === 0 || value === "0") {
    return "pass";
  }
  const text = String(value ?? "").trim().toLowerCase();
  if (REVIEW_MODES.includes(text)) {
    return text;
  }
  return "stop";
}

function modeWidget(node) {
  return widgetByName(node, "mode") || widgetByName(node, "pause");
}

function currentMode(node) {
  return normalizeMode(modeWidget(node)?.value);
}

function migrateModeWidget(node, info) {
  const widget = modeWidget(node);
  if (!widget) {
    return;
  }
  const named = info?.widgets_values_named || node.widgets_values_named;
  if (named && named.mode == null && Object.prototype.hasOwnProperty.call(named, "pause")) {
    widget.value = normalizeMode(named.pause);
    return;
  }
  widget.value = normalizeMode(widget.value);
}

function syncModeButtons(node) {
  const ui = node._artsyReview;
  if (!ui?.modeButtons) {
    return;
  }
  const mode = currentMode(node);
  for (const button of ui.modeButtons) {
    const active = button.dataset.mode === mode;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", String(active));
  }
}

function setNodeMode(node, mode) {
  const widget = modeWidget(node);
  const next = normalizeMode(mode);
  if (widget) {
    widget.value = next;
    widget.callback?.(next);
  }
  syncModeButtons(node);
  node.setDirtyCanvas?.(true, true);
}

function migrateAllReviewModes() {
  for (const node of app.graph?._nodes || []) {
    if (isReviewNode(node)) {
      migrateModeWidget(node);
      syncModeButtons(node);
    }
  }
}

function loadedImageName(node) {
  const value = widgetByName(node, "loaded_image")?.value || "";
  if (!value || value === "(from input)") {
    return "";
  }
  return value;
}

function nativePreviewWidget(node) {
  return node.widgets?.find((widget) => widget.name === "$$canvas-image-preview") || null;
}

function suppressNativePreview(node) {
  if (!node) {
    return;
  }
  node.hideOutputImages = true;
  const widgets = node.widgets || [];
  let removedPreview = false;
  for (let index = widgets.length - 1; index >= 0; index -= 1) {
    if (widgets[index]?.name === "$$canvas-image-preview") {
      widgets[index].onRemove?.();
      widgets.splice(index, 1);
      removedPreview = true;
    }
  }
  const hadImages = Boolean(node.imgs?.length);
  if (hadImages) {
    node.imgs = [];
  }
  if (!removedPreview && !hadImages) {
    return;
  }
  const width = Math.max(node.size?.[0] || 0, 360);
  const height = Math.max(node.size?.[1] || 0, 490);
  node.setSize([width, height]);
  node.setDirtyCanvas?.(true, true);
}

function keepNativePreviewHidden(node) {
  node.hideOutputImages = true;
  if (node._artsyHideNativePreview) {
    suppressNativePreview(node);
    return;
  }
  node._artsyHideNativePreview = true;
  const originalDraw = node.onDrawBackground;
  node.onDrawBackground = function artsyHideNativePreviewDraw(...args) {
    originalDraw?.apply(this, args);
    if (nativePreviewWidget(this) || this.imgs?.length) {
      suppressNativePreview(this);
    }
  };
  suppressNativePreview(node);
}

function suppressNativePreviewSoon(node) {
  keepNativePreviewHidden(node);
  queueMicrotask(() => suppressNativePreview(node));
  requestAnimationFrame(() => suppressNativePreview(node));
  for (const delay of [50, 200, 500, 1000]) {
    setTimeout(() => suppressNativePreview(node), delay);
  }
}

function viewUrl(image) {
  if (!image?.filename) {
    return "";
  }
  const params = new URLSearchParams({
    filename: image.filename,
    type: image.type || "temp",
    subfolder: image.subfolder || "",
    t: String(Date.now()),
  });
  return api.apiURL(`/view?${params.toString()}`);
}

function inputViewUrl(filename) {
  if (!filename) {
    return "";
  }
  const params = new URLSearchParams({
    filename,
    type: "input",
    t: String(Date.now()),
  });
  return api.apiURL(`/view?${params.toString()}`);
}

async function apiJson(path, options) {
  const response = await api.fetchApi(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}

function graphLink(linkId) {
  if (linkId == null || !app.graph) {
    return null;
  }
  const links = app.graph.links;
  if (!links) {
    return null;
  }
  return links[linkId] || links.get?.(linkId) || null;
}

function setResolution(ui, width, height) {
  if (!ui?.resolution) {
    return;
  }
  if (!width || !height) {
    ui.resolution.textContent = "";
    ui.resolution.hidden = true;
    return;
  }
  ui.resolution.hidden = false;
  ui.resolution.textContent = `${width} × ${height}`;
}

function updatePreviewActions(ui) {
  const hasImage = Boolean(ui.previewUrl);
  if (ui.openButton) {
    ui.openButton.hidden = !hasImage;
  }
  if (ui.clearButton) {
    ui.clearButton.hidden = !hasImage;
  }
}

function compareEnabled(node) {
  return Boolean(widgetByName(node, "compare")?.value);
}

function setCompareEnabled(node, enabled) {
  const widget = widgetByName(node, "compare");
  if (widget) {
    widget.value = Boolean(enabled);
    widget.callback?.(widget.value);
  }
  syncCompareButton(node);
  node.setDirtyCanvas?.(true, true);
}

function syncCompareButton(node) {
  const ui = node._artsyReview;
  if (!ui?.compareButton) {
    return;
  }
  const active = compareEnabled(node);
  ui.compareButton.classList.toggle("is-active", active);
  ui.compareButton.setAttribute("aria-pressed", String(active));
  ui.compareButton.disabled = !ui.compareUrl;
  renderPreview(ui, node);
}

function setSplitRatio(ui, ratio) {
  const clamped = Math.min(1, Math.max(0, ratio));
  ui.splitRatio = clamped;
  const percent = `${clamped * 100}%`;
  if (ui.compareRoot) {
    ui.compareRoot.style.setProperty("--split", percent);
  }
  if (ui.compareHandle) {
    ui.compareHandle.style.left = percent;
  }
}

function updateSplitFromPointer(ui, frame, event) {
  const rect = frame.getBoundingClientRect();
  if (!rect.width) {
    return;
  }
  setSplitRatio(ui, (event.clientX - rect.left) / rect.width);
}

function bindCompareDrag(ui) {
  if (ui.compareDragBound) {
    return;
  }
  ui.compareDragBound = true;
  const frame = ui.previewFrame;
  stopNodeDrag(frame);
  const swallow = (event) => {
    event.preventDefault();
    event.stopPropagation();
  };
  const onPointerMove = (event) => {
    if (!ui.compareActive) {
      return;
    }
    swallow(event);
    updateSplitFromPointer(ui, frame, event);
  };
  const endPointerDrag = (event) => {
    if (ui.comparePointerId == null || event.pointerId !== ui.comparePointerId) {
      return;
    }
    swallow(event);
    if (frame.hasPointerCapture?.(event.pointerId)) {
      frame.releasePointerCapture(event.pointerId);
    }
    ui.comparePointerId = null;
  };
  const onPointerDown = (event) => {
    if (!ui.compareActive || event.button > 0) {
      return;
    }
    swallow(event);
    ui.comparePointerId = event.pointerId;
    frame.setPointerCapture?.(event.pointerId);
    updateSplitFromPointer(ui, frame, event);
  };
  frame.addEventListener("pointerdown", onPointerDown, true);
  frame.addEventListener("pointermove", onPointerMove, true);
  frame.addEventListener("pointerup", endPointerDrag, true);
  frame.addEventListener("pointercancel", endPointerDrag, true);
}

function renderPreview(ui, node) {
  const frame = ui.previewFrame;
  const useCompare = compareEnabled(node) && ui.previewUrl && ui.compareUrl;
  ui.compareActive = Boolean(useCompare);
  frame.classList.toggle("is-compare", ui.compareActive);
  frame.classList.toggle("is-compare-ready", Boolean(ui.compareUrl));
  if (ui.compareButton) {
    ui.compareButton.disabled = !ui.compareUrl;
  }
  if (!ui.previewUrl && !ui.compareUrl) {
    frame.innerHTML = `<div class="artsy-review-empty">Queue the workflow or load an image file.</div>`;
    setResolution(ui, 0, 0);
    return;
  }
  if (!useCompare) {
    frame.innerHTML = "";
    const image = document.createElement("img");
    image.className = "artsy-review-single";
    image.alt = "Review preview";
    const updateResolution = () => {
      setResolution(ui, image.naturalWidth, image.naturalHeight);
    };
    image.addEventListener("load", updateResolution);
    image.addEventListener("error", () => setResolution(ui, 0, 0));
    image.src = ui.previewUrl || ui.compareUrl;
    frame.appendChild(image);
    if (image.complete) {
      updateResolution();
    }
    return;
  }
  frame.innerHTML = `
    <div class="artsy-review-compare" aria-label="Compare previous and current image">
      <img class="artsy-review-compare-new" alt="Current image" src="" />
      <img class="artsy-review-compare-old" alt="Previous image" src="" />
      <div class="artsy-review-compare-handle" role="separator" aria-orientation="vertical" title="Drag to compare"></div>
      <div class="artsy-review-compare-label artsy-review-compare-label-old">Previous</div>
      <div class="artsy-review-compare-label artsy-review-compare-label-new">Current</div>
    </div>
  `;
  ui.compareRoot = frame.querySelector(".artsy-review-compare");
  ui.compareHandle = frame.querySelector(".artsy-review-compare-handle");
  const newImage = frame.querySelector(".artsy-review-compare-new");
  const oldImage = frame.querySelector(".artsy-review-compare-old");
  const updateResolution = () => {
    const width = newImage.naturalWidth || oldImage.naturalWidth;
    const height = newImage.naturalHeight || oldImage.naturalHeight;
    setResolution(ui, width, height);
  };
  newImage.addEventListener("load", updateResolution);
  oldImage.addEventListener("load", updateResolution);
  newImage.addEventListener("error", () => setResolution(ui, 0, 0));
  oldImage.addEventListener("error", () => setResolution(ui, 0, 0));
  newImage.src = ui.previewUrl;
  oldImage.src = ui.compareUrl;
  setSplitRatio(ui, ui.splitRatio ?? 0.5);
  bindCompareDrag(ui);
  if (newImage.complete && oldImage.complete) {
    updateResolution();
  }
}

function setPreview(ui, node, url) {
  ui.previewUrl = url || "";
  updatePreviewActions(ui);
  renderPreview(ui, node);
}

function setComparePreview(ui, node, url) {
  ui.compareUrl = url || "";
  syncCompareButton(node);
}

function setBusy(ui, busy) {
  ui.busy = Boolean(busy);
  ui.continueButton.disabled = ui.busy;
  ui.stopButton.disabled = ui.busy;
}

function setStatus(ui, text, waiting, stopped = false) {
  ui.status.textContent = text;
  ui.status.classList.toggle("is-waiting", Boolean(waiting));
  ui.root.querySelector(".artsy-review")?.classList.toggle("is-waiting", Boolean(waiting));
  ui.continueButton.classList.toggle("is-waiting", Boolean(waiting));
  ui.continueButton.textContent = waiting ? "Continue" : "Continue from here";
  ui.waiting = Boolean(waiting);
  ui.stopped = Boolean(stopped) && !waiting;
}

function applyReviewState(node, payload) {
  const ui = node._artsyReview;
  if (!ui) {
    return;
  }
  const images = payload?.images || [];
  const compareImages = payload?.compare_images || [];
  if (images[0]) {
    setPreview(ui, node, viewUrl(images[0]));
  }
  if (compareImages[0]) {
    setComparePreview(ui, node, viewUrl(compareImages[0]));
  } else if (payload && Object.prototype.hasOwnProperty.call(payload, "compare_images")) {
    setComparePreview(ui, node, "");
  }
  if (payload?.waiting) {
    setStatus(ui, "Paused. Continue this job, or Stop to end it.", true, false);
    return;
  }
  if (payload?.stopped && images[0]) {
    setStatus(ui, "Stopped after this preview. Continue from here to run later stages.", false, true);
    return;
  }
  if (images[0]) {
    setStatus(ui, "Preview ready.", false, false);
    return;
  }
  setStatus(ui, "Load a file or run the previous stage.", false, false);
}

async function refreshStatus(node) {
  try {
    const status = await apiJson(`/artsy_stages/review/status?node_id=${encodeURIComponent(node.id)}`);
    applyReviewState(node, status);
  } catch (_error) {
    // Status is optional until the first run.
  }
}

async function queueFromThisNode(node) {
  const ui = node._artsyReview;
  const loaded = loadedImageName(node);
  const slot = (node.inputs || []).findIndex((input) => input.name === "image");
  const input = slot >= 0 ? node.inputs[slot] : null;
  const link = graphLink(input?.link);
  let restore = null;
  if (link) {
    restore = {
      originId: link.origin_id,
      originSlot: link.origin_slot,
      targetSlot: slot,
    };
  }

  if (!loaded && !restore && !ui?.hasPreview) {
    throw new Error("Load an image file or run the previous stage first.");
  }

  const skipWidget = widgetByName(node, "skip_pause");
  const previousSkip = skipWidget ? skipWidget.value : false;
  try {
    if (skipWidget) {
      skipWidget.value = true;
    }
    if (restore) {
      node.disconnectInput(slot);
    }
    setStatus(ui, "Continuing from this image...", false, false);
    await app.queuePrompt(0, 1);
  } finally {
    if (skipWidget) {
      skipWidget.value = previousSkip;
    }
    if (restore) {
      const origin = app.graph.getNodeById(restore.originId);
      origin?.connect(restore.originSlot, node, restore.targetSlot);
    }
    node.setDirtyCanvas(true, true);
  }
}

async function onContinue(node) {
  const ui = node._artsyReview;
  if (!ui || ui.busy) {
    return;
  }
  setBusy(ui, true);
  const loaded = loadedImageName(node);
  try {
    const result = await apiJson("/artsy_stages/review/continue", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        node_id: String(node.id),
        loaded_image: loaded,
      }),
    });
    if (result.continued) {
      applyReviewState(node, result.status || {});
      setStatus(ui, "Approved. Continuing the workflow...", false, false);
      return;
    }
    await queueFromThisNode(node);
  } catch (error) {
    setStatus(ui, error.message, ui.waiting, ui.stopped);
  } finally {
    setBusy(ui, false);
  }
}

async function onStop(node) {
  const ui = node._artsyReview;
  if (!ui || ui.busy || !ui.waiting) {
    return;
  }
  setBusy(ui, true);
  try {
    const result = await apiJson("/artsy_stages/review/stop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        node_id: String(node.id),
      }),
    });
    if (result.stopped) {
      applyReviewState(node, { ...(result.status || {}), waiting: false, stopped: true });
      setStatus(ui, "Stopped. Ending this job after the preview...", false, true);
      return;
    }
    setStatus(ui, "This review is no longer waiting.", false, ui.stopped);
  } catch (error) {
    setStatus(ui, error.message, ui.waiting, ui.stopped);
  } finally {
    setBusy(ui, false);
  }
}

function attachReview(node) {
  if (node._artsyReviewAttached) {
    migrateModeWidget(node);
    hideWidget(modeWidget(node));
    hideWidget(widgetByName(node, "compare"));
    syncModeButtons(node);
    syncCompareButton(node);
    return;
  }
  node._artsyReviewAttached = true;
  loadStyles();
  migrateModeWidget(node);

  hideWidget(widgetByName(node, "skip_pause"));
  hideWidget(widgetByName(node, "compare"));
  hideWidget(modeWidget(node));

  const loadedWidget = widgetByName(node, "loaded_image");
  if (loadedWidget && (loadedWidget.value == null || loadedWidget.value === undefined || loadedWidget.value === "")) {
    loadedWidget.value = "(from input)";
  }

  const root = document.createElement("div");
  root.className = "artsy-review-host";
  stopNodeDrag(root);
  root.innerHTML = `
    <div class="artsy-review">
      <div class="artsy-review-modes" role="group" aria-label="Review mode">
        <button type="button" class="artsy-review-mode" data-mode="pass">Pass</button>
        <button type="button" class="artsy-review-mode" data-mode="pause">Pause</button>
        <button type="button" class="artsy-review-mode" data-mode="stop">Stop</button>
        <button type="button" class="artsy-review-compare-toggle" aria-pressed="false" title="Slide to compare with previous image">Compare</button>
      </div>
      <div class="artsy-review-preview">
        <div class="artsy-review-empty">Queue the workflow or load an image file.</div>
      </div>
      <div class="artsy-review-status">Load a file or run the previous stage.</div>
      <div class="artsy-review-actions">
        <button type="button" class="artsy-review-open" hidden title="Open image in a new tab">Open</button>
        <button type="button" class="artsy-review-clear" hidden title="Clear preview and use wired input">Clear image</button>
        <button type="button" class="artsy-review-continue">Continue from here</button>
        <button type="button" class="artsy-review-stop">Stop</button>
      </div>
      <div class="artsy-review-resolution" hidden></div>
    </div>
  `;

  const ui = {
    root,
    status: root.querySelector(".artsy-review-status"),
    resolution: root.querySelector(".artsy-review-resolution"),
    modeButtons: [...root.querySelectorAll(".artsy-review-mode")],
    compareButton: root.querySelector(".artsy-review-compare-toggle"),
    previewFrame: root.querySelector(".artsy-review-preview"),
    openButton: root.querySelector(".artsy-review-open"),
    clearButton: root.querySelector(".artsy-review-clear"),
    continueButton: root.querySelector(".artsy-review-continue"),
    stopButton: root.querySelector(".artsy-review-stop"),
    waiting: false,
    stopped: false,
    busy: false,
    hasPreview: false,
    previewUrl: "",
    compareUrl: "",
    splitRatio: 0.5,
    compareActive: false,
    comparePointerId: null,
  };
  node._artsyReview = ui;
  attachedNodes.set(String(node.id), node);

  const wrappedApply = (payload) => {
    applyReviewState(node, payload);
    ui.hasPreview = Boolean(payload?.images?.[0]) || Boolean(loadedImageName(node));
  };

  for (const button of ui.modeButtons) {
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      setNodeMode(node, button.dataset.mode);
    });
  }
  ui.compareButton.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (!ui.compareUrl) {
      return;
    }
    setCompareEnabled(node, !compareEnabled(node));
  });
  ui.openButton.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (ui.previewUrl) {
      window.open(ui.previewUrl, "_blank", "noopener,noreferrer");
    }
  });
  ui.clearButton.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    clearLoadedImage(node, { clearHeld: true });
  });
  ui.continueButton.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    onContinue(node);
  });
  ui.stopButton.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    onStop(node);
  });

  if (loadedWidget) {
    const previousCallback = loadedWidget.callback;
    loadedWidget.callback = function onLoadedImageChanged(value) {
      previousCallback?.apply(this, arguments);
      const filename = loadedImageName(node);
      if (filename) {
        setPreview(ui, node, inputViewUrl(filename));
        ui.hasPreview = true;
        if (!ui.waiting) {
          setStatus(ui, "Loaded image file. Continue to run later stages.", false, false);
        }
      } else if (!ui.waiting) {
        setStatus(ui, "Using the connected image input.", false, false);
      }
      suppressNativePreviewSoon(node);
    };
    const initialFile = loadedImageName(node);
    if (initialFile) {
      setPreview(ui, node, inputViewUrl(initialFile));
      ui.hasPreview = true;
    }
  }

  const compareWidget = widgetByName(node, "compare");
  if (compareWidget) {
    const previousCompareCallback = compareWidget.callback;
    compareWidget.callback = function onCompareChanged(value) {
      previousCompareCallback?.apply(this, arguments);
      syncCompareButton(node);
    };
    syncCompareButton(node);
  }

  node.addDOMWidget("review_preview", "ARTSY_REVIEW_IMAGE", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 318,
  });

  const previewIndex = node.widgets.findIndex((widget) => widget.name === "review_preview");
  if (previewIndex >= 0 && previewIndex !== node.widgets.length - 1) {
    const [previewWidget] = node.widgets.splice(previewIndex, 1);
    node.widgets.push(previewWidget);
  }

  const currentWidth = node.size?.[0] || 0;
  const currentHeight = node.size?.[1] || 0;
  node.setSize([Math.max(currentWidth, 360), Math.max(currentHeight, 490)]);
  keepNativePreviewHidden(node);
  suppressNativePreviewSoon(node);
  syncModeButtons(node);

  const previousConfigure = node.onConfigure;
  node.onConfigure = function onReviewConfigure(info, ...args) {
    previousConfigure?.apply(this, [info, ...args]);
    migrateModeWidget(this, info);
    hideWidget(modeWidget(this));
    hideWidget(widgetByName(this, "skip_pause"));
    hideWidget(widgetByName(this, "compare"));
    syncModeButtons(this);
    syncCompareButton(this);
  };

  node.onExecuted = function onReviewExecuted(message) {
    const images = message?.images || [];
    if (images[0]) {
      wrappedApply({
        images,
        waiting: false,
        stopped: Boolean(node._artsyReview?.stopped),
      });
    }
    refreshStatus(node);
    suppressNativePreviewSoon(node);
  };

  refreshStatus(node);
}

app.registerExtension({
  name: "ArtsyStages.ReviewImage",
  setup() {
    const originalQueuePrompt = app.queuePrompt.bind(app);
    app.queuePrompt = async function artsyReviewQueuePrompt(...args) {
      migrateAllReviewModes();
      return originalQueuePrompt(...args);
    };
    api.addEventListener("executed", (event) => {
      const nodeId = event.detail?.node ?? event.detail?.display_node;
      const node = attachedNodes.get(String(nodeId))
        || app.graph?.getNodeById?.(Number(nodeId))
        || app.graph?.getNodeById?.(nodeId);
      if (node && isReviewNode(node)) {
        suppressNativePreviewSoon(node);
      }
    });
    api.addEventListener("artsy_stages.review", (event) => {
      const payload = event.detail || {};
      const node = attachedNodes.get(String(payload.node_id))
        || app.graph?.getNodeById?.(Number(payload.node_id))
        || app.graph?.getNodeById?.(payload.node_id);
      if (!node || !isReviewNode(node)) {
        return;
      }
      if (!node._artsyReviewAttached) {
        attachReview(node);
      }
      applyReviewState(node, payload);
      if (node._artsyReview) {
        node._artsyReview.hasPreview = Boolean(payload.images?.[0]);
      }
      suppressNativePreviewSoon(node);
    });
  },
  async nodeCreated(node) {
    if (!isReviewNode(node)) {
      return;
    }
    attachReview(node);
  },
  async loadedGraphNode(node) {
    if (!isReviewNode(node)) {
      return;
    }
    attachReview(node);
    migrateModeWidget(node);
    attachedNodes.set(String(node.id), node);
    refreshStatus(node);
    setTimeout(() => {
      const width = Math.max(node.size?.[0] || 0, 360);
      const height = Math.max(node.size?.[1] || 0, 490);
      node.setSize([width, height]);
      hideWidget(modeWidget(node));
      syncModeButtons(node);
      suppressNativePreviewSoon(node);
    }, 50);
  },
  nodeRemoved(node) {
    attachedNodes.delete(String(node?.id));
  },
});
