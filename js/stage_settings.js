/** Stage Settings weight sliders with 1:1 drag tracking. */

import { app } from "../../scripts/app.js";
import { hideWidget, stopNodeDrag } from "./picker_ui.js";

const STAGE_SETTINGS_NODE = "ArtsyStages_StageSettings";
const ILLUSTRIOUS_STYLE_LORAS_NODE = "ArtsyStages_SelectIllustriousStyleLoras";
const STAGE_CONTROL_NODE = "ArtsyStages_StageControl";
const UPSCALE_BACKEND_CONTROL_NODE = "ArtsyStages_UpscaleBackendControl";
const EYE_DETAIL_SETTINGS_NODE = "ArtsyStages_EyeDetailSettings";
const STAGE_CHOICES = ["image", "polish", "upscale", "face"];
const STYLE_ID = "artsy-stages-stage-settings-css";
const WEIGHT_MIN = 0;
const WEIGHT_MAX = 2;
const DRAG_SNAP = 0.05;
const BUTTON_STEP = 0.1;

function loadStyles() {
  if (document.getElementById(STYLE_ID)) {
    return;
  }
  const link = document.createElement("link");
  link.id = STYLE_ID;
  link.rel = "stylesheet";
  link.href = new URL("./stage_settings.css", import.meta.url).href;
  document.head.appendChild(link);
}

function nodeClassName(node) {
  return node?.comfyClass || node?.type || node?.constructor?.comfyClass || "";
}

function clampWeight(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return 1;
  }
  return Math.min(WEIGHT_MAX, Math.max(WEIGHT_MIN, number));
}

function snapWeight(value, step) {
  return clampWeight(Number((Math.round(clampWeight(value) / step) * step).toFixed(4)));
}

function formatWeight(value) {
  return clampWeight(value).toFixed(2);
}

function widgetByName(node, name) {
  return node.widgets?.find((widget) => widget.name === name);
}

function moveWidgetAfter(node, widgetName, afterName) {
  const widgets = node.widgets;
  if (!widgets) {
    return;
  }
  const from = widgets.findIndex((widget) => widget.name === widgetName);
  const after = widgets.findIndex((widget) => widget.name === afterName);
  if (from < 0 || after < 0 || from === after + 1) {
    return;
  }
  const [widget] = widgets.splice(from, 1);
  const insertAt = widgets.findIndex((item) => item.name === afterName) + 1;
  widgets.splice(insertAt, 0, widget);
}

function attachWeightSlider(node, widgetName) {
  const valueWidget = widgetByName(node, widgetName);
  if (!valueWidget || node[`__artsyWeightSlider_${widgetName}`]) {
    return;
  }
  node[`__artsyWeightSlider_${widgetName}`] = { render: () => {} };
  hideWidget(valueWidget);

  const root = document.createElement("div");
  root.className = "artsy-weight-slider";
  stopNodeDrag(root);
  root.innerHTML = `
    <button type="button" data-dir="-1" title="Decrease by ${BUTTON_STEP}">−</button>
    <div class="artsy-weight-track" data-capture-wheel="true">
      <div class="artsy-weight-fill"></div>
    </div>
    <div class="artsy-weight-value"></div>
    <button type="button" data-dir="1" title="Increase by ${BUTTON_STEP}">+</button>
  `;

  const track = root.querySelector(".artsy-weight-track");
  const fill = root.querySelector(".artsy-weight-fill");
  const valueEl = root.querySelector(".artsy-weight-value");
  const minus = root.querySelector('[data-dir="-1"]');
  const plus = root.querySelector('[data-dir="1"]');

  const render = () => {
    const value = clampWeight(valueWidget.value);
    const ratio = (value - WEIGHT_MIN) / (WEIGHT_MAX - WEIGHT_MIN);
    fill.style.width = `${ratio * 100}%`;
    valueEl.textContent = formatWeight(value);
    minus.disabled = value <= WEIGHT_MIN;
    plus.disabled = value >= WEIGHT_MAX;
  };

  const writeValue = (value) => {
    valueWidget.value = clampWeight(value);
    if (typeof valueWidget.callback === "function") {
      valueWidget.callback(valueWidget.value);
    }
    render();
    node.setDirtyCanvas(true, true);
  };

  const valueFromPointer = (event) => {
    const rect = track.getBoundingClientRect();
    const width = Math.max(rect.width, 1);
    const ratio = Math.min(1, Math.max(0, (event.clientX - rect.left) / width));
    return snapWeight(WEIGHT_MIN + ratio * (WEIGHT_MAX - WEIGHT_MIN), DRAG_SNAP);
  };

  const onPointerMove = (event) => {
    writeValue(valueFromPointer(event));
  };

  const stopDrag = (event) => {
    track.releasePointerCapture?.(event.pointerId);
    track.removeEventListener("pointermove", onPointerMove);
    track.removeEventListener("pointerup", stopDrag);
    track.removeEventListener("pointercancel", stopDrag);
  };

  track.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    track.setPointerCapture?.(event.pointerId);
    writeValue(valueFromPointer(event));
    track.addEventListener("pointermove", onPointerMove);
    track.addEventListener("pointerup", stopDrag);
    track.addEventListener("pointercancel", stopDrag);
  });

  minus.addEventListener("click", () => writeValue(snapWeight(Number(valueWidget.value) - BUTTON_STEP, BUTTON_STEP)));
  plus.addEventListener("click", () => writeValue(snapWeight(Number(valueWidget.value) + BUTTON_STEP, BUTTON_STEP)));

  node.addDOMWidget(`${widgetName}_slider`, "ARTSY_WEIGHT_SLIDER", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 26,
  });
  moveWidgetAfter(node, `${widgetName}_slider`, widgetName);

  const originalCallback = valueWidget.callback;
  valueWidget.callback = function (...args) {
    const result = originalCallback?.apply(this, args);
    render();
    return result;
  };
  node[`__artsyWeightSlider_${widgetName}`] = { render };
  render();
}

