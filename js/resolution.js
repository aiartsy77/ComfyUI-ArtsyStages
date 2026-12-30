/** Resolution node UI: pixels vs megapixels, preview, and a reference table. */

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { stopNodeDrag } from "./picker_ui.js";

const RESOLUTION_NODE = "ArtsyStages_BaseResolution";
const STYLE_ID = "artsy-stages-resolution-css";
const PIXEL_MULTIPLE = 32;
const PIXEL_MULTIPLE_CHOICES = [1, 16, 32, 64];
const MP_PIXELS = 1_000_000;
const RATIO_CHOICES = ["1:1", "5:4", "4:5", "4:3", "3:4", "3:2", "2:3", "16:9", "9:16", "2:1", "1:2"];
const TABLE_MEGAPIXELS = [0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0];
const PIXEL_WIDGETS = ["width", "height", "upscale_by"];
const MP_WIDGETS = ["megapixels", "ratio", "upscale_megapixels"];
const RESOLUTION_UI_MIN_HEIGHT = 124;
const RESOLUTION_NODE_MIN_WIDTH = 280;
const RESOLUTION_NODE_MIN_HEIGHT = 292;

function loadStyles() {
  if (document.getElementById(STYLE_ID)) {
    return;
  }
  const link = document.createElement("link");
  link.id = STYLE_ID;
  link.rel = "stylesheet";
  link.href = new URL("./resolution.css", import.meta.url).href;
  document.head.appendChild(link);
}

function nodeClassName(node) {
  return node?.comfyClass || node?.type || node?.constructor?.comfyClass || "";
}

function widgetByName(node, name) {
  return node.widgets?.find((widget) => widget.name === name);
}

function widgetValue(node, name, fallback) {
  const widget = widgetByName(node, name);
  return widget ? widget.value : fallback;
}

function setWidgetValue(node, name, value) {
  const widget = widgetByName(node, name);
  if (!widget) {
    return;
  }
  widget.value = value;
  widget.callback?.(value);
}

function normalizePixelMultiple(value) {
  const multiple = Number.parseInt(String(value ?? PIXEL_MULTIPLE), 10);
  return PIXEL_MULTIPLE_CHOICES.includes(multiple) ? multiple : PIXEL_MULTIPLE;
}

function currentMultiple(node) {
  return normalizePixelMultiple(widgetValue(node, "multiple", PIXEL_MULTIPLE));
}

function snapMultiple(value, multiple = PIXEL_MULTIPLE, minimum = 64) {
  const pixelMultiple = Math.max(1, normalizePixelMultiple(multiple));
  const snapped = Math.round(Number(value) / pixelMultiple) * pixelMultiple;
  return Math.max(minimum, snapped);
}

function parseRatio(value) {
  const parts = String(value || "2:3").replace("/", ":").split(":");
  const widthPart = Math.max(1, Number.parseInt(parts[0], 10) || 2);
  const heightPart = Math.max(1, Number.parseInt(parts[1], 10) || 3);
  return [widthPart, heightPart];
}

function megapixelsOf(width, height) {
  return (Math.max(1, width) * Math.max(1, height)) / MP_PIXELS;
}

function ratioIsExact(width, height, ratio) {
  const [ratioW, ratioH] = parseRatio(ratio);
  return width * ratioH === height * ratioW;
}

function closestRatio(width, height) {
  const actual = Math.max(1, width) / Math.max(1, height);
  let best = "2:3";
  let bestError = Number.POSITIVE_INFINITY;
  for (const choice of RATIO_CHOICES) {
    const [ratioW, ratioH] = parseRatio(choice);
    const error = Math.abs(actual / (ratioW / ratioH) - 1);
    if (error < bestError) {
      best = choice;
      bestError = error;
    }
  }
  return best;
}

function resolveMpSize(megapixels, ratio, multiple = PIXEL_MULTIPLE) {
  const [ratioW, ratioH] = parseRatio(ratio);
  const target = Math.max(0.05, Number(megapixels) || 1) * MP_PIXELS;
  const width = snapMultiple(Math.sqrt(target * ratioW / ratioH), multiple);
  const height = snapMultiple(Math.sqrt(target * ratioH / ratioW), multiple);
  return {
    width,
    height,
    exact: ratioIsExact(width, height, ratio),
  };
}

