import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { fetchCardCatalog } from "./card_catalog.js";
import {
  bindFavoriteStar,
  bindFilterChips,
  bindPreviewImage,
  confirmDelete,
  createChoiceButton,
  favoriteStarHtml,
  fitCompactNode,
  hideWidget,
  openPickerDialog,
  stopNodeDrag,
  updateChoiceButton,
} from "./picker_ui.js";

const STYLE_IDS = {
  base: "artsy-stages-character-card-css",
  scene: "artsy-stages-scene-card-css",
};

const LOAD_NODES = {
  ArtsyStages_LoadPerspectiveCard: "perspective",
  ArtsyStages_LoadExpressionCard: "expression",
  ArtsyStages_LoadPoseCard: "pose",
  ArtsyStages_LoadBasePromptCard: "base_prompt",
  ArtsyStages_LoadStylePromptCard: "style_prompt",
  ArtsyStages_LoadKrea2BasePromptCard: "krea2_base_prompt",
  ArtsyStages_LoadKrea2StylePromptCard: "krea2_style_prompt",
  ArtsyStages_LoadMinimaxH3ImageBasePromptCard: "minimax_h3_image_base_prompt",
  ArtsyStages_LoadMinimaxH3ImageStylePromptCard: "minimax_h3_image_style_prompt",
  ArtsyStages_LoadGenericPerspectiveCard: "generic_perspective",
  ArtsyStages_LoadGenericExpressionCard: "generic_expression",
  ArtsyStages_LoadGenericPoseCard: "generic_pose",
};

const COMPOSE_NODE = "ArtsyStages_ComposeScene";
const COMPOSE_NATURAL_NODE = "ArtsyStages_ComposeNaturalScene";

const COMPOSE_CONFIGS = {
  [COMPOSE_NODE]: {
    cardTypes: { pose: "pose", perspective: "perspective", expression: "expression" },
    showOverride: true,
    largePosePicker: true,
  },
  [COMPOSE_NATURAL_NODE]: {
    cardTypes: { pose: "generic_pose", perspective: "generic_perspective", expression: "generic_expression" },
    showOverride: false,
    largePosePicker: true,
  },
};
const STAGE_SETTINGS_NODE = "ArtsyStages_StageSettings";
const FRAMING_KEYS = ["face", "torso", "hips", "thighs", "legs", "full_body"];

function loadStyles() {
  if (!document.getElementById(STYLE_IDS.base)) {
    const link = document.createElement("link");
    link.id = STYLE_IDS.base;
    link.rel = "stylesheet";
    link.href = new URL("./character_card_picker.css", import.meta.url).href;
    document.head.appendChild(link);
  }
  if (!document.getElementById(STYLE_IDS.scene)) {
    const link = document.createElement("link");
    link.id = STYLE_IDS.scene;
    link.rel = "stylesheet";
    link.href = new URL("./scene_cards.css", import.meta.url).href;
    document.head.appendChild(link);
  }
}

