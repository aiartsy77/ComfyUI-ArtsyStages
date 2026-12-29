/** Build Outfit: hide inactive mode / set widgets; gender-filter combos. */

import { app } from "../../scripts/app.js";
import { hideWidget } from "./picker_ui.js";

const BUILD_OUTFIT_NODE = "ArtsyStages_BuildOutfit";

const MODES_FEMALE = ["one_piece", "separates", "set"];
const MODES_MALE = ["one_piece", "separates"];

const FOOTWEAR_FEMALE = [
  "none",
  "heels",
  "high_heels",
  "boots",
  "knee_boots",
  "sneakers",
  "sandals",
  "flats",
  "loafers",
  "dress_shoes",
];
const FOOTWEAR_MALE = ["none", "boots", "knee_boots", "sneakers", "sandals", "loafers", "dress_shoes"];

const HEADWEAR_FEMALE = [
  "none",
  "tiara",
  "crown",
  "cowboy_hat",
  "baseball_cap",
  "stewardess_cap",
  "police_cap",
  "military_cap",
  "sailor_hat",
  "beret",
  "sun_hat",
  "beanie",
  "headband",
  "hair_ribbon",
  "maid_headband",
  "hood_up",
  "sunglasses_on_head",
];
const HEADWEAR_MALE = HEADWEAR_FEMALE.filter((item) => item !== "tiara" && item !== "maid_headband");

const ONE_PIECE_FEMALE = [
  "none",
  "dress",
  "mini_dress",
  "midi_dress",
  "maxi_dress",
  "gown",
  "princess_dress",
  "ball_gown",
  "frilled_dress",
  "idol_dress",
  "magical_girl_dress",
  "sundress",
  "leotard",
  "high_leg_leotard",
  "bodysuit",
  "swimsuit",
  "one_piece_swimsuit",
  "romper",
  "jumpsuit",
  "robe",
  "negligee_dress",
];
const ONE_PIECE_MALE = ["none", "shirt", "robe", "jumpsuit", "wetsuit"];

function nodeClassName(node) {
  return node?.comfyClass || node?.type || node?.constructor?.comfyClass || "";
}

function widgetByName(node, name) {
  return node.widgets?.find((widget) => widget.name === name);
}

function widgetValue(node, name, fallback = "") {
  const widget = widgetByName(node, name);
  return widget ? widget.value : fallback;
}

function writeWidgetValue(node, name, value) {
  const widget = widgetByName(node, name);
  if (!widget) {
    return;
  }
  widget.value = value;
  widget.callback?.(value);
}

function rememberWidget(widget) {
  if (!widget || widget.__artsyOutfitWidgetStateSaved) {
    return;
  }
  widget.__artsyOutfitWidgetStateSaved = true;
  widget.__artsyOutfitOriginalDraw = widget.draw;
  widget.__artsyOutfitOriginalComputeSize = widget.computeSize;
  widget.__artsyOutfitOriginalHidden = Boolean(widget.hidden);
}

function setWidgetVisible(widget, visible) {
  if (!widget) {
    return;
  }
  rememberWidget(widget);
  if (!visible) {
    hideWidget(widget);
    return;
  }
  widget.hidden = widget.__artsyOutfitOriginalHidden;
  if (widget.__artsyOutfitOriginalDraw) {
    widget.draw = widget.__artsyOutfitOriginalDraw;
  } else {
    delete widget.draw;
  }
  if (widget.__artsyOutfitOriginalComputeSize) {
    widget.computeSize = widget.__artsyOutfitOriginalComputeSize;
  } else {
    delete widget.computeSize;
  }
  if (widget.element) {
    widget.element.style.display = "";
  }
}

function setWidgetHiddenByName(node, name, hidden) {
  setWidgetVisible(widgetByName(node, name), !hidden);
}