function resolveGenerationSize(node) {
  const mode = String(widgetValue(node, "mode", "pixels") || "pixels");
  const multiple = currentMultiple(node);
  if (mode === "megapixels") {
    const ratio = String(widgetValue(node, "ratio", "2:3") || "2:3");
    const base = resolveMpSize(widgetValue(node, "megapixels", 1), ratio, multiple);
    const upscaled = resolveMpSize(widgetValue(node, "upscale_megapixels", 2), ratio, multiple);
    const scale = Math.sqrt((upscaled.width * upscaled.height) / Math.max(1, base.width * base.height));
    return {
      width: base.width,
      height: base.height,
      upscaleBy: scale,
      upscaledWidth: upscaled.width,
      upscaledHeight: upscaled.height,
      exact: base.exact,
    };
  }
  const width = snapMultiple(widgetValue(node, "width", 832), multiple);
  const height = snapMultiple(widgetValue(node, "height", 1216), multiple);
  const upscaleBy = Number(widgetValue(node, "upscale_by", 1.4)) || 1.4;
  return {
    width,
    height,
    upscaleBy,
    upscaledWidth: Math.round(width * upscaleBy),
    upscaledHeight: Math.round(height * upscaleBy),
    exact: ratioIsExact(width, height, closestRatio(width, height)),
  };
}

function localResolutionTable(multiple = PIXEL_MULTIPLE) {
  const pixelMultiple = normalizePixelMultiple(multiple);
  return {
    multiple: pixelMultiple,
    mp_pixels: MP_PIXELS,
    megapixels: TABLE_MEGAPIXELS,
    ratios: RATIO_CHOICES,
    rows: TABLE_MEGAPIXELS.map((megapixels) => ({
      megapixels,
      cells: RATIO_CHOICES.map((ratio) => {
        const size = resolveMpSize(megapixels, ratio, pixelMultiple);
        return {
          ratio,
          width: size.width,
          height: size.height,
          exact: size.exact,
          megapixels: Number(megapixelsOf(size.width, size.height).toFixed(3)),
        };
      }),
    })),
  };
}

async function loadResolutionTable(multiple = PIXEL_MULTIPLE) {
  const pixelMultiple = normalizePixelMultiple(multiple);
  try {
    const response = await api.fetchApi(`/artsy_stages/resolution_table?multiple=${pixelMultiple}`);
    if (response.ok) {
      return await response.json();
    }
  } catch (_error) {
    // Fall back to the local table when the route is unavailable.
  }
  return localResolutionTable(pixelMultiple);
}

function rememberWidget(widget) {
  if (!widget || widget.__artsyWidgetStateSaved) {
    return;
  }
  widget.__artsyWidgetStateSaved = true;
  widget.__artsyOriginalDraw = widget.draw;
  widget.__artsyOriginalComputeSize = widget.computeSize;
  widget.__artsyOriginalHidden = Boolean(widget.hidden);
}

function setWidgetHidden(widget, hidden) {
  if (!widget) {
    return;
  }
  rememberWidget(widget);
  if (hidden) {
    widget.hidden = true;
    widget.computeSize = () => [0, -4];
    widget.draw = () => {};
    if (widget.element) {
      widget.element.style.display = "none";
    }
    return;
  }
  widget.hidden = widget.__artsyOriginalHidden;
  if (widget.__artsyOriginalDraw) {
    widget.draw = widget.__artsyOriginalDraw;
  } else {
    delete widget.draw;
  }
  if (widget.__artsyOriginalComputeSize) {
    widget.computeSize = widget.__artsyOriginalComputeSize;
  } else {
    delete widget.computeSize;
  }
  if (widget.element) {
    widget.element.style.display = "";
  }
}

function currentMode(node) {
  return String(widgetValue(node, "mode", "pixels") || "pixels") === "megapixels" ? "megapixels" : "pixels";
}

function applyModeVisibility(node) {
  setWidgetHidden(widgetByName(node, "mode"), true);
  setWidgetHidden(widgetByName(node, "multiple"), false);
  const megapixelMode = currentMode(node) === "megapixels";
  for (const name of PIXEL_WIDGETS) {
    setWidgetHidden(widgetByName(node, name), megapixelMode);
  }
  for (const name of MP_WIDGETS) {
    setWidgetHidden(widgetByName(node, name), !megapixelMode);
  }
}

function applyPixelStep(node) {
  const multiple = currentMultiple(node);
  for (const name of ["width", "height"]) {
    const widget = widgetByName(node, name);
    if (!widget) {
      continue;
    }
    for (const options of [widget.options, widget._options, widget._rawOptions]) {
      if (!options) {
        continue;
      }
      options.step = multiple;
      if ("step2" in options) {
        options.step2 = multiple;
      }
    }
  }
}

function updateModeButtons(node) {
  const mode = currentMode(node);
  const buttons = node.__artsyResolutionModeButtons;
  if (!buttons) {
    return;
  }
  buttons.pixels.classList.toggle("active", mode === "pixels");
  buttons.megapixels.classList.toggle("active", mode === "megapixels");
  buttons.pixels.setAttribute("aria-pressed", mode === "pixels" ? "true" : "false");
  buttons.megapixels.setAttribute("aria-pressed", mode === "megapixels" ? "true" : "false");
}