async function apiJson(path, options) {
  const response = await api.fetchApi(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}

function groupsUsingCard(catalog, card) {
  if (!card?.id) {
    return [];
  }
  return (catalog.cards || [])
    .filter((item) => item.kind === "group" && (item.members || []).includes(card.id))
    .map((item) => item.name || item.id);
}

function isGenericSceneCard(cardType) {
  return (
    cardType === "generic_pose"
    || cardType === "generic_perspective"
    || cardType === "generic_expression"
  );
}

/** Map catalog type (generic_* or illustrious) to pose / perspective / expression role. */
function sceneCardRole(cardType) {
  if (cardType === "generic_pose" || cardType === "pose") {
    return "pose";
  }
  if (cardType === "generic_perspective" || cardType === "perspective") {
    return "perspective";
  }
  if (cardType === "generic_expression" || cardType === "expression") {
    return "expression";
  }
  return cardType;
}

function cardTypeLabel(cardType) {
  if (cardType === "base_prompt" || cardType === "krea2_base_prompt" || cardType === "minimax_h3_image_base_prompt") {
    if (cardType === "krea2_base_prompt") {
      return "Krea 2 base prompt";
    }
    if (cardType === "minimax_h3_image_base_prompt") {
      return "MiniMax H3 base prompt";
    }
    return "Base prompt";
  }
  if (cardType === "style_prompt" || cardType === "krea2_style_prompt" || cardType === "minimax_h3_image_style_prompt") {
    if (cardType === "krea2_style_prompt") {
      return "Krea 2 style prompt";
    }
    if (cardType === "minimax_h3_image_style_prompt") {
      return "MiniMax H3 style prompt";
    }
    return "Style prompt";
  }
  if (sceneCardRole(cardType) === "pose") {
    return "Pose";
  }
  if (sceneCardRole(cardType) === "perspective") {
    return "Perspective";
  }
  if (sceneCardRole(cardType) === "expression") {
    return "Expression";
  }
  return cardType.charAt(0).toUpperCase() + cardType.slice(1);
}

function matchesFilter(card, keyword) {
  if (!keyword) {
    return true;
  }
  const haystack = [
    card.name,
    card.id,
    card.path,
    card.folder,
    card.filename,
    card.kind,
    card.prompt,
    card.lora,
    card.openpose,
    (card.tags || []).join(" "),
  ]
    .join(" ")
    .toLowerCase();
  return haystack.includes(keyword);
}

function badgesFor(cardType, card) {
  const badges = [];
  if (card.kind) {
    badges.push(`<span class="artsy-badge">${card.kind}</span>`);
  }
  if (card.kind === "group") {
    badges.push(`<span class="artsy-badge">${card.member_count || 0} members</span>`);
  }
  const role = sceneCardRole(cardType);
  if (role === "perspective" && card.kind !== "group") {
    if (card.visible?.front) {
      badges.push(`<span class="artsy-badge">front</span>`);
    }
    if (card.visible?.rear) {
      badges.push(`<span class="artsy-badge">rear</span>`);
    }
    if (card.zoom) {
      badges.push(`<span class="artsy-badge">zoom ${card.zoom}</span>`);
    }
  }
  if (role === "pose" && !isGenericSceneCard(cardType) && card.override_perspective) {
    badges.push(`<span class="artsy-badge override">overrides view</span>`);
  }
  return badges.join("");
}

function thumbnailHtml(card, openposeConfigured) {
  if (!openposeConfigured || !card.openpose) {
    return `<div></div>`;
  }
  const src = api.apiURL(`/artsy_stages/openpose/image?path=${encodeURIComponent(card.openpose)}`);
  return `<img class="thumb" alt="" src="${src}" />`;
}

function folderOptions(folders) {
  return ["", ...(folders || [])]
    .filter((value, index, all) => all.indexOf(value) === index)
    .map((value) => `<option value="${value}">${value || "(cards root)"}</option>`)
    .join("");
}

function emptyCard(cardType, kind) {
  const role = sceneCardRole(cardType);
  if (kind === "group") {
    return { id: "", name: "", kind: "group", members: [], tags: [], notes: "" };
  }
  if (isGenericSceneCard(cardType)) {
    if (role === "perspective") {
      return {
        id: "",
        name: "",
        kind: "view",
        prompt: "",
        zoom: 4,
        facing: "front",
        visible: { front: true, rear: false },
        framing: { face: false, torso: true, hips: true, thighs: false, legs: false, full_body: false },
        tags: [],
        notes: "",
      };
    }
    return { id: "", name: "", kind: "prompt", prompt: "", tags: [], notes: "" };
  }
  if (role === "perspective") {
    return {
      id: "",
      name: "",
      kind: "view",
      prompt: "",
      zoom: 4,
      facing: "front",
      visible: { front: true, rear: false },
      framing: { face: false, torso: true, hips: true, thighs: false, legs: false, full_body: false },
      tags: [],
      notes: "",
    };
  }
  if (role === "expression" || cardType === "style_prompt") {
    return { id: "", name: "", kind: "prompt", prompt: "", tags: [], notes: "" };
  }
  if (cardType === "base_prompt") {
    return { id: "", name: "", kind: kind || "image", prompt: "", tags: [], notes: "" };
  }
  return {
    id: "",
    name: "",
    kind: kind || "prompt",
    prompt: "",
    lora: "",
    trigger: "",
    openpose: "",
    override_perspective: false,
    zoom: 0,
    visible: { front: false, rear: false },
    framing: { face: false, torso: false, hips: false, thighs: false, legs: false, full_body: false },
    tags: [],
    notes: "",
  };
}

function kindsFor(cardType) {
  const role = sceneCardRole(cardType);
  if (role === "perspective") {
    return ["view", "group"];
  }
  if (role === "expression") {
    return ["prompt", "group"];
  }
  if (cardType === "style_prompt") {
    return ["prompt"];
  }
  if (cardType === "base_prompt") {
    return ["image", "face", "negative", "eye"];
  }
  if (role === "pose" && isGenericSceneCard(cardType)) {
    return ["prompt", "group"];
  }
  return ["prompt", "lora", "openpose", "group"];
}

function collectForm(editor, cardType) {
  const kind = editor.querySelector('[name="kind"]').value;
  const card = emptyCard(cardType, kind);
  card.id = editor.querySelector('[name="id"]').value.trim();
  card.name = editor.querySelector('[name="name"]').value.trim();
  card.kind = kind;
  card.tags = editor
    .querySelector('[name="tags"]')
    .value.split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  card.notes = editor.querySelector('[name="notes"]').value;
  if (kind === "group") {
    card.members = [...editor.querySelectorAll('[name="member"]:checked')].map((input) => input.value);
    return card;
  }
  card.prompt = editor.querySelector('[name="prompt"]').value;
  const role = sceneCardRole(cardType);
  if (role === "perspective") {
    card.zoom = Number(editor.querySelector('[name="zoom"]').value || 4);
    card.facing = editor.querySelector('[name="facing"]').value;
    card.visible.front = editor.querySelector('[name="visible_front"]').checked;
    card.visible.rear = editor.querySelector('[name="visible_rear"]').checked;
    for (const key of FRAMING_KEYS) {
      card.framing[key] = editor.querySelector(`[name="framing_${key}"]`).checked;
    }
  }
  if (role === "pose" && !isGenericSceneCard(cardType)) {
    card.lora = editor.querySelector('[name="lora"]').value;
    card.trigger = editor.querySelector('[name="trigger"]').value;
    card.openpose = editor.querySelector('[name="openpose"]').value;
    card.override_perspective = editor.querySelector('[name="override_perspective"]').checked;
    card.zoom = Number(editor.querySelector('[name="zoom"]').value || 0);
    card.visible.front = editor.querySelector('[name="visible_front"]').checked;
    card.visible.rear = editor.querySelector('[name="visible_rear"]').checked;
    for (const key of FRAMING_KEYS) {
      card.framing[key] = editor.querySelector(`[name="framing_${key}"]`).checked;
    }
  }
  return card;
}

function renderFormFields(cardType, card, catalog) {
  const kind = card.kind || kindsFor(cardType)[0];
  const kindOptions = kindsFor(cardType)
    .map((value) => `<option value="${value}" ${value === kind ? "selected" : ""}>${value}</option>`)
    .join("");
  const memberChoices = (catalog.cards || [])
    .filter((item) => item.kind && item.kind !== "group" && item.id)
    .map((item) => {
      const checked = (card.members || []).includes(item.id) ? "checked" : "";
      return `<label><input type="checkbox" name="member" value="${item.id}" ${checked} /> ${item.name || item.id} <span class="path">${item.id}</span></label>`;
    })
    .join("");
  const framingBoxes = FRAMING_KEYS.map((key) => {
    const checked = card.framing?.[key] ? "checked" : "";
    return `<label class="inline"><input type="checkbox" name="framing_${key}" ${checked} /> ${key.replace("_", " ")}</label>`;
  }).join("");
  let extra = "";
  if (kind === "group") {
    extra = `
      <label>Members
        <input type="search" name="member_filter" placeholder="Filter members" />
      </label>
      <div class="artsy-members">${memberChoices || "<div class='hint'>Create non-group cards first.</div>"}</div>
    `;
  } else {
    const promptClass = cardType === "base_prompt" ? "artsy-base-prompt" : "artsy-notes";
    const promptHint = isGenericSceneCard(cardType)
      ? `<div class="hint">Natural-language phrase for ${cardTypeLabel(cardType).toLowerCase()} cards in Compose Scene (Natural Language).</div>`
      : "";
    extra = `<label>Prompt<textarea name="prompt" class="${promptClass}"></textarea></label>${promptHint}`;
    if (cardType === "base_prompt") {
      extra += kind === "negative" || kind === "eye"
        ? `<div class="hint">Use &lt;extra_neg&gt; where character and clothing extra negatives should be inserted. Eye cards should stay shorter than full-image negative cards.</div>`
        : `<div class="hint">Use placeholders such as &lt;character&gt;, &lt;expression&gt;, and &lt;pose&gt;. Face cards should use a shorter template than full-image cards. LoRA tags belong on cards and style strings, not in the CLIP prompt.</div>`;
    }
    const role = sceneCardRole(cardType);
    if (role === "perspective") {
      extra += `
        <div class="artsy-form-grid">
          <label>Facing
            <select name="facing">
              <option value="front">front</option>
              <option value="rear">rear</option>
              <option value="side">side</option>
              <option value="three_quarter">three_quarter</option>
            </select>
          </label>
          <label>Zoom
            <input name="zoom" type="number" min="1" max="5" />
          </label>
        </div>
        <div class="artsy-check-row">
          <label class="inline"><input type="checkbox" name="visible_front" /> Visible front</label>
          <label class="inline"><input type="checkbox" name="visible_rear" /> Visible rear</label>
        </div>
        <div class="artsy-flag-grid">${framingBoxes}</div>
      `;
    }
    if (role === "pose" && !isGenericSceneCard(cardType)) {
      extra += `
        <div class="artsy-form-grid">
          <label>LoRA<input name="lora" /></label>
          <label>Trigger<input name="trigger" /></label>
        </div>
        <label>OpenPose image<input name="openpose" placeholder="folder/image.png" /></label>
        <label>Zoom (0 = inherit)<input name="zoom" type="number" min="0" max="5" /></label>
        <label class="inline"><input type="checkbox" name="override_perspective" /> Override perspective</label>
        <div class="notice">Visibility and framing are used when this pose overrides perspective.</div>
        <div class="artsy-check-row">
          <label class="inline"><input type="checkbox" name="visible_front" /> Visible front</label>
          <label class="inline"><input type="checkbox" name="visible_rear" /> Visible rear</label>
        </div>
        <div class="artsy-flag-grid">${framingBoxes}</div>
      `;
    }
  }
  return `
    <div class="artsy-form-grid">
      <label>Id<input name="id" /></label>
      <label>Name<input name="name" /></label>
    </div>
    <label>Kind<select name="kind">${kindOptions}</select></label>
    ${extra}
    <label>Tags<input name="tags" placeholder="comma,separated,tags" /></label>
    <label>Notes<textarea name="notes" class="artsy-notes"></textarea></label>
  `;
}

function fillForm(editor, cardType, card) {
  const setValue = (name, value) => {
    const field = editor.querySelector(`[name="${name}"]`);
    if (field) {
      field.value = value ?? "";
    }
  };
  const setChecked = (name, value) => {
    const field = editor.querySelector(`[name="${name}"]`);
    if (field) {
      field.checked = Boolean(value);
    }
  };
  setValue("id", card.id || "");
  setValue("name", card.name || "");
  setValue("kind", card.kind || kindsFor(cardType)[0]);
  setValue("prompt", card.prompt || "");
  setValue("tags", (card.tags || []).join(", "));
  setValue("notes", card.notes || "");
  setValue("lora", card.lora || "");
  setValue("trigger", card.trigger || "");
  setValue("openpose", card.openpose || "");
  setValue("zoom", card.zoom ?? (sceneCardRole(cardType) === "perspective" ? 4 : 0));
  setValue("facing", card.facing || "front");
  setChecked("override_perspective", card.override_perspective);
  setChecked("visible_front", card.visible?.front);
  setChecked("visible_rear", card.visible?.rear);
  for (const key of FRAMING_KEYS) {
    setChecked(`framing_${key}`, card.framing?.[key]);
  }
  const promptField = editor.querySelector('[name="prompt"]');
  if (promptField) {
    promptField.value = card.prompt || "";
  }
}

function openEditor({ cardType, title, path, folder, filename, card, yamlText, catalog, overwrite, onSaved }) {
  const backdrop = document.createElement("div");
  backdrop.className = "artsy-modal-backdrop artsy-editor-backdrop";
  const editor = document.createElement("div");
  editor.className = "artsy-editor";
  stopNodeDrag(editor);
  editor.innerHTML = `
    <h3>${title}</h3>
    <div class="artsy-editor-path">
      <label>Folder
        <select name="folder">${folderOptions(catalog.folders)}</select>
      </label>
      <label>New folder
        <input name="new_folder" placeholder="optional/subfolder" />
      </label>
      <label>Filename
        <input name="filename" placeholder="${cardType}.yaml" />
      </label>
    </div>
    <div class="artsy-editor-tabs">
      <button type="button" class="active" data-tab="form">Form</button>
      <button type="button" data-tab="yaml">YAML</button>
    </div>
    <div class="artsy-form-pane"></div>
    <label class="artsy-yaml-label artsy-yaml-pane" hidden>YAML
      <textarea class="artsy-yaml" spellcheck="false"></textarea>
    </label>
    <div class="hint">Form is the default editor. YAML can be pasted or bulk-edited. Subfolders are created as needed.</div>
    <div class="error" hidden></div>
    <div class="artsy-editor-actions">
      <button type="button" class="primary" data-action="save">Save</button>
      <button type="button" data-action="cancel">Cancel</button>
    </div>
  `;

  const folderSelect = editor.querySelector('[name="folder"]');
  const newFolderInput = editor.querySelector('[name="new_folder"]');
  const filenameInput = editor.querySelector('[name="filename"]');
  const yamlInput = editor.querySelector(".artsy-yaml");
  const formPane = editor.querySelector(".artsy-form-pane");
  const yamlPane = editor.querySelector(".artsy-yaml-pane");
  const errorBox = editor.querySelector(".error");
  let currentCard = card || emptyCard(cardType);
  let activeTab = "form";

  folderSelect.value = folder || "";
  filenameInput.value = filename || "";
  yamlInput.value = yamlText || "";
  if (overwrite) {
    filenameInput.disabled = true;
    folderSelect.disabled = true;
    newFolderInput.disabled = true;
  }

  const renderForm = () => {
    formPane.innerHTML = renderFormFields(cardType, currentCard, catalog);
    fillForm(editor, cardType, currentCard);
    const kindSelect = formPane.querySelector('[name="kind"]');
    kindSelect.addEventListener("change", () => {
      currentCard = collectForm(editor, cardType);
      currentCard.kind = kindSelect.value;
      if (currentCard.kind !== "group") {
        currentCard = { ...emptyCard(cardType, currentCard.kind), ...currentCard, kind: currentCard.kind };
      }
      renderForm();
    });
    const memberFilter = formPane.querySelector('[name="member_filter"]');
    if (memberFilter) {
      memberFilter.addEventListener("input", () => {
        const keyword = memberFilter.value.trim().toLowerCase();
        for (const label of formPane.querySelectorAll(".artsy-members label")) {
          label.style.display = label.textContent.toLowerCase().includes(keyword) ? "" : "none";
        }
      });
    }
  };

  const setTab = async (tab) => {
    errorBox.hidden = true;
    try {
      if (tab === "yaml" && activeTab === "form") {
        currentCard = collectForm(editor, cardType);
        const preview = await apiJson(`/artsy_stages/scene_cards/${cardType}/preview`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ card: currentCard }),
        });
        yamlInput.value = preview.yaml || "";
        currentCard = preview.card || currentCard;
      } else if (tab === "form" && activeTab === "yaml") {
        const preview = await apiJson(`/artsy_stages/scene_cards/${cardType}/preview`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ yaml: yamlInput.value }),
        });
        currentCard = preview.card || currentCard;
        renderForm();
      }
      activeTab = tab;
      formPane.hidden = tab !== "form";
      yamlPane.hidden = tab !== "yaml";
      editor.querySelector('[data-tab="form"]').classList.toggle("active", tab === "form");
      editor.querySelector('[data-tab="yaml"]').classList.toggle("active", tab === "yaml");
    } catch (error) {
      errorBox.hidden = false;
      errorBox.textContent = error.message;
    }
  };

  renderForm();
  editor.querySelector('[data-tab="form"]').onclick = () => setTab("form");
  editor.querySelector('[data-tab="yaml"]').onclick = () => setTab("yaml");

  const close = () => backdrop.remove();
  editor.querySelector('[data-action="cancel"]').onclick = close;
  backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop) {
      close();
    }
  });

  editor.querySelector('[data-action="save"]').onclick = async () => {
    errorBox.hidden = true;
    const chosenFolder = (newFolderInput.value || folderSelect.value || "").trim();
    try {
      const payload = overwrite
        ? { path, overwrite: true }
        : { folder: chosenFolder, filename: filenameInput.value, overwrite: false };
      if (activeTab === "yaml") {
        payload.yaml = yamlInput.value;
      } else {
        payload.card = collectForm(editor, cardType);
      }
      const saved = await apiJson(`/artsy_stages/scene_cards/${cardType}/item`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      close();
      onSaved(saved.path, saved.card);
    } catch (error) {
      errorBox.hidden = false;
      errorBox.textContent = error.message;
    }
  };

  backdrop.appendChild(editor);
  document.body.appendChild(backdrop);
}