function setComboValues(widget, values) {
  if (!widget || !Array.isArray(values)) {
    return;
  }
  for (const options of [widget.options, widget._options, widget._rawOptions]) {
    if (options) {
      options.values = values;
    }
  }
  if (!values.includes(String(widget.value ?? ""))) {
    widget.value = values[0];
    widget.callback?.(widget.value);
  }
}

function pieceWidgetNames(prefix) {
  return [`${prefix}_garment`, `${prefix}_color`, `${prefix}_fabric`];
}

function hideWidgetNames(node, names) {
  for (const name of names) {
    setWidgetHiddenByName(node, name, true);
  }
}

function showWidgetNames(node, names) {
  for (const name of names) {
    setWidgetHiddenByName(node, name, false);
  }
}

const ONE_PIECE_WIDGETS = [
  ...pieceWidgetNames("one_piece"),
  ...pieceWidgetNames("outerwear"),
];

const SEPARATES_WIDGETS = [
  ...pieceWidgetNames("jacket"),
  ...pieceWidgetNames("top"),
  ...pieceWidgetNames("bottoms"),
];

const SET_BASE_WIDGETS = ["set_kind", "set_shared_color"];

const SET_KIND_WIDGETS = {
  bikini: ["set_bikini_style", ...pieceWidgetNames("set_bikini_top"), ...pieceWidgetNames("set_bikini_bottom"), ...pieceWidgetNames("set_bikini_cover_up")],
  lingerie: [
    ...pieceWidgetNames("set_lingerie_bra"),
    ...pieceWidgetNames("set_lingerie_bottom"),
    ...pieceWidgetNames("set_lingerie_robe"),
  ],
  cheerleader: [
    ...pieceWidgetNames("set_cheerleader_top"),
    ...pieceWidgetNames("set_cheerleader_skirt"),
    ...pieceWidgetNames("set_cheerleader_jacket"),
  ],
  school_uniform: [
    "set_school_style",
    ...pieceWidgetNames("set_school_top"),
    ...pieceWidgetNames("set_school_bottoms"),
    ...pieceWidgetNames("set_school_neckwear"),
    ...pieceWidgetNames("set_school_blazer"),
  ],
  service_uniform: [
    "set_service_style",
    ...pieceWidgetNames("set_service_jacket"),
    ...pieceWidgetNames("set_service_top"),
    ...pieceWidgetNames("set_service_bottoms"),
  ],
  idol: [
    "set_idol_layout",
    ...pieceWidgetNames("set_idol_dress"),
    ...pieceWidgetNames("set_idol_top"),
    ...pieceWidgetNames("set_idol_skirt"),
    ...pieceWidgetNames("set_idol_jacket"),
  ],
  magical_girl: [...pieceWidgetNames("set_magical_girl_dress")],
};

const ALL_SET_KIND_WIDGETS = Object.values(SET_KIND_WIDGETS).flat();

function currentGender(node) {
  return String(widgetValue(node, "gender", "female") || "female") === "male" ? "male" : "female";
}

function currentMode(node) {
  let mode = String(widgetValue(node, "mode", "separates") || "separates");
  if (currentGender(node) === "male" && mode === "set") {
    mode = "separates";
    writeWidgetValue(node, "mode", mode);
  }
  return mode;
}

function applyGenderCombos(node) {
  const female = currentGender(node) === "female";
  setComboValues(widgetByName(node, "mode"), female ? MODES_FEMALE : MODES_MALE);
  setComboValues(widgetByName(node, "footwear_type"), female ? FOOTWEAR_FEMALE : FOOTWEAR_MALE);
  setComboValues(widgetByName(node, "headwear_type"), female ? HEADWEAR_FEMALE : HEADWEAR_MALE);
  setComboValues(widgetByName(node, "one_piece_garment"), female ? ONE_PIECE_FEMALE : ONE_PIECE_MALE);
}