function refreshResolutionNode(node) {
  applyModeVisibility(node);
  applyPixelStep(node);
  updateModeButtons(node);
  renderPreview(node);
  const computed = node.computeSize?.() || node.size;
  if (computed) {
    node.setSize([
      Math.max(node.size?.[0] || 0, computed[0], RESOLUTION_NODE_MIN_WIDTH),
      Math.max(node.size?.[1] || 0, computed[1], RESOLUTION_NODE_MIN_HEIGHT),
    ]);
  }
  node.setDirtyCanvas(true, true);
}

function switchResolutionMode(node, nextMode) {
  const mode = nextMode === "megapixels" ? "megapixels" : "pixels";
  const previous = currentMode(node);
  if (mode !== previous) {
    syncModeValues(node, mode);
  }
  const modeWidget = widgetByName(node, "mode");
  if (modeWidget) {
    modeWidget.value = mode;
  }
  refreshResolutionNode(node);
}

function syncModeValues(node, nextMode) {
  const multiple = currentMultiple(node);
  if (nextMode === "megapixels") {
    const width = snapMultiple(widgetValue(node, "width", 832), multiple);
    const height = snapMultiple(widgetValue(node, "height", 1216), multiple);
    const upscaleBy = Number(widgetValue(node, "upscale_by", 1.4)) || 1.4;
    setWidgetValue(node, "megapixels", Number(megapixelsOf(width, height).toFixed(2)));
    setWidgetValue(node, "ratio", closestRatio(width, height));
    setWidgetValue(node, "upscale_megapixels", Number((megapixelsOf(width, height) * upscaleBy * upscaleBy).toFixed(2)));
    return;
  }
  const resolved = resolveGenerationSize({
    widgets: [
      { name: "mode", value: "megapixels" },
      { name: "megapixels", value: widgetValue(node, "megapixels", 1) },
      { name: "ratio", value: widgetValue(node, "ratio", "2:3") },
      { name: "upscale_megapixels", value: widgetValue(node, "upscale_megapixels", 2) },
      { name: "multiple", value: multiple },
    ],
  });
  setWidgetValue(node, "width", resolved.width);
  setWidgetValue(node, "height", resolved.height);
  setWidgetValue(node, "upscale_by", Number(resolved.upscaleBy.toFixed(3)));
}

function renderPreview(node) {
  const preview = node.__artsyResolutionPreview;
  if (!preview) {
    return;
  }
  const resolved = resolveGenerationSize(node);
  const ratio = closestRatio(resolved.width, resolved.height);
  const exactNote = ratioIsExact(resolved.width, resolved.height, ratio)
    ? `${ratio} exact`
    : `${ratio} approx`;
  preview.innerHTML = `
    <div>${resolved.width} × ${resolved.height} → ${resolved.upscaledWidth} × ${resolved.upscaledHeight}</div>
    <div class="muted">${megapixelsOf(resolved.width, resolved.height).toFixed(2)} MP · ${resolved.upscaleBy.toFixed(2)}× · ${exactNote}</div>
  `;
}

async function openResolutionTable(node) {
  loadStyles();
  const table = await loadResolutionTable(currentMultiple(node));
  document.querySelectorAll(".artsy-resolution-backdrop").forEach((existing) => existing.remove());
  const backdrop = document.createElement("div");
  backdrop.className = "artsy-modal-backdrop artsy-resolution-backdrop";
  const dialog = document.createElement("div");
  dialog.className = "artsy-resolution-dialog";
  stopNodeDrag(dialog);
  const header = document.createElement("h3");
  header.textContent = "Resolutions";
  const note = document.createElement("div");
  note.className = "note";
  note.textContent = `1 MP = ${table.mp_pixels.toLocaleString()} pixels. Width and height snap to multiples of ${table.multiple}.`;
  const legend = document.createElement("div");
  legend.className = "legend";
  legend.textContent = `Gold cells marked with * are not an exact ratio after the ${table.multiple}-pixel constraint.`;
  const wrap = document.createElement("div");
  wrap.className = "artsy-resolution-table-wrap";
  const tableEl = document.createElement("table");
  tableEl.className = "artsy-resolution-table";
  const head = document.createElement("tr");
  head.innerHTML = `<th>MP</th>${table.ratios.map((ratio) => `<th>${ratio}</th>`).join("")}`;
  tableEl.appendChild(head);
  for (const row of table.rows) {
    const tr = document.createElement("tr");
    const mpCell = document.createElement("th");
    mpCell.textContent = String(row.megapixels);
    tr.appendChild(mpCell);
    for (const cell of row.cells) {
      const td = document.createElement("td");
      td.className = cell.exact ? "exact" : "inexact";
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = cell.exact ? `${cell.width}×${cell.height}` : `${cell.width}×${cell.height}*`;
      button.title = cell.exact
        ? `${cell.ratio} exact · ${cell.megapixels} MP`
        : `${cell.ratio} is not exact after snapping to multiples of ${table.multiple} · ${cell.megapixels} MP`;
      button.addEventListener("click", () => {
        switchResolutionMode(node, "megapixels");
        setWidgetValue(node, "megapixels", row.megapixels);
        setWidgetValue(node, "ratio", cell.ratio);
        refreshResolutionNode(node);
        backdrop.remove();
      });
      td.appendChild(button);
      tr.appendChild(td);
    }
    tableEl.appendChild(tr);
  }
  wrap.appendChild(tableEl);
  const actions = document.createElement("div");
  actions.className = "actions";
  const close = document.createElement("button");
  close.type = "button";
  close.textContent = "Close";
  close.addEventListener("click", () => backdrop.remove());
  actions.appendChild(close);
  dialog.append(header, note, legend, wrap, actions);
  backdrop.appendChild(dialog);
  backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop) {
      backdrop.remove();
    }
  });
  document.body.appendChild(backdrop);
}