function choiceDetail(card, fallback) {
  if (!card) {
    return fallback || "";
  }
  return card.id || card.path || fallback || "";
}

function attachScenePicker(node, cardType, options = {}) {
  const widgetName = options.widgetName || "card";
  const selectBy = options.selectBy || "path";
  const headless = Boolean(options.headless);
  const allowEmpty = Boolean(options.allowEmpty);
  if (node[`__artsyScenePicker_${widgetName}`]) {
    return node[`__artsyScenePicker_${widgetName}`];
  }
  loadStyles();

  const valueWidget = node.widgets?.find((widget) => widget.name === widgetName);
  hideWidget(valueWidget);

  let catalog = { cards: [], folders: [], template: {}, template_yaml: "", directory: "", configured_path: "", config_file: "" };
  let pickerOpen = false;
  let choiceButton = options.choiceButton || null;

  if (!headless && !choiceButton) {
    const root = document.createElement("div");
    root.className = "artsy-card-choice-host";
    stopNodeDrag(root);
    choiceButton = createChoiceButton();
    root.appendChild(choiceButton);
    node.addDOMWidget(`${widgetName}_picker`, "ARTSY_SCENE_CARD_PICKER", root, {
      serialize: false,
      hideOnZoom: false,
      getMinHeight: () => 46,
    });
    if (options.fit !== false) {
      fitCompactNode(node, 320, 90, 540);
    }
  }

  const selectedValue = () => (valueWidget ? String(valueWidget.value || "") : "");
  const selectedCard = () =>
    (catalog.cards || []).find((card) => (selectBy === "id" ? card.id : card.path) === selectedValue());

  const renderChoice = () => {
    if (!choiceButton) {
      return;
    }
    const current = selectedCard();
    const showChoiceDetail = options.showChoiceDetail !== false;
    updateChoiceButton(choiceButton, {
      name: current?.name || current?.filename || selectedValue(),
      detail: showChoiceDetail ? choiceDetail(current, selectedValue()) : "",
      emptyName: allowEmpty ? "None" : `No ${cardTypeLabel(cardType).toLowerCase()} selected`,
      emptyDetail: allowEmpty ? "No style prompt phrase" : "Click to choose, filter, or manage cards",
    });
    if (options.onChoiceRender) {
      options.onChoiceRender(choiceButton, current || null);
    }
  };

  const setSelected = (card, modal) => {
    if (valueWidget) {
      valueWidget.value = card ? (selectBy === "id" ? card.id : card.path) : "";
    }
    node.setDirtyCanvas(true, true);
    renderChoice();
    if (modal) {
      modal.render();
    }
    if (options.onChange) {
      options.onChange(card || null, catalog);
    }
  };

  const refreshCatalog = async (modal, { refresh = false } = {}) => {
    catalog = await fetchCardCatalog(`/artsy_stages/scene_cards/${cardType}`, apiJson, {
      includeTemplate: refresh || !catalog.template_yaml,
      refresh,
    });
    if (!allowEmpty && !selectedValue() && catalog.cards?.length) {
      setSelected(catalog.cards[0], modal);
      return catalog;
    }
    renderChoice();
    if (modal) {
      modal.render();
    }
    if (options.onChange) {
      options.onChange(selectedCard() || null, catalog);
    }
    return catalog;
  };

  const openModal = () => {
    if (pickerOpen) {
      return;
    }
    pickerOpen = true;
    const { picker, close: closeModal } = openPickerDialog({
      title: `Select ${cardTypeLabel(cardType).toLowerCase()} card`,
      dialogClass: cardType === "pose" || cardType === "generic_pose" ? "artsy-picker-dialog-large" : "",
      onClose: () => {
        pickerOpen = false;
      },
    });

    picker.innerHTML = `
      <div class="artsy-card-toolbar">
        <input type="search" placeholder="Filter ${cardType} cards" />
        <button type="button" data-action="favorites" title="Show favorites only">★</button>
        <button type="button" data-action="refresh" title="Refresh">↻</button>
      </div>
      ${cardType === "pose" ? `
      <div class="artsy-filter-chips" data-role="kind-filters">
        <button type="button" data-filter="">All</button>
        <button type="button" data-filter="prompt">Prompt</button>
        <button type="button" data-filter="lora">LoRA</button>
        <button type="button" data-filter="openpose">OpenPose</button>
      </div>` : ""}
      ${cardType === "generic_pose" ? `
      <div class="artsy-filter-chips" data-role="kind-filters">
        <button type="button" data-filter="">All</button>
        <button type="button" data-filter="prompt">Prompt</button>
        <button type="button" data-filter="group">Group</button>
      </div>` : ""}
      <div class="artsy-card-actions">
        <button type="button" class="primary" data-action="new">New card</button>
        <button type="button" data-action="edit">Edit selected</button>
        <button type="button" class="danger" data-action="delete">Delete selected</button>
      </div>
      <div class="artsy-card-list"></div>
      <div class="artsy-card-status">No card selected</div>
    `;
    picker.classList.add("artsy-scene-picker");
    if (cardType === "pose" || cardType === "generic_pose") {
      picker.classList.add("artsy-pose-picker");
    }

    const filterInput = picker.querySelector('input[type="search"]');
    const listEl = picker.querySelector(".artsy-card-list");
    const statusEl = picker.querySelector(".artsy-card-status");
    const favoritesButton = picker.querySelector('[data-action="favorites"]');
    let favoritesOnly = false;
    let kindFilter = "";
    const modal = { render: () => render() };
    if (cardType === "pose" || cardType === "generic_pose") {
      bindFilterChips(picker.querySelector('[data-role="kind-filters"]'), {
        value: kindFilter,
        onChange: (next) => {
          kindFilter = next;
          render();
        },
      });
    }

    const renderEmpty = () => {
      listEl.innerHTML = "";
      const empty = document.createElement("div");
      empty.className = "artsy-empty";
      empty.innerHTML = [
        `No ${cardType} cards found.`,
        "",
        "Configure the cards folder in:",
        `<code>${catalog.config_file || "config.yaml"}</code>`,
        "",
        `Set paths.${cardType === "base_prompt" ? "base_prompt_cards" : cardType === "style_prompt" ? "style_prompt_cards" : cardType + "_cards"}, then add .yaml/.yml cards or click <b>New card</b>.`,
        `Current setting: <code>${catalog.configured_path || ""}</code>`,
        `Resolved folder: <code>${catalog.directory || ""}</code>`,
      ].join("<br>");
      listEl.appendChild(empty);
    };

    const render = () => {
      const keyword = filterInput.value.trim().toLowerCase();
      const cards = (catalog.cards || []).filter((card) => {
        if (favoritesOnly && !card.favorite) {
          return false;
        }
        if (kindFilter && card.kind !== kindFilter) {
          return false;
        }
        return matchesFilter(card, keyword);
      });
      const showNone = allowEmpty && (!keyword || "none".includes(keyword) || "no style prompt".includes(keyword));
      if (!(catalog.cards || []).length) {
        renderEmpty();
        if (showNone) {
          const noneRow = document.createElement("div");
          noneRow.className = "artsy-card-row" + (!selectedValue() ? " selected" : "");
          noneRow.innerHTML = `
            <div></div>
            <div></div>
            <div class="meta">
              <div class="name">None</div>
              <div class="path">No style prompt phrase</div>
            </div>
            <div class="path">none</div>
          `;
          noneRow.addEventListener("click", () => setSelected(null, modal));
          noneRow.addEventListener("dblclick", () => {
            setSelected(null, modal);
            closeModal();
          });
          listEl.prepend(noneRow);
        }
      } else if (!cards.length && !showNone) {
        listEl.innerHTML = `<div class="artsy-empty">No cards match this filter.</div>`;
      } else {
        listEl.innerHTML = "";
        if (showNone) {
          const noneRow = document.createElement("div");
          noneRow.className = "artsy-card-row" + (!selectedValue() ? " selected" : "");
          noneRow.innerHTML = `
            <div></div>
            <div></div>
            <div class="meta">
              <div class="name">None</div>
              <div class="path">No style prompt phrase</div>
            </div>
            <div class="path">none</div>
          `;
          noneRow.addEventListener("click", () => setSelected(null, modal));
          noneRow.addEventListener("dblclick", () => {
            setSelected(null, modal);
            closeModal();
          });
          listEl.appendChild(noneRow);
        }
        for (const card of cards) {
          const row = document.createElement("div");
          const selected = (selectBy === "id" ? card.id : card.path) === selectedValue();
          row.className = "artsy-card-row" + (selected ? " selected" : "");
          const preview = card.kind === "group"
            ? `${card.member_count || 0} members`
            : ((card.prompt || "").split("\n").find((line) => line.trim()) || card.path);
          row.innerHTML = `
            ${favoriteStarHtml(card.favorite)}
            ${thumbnailHtml(card, catalog.openpose_configured)}
            <div class="meta">
              <div class="name">${card.name || card.filename}</div>
              <div class="path">${preview}${card.error ? " — " + card.error : ""}</div>
              <div class="artsy-badge-row">${badgesFor(cardType, card)}</div>
            </div>
            <div class="path">${card.id || ""}</div>
          `;
          row.addEventListener("click", () => setSelected(card, modal));
          row.addEventListener("dblclick", () => {
            setSelected(card, modal);
            closeModal();
          });
          bindFavoriteStar(row.querySelector(".star"), card, {
            toggle: (_card, favorite) => apiJson(`/artsy_stages/scene_cards/${cardType}/favorite`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ path: card.path, favorite }),
            }),
            onChanged: () => modal.render(),
            onError: (error) => {
              statusEl.textContent = error.message;
            },
          });
          bindPreviewImage(row.querySelector("img.thumb"), {
            title: card.name || card.filename || "OpenPose preview",
          });
          listEl.appendChild(row);
        }
        const selectedRow = listEl.querySelector(".artsy-card-row.selected");
        if (selectedRow) {
          selectedRow.scrollIntoView({ block: "nearest" });
        }
      }
      const current = selectedCard();
      statusEl.textContent = current
        ? `Selected: ${current.name || current.filename} (${current.id || current.path})`
        : selectedValue()
          ? `Selected: ${selectedValue()}`
          : "No card selected";
    };

    filterInput.addEventListener("input", render);
    favoritesButton.addEventListener("click", () => {
      favoritesOnly = !favoritesOnly;
      favoritesButton.classList.toggle("primary", favoritesOnly);
      render();
    });
    picker.querySelector('[data-action="refresh"]').addEventListener("click", () => {
      refreshCatalog(modal, { refresh: true }).catch((error) => {
        statusEl.textContent = error.message;
      });
    });
    picker.querySelector('[data-action="new"]').addEventListener("click", () => {
      const filename = `new_${cardType}.yaml`;
      openEditor({
        cardType,
        title: `New ${cardTypeLabel(cardType).toLowerCase()} card`,
        path: "",
        folder: "",
        filename,
        card: catalog.template || emptyCard(cardType),
        yamlText: catalog.template_yaml || "",
        catalog,
        overwrite: false,
        onSaved: async (path) => {
          await refreshCatalog(modal, { refresh: true });
          const created = (catalog.cards || []).find((card) => card.path === path);
          if (created) {
            setSelected(created, modal);
          }
        },
      });
    });
    picker.querySelector('[data-action="edit"]').addEventListener("click", async () => {
      const current = selectedCard();
      if (!current) {
        statusEl.textContent = "Select a card to edit.";
        return;
      }
      try {
        const item = await apiJson(
          `/artsy_stages/scene_cards/${cardType}/item?path=${encodeURIComponent(current.path)}`,
        );
        const parts = current.path.split("/");
        const filename = parts.pop();
        openEditor({
          cardType,
          title: `Edit ${cardTypeLabel(cardType).toLowerCase()} card`,
          path: current.path,
          folder: parts.join("/"),
          filename,
          card: item.card || current,
          yamlText: item.yaml || "",
          catalog,
          overwrite: true,
          onSaved: async () => {
            await refreshCatalog(modal, { refresh: true });
          },
        });
      } catch (error) {
        statusEl.textContent = error.message;
      }
    });
    picker.querySelector('[data-action="delete"]').addEventListener("click", async () => {
      const current = selectedCard();
      if (!current) {
        statusEl.textContent = "Select a card to delete.";
        return;
      }
      const usedBy = groupsUsingCard(catalog, current);
      const label = `${current.name || current.filename} (${current.path})`;
      let message = `This removes ${label} from disk. This cannot be undone.`;
      if (usedBy.length) {
        message += ` It is still listed in: ${usedBy.join(", ")}.`;
      }
      const confirmed = await confirmDelete({
        title: `Delete ${cardTypeLabel(cardType).toLowerCase()} card?`,
        message,
      });
      if (!confirmed) {
        return;
      }
      try {
        await apiJson(`/artsy_stages/scene_cards/${cardType}/delete`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path: current.path }),
        });
        setSelected(null, modal);
        await refreshCatalog(modal, { refresh: true });
      } catch (error) {
        statusEl.textContent = error.message;
      }
    });

    if (catalog.cards?.length) {
      render();
    } else {
      listEl.innerHTML = `<div class="artsy-empty">Loading ${cardType} cards…</div>`;
      statusEl.textContent = `Loading ${cardType} cards…`;
      refreshCatalog(modal, { refresh: false }).catch((error) => {
        statusEl.textContent = error.message;
        renderEmpty();
      });
    }
    filterInput.focus();
  };

  if (choiceButton) {
    choiceButton.addEventListener("click", openModal);
  }

  const picker = { refresh: refreshCatalog, selectedCard, setSelected, getCatalog: () => catalog, openModal, renderChoice };
  node[`__artsyScenePicker_${widgetName}`] = picker;

  renderChoice();
  refreshCatalog(null, { refresh: false }).catch((error) => {
    if (choiceButton) {
      updateChoiceButton(choiceButton, {
        name: "Could not load cards",
        detail: error.message,
      });
    }
  });
  return picker;
}

