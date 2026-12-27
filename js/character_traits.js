/** Reset control for Override Character Traits. */

import { app } from "../../scripts/app.js";
import { stopNodeDrag } from "./picker_ui.js";

const OVERRIDE_TRAITS_NODE = "ArtsyStages_OverrideCharacterTraits";
const STYLE_ID = "artsy-stages-character-traits-css";
const PASSTHROUGH = "passthrough";

const RESET_VALUES = {
  eyes: PASSTHROUGH,
  skin: PASSTHROUGH,
  hair_color: PASSTHROUGH,
  hair_length: PASSTHROUGH,
  hair_style: PASSTHROUGH,
  bangs: PASSTHROUGH,
  beautifully_styled_hair: false,
  breast_size: PASSTHROUGH,
};

function loadStyles() {
  if (document.getElementById(STYLE_ID)) {
    return;
  }
  const link = document.createElement("link");
  link.id = STYLE_ID;
  link.rel = "stylesheet";
  link.href = new URL("./character_traits.css", import.meta.url).href;
  document.head.appendChild(link);
}

function nodeClassName(node) {
  return node?.comfyClass || node?.type || node?.constructor?.comfyClass || "";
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

function writeWidgetValue(widget, value) {
  if (!widget) {
    return;
  }
  widget.value = value;
  if (typeof widget.callback === "function") {
    widget.callback(widget.value);
  }
}

function resetTraitOverrides(node) {
  for (const [name, value] of Object.entries(RESET_VALUES)) {
    writeWidgetValue(widgetByName(node, name), value);
  }
  node.setDirtyCanvas?.(true, true);
}

function attachResetUi(node) {
  if (node.__artsyCharacterTraitsReset) {
    return;
  }
  node.__artsyCharacterTraitsReset = true;
  loadStyles();

  const root = document.createElement("div");
  root.className = "artsy-character-traits-reset";
  stopNodeDrag(root);
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Reset";
  button.title = "Set all traits to passthrough and turn off boolean options";
  button.addEventListener("click", () => resetTraitOverrides(node));
  root.append(button);

  node.addDOMWidget("trait_reset", "ARTSY_TRAIT_RESET", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 30,
  });
  moveWidgetAfter(node, "trait_reset", "character_card");
}

function attachForNode(node) {
  if (nodeClassName(node) !== OVERRIDE_TRAITS_NODE) {
    return;
  }
  attachResetUi(node);
}

app.registerExtension({
  name: "ArtsyStages.CharacterTraits",
  async nodeCreated(node) {
    attachForNode(node);
  },
  async loadedGraphNode(node) {
    attachForNode(node);
  },
});