function migrateLegacyResolutionWidgets(node) {
  const widthWidget = widgetByName(node, "width");
  const modeWidget = widgetByName(node, "mode");
  if (!widthWidget || !modeWidget) {
    return;
  }
  if (typeof modeWidget.value === "number") {
    const legacyWidth = modeWidget.value;
    const legacyHeight = widthWidget.value;
    modeWidget.value = "pixels";
    widthWidget.value = legacyWidth;
    const heightWidget = widgetByName(node, "height");
    if (heightWidget) {
      heightWidget.value = legacyHeight;
    }
  }
}

function attachResolutionUi(node) {
  migrateLegacyResolutionWidgets(node);
  if (node.__artsyResolutionUi) {
    refreshResolutionNode(node);
    return;
  }
  node.__artsyResolutionUi = true;
  loadStyles();

  const root = document.createElement("div");
  root.className = "artsy-resolution-ui";
  stopNodeDrag(root);
  const modes = document.createElement("div");
  modes.className = "artsy-resolution-modes";
  const pixelsButton = document.createElement("button");
  pixelsButton.type = "button";
  pixelsButton.textContent = "Pixels";
  const megapixelsButton = document.createElement("button");
  megapixelsButton.type = "button";
  megapixelsButton.textContent = "Megapixels";
  pixelsButton.addEventListener("click", () => switchResolutionMode(node, "pixels"));
  megapixelsButton.addEventListener("click", () => switchResolutionMode(node, "megapixels"));
  modes.append(pixelsButton, megapixelsButton);
  const preview = document.createElement("div");
  preview.className = "artsy-resolution-preview";
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "View resolutions";
  button.addEventListener("click", () => openResolutionTable(node));
  root.append(modes, preview, button);
  node.__artsyResolutionPreview = preview;
  node.__artsyResolutionModeButtons = {
    pixels: pixelsButton,
    megapixels: megapixelsButton,
  };
  node.addDOMWidget("resolution_ui", "ARTSY_RESOLUTION_UI", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => RESOLUTION_UI_MIN_HEIGHT,
  });
  const uiWidget = widgetByName(node, "resolution_ui");
  if (uiWidget && node.widgets?.[0] !== uiWidget) {
    node.widgets.splice(node.widgets.indexOf(uiWidget), 1);
    node.widgets.unshift(uiWidget);
  }

  for (const name of [...PIXEL_WIDGETS, ...MP_WIDGETS, "multiple"]) {
    const widget = widgetByName(node, name);
    if (!widget) {
      continue;
    }
    const original = widget.callback;
    widget.callback = function (...args) {
      const result = original?.apply(this, args);
      if (name === "multiple") {
        refreshResolutionNode(node);
      } else {
        renderPreview(node);
        node.setDirtyCanvas(true, true);
      }
      return result;
    };
  }

  const originalConfigure = node.onConfigure;
  node.onConfigure = function (...args) {
    const result = originalConfigure?.apply(this, args);
    migrateLegacyResolutionWidgets(this);
    refreshResolutionNode(this);
    return result;
  };

  refreshResolutionNode(node);
}

app.registerExtension({
  name: "ArtsyStages.Resolution",
  async nodeCreated(node) {
    if (nodeClassName(node) === RESOLUTION_NODE) {
      attachResolutionUi(node);
    }
  },
  async loadedGraphNode(node) {
    if (nodeClassName(node) === RESOLUTION_NODE) {
      attachResolutionUi(node);
    }
  },
});