function attachCompose(node, config) {
  if (node.__artsyCompose) {
    return;
  }
  node.__artsyCompose = true;
  const cardTypes = config?.cardTypes || COMPOSE_CONFIGS[COMPOSE_NODE].cardTypes;
  const showOverride = config?.showOverride !== false;
  loadStyles();
  for (const name of ["pose", "perspective", "expression", "extra"]) {
    hideWidget(node.widgets?.find((widget) => widget.name === name));
  }

  const root = document.createElement("div");
  root.className = "artsy-compose";
  stopNodeDrag(root);
  root.innerHTML = `
    <div class="artsy-compose-selected">
      <button type="button" class="artsy-card-choice" data-slot="pose">
        <span class="artsy-card-choice-text"><span class="name">Pose: none</span><span class="path">Click to choose</span></span>
        <span class="artsy-card-choice-caret" aria-hidden="true">▾</span>
      </button>
      <button type="button" class="artsy-card-choice" data-slot="perspective">
        <span class="artsy-card-choice-text"><span class="name">Perspective: none</span><span class="path">Click to choose</span></span>
        <span class="artsy-card-choice-caret" aria-hidden="true">▾</span>
      </button>
      <button type="button" class="artsy-card-choice" data-slot="expression">
        <span class="artsy-card-choice-text"><span class="name">Expression: none</span><span class="path">Click to choose</span></span>
        <span class="artsy-card-choice-caret" aria-hidden="true">▾</span>
      </button>
    </div>
    <div class="notice" data-role="override" hidden${showOverride ? "" : ' style="display:none"'}>This pose overrides perspective. The camera prompt will come from the pose, but the selected perspective stays in the combo.</div>
    <label>Extra prompt
      <input data-role="extra" placeholder="optional extra prompt" />
    </label>
    <div class="artsy-card-status" data-role="combo">Combo: —</div>
  `;

  const extraInput = root.querySelector('[data-role="extra"]');
  const comboEl = root.querySelector('[data-role="combo"]');
  const overrideEl = root.querySelector('[data-role="override"]');
  const extraWidget = node.widgets?.find((widget) => widget.name === "extra");
  extraInput.value = extraWidget ? String(extraWidget.value || "") : "";

  const widgetValue = (name) => {
    const widget = node.widgets?.find((item) => item.name === name);
    return widget ? String(widget.value || "") : "";
  };

  const updateSummary = () => {
    for (const slotName of ["pose", "perspective", "expression"]) {
      const catalogType = cardTypes[slotName];
      const slot = root.querySelector(`[data-slot="${slotName}"]`);
      const picker = node[`__artsyScenePicker_${slotName}`];
      const card = picker?.selectedCard();
      updateChoiceButton(slot, {
        name: card
          ? `${cardTypeLabel(catalogType)}: ${card.name || card.id}`
          : `${cardTypeLabel(catalogType)}: ${widgetValue(slotName) || "none"}`,
        detail: card ? "" : "Click to choose, filter, or manage cards",
      });
      slot.classList.toggle(
        "dimmed",
        showOverride
          && slotName === "perspective"
          && Boolean(node.__artsyScenePicker_pose?.selectedCard()?.override_perspective),
      );
    }
    const poseCard = node.__artsyScenePicker_pose?.selectedCard();
    overrideEl.hidden = !showOverride || !poseCard?.override_perspective;
    const extra = extraInput.value.trim();
    const combo = `${widgetValue("pose")};${widgetValue("perspective")};${widgetValue("expression")}${extra ? ";" + extra : ""}`;
    comboEl.textContent = `Combo: ${combo}`;
    if (extraWidget) {
      extraWidget.value = extraInput.value;
    }
    node.setDirtyCanvas(true, true);
  };

  extraInput.addEventListener("input", updateSummary);

  for (const slotName of ["pose", "perspective", "expression"]) {
    const catalogType = cardTypes[slotName];
    const slot = root.querySelector(`[data-slot="${slotName}"]`);
    attachScenePicker(node, catalogType, {
      widgetName: slotName,
      selectBy: "id",
      headless: true,
      choiceButton: slot,
      showChoiceDetail: false,
      onChange: updateSummary,
    });
  }

  node.addDOMWidget("scene_compose", "ARTSY_SCENE_COMPOSE", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 210,
  });
  fitCompactNode(node, 360, 260, 720);
  updateSummary();
}

