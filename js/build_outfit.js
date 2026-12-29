/** Build Outfit: sectioned UI with icons, color swatches, and mode-aware visibility. */

import { app } from "../../scripts/app.js";
import { hideWidget, stopNodeDrag } from "./picker_ui.js";

const BUILD_OUTFIT_NODE = "ArtsyStages_BuildOutfit";
const STYLE_ID = "artsy-stages-build-outfit-css";
const NODE_MIN_WIDTH = 320;

const MODES_FEMALE = ["one_piece", "separates", "set"];
const MODES_MALE = ["one_piece", "separates"];
const GENDERS = ["female", "male"];

const COLORS = [
  "black",
  "white",
  "red",
  "pink",
  "blue",
  "light_blue",
  "navy",
  "green",
  "purple",
  "electric_purple",
  "magenta",
  "teal",
  "cyan",
  "gold",
  "silver",
  "brown",
  "beige",
  "grey",
  "orange",
  "yellow",
  "none",
  "match_outfit",
];

const COLOR_CSS = {
  black: "#111111",
  white: "#f5f5f5",
  red: "#d32f2f",
  pink: "#f48fb1",
  blue: "#1e88e5",
  light_blue: "#81d4fa",
  navy: "#1a237e",
  green: "#43a047",
  purple: "#8e24aa",
  electric_purple: "#bf00ff",
  magenta: "#ff00aa",
  teal: "#00897b",
  cyan: "#00e5ff",
  gold: "#d4af37",
  silver: "#c0c0c0",
  brown: "#6d4c41",
  beige: "#f5f5dc",
  grey: "#9e9e9e",
  orange: "#fb8c00",
  yellow: "#fdd835",
};

const FABRICS = [
  "none",
  "cotton",
  "silk",
  "satin",
  "lace",
  "leather",
  "denim",
  "wool",
  "knit",
  "velvet",
  "mesh",
  "latex",
  "sheer",
  "sequin",
];