function applyModeVisibility(node) {
  const mode = currentMode(node);
  const showOnePiece = mode === "one_piece";
  const showSeparates = mode === "separates";
  const showSet = mode === "set" && currentGender(node) === "female";
  if (showOnePiece) {
    showWidgetNames(node, ONE_PIECE_WIDGETS);
  } else {
    hideWidgetNames(node, ONE_PIECE_WIDGETS);
  }
  if (showSeparates) {
    showWidgetNames(node, SEPARATES_WIDGETS);
  } else {
    hideWidgetNames(node, SEPARATES_WIDGETS);
  }
  if (showSet) {
    showWidgetNames(node, SET_BASE_WIDGETS);
  } else {
    hideWidgetNames(node, SET_BASE_WIDGETS);
    hideWidgetNames(node, ALL_SET_KIND_WIDGETS);
  }
}

function applySetKindVisibility(node) {
  if (currentMode(node) !== "set" || currentGender(node) !== "female") {
    return;
  }
  const kind = String(widgetValue(node, "set_kind", "school_uniform") || "school_uniform");
  for (const [key, names] of Object.entries(SET_KIND_WIDGETS)) {
    if (key === kind) {
      showWidgetNames(node, names);
    } else {
      hideWidgetNames(node, names);
    }
  }
  applySetSubVisibility(node, kind);
}

function applySetSubVisibility(node, kind) {
  if (kind === "school_uniform") {
    const style = String(widgetValue(node, "set_school_style", "serafuku") || "serafuku");
    const blazerWidgets = pieceWidgetNames("set_school_blazer");
    if (style === "blazer") {
      showWidgetNames(node, blazerWidgets);
    } else {
      hideWidgetNames(node, blazerWidgets);
    }
  }
  if (kind === "service_uniform") {
    const style = String(widgetValue(node, "set_service_style", "military") || "military");
    const jacketWidgets = pieceWidgetNames("set_service_jacket");
    if (style === "stewardess") {
      hideWidgetNames(node, jacketWidgets);
    } else {
      showWidgetNames(node, jacketWidgets);
    }
  }
  if (kind === "idol") {
    const layout = String(widgetValue(node, "set_idol_layout", "dress") || "dress");
    const dressWidgets = pieceWidgetNames("set_idol_dress");
    const topSkirtWidgets = [...pieceWidgetNames("set_idol_top"), ...pieceWidgetNames("set_idol_skirt")];
    const jacketWidgets = pieceWidgetNames("set_idol_jacket");
    if (layout === "dress") {
      showWidgetNames(node, dressWidgets);
      hideWidgetNames(node, topSkirtWidgets);
    } else {
      hideWidgetNames(node, dressWidgets);
      showWidgetNames(node, topSkirtWidgets);
    }
    showWidgetNames(node, jacketWidgets);
  }
}

function applyOutfitVisibility(node) {
  applyGenderCombos(node);
  applyModeVisibility(node);
  applySetKindVisibility(node);
  node.setDirtyCanvas?.(true, true);
}

const WATCH_WIDGETS = new Set([
  "gender",
  "mode",
  "set_kind",
  "set_school_style",
  "set_service_style",
  "set_idol_layout",
]);

function hookOutfitNode(node) {
  if (node.__artsyBuildOutfitUi) {
    return;
  }
  node.__artsyBuildOutfitUi = true;
  for (const widget of node.widgets || []) {
    if (!WATCH_WIDGETS.has(widget.name)) {
      continue;
    }
    const original = widget.callback;
    widget.callback = function (...args) {
      const result = original?.apply(this, args);
      applyOutfitVisibility(node);
      return result;
    };
  }
  applyOutfitVisibility(node);
}

function attachForNode(node) {
  if (nodeClassName(node) !== BUILD_OUTFIT_NODE) {
    return;
  }
  hookOutfitNode(node);
}

app.registerExtension({
  name: "ArtsyStages.BuildOutfit",
  async nodeCreated(node) {
    attachForNode(node);
  },
  async loadedGraphNode(node) {
    attachForNode(node);
  },
});