function migrateStageSettingsWidgets(node) {
  const widgets = node.widgets;
  if (!widgets?.length) {
    return;
  }
  const enabledWidget = widgets.find((widget) => widget.name === "enabled");
  const strengthWidget = widgets.find((widget) => widget.name === "strength");
  if (!enabledWidget && !strengthWidget) {
    return;
  }
  node.__artsyLegacyStageRun = {
    enabled: enabledWidget ? Boolean(enabledWidget.value) : true,
    strength: strengthWidget ? String(strengthWidget.value || "medium") : "medium",
  };
  for (let index = widgets.length - 1; index >= 0; index -= 1) {
    if (widgets[index]?.name === "enabled" || widgets[index]?.name === "strength") {
      widgets.splice(index, 1);
    }
  }
}

function migrateEyeDetailSettingsWidgets(node) {
  const widgets = node.widgets;
  if (!widgets?.length) {
    return;
  }
  for (let index = widgets.length - 1; index >= 0; index -= 1) {
    if (widgets[index]?.name === "enabled" || widgets[index]?.name === "strength") {
      widgets.splice(index, 1);
    }
  }
}

function attachStyleWeightSlider(node) {
  if (!widgetByName(node, "style_weight")) {
    return;
  }
  loadStyles();
  attachWeightSlider(node, "style_weight");
}

function attachStageSettingsUi(node) {
  migrateStageSettingsWidgets(node);
  if (node.__artsyStageSettingsUi) {
    attachWeightSlider(node, "char_weight");
    attachWeightSlider(node, "clothing_weight");
    attachStyleWeightSlider(node);
    return;
  }
  node.__artsyStageSettingsUi = true;
  loadStyles();
  attachWeightSlider(node, "char_weight");
  attachWeightSlider(node, "clothing_weight");
  attachStyleWeightSlider(node);
  moveWidgetAfter(node, "style_weight_slider", "style_weight");
  const originalConfigure = node.onConfigure;
  node.onConfigure = function (...args) {
    const result = originalConfigure?.apply(this, args);
    this.__artsyWeightSlider_char_weight?.render?.();
    this.__artsyWeightSlider_clothing_weight?.render?.();
    this.__artsyWeightSlider_style_weight?.render?.();
    return result;
  };
}

app.registerExtension({
  name: "ArtsyStages.StageSettings",
  async nodeCreated(node) {
    if (nodeClassName(node) === STAGE_SETTINGS_NODE) {
      attachStageSettingsUi(node);
    }
    if (nodeClassName(node) === ILLUSTRIOUS_STYLE_LORAS_NODE) {
      attachStyleWeightSlider(node);
    }
    if (nodeClassName(node) === EYE_DETAIL_SETTINGS_NODE) {
      migrateEyeDetailSettingsWidgets(node);
    }
    if (nodeClassName(node) === STAGE_CONTROL_NODE) {
      node.setSize([Math.max(node.size?.[0] || 0, 220), Math.max(node.size?.[1] || 0, 90)]);
    }
    if (nodeClassName(node) === UPSCALE_BACKEND_CONTROL_NODE) {
      node.setSize([Math.max(node.size?.[0] || 0, 280), Math.max(node.size?.[1] || 0, 130)]);
    }
  },
  async loadedGraphNode(node) {
    if (nodeClassName(node) === STAGE_SETTINGS_NODE) {
      attachStageSettingsUi(node);
    }
    if (nodeClassName(node) === ILLUSTRIOUS_STYLE_LORAS_NODE) {
      attachStyleWeightSlider(node);
    }
    if (nodeClassName(node) === EYE_DETAIL_SETTINGS_NODE) {
      migrateEyeDetailSettingsWidgets(node);
    }
    if (nodeClassName(node) === STAGE_CONTROL_NODE) {
      node.setSize([Math.max(node.size?.[0] || 0, 220), Math.max(node.size?.[1] || 0, 90)]);
    }
    if (nodeClassName(node) === UPSCALE_BACKEND_CONTROL_NODE) {
      node.setSize([Math.max(node.size?.[0] || 0, 280), Math.max(node.size?.[1] || 0, 130)]);
    }
  },
});