const FOOTWEAR_FEMALE = [
  "none",
  "heels",
  "high_heels",
  "platform_heels",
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

const HOSIERY_TYPES = [
  "none",
  "pantyhose",
  "sheer_pantyhose",
  "thighhighs",
  "stockings",
  "knee_socks",
  "ankle_socks",
  "leggings",
  "ankle_warmers",
];

const JEWELRY_EARRINGS = [
  "none",
  "stud_earrings",
  "hoop_earrings",
  "small_hoops",
  "drop_earrings",
  "dangle_earrings",
  "pearl_earrings",
  "chandelier_earrings",
  "ear_cuff",
];
const JEWELRY_NECKLACE = [
  "none",
  "choker",
  "pendant_necklace",
  "chain_necklace",
  "pearl_necklace",
  "layered_necklace",
  "statement_necklace",
  "lariat_necklace",
];
const JEWELRY_WRIST = [
  "none",
  "bracelet",
  "bangle",
  "wristband",
  "cuff_bracelet",
  "beaded_bracelet",
  "tennis_bracelet",
  "leather_wristband",
];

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
  "summer_dress",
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

const JACKETS_FEMALE = [
  "none",
  "blazer",
  "suit_jacket",
  "jacket",
  "military_jacket",
  "police_jacket",
  "cardigan",
  "coat",
  "denim_jacket",
  "leather_jacket",
];
const JACKETS_MALE = ["none", "jacket", "blazer", "coat"];

const TOPS_FEMALE = [
  "none",
  "t_shirt",
  "blouse",
  "shirt",
  "uniform_blouse",
  "sailor_collar_top",
  "crop_top",
  "tank_top",
  "camisole",
  "sweater",
  "hoodie",
  "tube_top",
  "sports_bra",
];
const TOPS_MALE = ["none", "t_shirt", "shirt", "hoodie", "sweater"];

const BOTTOMS_FEMALE = [
  "none",
  "skirt",
  "mini_skirt",
  "pleated_skirt",
  "pencil_skirt",
  "jeans",
  "trousers",
  "dress_pants",
  "shorts",
  "bike_shorts",
];
const BOTTOMS_MALE = ["none", "jeans", "trousers", "shorts", "dress_pants"];

const NECKWEAR = ["none", "neckerchief", "ribbon", "tie"];
const SET_KINDS_FEMALE = [
  "bikini",
  "lingerie",
  "cheerleader",
  "school_uniform",
  "service_uniform",
  "idol",
  "magical_girl",
];
const BIKINI_STYLES = ["classic", "sport", "string"];
const BIKINI_TOP = ["none", "bikini_top", "triangle_top", "bandeau_top"];
const BIKINI_BOTTOM = ["none", "bikini_bottom", "string_bottom", "high_waist_bottom"];
const BIKINI_COVER_UP = ["none", "sarong", "cover_up", "beach_robe"];
const LINGERIE_BRA = ["none", "bra", "lace_bra", "sports_bra", "bralette"];
const LINGERIE_BOTTOM = ["none", "panties", "thong", "boyshorts", "garter_belt"];
const LINGERIE_ROBE = ["none", "robe", "sheer_robe", "silk_robe"];
const CHEERLEADER_TOP = ["none", "crop_top", "cheerleader_top", "sports_bra"];
const CHEERLEADER_SKIRT = ["none", "pleated_skirt", "mini_skirt", "cheerleader_skirt"];
const CHEERLEADER_JACKET = ["none", "jacket", "track_jacket", "varsity_jacket"];
const SCHOOL_STYLES = ["serafuku", "blazer"];
const SERVICE_STYLES = ["military", "police", "stewardess"];
const IDOL_LAYOUTS = ["dress", "top_skirt"];
const IDOL_DRESS = ["none", "idol_dress", "mini_dress", "frilled_dress"];
const IDOL_TOP = ["none", "crop_top", "tube_top", "blouse", "idol_top"];
const IDOL_SKIRT = ["none", "mini_skirt", "pleated_skirt", "idol_skirt"];
const IDOL_JACKET = ["none", "jacket", "blazer", "cardigan"];
const MAGICAL_GIRL_DRESS = ["none", "magical_girl_dress", "frilled_dress", "princess_dress"];

function loadStyles() {
  if (document.getElementById(STYLE_ID)) {
    return;
  }
  const link = document.createElement("link");
  link.id = STYLE_ID;
  link.rel = "stylesheet";
  link.href = new URL("./build_outfit.css", import.meta.url).href;
  document.head.appendChild(link);
}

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

function setWidgetValue(node, name, value) {
  const widget = widgetByName(node, name);
  if (!widget) {
    return;
  }
  widget.value = value;
  widget.callback?.(value);
}

const GARMENT_ALIASES = {
  sundress: "summer_dress",
};
const GARMENT_LABELS = {
  summer_dress: "summer dress / short dress / sundress",
};

function canonicalGarment(value) {
  const key = String(value || "none");
  return GARMENT_ALIASES[key] || key;
}

function catalogLabel(value) {
  const key = String(value || "");
  return GARMENT_LABELS[key] || key.replaceAll("_", " ");
}

function currentGender(node) {
  return String(widgetValue(node, "gender", "female") || "female") === "male" ? "male" : "female";
}

function currentMode(node) {
  let mode = String(widgetValue(node, "mode", "separates") || "separates");
  if (currentGender(node) === "male" && mode === "set") {
    mode = "separates";
    setWidgetValue(node, "mode", mode);
  }
  return mode;
}

function hideNativeWidgets(node) {
  for (const widget of node.widgets || []) {
    if (widget.name === "outfit_ui") {
      continue;
    }
    hideWidget(widget);
  }
}

function optionList(values, selected) {
  return values
    .map((value) => {
      const chosen = String(value) === String(selected) ? " selected" : "";
      return `<option value="${value}"${chosen}>${catalogLabel(value)}</option>`;
    })
    .join("");
}

function swatchClass(color) {
  if (color === "none") {
    return "artsy-build-outfit-swatch is-none";
  }
  if (color === "match_outfit") {
    return "artsy-build-outfit-swatch is-match";
  }
  return "artsy-build-outfit-swatch";
}

function swatchStyle(color) {
  const css = COLOR_CSS[color];
  return css ? `background:${css}` : "";
}

function fieldId(node, name) {
  return `artsy-outfit-${node.id ?? "new"}-${name}`;
}

function comboRow(node, name, label, values, selected) {
  const id = fieldId(node, name);
  return `
    <div class="artsy-build-outfit-row" data-row="${name}">
      <label for="${id}">${label}</label>
      <select id="${id}" data-widget="${name}">${optionList(values, selected)}</select>
    </div>
  `;
}

function pieceRows(node, prefix, garments, garmentLabel) {
  const rawGarment = String(widgetValue(node, `${prefix}_garment`, "none") || "none");
  const garment = canonicalGarment(rawGarment);
  if (garment !== rawGarment) {
    setWidgetValue(node, `${prefix}_garment`, garment);
  }
  const color = String(widgetValue(node, `${prefix}_color`, "none") || "none");
  const fabric = String(widgetValue(node, `${prefix}_fabric`, "none") || "none");
  const hideDetails = garment === "none";
  const colorId = fieldId(node, `${prefix}_color`);
  const fabricId = fieldId(node, `${prefix}_fabric`);
  return `
    ${comboRow(node, `${prefix}_garment`, garmentLabel, garments, garment)}
    <div class="artsy-build-outfit-row" data-row="${prefix}_color" ${hideDetails ? "hidden" : ""}>
      <label for="${colorId}">color</label>
      <div class="artsy-build-outfit-color">
        <span class="${swatchClass(color)}" data-swatch="${prefix}_color" style="${swatchStyle(color)}"></span>
        <select id="${colorId}" data-widget="${prefix}_color" data-color="true">${optionList(COLORS, color)}</select>
      </div>
    </div>
    <div class="artsy-build-outfit-row" data-row="${prefix}_fabric" ${hideDetails ? "hidden" : ""}>
      <label for="${fabricId}">fabric</label>
      <select id="${fabricId}" data-widget="${prefix}_fabric">${optionList(FABRICS, fabric)}</select>
    </div>
  `;
}

function accessoryRows(node, prefix, types, typeLabel) {
  const kind = String(widgetValue(node, `${prefix}_type`, "none") || "none");
  const color = String(widgetValue(node, `${prefix}_color`, "none") || "none");
  const hideDetails = kind === "none";
  const colorId = fieldId(node, `${prefix}_color`);
  return `
    ${comboRow(node, `${prefix}_type`, typeLabel, types, kind)}
    <div class="artsy-build-outfit-row" data-row="${prefix}_color" ${hideDetails ? "hidden" : ""}>
      <label for="${colorId}">color</label>
      <div class="artsy-build-outfit-color">
        <span class="${swatchClass(color)}" data-swatch="${prefix}_color" style="${swatchStyle(color)}"></span>
        <select id="${colorId}" data-widget="${prefix}_color" data-color="true">${optionList(COLORS, color)}</select>
      </div>
    </div>
  `;
}

function sectionHtml(id, icon, title, body, hidden = false) {
  return `
    <section class="artsy-build-outfit-section" data-section="${id}" ${hidden ? "hidden" : ""}>
      <h4 class="artsy-build-outfit-heading"><span class="artsy-build-outfit-icon">${icon}</span>${title}</h4>
      ${body}
    </section>
  `;
}

function genderChoices(node) {
  const female = currentGender(node) === "female";
  return {
    modes: female ? MODES_FEMALE : MODES_MALE,
    footwear: female ? FOOTWEAR_FEMALE : FOOTWEAR_MALE,
    headwear: female ? HEADWEAR_FEMALE : HEADWEAR_MALE,
    onePiece: female ? ONE_PIECE_FEMALE : ONE_PIECE_MALE,
    jackets: female ? JACKETS_FEMALE : JACKETS_MALE,
    tops: female ? TOPS_FEMALE : TOPS_MALE,
    bottoms: female ? BOTTOMS_FEMALE : BOTTOMS_MALE,
  };
}

function mainSectionHtml(node) {
  const mode = currentMode(node);
  const choices = genderChoices(node);
  if (mode === "one_piece") {
    return sectionHtml("main", "👗", "One piece", pieceRows(node, "one_piece", choices.onePiece, "garment"));
  }
  if (mode === "set") {
    const kind = String(widgetValue(node, "set_kind", "school_uniform") || "school_uniform");
    let body = comboRow(node, "set_kind", "kind", SET_KINDS_FEMALE, kind);
    const shared = String(widgetValue(node, "set_shared_color", "navy") || "navy");
    const sharedId = fieldId(node, "set_shared_color");
    body += `
    <div class="artsy-build-outfit-row" data-row="set_shared_color">
      <label for="${sharedId}">shared</label>
      <div class="artsy-build-outfit-color">
        <span class="${swatchClass(shared)}" data-swatch="set_shared_color" style="${swatchStyle(shared)}"></span>
        <select id="${sharedId}" data-widget="set_shared_color" data-color="true">${optionList(COLORS, shared)}</select>
      </div>
    </div>`;
    if (kind === "bikini") {
      body += comboRow(node, "set_bikini_style", "style", BIKINI_STYLES, widgetValue(node, "set_bikini_style", "classic"));
      body += pieceRows(node, "set_bikini_top", BIKINI_TOP, "top");
      body += pieceRows(node, "set_bikini_bottom", BIKINI_BOTTOM, "bottom");
    } else if (kind === "lingerie") {
      body += pieceRows(node, "set_lingerie_bra", LINGERIE_BRA, "bra");
      body += pieceRows(node, "set_lingerie_bottom", LINGERIE_BOTTOM, "bottom");
    } else if (kind === "cheerleader") {
      body += pieceRows(node, "set_cheerleader_top", CHEERLEADER_TOP, "top");
      body += pieceRows(node, "set_cheerleader_skirt", CHEERLEADER_SKIRT, "skirt");
    } else if (kind === "school_uniform") {
      body += comboRow(node, "set_school_style", "style", SCHOOL_STYLES, widgetValue(node, "set_school_style", "serafuku"));
      body += pieceRows(node, "set_school_top", choices.tops, "top");
      body += pieceRows(node, "set_school_bottoms", choices.bottoms, "bottoms");
      body += pieceRows(node, "set_school_neckwear", NECKWEAR, "neckwear");
    } else if (kind === "service_uniform") {
      body += comboRow(node, "set_service_style", "style", SERVICE_STYLES, widgetValue(node, "set_service_style", "military"));
      body += pieceRows(node, "set_service_top", choices.tops, "top");
      body += pieceRows(node, "set_service_bottoms", choices.bottoms, "bottoms");
    } else if (kind === "idol") {
      const layout = String(widgetValue(node, "set_idol_layout", "dress") || "dress");
      body += comboRow(node, "set_idol_layout", "layout", IDOL_LAYOUTS, layout);
      if (layout === "dress") {
        body += pieceRows(node, "set_idol_dress", IDOL_DRESS, "dress");
      } else {
        body += pieceRows(node, "set_idol_top", IDOL_TOP, "top");
        body += pieceRows(node, "set_idol_skirt", IDOL_SKIRT, "skirt");
      }
    } else if (kind === "magical_girl") {
      body += pieceRows(node, "set_magical_girl_dress", MAGICAL_GIRL_DRESS, "dress");
    }
    return sectionHtml("main", "🎀", "Set", body);
  }
  return sectionHtml(
    "main",
    "👕",
    "Top and bottoms",
    `${pieceRows(node, "top", choices.tops, "top")}${pieceRows(node, "bottoms", choices.bottoms, "bottoms")}`,
  );
}

function jacketSectionHtml(node) {
  const mode = currentMode(node);
  const choices = genderChoices(node);
  if (mode === "one_piece") {
    return sectionHtml("jacket", "🧥", "Outerwear", pieceRows(node, "outerwear", choices.jackets, "garment"));
  }
  if (mode === "separates") {
    return sectionHtml("jacket", "🧥", "Jacket", pieceRows(node, "jacket", choices.jackets, "garment"));
  }
  const kind = String(widgetValue(node, "set_kind", "school_uniform") || "school_uniform");
  if (kind === "bikini") {
    return sectionHtml("jacket", "🧥", "Cover-up", pieceRows(node, "set_bikini_cover_up", BIKINI_COVER_UP, "garment"));
  }
  if (kind === "lingerie") {
    return sectionHtml("jacket", "🧥", "Robe", pieceRows(node, "set_lingerie_robe", LINGERIE_ROBE, "garment"));
  }
  if (kind === "cheerleader") {
    return sectionHtml("jacket", "🧥", "Jacket", pieceRows(node, "set_cheerleader_jacket", CHEERLEADER_JACKET, "garment"));
  }
  if (kind === "school_uniform") {
    const style = String(widgetValue(node, "set_school_style", "serafuku") || "serafuku");
    if (style !== "blazer") {
      return "";
    }
    return sectionHtml("jacket", "🧥", "Blazer", pieceRows(node, "set_school_blazer", choices.jackets, "garment"));
  }
  if (kind === "service_uniform") {
    const style = String(widgetValue(node, "set_service_style", "military") || "military");
    if (style === "stewardess") {
      return "";
    }
    return sectionHtml("jacket", "🧥", "Jacket", pieceRows(node, "set_service_jacket", choices.jackets, "garment"));
  }
  if (kind === "idol") {
    return sectionHtml("jacket", "🧥", "Jacket", pieceRows(node, "set_idol_jacket", IDOL_JACKET, "garment"));
  }
  return "";
}

function renderOutfitUi(node) {
  const root = node.__artsyBuildOutfitRoot;
  if (!root) {
    return;
  }
  const choices = genderChoices(node);
  const gender = currentGender(node);
  const mode = currentMode(node);
  root.innerHTML = `
    <div class="artsy-build-outfit-controls">
      ${comboRow(node, "gender", "gender", GENDERS, gender)}
      ${comboRow(node, "mode", "mode", choices.modes, mode)}
    </div>
    ${mainSectionHtml(node)}
    ${jacketSectionHtml(node)}
    ${sectionHtml("hosiery", "🧦", "Hosiery", accessoryRows(node, "hosiery", HOSIERY_TYPES, "type"))}
    ${sectionHtml("footwear", "👠", "Footwear", accessoryRows(node, "footwear", choices.footwear, "type"))}
    ${sectionHtml("headwear", "🎩", "Headwear", accessoryRows(node, "headwear", choices.headwear, "type"))}
    ${sectionHtml("earrings", "💎", "Earrings", accessoryRows(node, "earrings", JEWELRY_EARRINGS, "type"))}
    ${sectionHtml("necklace", "📿", "Necklace", accessoryRows(node, "necklace", JEWELRY_NECKLACE, "type"))}
    ${sectionHtml("wrist", "⌚", "Wrist", accessoryRows(node, "wrist", JEWELRY_WRIST, "type"))}
  `;
  bindOutfitUi(node);
  fitOutfitNode(node);
}

function updateSwatch(root, name, color) {
  const swatch = root.querySelector(`[data-swatch="${name}"]`);
  if (!swatch) {
    return;
  }
  swatch.className = swatchClass(color);
  swatch.style.cssText = swatchStyle(color);
}

function bindOutfitUi(node) {
  const root = node.__artsyBuildOutfitRoot;
  if (!root) {
    return;
  }
  for (const select of root.querySelectorAll("select[data-widget]")) {
    select.addEventListener("change", () => {
      const name = select.dataset.widget;
      setWidgetValue(node, name, select.value);
      if (select.dataset.color === "true") {
        updateSwatch(root, name, select.value);
      }
      if (
        name === "gender" ||
        name === "mode" ||
        name === "set_kind" ||
        name === "set_school_style" ||
        name === "set_service_style" ||
        name === "set_idol_layout" ||
        name.endsWith("_garment") ||
        name.endsWith("_type")
      ) {
        renderOutfitUi(node);
        return;
      }
      node.setDirtyCanvas?.(true, true);
    });
  }
}

function measureOutfitContentHeight(root) {
  if (!root) {
    return 180;
  }
  // Sum children instead of root.scrollHeight. ComfyUI stretches the DOM widget
  // to the node height, so scrollHeight grows with the node and feeds back.
  const styles = getComputedStyle(root);
  const gap = Number.parseFloat(styles.rowGap || styles.gap) || 0;
  const padding = (Number.parseFloat(styles.paddingTop) || 0) + (Number.parseFloat(styles.paddingBottom) || 0);
  const children = [...root.children].filter((child) => !child.hidden && getComputedStyle(child).display !== "none");
  let height = padding;
  children.forEach((child, index) => {
    height += child.offsetHeight;
    if (index > 0) {
      height += gap;
    }
  });
  return Math.max(180, Math.ceil(height));
}

function outfitWidgetHeight(node) {
  const root = node.__artsyBuildOutfitRoot;
  const laidOut = Boolean(root && [...root.children].some((child) => child.offsetHeight > 0));
  if (laidOut) {
    node.__artsyBuildOutfitHeight = measureOutfitContentHeight(root);
  }
  return node.__artsyBuildOutfitHeight || 180;
}

function fitOutfitNode(node) {
  const apply = () => {
    const contentHeight = outfitWidgetHeight(node);
    const width = Math.max(node.size?.[0] || 0, NODE_MIN_WIDTH);
    const computed = node.computeSize?.();
    const height = Math.max(computed?.[1] || 0, contentHeight + 48);
    if (Math.abs((node.size?.[1] || 0) - height) > 2 || (node.size?.[0] || 0) < NODE_MIN_WIDTH) {
      node.setSize?.([width, height]);
    }
    node.setDirtyCanvas?.(true, true);
  };
  apply();
  requestAnimationFrame(apply);
}

function attachOutfitUi(node) {
  if (node.__artsyBuildOutfitUi) {
    renderOutfitUi(node);
    return;
  }
  node.__artsyBuildOutfitUi = true;
  loadStyles();
  hideNativeWidgets(node);
  const root = document.createElement("div");
  root.className = "artsy-build-outfit";
  stopNodeDrag(root);
  node.__artsyBuildOutfitRoot = root;
  node.addDOMWidget("outfit_ui", "ARTSY_BUILD_OUTFIT", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => outfitWidgetHeight(node),
    getMaxHeight: () => outfitWidgetHeight(node),
  });
  renderOutfitUi(node);
  const originalConfigure = node.onConfigure;
  node.onConfigure = function (...args) {
    const result = originalConfigure?.apply(this, args);
    hideNativeWidgets(node);
    renderOutfitUi(node);
    return result;
  };
}

function attachForNode(node) {
  if (nodeClassName(node) !== BUILD_OUTFIT_NODE) {
    return;
  }
  attachOutfitUi(node);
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