function nodeClassName(node) {
  return node?.comfyClass || node?.type || node?.constructor?.comfyClass || "";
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

function attachStageSettingsStylePrompt(node) {
  attachScenePicker(node, "style_prompt", {
    widgetName: "style_prompt",
    selectBy: "path",
    allowEmpty: true,
    fit: false,
  });
  moveWidgetAfter(node, "style_prompt_picker", "style_prompt");
  const width = Math.max(node.size?.[0] || 0, 400);
  const height = Math.max(node.size?.[1] || 0, 780);
  node.setSize([width, height]);
  if (!node.__artsyStageStylePromptUi) {
    node.__artsyStageStylePromptUi = true;
    const originalConfigure = node.onConfigure;
    node.onConfigure = function (...args) {
      const result = originalConfigure?.apply(this, args);
      moveWidgetAfter(this, "style_prompt_picker", "style_prompt");
      return result;
    };
  }
}

app.registerExtension({
  name: "ArtsyStages.SceneCardPicker",
  async nodeCreated(node) {
    const className = nodeClassName(node);
    if (LOAD_NODES[className]) {
      attachScenePicker(node, LOAD_NODES[className], { widgetName: "card", selectBy: "path" });
    }
    if (COMPOSE_CONFIGS[className]) {
      attachCompose(node, COMPOSE_CONFIGS[className]);
    }
    if (className === STAGE_SETTINGS_NODE) {
      attachStageSettingsStylePrompt(node);
    }
  },
  async loadedGraphNode(node) {
    const className = nodeClassName(node);
    if (LOAD_NODES[className]) {
      attachScenePicker(node, LOAD_NODES[className], { widgetName: "card", selectBy: "path" });
    }
    if (COMPOSE_CONFIGS[className]) {
      attachCompose(node, COMPOSE_CONFIGS[className]);
    }
    if (className === STAGE_SETTINGS_NODE) {
      attachStageSettingsStylePrompt(node);
    }
  },
});
