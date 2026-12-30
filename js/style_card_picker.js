import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { fetchCardCatalog } from "./card_catalog.js";
import {
  bindFavoriteStar,
  bindFilterChips,
  bindSearchClear,
  bindPreviewImage,
  confirmDelete,
  confirmDialog,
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
  style: "artsy-stages-style-card-css",
};

const SUBSTRATE_NODE = "ArtsyStages_LoadSubstrateCard";
const STYLE_NODE = "ArtsyStages_SelectIllustriousStyleLoras";
const KREA2_STYLE_NODE = "ArtsyStages_SelectKrea2StyleLoras";
const MINIMAX_H3_IMAGE_STYLE_NODE = "ArtsyStages_SelectMinimaxH3ImageStyleLoras";
const STAGE_SETTINGS_NODE = "ArtsyStages_StageSettings";
const STYLE_LORA_LOOK_FILTERS = new Set(["2d", "3d", "realistic"]);
const STYLE_LORA_SORT_OPTIONS = [
  { value: "name", label: "Alphabetically" },
  { value: "lora_mtime", label: "Download date" },
  { value: "card_mtime", label: "Card date" },
];
const styleLoraPickerPrefsCache = {};
const QUEUE_FILTERED_WARN_COUNT = 10;
const QUEUE_FILTERED_MAX_COUNT = 100;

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
  if (!document.getElementById(STYLE_IDS.style)) {
    const link = document.createElement("link");
    link.id = STYLE_IDS.style;
    link.rel = "stylesheet";
    link.href = new URL("./style_cards.css", import.meta.url).href;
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

function isStyleLoraCardType(cardType) {
  return cardType === "style" || cardType === "krea2_style" || cardType === "minimax_h3_image_style";
}

function cardTypeLabel(cardType) {
  if (cardType === "krea2_style") {
    return "Krea 2 style";
  }
  if (cardType === "minimax_h3_image_style") {
    return "MiniMax H3 style";
  }
  return cardType === "style" ? "Style" : "Substrate";
}

function cardTags(card) {
  return (card.tags || []).map((tag) => String(tag || "").trim().toLowerCase()).filter(Boolean);
}

function styleLook(card) {
  const tags = cardTags(card);
  const looks = ["realistic", "3d", "2d"].filter((tag) => tags.includes(tag));
  return looks.length === 1 ? looks[0] : "";
}

function styleCreators(cards) {
  return [...new Set((cards || []).map((card) => String(card.creator || "").trim()).filter(Boolean))]
    .sort((left, right) => left.localeCompare(right, undefined, { sensitivity: "base" }));
}

function styleLoraPickerStorageKey(cardType) {
  return `artsy-stages-style-lora-picker:${cardType}`;
}

function loadStyleLoraPickerPrefs(cardType) {
  if (styleLoraPickerPrefsCache[cardType]) {
    return styleLoraPickerPrefsCache[cardType];
  }
  let parsed = {};
  try {
    const raw = sessionStorage.getItem(styleLoraPickerStorageKey(cardType));
    if (raw) {
      parsed = JSON.parse(raw);
    }
  } catch {
    parsed = {};
  }
  styleLoraPickerPrefsCache[cardType] = parsed;
  return parsed;
}

function saveStyleLoraPickerPrefs(cardType, prefs) {
  styleLoraPickerPrefsCache[cardType] = prefs;
  try {
    sessionStorage.setItem(styleLoraPickerStorageKey(cardType), JSON.stringify(prefs));
  } catch {
    /* ignore quota / private mode */
  }
}

function compareStyleLoraCards(left, right, sortMode, sortDescending) {
  let delta = 0;
  if (sortMode === "lora_mtime" || sortMode === "card_mtime") {
    const field = sortMode;
    delta = Number(left[field] || 0) - Number(right[field] || 0);
  } else {
    const leftName = String(left.name || left.id || "").toLowerCase();
    const rightName = String(right.name || right.id || "").toLowerCase();
    delta = leftName.localeCompare(rightName, undefined, { sensitivity: "base" });
    if (delta === 0) {
      delta = String(left.path || "").localeCompare(String(right.path || ""), undefined, { sensitivity: "base" });
    }
  }
  if (sortDescending) {
    delta = -delta;
  }
  return delta;
}

function sortStyleLoraCards(cards, sortMode, sortDescending) {
  return [...cards].sort((left, right) => compareStyleLoraCards(left, right, sortMode, sortDescending));
}

function orderStyleLoraCardsForDisplay(cards, { multi, sortMode, sortDescending, selectedIds, selectedOrder }) {
  const sorted = sortStyleLoraCards(cards, sortMode, sortDescending);
  if (!multi || !selectedIds?.size) {
    return sorted;
  }
  const byId = new Map(sorted.map((card) => [card.id, card]));
  const pinned = [];
  for (const id of selectedOrder || []) {
    const card = byId.get(id);
    if (card && selectedIds.has(id)) {
      pinned.push(card);
    }
  }
  const pinnedIds = new Set(pinned.map((card) => card.id));
  return [...pinned, ...sorted.filter((card) => !pinnedIds.has(card.id))];
}

function styleLoraQuickFilterTagList(catalog) {
  return (catalog?.quick_filter_tags || [])
    .map((tag) => String(tag || "").trim().toLowerCase())
    .filter(Boolean);
}

function isValidStyleChipFilter(chipFilter, quickFilterTagSet) {
  if (!chipFilter) {
    return true;
  }
  if (STYLE_LORA_LOOK_FILTERS.has(chipFilter)) {
    return true;
  }
  return quickFilterTagSet.has(chipFilter);
}

function mountStyleLoraQuickFilterChips(host, catalog) {
  if (!host) {
    return;
  }
  const sortControls = host.querySelector(".artsy-sort-controls");
  const tags = styleLoraQuickFilterTagList(catalog);
  const tagSet = new Set(tags);
  for (const button of host.querySelectorAll("button[data-filter]")) {
    const value = button.dataset.filter || "";
    if (value && !STYLE_LORA_LOOK_FILTERS.has(value) && !tagSet.has(value)) {
      button.remove();
    }
  }
  for (const tag of tags) {
    if (host.querySelector(`button[data-filter="${tag}"]`)) {
      continue;
    }
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.filter = tag;
    button.textContent = tag;
    host.insertBefore(button, sortControls || null);
  }
}

function matchesStyleChipFilter(card, chipFilter, quickFilterTagSet) {
  if (!chipFilter) {
    return true;
  }
  const tags = cardTags(card);
  if (STYLE_LORA_LOOK_FILTERS.has(chipFilter) || quickFilterTagSet.has(chipFilter)) {
    return tags.includes(chipFilter);
  }
  return false;
}

function resolveStoredChipFilter(storedPrefs) {
  if (storedPrefs.chipFilter) {
    return storedPrefs.chipFilter;
  }
  if (storedPrefs.lookFilter) {
    return storedPrefs.lookFilter;
  }
  const quickTags = storedPrefs.quickTags;
  if (Array.isArray(quickTags) && quickTags.length) {
    return String(quickTags[0] || "");
  }
  return "";
}

function snapshotStyleLoraPickerPrefs({
  keyword,
  favoritesOnly,
  chipFilter,
  creator,
  sortMode,
  sortDescending,
}) {
  return {
    keyword: keyword || "",
    favoritesOnly: Boolean(favoritesOnly),
    chipFilter: chipFilter || "",
    creator: creator || "",
    sortMode: sortMode || "name",
    sortDescending: Boolean(sortDescending),
  };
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
    card.lora,
    card.creator,
    card.lora_path,
    card.trigger,
    card.preview,
    card.prompt,
    (card.tags || []).join(" "),
    ...(card.entries || []).map((entry) => `${entry.lora || ""} ${entry.trigger || ""}`),
  ]
    .join(" ")
    .toLowerCase();
  return haystack.includes(keyword);
}

function folderOptions(folders) {
  return ["", ...(folders || [])]
    .filter((value, index, all) => all.indexOf(value) === index)
    .map((value) => `<option value="${value}">${value || "(cards root)"}</option>`)
    .join("");
}

function emptyCard(cardType) {
  if (isStyleLoraCardType(cardType)) {
    return {
    id: "",
    name: "",
    lora: "",
    creator: "",
    path: "",
    trigger: "",
    preview: "",
    weight: 1,
    tags: [],
    notes: "",
  };
  }
  return { id: "", name: "", entries: [{ lora: "", weight: 1, trigger: "" }], tags: [], notes: "" };
}

function parseSelection(raw) {
  try {
    const data = JSON.parse(String(raw || "[]"));
    return Array.isArray(data) ? data.filter((item) => item && item.id) : [];
  } catch {
    return [];
  }
}

function serializeSelection(items) {
  return JSON.stringify(
    (items || []).map((item) => ({
      id: item.id,
      weight: Number(item.weight),
    })),
  );
}

function entryRowHtml(entry = {}) {
  return `
    <div class="artsy-entry">
      <label>LoRA<input name="entry_lora" value="${entry.lora || ""}" placeholder="filename or <lora:name:0.6>" /></label>
      <label>Weight<input name="entry_weight" type="number" step="0.05" value="${entry.weight ?? 1}" /></label>
      <button type="button" data-action="remove-entry">Remove</button>
      <label class="trigger">Trigger<input name="entry_trigger" value="${entry.trigger || ""}" /></label>
    </div>
  `;
}

function collectForm(editor, cardType) {
  const card = emptyCard(cardType);
  card.id = editor.querySelector('[name="id"]').value.trim();
  card.name = editor.querySelector('[name="name"]').value.trim();
  card.tags = editor
    .querySelector('[name="tags"]')
    .value.split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  card.notes = editor.querySelector('[name="notes"]').value;
  if (isStyleLoraCardType(cardType)) {
    card.lora = editor.querySelector('[name="lora"]').value.trim();
    card.creator = editor.querySelector('[name="creator"]').value.trim();
    card.path = editor.querySelector('[name="path"]').value.trim();
    card.trigger = editor.querySelector('[name="trigger"]').value.trim();
    card.preview = editor.querySelector('[name="preview"]').value.trim();
    card.weight = Number(editor.querySelector('[name="weight"]').value || 1);
    return card;
  }
  card.entries = [...editor.querySelectorAll(".artsy-entry")].map((row) => ({
    lora: row.querySelector('[name="entry_lora"]').value.trim(),
    weight: Number(row.querySelector('[name="entry_weight"]').value || 1),
    trigger: row.querySelector('[name="entry_trigger"]').value.trim(),
  }));
  return card;
}

function renderFormFields(cardType, card) {
  if (isStyleLoraCardType(cardType)) {
    return `
      <div class="artsy-form-grid">
        <label>Id<input name="id" /></label>
        <label>Name<input name="name" /></label>
      </div>
      <label>LoRA tag<input name="lora" placeholder="Jarri34_style or <lora:Jarri34_style:0.6>" /></label>
      <div class="artsy-form-grid">
        <label>Creator<input name="creator" placeholder="Civitai username" /></label>
        <label>Preferred weight<input name="weight" type="number" step="0.05" /></label>
      </div>
      <label>LoRA path<input name="path" placeholder="Illustrious/style/Creator/file.safetensors" /></label>
      <label>Trigger<input name="trigger" placeholder="trigger words" /></label>
      <label>Preview image<input name="preview" placeholder="path to preview image" /></label>
      <div class="artsy-style-preview" hidden>
        <img alt="LoRA preview" />
      </div>
      <label>Tags<input name="tags" placeholder="comma,separated,tags" /></label>
      <div class="hint">Tags are informational and stay out of the prompt. Trigger words are added to the prompt.</div>
      <label>Notes<textarea name="notes" class="artsy-notes"></textarea></label>
    `;
  }
  const entries = (card.entries && card.entries.length ? card.entries : [{ lora: "", weight: 1, trigger: "" }])
    .map((entry) => entryRowHtml(entry))
    .join("");
  return `
    <div class="artsy-form-grid">
      <label>Id<input name="id" /></label>
      <label>Name<input name="name" /></label>
    </div>
    <div class="artsy-entry-list">${entries}</div>
    <button type="button" data-action="add-entry">Add LoRA</button>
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
  setValue("id", card.id || "");
  setValue("name", card.name || "");
  setValue("tags", (card.tags || []).join(", "));
  setValue("notes", card.notes || "");
  setValue("lora", card.lora || "");
  setValue("creator", card.creator || "");
  setValue("path", card.path || card.lora_path || "");
  setValue("trigger", card.trigger || "");
  setValue("preview", card.preview || "");
  setValue("weight", card.weight ?? 1);
  updateStylePreview(editor, card);
}

function loraPreviewUrl(loraPath) {
  if (!loraPath) {
    return "";
  }
  return api.apiURL(`/artsy_stages/loras/preview?path=${encodeURIComponent(loraPath)}`);
}

function styleCardThumbUrl(cardType, card) {
  if (!card?.path) {
    return "";
  }
  return api.apiURL(
    `/artsy_stages/style_cards/${encodeURIComponent(cardType)}/image?path=${encodeURIComponent(card.path)}`,
  );
}

function styleCardRowDetail(card, weight) {
  return `${card.creator ? `${card.creator} · ` : ""}${card.lora || card.lora_path || card.path} @ ${weight}`;
}

function updateStylePreview(editor, card) {
  const host = editor.querySelector(".artsy-style-preview");
  const image = host?.querySelector("img");
  if (!host || !image) {
    return;
  }
  const loraPath = card.path || card.lora_path || "";
  if (!loraPath) {
    host.hidden = true;
    image.removeAttribute("src");
    return;
  }
  image.onload = () => {
    host.hidden = false;
  };
  image.onerror = () => {
    host.hidden = true;
  };
  image.src = loraPreviewUrl(loraPath);
}

function openNewCardChoice({ onBlank, onFromLora }) {
  const backdrop = document.createElement("div");
  backdrop.className = "artsy-modal-backdrop artsy-editor-backdrop";
  const dialog = document.createElement("div");
  dialog.className = "artsy-editor artsy-confirm";
  stopNodeDrag(dialog);
  dialog.innerHTML = `
    <h3>New style card</h3>
    <div class="artsy-confirm-message">Create a blank card, or prefill one from a LoRA already installed in ComfyUI.</div>
    <div class="artsy-editor-actions">
      <button type="button" class="primary" data-action="from-lora">From existing LoRA</button>
      <button type="button" data-action="blank">Blank card</button>
      <button type="button" data-action="cancel">Cancel</button>
    </div>
  `;
  const close = () => backdrop.remove();
  dialog.querySelector('[data-action="from-lora"]').onclick = () => {
    close();
    onFromLora();
  };
  dialog.querySelector('[data-action="blank"]').onclick = () => {
    close();
    onBlank();
  };
  dialog.querySelector('[data-action="cancel"]').onclick = close;
  backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop) {
      close();
    }
  });
  backdrop.appendChild(dialog);
  document.body.appendChild(backdrop);
}

function matchesLoraFilter(lora, keyword, folder) {
  if (folder && lora.folder !== folder) {
    return false;
  }
  if (!keyword) {
    return true;
  }
  const haystack = [lora.name, lora.stem, lora.filename, lora.path, lora.folder, lora.creator]
    .join(" ")
    .toLowerCase();
  return haystack.includes(keyword);
}

async function openLoraBrowser({ onSelect }) {
  const { picker, close } = openPickerDialog({
    title: "Create style card from LoRA",
  });
  picker.innerHTML = `
    <div class="artsy-card-toolbar">
      <div class="artsy-search-wrap">
        <input type="search" placeholder="Filter LoRAs" />
        <button type="button" class="artsy-search-clear" data-action="clear-search" title="Clear search" hidden aria-label="Clear search">×</button>
      </div>
      <select class="artsy-lora-folder">
        <option value="">All folders</option>
      </select>
      <button type="button" data-action="refresh" title="Refresh">↻</button>
    </div>
    <div class="artsy-card-list artsy-lora-list"></div>
    <div class="artsy-card-status">Loading LoRAs…</div>
  `;
  picker.classList.add("artsy-lora-picker");

  const filterInput = picker.querySelector('input[type="search"]');
  const folderSelect = picker.querySelector(".artsy-lora-folder");
  const listEl = picker.querySelector(".artsy-lora-list");
  const statusEl = picker.querySelector(".artsy-card-status");
  let catalog = { loras: [], folders: [], roots: [] };
  bindSearchClear(picker.querySelector(".artsy-search-wrap"), filterInput, { onChange: () => render() });

    const render = () => {
    const keyword = filterInput.value.trim().toLowerCase();
    const folder = folderSelect.value;
    const loras = (catalog.loras || []).filter((lora) => matchesLoraFilter(lora, keyword, folder));
    const visible = loras.slice(0, 250);
    listEl.innerHTML = "";
    if (!(catalog.loras || []).length) {
      listEl.innerHTML = `<div class="artsy-empty">No LoRAs found in ComfyUI's configured LoRA folders.</div>`;
    } else if (!loras.length) {
      listEl.innerHTML = `<div class="artsy-empty">No LoRAs match this filter.</div>`;
    } else {
      for (const lora of visible) {
        const row = document.createElement("div");
        row.className = "artsy-card-row";
        const thumb = lora.has_preview
          ? `<img class="thumb" alt="" loading="lazy" src="${loraPreviewUrl(lora.path)}" />`
          : `<div class="thumb empty"></div>`;
        row.innerHTML = `
          ${thumb}
          <div class="meta">
            <div class="name">${lora.name || lora.stem}</div>
            <div class="path">${lora.path}</div>
          </div>
          <div class="path">${lora.creator || ""}</div>
        `;
        row.addEventListener("click", async () => {
          statusEl.textContent = `Resolving ${lora.path}…`;
          try {
            const resolved = await apiJson(`/artsy_stages/loras/item?path=${encodeURIComponent(lora.path)}`);
            close();
            onSelect(resolved.card || {}, resolved.lora || lora);
          } catch (error) {
            statusEl.textContent = error.message;
          }
        });
        listEl.appendChild(row);
      }
    }
    statusEl.textContent = loras.length > visible.length
      ? `Showing ${visible.length} of ${loras.length} LoRAs. Filter to narrow the list.`
      : `${loras.length} LoRA${loras.length === 1 ? "" : "s"}`;
  };

  const refresh = async () => {
    catalog = await apiJson("/artsy_stages/loras");
    const current = folderSelect.value;
    folderSelect.innerHTML = `<option value="">All folders</option>${(catalog.folders || [])
      .map((folder) => `<option value="${folder}">${folder}</option>`)
      .join("")}`;
    folderSelect.value = (catalog.folders || []).includes(current) ? current : "";
    render();
  };

  filterInput.addEventListener("input", render);
  folderSelect.addEventListener("change", render);
  picker.querySelector('[data-action="refresh"]').addEventListener("click", () => {
    refresh().catch((error) => {
      statusEl.textContent = error.message;
    });
  });
  try {
    await refresh();
  } catch (error) {
    statusEl.textContent = error.message;
  }
  filterInput.focus();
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

  const bindEntryButtons = () => {
    const addButton = formPane.querySelector('[data-action="add-entry"]');
    if (addButton) {
      addButton.onclick = () => {
        currentCard = collectForm(editor, cardType);
        currentCard.entries = [...(currentCard.entries || []), { lora: "", weight: 1, trigger: "" }];
        renderForm();
      };
    }
    for (const button of formPane.querySelectorAll('[data-action="remove-entry"]')) {
      button.onclick = () => {
        currentCard = collectForm(editor, cardType);
        const row = button.closest(".artsy-entry");
        const index = [...formPane.querySelectorAll(".artsy-entry")].indexOf(row);
        currentCard.entries = (currentCard.entries || []).filter((_, itemIndex) => itemIndex !== index);
        renderForm();
      };
    }
  };

  const renderForm = () => {
    formPane.innerHTML = renderFormFields(cardType, currentCard);
    fillForm(editor, cardType, currentCard);
    bindEntryButtons();
    const pathInput = formPane.querySelector('[name="path"]');
    if (pathInput) {
      pathInput.addEventListener("change", () => {
        currentCard = collectForm(editor, cardType);
        updateStylePreview(editor, currentCard);
      });
    }
  };

  const setTab = async (tab) => {
    errorBox.hidden = true;
    try {
      if (tab === "yaml" && activeTab === "form") {
        currentCard = collectForm(editor, cardType);
        const preview = await apiJson(`/artsy_stages/style_cards/${cardType}/preview`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ card: currentCard }),
        });
        yamlInput.value = preview.yaml || "";
        currentCard = preview.card || currentCard;
      } else if (tab === "form" && activeTab === "yaml") {
        const preview = await apiJson(`/artsy_stages/style_cards/${cardType}/preview`, {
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
      const saved = await apiJson(`/artsy_stages/style_cards/${cardType}/item`, {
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

function attachCardPicker(node, cardType, options = {}) {
  const widgetName = options.widgetName || "card";
  const multi = Boolean(options.multi);
  if (node[`__artsyStylePicker_${widgetName}`]) {
    return node[`__artsyStylePicker_${widgetName}`];
  }
  loadStyles();

  const valueWidget = node.widgets?.find((widget) => widget.name === widgetName);
  hideWidget(valueWidget);

  const allowNone = Boolean(options.allowNone);
  const isNoneValue = (value) => allowNone && (!value || String(value).trim().toLowerCase() === "none");

  let catalog = { cards: [], folders: [], template: {}, template_yaml: "", directory: "", configured_path: "", config_file: "" };
  let pickerOpen = false;
  let focusedId = "";

  const selectedPath = () => (multi ? "" : valueWidget ? String(valueWidget.value || "") : "");
  const selectedItems = () => (multi ? parseSelection(valueWidget?.value) : []);
  const selectedCard = () => (catalog.cards || []).find((card) => card.path === selectedPath());
  const cardById = (cardId) => (catalog.cards || []).find((card) => card.id === cardId || card.path === cardId);

  const root = options.root || document.createElement("div");
  const choiceButton = options.choiceButton || createChoiceButton();
  if (!options.root) {
    root.className = multi ? "artsy-style-select" : "artsy-card-choice-host";
    stopNodeDrag(root);
    if (!multi) {
      root.appendChild(choiceButton);
    }
  }

  const renderChoice = () => {
    if (multi) {
      options.onChange?.(selectedItems(), catalog);
      return;
    }
    const current = selectedCard();
    const noneSelected = !multi && isNoneValue(selectedPath());
    updateChoiceButton(choiceButton, {
      name: noneSelected ? "None" : current?.name || current?.filename || selectedPath(),
      detail: noneSelected ? "No substrate LoRAs" : current ? current.path : selectedPath(),
      emptyName: allowNone ? "None" : `No ${cardType} selected`,
      emptyDetail: allowNone ? "No substrate LoRAs" : "Click to choose, filter, or manage cards",
    });
  };

  const writeSelection = (items) => {
    if (valueWidget) {
      valueWidget.value = serializeSelection(items);
    }
    node.setDirtyCanvas(true, true);
    renderChoice();
  };

  const setSelectedPath = (path, modal) => {
    if (valueWidget) {
      valueWidget.value = path || "";
    }
    node.setDirtyCanvas(true, true);
    renderChoice();
    modal?.render();
  };

  const refreshCatalog = async (modal, { refresh = false } = {}) => {
    catalog = await fetchCardCatalog(`/artsy_stages/style_cards/${cardType}`, apiJson, {
      includeTemplate: refresh || !catalog.template_yaml,
      refresh,
    });
    if (!multi && !options.allowEmpty && !allowNone && !selectedPath() && catalog.cards?.length) {
      setSelectedPath(catalog.cards[0].path, modal);
      return catalog;
    }
    renderChoice();
    modal?.render();
    return catalog;
  };

  const openModal = () => {
    if (pickerOpen) {
      return;
    }
    pickerOpen = true;
    const { picker, close: closeModal } = openPickerDialog({
      title: multi ? "Select style LoRAs" : `Select ${cardType} card`,
      dialogClass: isStyleLoraCardType(cardType) ? "artsy-picker-dialog-large" : "",
      onClose: () => {
        pickerOpen = false;
      },
    });
    picker.innerHTML = `
      <div class="artsy-card-toolbar">
        <div class="artsy-search-wrap">
          <input type="search" placeholder="Filter ${cardType} cards" />
          <button type="button" class="artsy-search-clear" data-action="clear-search" title="Clear search" hidden aria-label="Clear search">×</button>
        </div>
        ${isStyleLoraCardType(cardType) ? `<select class="artsy-filter-select" data-role="creator-filter"><option value="">All creators</option></select>` : ""}
        <button type="button" data-action="favorites" title="Show favorites only">★</button>
        <button type="button" data-action="refresh" title="Refresh">↻</button>
      </div>
      ${isStyleLoraCardType(cardType) ? `
      <div class="artsy-filter-chips artsy-filter-chips-with-sort" data-role="style-filters">
        <button type="button" data-filter="">All styles</button>
        <button type="button" data-filter="2d">2D</button>
        <button type="button" data-filter="3d">3D</button>
        <button type="button" data-filter="realistic">Realistic</button>
        <div class="artsy-sort-controls">
          <select class="artsy-filter-select artsy-filter-sort" data-role="sort" title="Sort cards">
            ${STYLE_LORA_SORT_OPTIONS.map((option) => `<option value="${option.value}">${option.label}</option>`).join("")}
          </select>
          <button type="button" class="artsy-sort-direction" data-action="sort-dir" title="Sort direction">↓</button>
        </div>
      </div>` : ""}
      <div class="artsy-card-actions">
        ${multi && isStyleLoraCardType(cardType) ? `<button type="button" data-action="queue-filtered">Queue filtered</button>` : ""}
        ${multi ? `<button type="button" data-action="deselect-all">Deselect all</button>` : ""}
        <button type="button" class="primary" data-action="new">New card</button>
        <button type="button" data-action="edit">Edit selected</button>
        <button type="button" class="danger" data-action="delete">Delete selected</button>
      </div>
      <div class="artsy-card-list"></div>
      <div class="artsy-card-status">No card selected</div>
    `;
    picker.classList.add(multi ? "artsy-style-picker" : "artsy-substrate-picker");

    const filterInput = picker.querySelector('input[type="search"]');
    const searchWrap = picker.querySelector(".artsy-search-wrap");
    const creatorSelect = picker.querySelector('[data-role="creator-filter"]');
    const listEl = picker.querySelector(".artsy-card-list");
    const statusEl = picker.querySelector(".artsy-card-status");
    const favoritesButton = picker.querySelector('[data-action="favorites"]');
    const sortSelect = picker.querySelector('[data-role="sort"]');
    const sortDirButton = picker.querySelector('[data-action="sort-dir"]');
    const storedPrefs = isStyleLoraCardType(cardType) ? loadStyleLoraPickerPrefs(cardType) : {};
    let favoritesOnly = Boolean(storedPrefs.favoritesOnly);
    let quickFilterTagSet = new Set(styleLoraQuickFilterTagList(catalog));
    let chipFilter = resolveStoredChipFilter(storedPrefs);
    if (!isValidStyleChipFilter(chipFilter, quickFilterTagSet)) {
      chipFilter = "";
    }
    let sortMode = storedPrefs.sortMode || "name";
    let sortDescending = Object.prototype.hasOwnProperty.call(storedPrefs, "sortDescending")
      ? Boolean(storedPrefs.sortDescending)
      : sortMode !== "name";
    filterInput.value = storedPrefs.keyword || "";
    if (creatorSelect && storedPrefs.creator) {
      creatorSelect.dataset.pendingValue = storedPrefs.creator;
    }
    if (sortSelect) {
      sortSelect.value = STYLE_LORA_SORT_OPTIONS.some((option) => option.value === sortMode) ? sortMode : "name";
    }
    const paintSortDirection = () => {
      if (!sortDirButton) {
        return;
      }
      sortDirButton.textContent = sortDescending ? "↓" : "↑";
      sortDirButton.title = sortDescending ? "Descending" : "Ascending";
    };
    paintSortDirection();
    favoritesButton.classList.toggle("primary", favoritesOnly);

    const persistPickerPrefs = () => {
      if (!isStyleLoraCardType(cardType)) {
        return;
      }
      saveStyleLoraPickerPrefs(
        cardType,
        snapshotStyleLoraPickerPrefs({
          keyword: filterInput.value,
          favoritesOnly,
          chipFilter,
          creator: creatorSelect ? creatorSelect.value : "",
          sortMode,
          sortDescending,
        }),
      );
    };

    const styleFiltersHost = picker.querySelector('[data-role="style-filters"]');
    if (isStyleLoraCardType(cardType)) {
      mountStyleLoraQuickFilterChips(styleFiltersHost, catalog);
    }

    let styleFilterChips = null;
    const modal = { render: () => render() };
    if (isStyleLoraCardType(cardType)) {
      styleFilterChips = bindFilterChips(styleFiltersHost, {
        value: chipFilter,
        onChange: (next) => {
          chipFilter = next;
          persistPickerPrefs();
          render();
        },
      });
    }

    const fillCreatorFilter = () => {
      if (!creatorSelect) {
        return;
      }
      const current = creatorSelect.value;
      const creators = styleCreators(catalog.cards);
      creatorSelect.innerHTML = [
        `<option value="">All creators</option>`,
        ...creators.map((creator) => `<option value="${creator.replace(/"/g, "&quot;")}">${creator}</option>`),
      ].join("");
      const pending = creatorSelect.dataset.pendingValue || "";
      if (pending && creators.includes(pending)) {
        creatorSelect.value = pending;
        delete creatorSelect.dataset.pendingValue;
      } else {
        creatorSelect.value = creators.includes(current) ? current : "";
      }
    };

    const focusedCard = () => {
      if (focusedId) {
        return cardById(focusedId);
      }
      if (multi) {
        const first = selectedItems()[0];
        return first ? cardById(first.id) : null;
      }
      return selectedCard();
    };

    const appendNoneRow = () => {
      const row = document.createElement("div");
      const selected = isNoneValue(selectedPath());
      row.className = "artsy-card-row" + (selected ? " selected" : "");
      row.innerHTML = `
        <div></div>
        <div class="meta">
          <div class="name">None</div>
          <div class="path">No substrate LoRAs</div>
        </div>
        <div class="path">none</div>
      `;
      row.addEventListener("click", () => {
        focusedId = "";
        setSelectedPath("None", modal);
      });
      row.addEventListener("dblclick", () => {
        focusedId = "";
        setSelectedPath("None", modal);
        closeModal();
      });
      listEl.appendChild(row);
    };

    const getFilteredCards = () => {
      const keyword = filterInput.value.trim().toLowerCase();
      const creator = creatorSelect ? creatorSelect.value : "";
      return (catalog.cards || []).filter((card) => {
        if (favoritesOnly && !card.favorite) {
          return false;
        }
        if (creator && String(card.creator || "").trim() !== creator) {
          return false;
        }
        if (chipFilter && !matchesStyleChipFilter(card, chipFilter, quickFilterTagSet)) {
          return false;
        }
        return matchesFilter(card, keyword);
      });
    };

    const renderEmpty = () => {
      listEl.innerHTML = "";
      if (allowNone && !multi) {
        appendNoneRow();
      }
      const empty = document.createElement("div");
      empty.className = "artsy-empty";
      empty.innerHTML = [
        `No ${cardType} cards found.`,
        "",
        "Configure the cards folder in:",
        `<code>${catalog.config_file || "config.yaml"}</code>`,
        "",
        `Set paths.${cardType}_cards, then add .yaml/.yml cards or click <b>New card</b>.`,
        `Current setting: <code>${catalog.configured_path || ""}</code>`,
        `Resolved folder: <code>${catalog.directory || ""}</code>`,
      ].join("<br>");
      listEl.appendChild(empty);
    };

    const render = () => {
      fillCreatorFilter();
      quickFilterTagSet = new Set(styleLoraQuickFilterTagList(catalog));
      mountStyleLoraQuickFilterChips(styleFiltersHost, catalog);
      if (!isValidStyleChipFilter(chipFilter, quickFilterTagSet)) {
        chipFilter = "";
      }
      styleFilterChips?.setValue(chipFilter);
      const keyword = filterInput.value.trim().toLowerCase();
      const cards = getFilteredCards();
      const selection = selectedItems();
      const selectedIds = new Set(selection.map((item) => item.id));
      const selectedOrder = selection.map((item) => item.id);
      const orderedCards = isStyleLoraCardType(cardType)
        ? orderStyleLoraCardsForDisplay(cards, { multi, sortMode, sortDescending, selectedIds, selectedOrder })
        : cards;
      const selectedWeights = new Map(selectedItems().map((item) => [item.id, item.weight]));
      const showNone = allowNone && !multi && (!keyword || "none".includes(keyword) || "no substrate loras".includes(keyword));
      if (!(catalog.cards || []).length) {
        renderEmpty();
      } else if (!cards.length && !showNone) {
        listEl.innerHTML = `<div class="artsy-empty">No cards match this filter.</div>`;
      } else {
        listEl.innerHTML = "";
        if (showNone) {
          appendNoneRow();
        }
        if (!cards.length) {
          const empty = document.createElement("div");
          empty.className = "artsy-empty";
          empty.textContent = "No cards match this filter.";
          listEl.appendChild(empty);
        }
        for (const card of orderedCards) {
          const row = document.createElement("div");
          const selected = multi ? selectedIds.has(card.id) : card.path === selectedPath();
          const weight = selectedWeights.has(card.id)
            ? Number(selectedWeights.get(card.id))
            : Number(card.weight ?? 1);
          row.className = "artsy-card-row" + (selected ? " selected" : "");
          const preview = isStyleLoraCardType(cardType)
            ? styleCardRowDetail(card, weight)
            : `${(card.entries || []).length} LoRAs`;
          const thumbUrl = isStyleLoraCardType(cardType) ? styleCardThumbUrl(cardType, card) : "";
          const thumb = isStyleLoraCardType(cardType)
            ? thumbUrl
              ? `<img class="thumb" alt="" loading="lazy" src="${thumbUrl}" />`
              : `<div class="thumb empty"></div>`
            : "";
          row.innerHTML = `
            ${favoriteStarHtml(card.favorite)}
            ${thumb}
            ${multi ? `<input type="checkbox" ${selected ? "checked" : ""} />` : ""}
            <div class="meta">
              <div class="name">${card.name || card.filename}</div>
              <div class="path">${preview}${card.error ? " — " + card.error : ""}</div>
              <div class="artsy-badge-row">${[styleLook(card), ...(card.tags || [])].filter((tag, index, all) => tag && all.indexOf(tag) === index).map((tag) => `<span class="artsy-badge">${tag}</span>`).join("")}</div>
            </div>
          `;
          const toggle = () => {
            focusedId = card.id;
            if (!multi) {
              setSelectedPath(card.path, modal);
              return;
            }
            const items = selectedItems();
            const existing = items.find((item) => item.id === card.id);
            if (existing) {
              writeSelection(items.filter((item) => item.id !== card.id));
            } else {
              writeSelection([...items, { id: card.id, weight: Number(weight) }]);
            }
            modal.render();
          };
          row.addEventListener("click", toggle);
          row.addEventListener("dblclick", () => {
            focusedId = card.id;
            if (!multi) {
              setSelectedPath(card.path, modal);
              closeModal();
              return;
            }
            const items = selectedItems();
            if (!items.find((item) => item.id === card.id)) {
              writeSelection([...items, { id: card.id, weight: Number(weight) }]);
            }
            closeModal();
          });
          bindFavoriteStar(row.querySelector(".star"), card, {
            toggle: (_card, favorite) => apiJson(`/artsy_stages/style_cards/${cardType}/favorite`, {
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
            title: card.name || card.filename || "Style preview",
          });
          listEl.appendChild(row);
        }
      }
      if (multi) {
        const items = selectedItems();
        statusEl.textContent = items.length
          ? `Selected: ${items.map((item) => item.id).join(", ")}`
          : "No style LoRAs selected";
      } else {
        const current = selectedCard();
        statusEl.textContent = isNoneValue(selectedPath())
          ? "Selected: None"
          : current
            ? `Selected: ${current.name || current.filename} (${current.path})`
            : selectedPath()
              ? `Selected: ${selectedPath()}`
              : "No card selected";
      }
    };

    const renderAndPersist = () => {
      searchClear.refresh();
      persistPickerPrefs();
      render();
    };
    const searchClear = bindSearchClear(searchWrap, filterInput, { onChange: renderAndPersist });
    searchClear.refresh();
    filterInput.addEventListener("input", renderAndPersist);
    creatorSelect?.addEventListener("change", renderAndPersist);
    sortSelect?.addEventListener("change", () => {
      sortMode = sortSelect.value || "name";
      renderAndPersist();
    });
    sortDirButton?.addEventListener("click", () => {
      sortDescending = !sortDescending;
      paintSortDirection();
      renderAndPersist();
    });
    favoritesButton.addEventListener("click", () => {
      favoritesOnly = !favoritesOnly;
      favoritesButton.classList.toggle("primary", favoritesOnly);
      renderAndPersist();
    });
    picker.querySelector('[data-action="refresh"]').addEventListener("click", () => {
      refreshCatalog(modal, { refresh: true }).catch((error) => {
        statusEl.textContent = error.message;
      });
    });
    picker.querySelector('[data-action="deselect-all"]')?.addEventListener("click", () => {
      writeSelection([]);
      modal.render();
    });
    const queueFilteredButton = picker.querySelector('[data-action="queue-filtered"]');
    queueFilteredButton?.addEventListener("click", async () => {
      if (queueFilteredButton.disabled) {
        return;
      }
      fillCreatorFilter();
      const allFiltered = getFilteredCards();
      if (!allFiltered.length) {
        statusEl.textContent = "No cards match this filter.";
        return;
      }
      const capped = allFiltered.length > QUEUE_FILTERED_MAX_COUNT;
      const toQueue = allFiltered.slice(0, QUEUE_FILTERED_MAX_COUNT);
      const count = toQueue.length;
      if (count > QUEUE_FILTERED_WARN_COUNT) {
        const parts = [
          `Queue ${count} ComfyUI job(s)? Each run uses one style LoRA on this node only.`,
          capped
            ? `The filter matched ${allFiltered.length} cards; only the first ${QUEUE_FILTERED_MAX_COUNT} will be queued.`
            : "",
          "Other graph settings (prompt, seed, checkpoint, etc.) stay the same.",
        ].filter(Boolean);
        const confirmed = await confirmDialog({
          title: "Queue filtered style LoRAs?",
          message: parts.join("\n\n"),
          confirmLabel: `Queue ${count}`,
          cancelLabel: "Cancel",
        });
        if (!confirmed) {
          return;
        }
      }
      const previousSelection = selectedItems();
      const selectedWeights = new Map(previousSelection.map((item) => [item.id, item.weight]));
      queueFilteredButton.disabled = true;
      let queued = 0;
      try {
        for (const card of toQueue) {
          queued += 1;
          const weight = selectedWeights.has(card.id)
            ? Number(selectedWeights.get(card.id))
            : Number(card.weight ?? 1);
          statusEl.textContent = `Queuing ${queued}/${count}: ${card.name || card.id}…`;
          writeSelection([{ id: card.id, weight }]);
          await app.queuePrompt(0, 1);
        }
        const capNote = capped ? ` (capped at ${QUEUE_FILTERED_MAX_COUNT})` : "";
        statusEl.textContent = `Queued ${count} job(s)${capNote}. Selection restored.`;
      } catch (error) {
        statusEl.textContent = error.message || String(error);
      } finally {
        writeSelection(previousSelection);
        queueFilteredButton.disabled = false;
        modal.render();
      }
    });
    const openBlankEditor = (card = null, extras = {}) => {
      openEditor({
        cardType,
        title: `New ${cardTypeLabel(cardType).toLowerCase()} card`,
        path: "",
        folder: extras.folder || "",
        filename: extras.filename || `new_${cardType}.yaml`,
        card: card || catalog.template || emptyCard(cardType),
        yamlText: extras.yamlText || catalog.template_yaml || "",
        catalog,
        overwrite: false,
        onSaved: async (path, savedCard) => {
          await refreshCatalog(modal, { refresh: true });
          if (multi && savedCard?.id) {
            const items = selectedItems();
            if (!items.some((item) => item.id === savedCard.id)) {
              writeSelection([...items, { id: savedCard.id, weight: Number(savedCard.weight ?? 1) }]);
            }
            modal.render();
            return;
          }
          setSelectedPath(path, modal);
        },
      });
    };
    picker.querySelector('[data-action="new"]').addEventListener("click", () => {
      if (cardType !== "style") {
        openBlankEditor();
        return;
      }
      openNewCardChoice({
        onBlank: () => openBlankEditor(),
        onFromLora: () => {
          openLoraBrowser({
            onSelect: (card) => {
              const folder = card.folder || card.creator || "";
              openBlankEditor(card, {
                folder: (catalog.folders || []).includes(folder) ? folder : "",
                filename: card.filename || `new_${cardType}.yaml`,
              });
              if (folder && !(catalog.folders || []).includes(folder)) {
                const editor = document.querySelector('.artsy-editor [name="new_folder"]');
                if (editor) {
                  editor.value = folder;
                }
              }
            },
          }).catch((error) => {
            statusEl.textContent = error.message;
          });
        },
      });
    });
    picker.querySelector('[data-action="edit"]').addEventListener("click", async () => {
      const current = focusedCard();
      if (!current) {
        statusEl.textContent = "Select a card to edit.";
        return;
      }
      try {
        const item = await apiJson(
          `/artsy_stages/style_cards/${cardType}/item?path=${encodeURIComponent(current.path)}`,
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
      const current = focusedCard();
      if (!current) {
        statusEl.textContent = "Select a card to delete.";
        return;
      }
      const confirmed = await confirmDelete({
        title: `Delete ${cardTypeLabel(cardType).toLowerCase()} card?`,
        message: `This removes ${current.name || current.filename} (${current.path}) from disk. This cannot be undone.`,
      });
      if (!confirmed) {
        return;
      }
      try {
        await apiJson(`/artsy_stages/style_cards/${cardType}/delete`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path: current.path }),
        });
        if (multi) {
          writeSelection(selectedItems().filter((item) => item.id !== current.id));
        } else {
          setSelectedPath(allowNone ? "None" : "", modal);
        }
        focusedId = "";
        await refreshCatalog(modal, { refresh: true });
      } catch (error) {
        statusEl.textContent = error.message;
      }
    });

    if (catalog.cards?.length) {
      render();
    } else {
      listEl.innerHTML = `<div class="artsy-empty">Loading ${cardTypeLabel(cardType).toLowerCase()} cards…</div>`;
      statusEl.textContent = `Loading ${cardTypeLabel(cardType).toLowerCase()} cards…`;
      refreshCatalog(modal, { refresh: false }).catch((error) => {
        statusEl.textContent = error.message;
        renderEmpty();
      });
    }
    filterInput.focus();
  };

  choiceButton.addEventListener("click", openModal);

  const picker = {
    refresh: refreshCatalog,
    selectedCard,
    selectedItems,
    openModal,
    renderChoice,
    getCatalog: () => catalog,
  };
  node[`__artsyStylePicker_${widgetName}`] = picker;

  if (!options.root && !multi) {
    node.addDOMWidget(`${widgetName}_picker`, "ARTSY_SUBSTRATE_CARD_PICKER", root, {
      serialize: false,
      hideOnZoom: false,
      getMinHeight: () => 46,
    });
    if (widgetName === "card") {
      fitCompactNode(node, 320, 90, 200);
    }
  }

  renderChoice();
  refreshCatalog(null, { refresh: false }).catch((error) => {
    if (!multi) {
      updateChoiceButton(choiceButton, {
        name: "Could not load cards",
        detail: error.message,
      });
    }
  });
  return picker;
}

function attachStyleSelector(node, widgetName = "selection", cardType = "style") {
  if (node.__artsyStyleSelector) {
    return;
  }
  node.__artsyStyleSelector = true;
  loadStyles();

  const root = document.createElement("div");
  root.className = "artsy-style-select";
  stopNodeDrag(root);
  const choiceButton = createChoiceButton();
  const selectedHost = document.createElement("div");
  selectedHost.className = "artsy-style-selected";
  root.appendChild(choiceButton);
  root.appendChild(selectedHost);

  const selectionWidget = node.widgets?.find((widget) => widget.name === widgetName);
  hideWidget(selectionWidget);

  const writeItems = (items) => {
    if (selectionWidget) {
      selectionWidget.value = serializeSelection(items);
    }
    node.setDirtyCanvas(true, true);
  };

  const renderSelected = () => {
    const items = parseSelection(selectionWidget?.value);
    const catalog = node.__artsyStylePicker_selection?.getCatalog?.() || { cards: [] };
    selectedHost.innerHTML = "";
    for (const item of items) {
      const card = (catalog.cards || []).find((entry) => entry.id === item.id);
      const row = document.createElement("div");
      row.className = "artsy-style-row";
      row.dataset.id = item.id;
      row.innerHTML = `
        <div class="artsy-style-row-meta">
          <div class="name">${card?.name || item.id}</div>
          <div class="path">${card?.lora || item.id}</div>
        </div>
        <input type="number" step="0.05" value="${item.weight ?? 1}" />
        <button type="button" title="Remove">×</button>
      `;
      row.querySelector("input").addEventListener("change", (event) => {
        const next = parseSelection(selectionWidget.value).map((entry) =>
          entry.id === item.id ? { ...entry, weight: Number(event.target.value || 0) } : entry,
        );
        writeItems(next);
        updateChoiceButton(choiceButton, {
          name: `${next.length} style LoRA${next.length === 1 ? "" : "s"} selected`,
          detail: next
            .map((entry) => {
              const match = (catalog.cards || []).find((cardItem) => cardItem.id === entry.id);
              return `${match?.name || entry.id}@${entry.weight}`;
            })
            .join(", "),
        });
      });
      row.querySelector("button").addEventListener("click", () => {
        const next = parseSelection(selectionWidget.value).filter((entry) => entry.id !== item.id);
        writeItems(next);
        renderSelected();
      });
      selectedHost.appendChild(row);
    }
    updateChoiceButton(choiceButton, {
      name: items.length ? `${items.length} style LoRA${items.length === 1 ? "" : "s"} selected` : "",
      detail: items.length
        ? items
            .map((item) => {
              const card = (catalog.cards || []).find((entry) => entry.id === item.id);
              return `${card?.name || item.id}@${item.weight}`;
            })
            .join(", ")
        : "",
      emptyName: "No style LoRAs selected",
      emptyDetail: "Click to choose, filter, or manage cards",
    });
    resizeStyleNode(node, items.length);
  };

  const picker = attachCardPicker(node, cardType, {
    widgetName,
    multi: true,
    root,
    choiceButton,
    onChange: () => renderSelected(),
  });
  node[`__artsyStylePicker_${widgetName}`] = picker;

  node.addDOMWidget(`${widgetName}_selector`, "ARTSY_STYLE_SELECTOR", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 56 + parseSelection(selectionWidget?.value).length * 42,
  });
  if (widgetName === "selection") {
    fitCompactNode(node, 340, 120, 200);
  }
  picker.refresh().then(() => renderSelected()).catch(() => renderSelected());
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

function moveWidgetToEnd(node, widgetName) {
  const widgets = node.widgets;
  if (!widgets) {
    return;
  }
  const from = widgets.findIndex((widget) => widget.name === widgetName);
  if (from < 0 || from === widgets.length - 1) {
    return;
  }
  const [widget] = widgets.splice(from, 1);
  widgets.push(widget);
}

function orderStageSettingsPickers(node) {
  moveWidgetAfter(node, "substrate_picker", "substrate");
  moveWidgetAfter(node, "style_selection_selector", "style_selection");
  moveWidgetAfter(node, "style_weight_slider", "style_weight");
  moveWidgetToEnd(node, "override_style");
  moveWidgetToEnd(node, "style_selection");
  moveWidgetToEnd(node, "style_selection_selector");
  moveWidgetToEnd(node, "override_style_weight");
  moveWidgetToEnd(node, "style_weight");
  moveWidgetToEnd(node, "style_weight_slider");
  node.setDirtyCanvas(true, true);
}

function attachStageSettingsPickers(node) {
  if (!node.__artsyStageSettingsPickers) {
    node.__artsyStageSettingsPickers = true;
    attachCardPicker(node, "substrate", { widgetName: "substrate", allowEmpty: true, allowNone: true });
    attachStyleSelector(node, "style_selection");
    const width = Math.max(node.size?.[0] || 0, 400);
    const height = Math.max(node.size?.[1] || 0, 760);
    node.setSize([width, height]);
    const originalConfigure = node.onConfigure;
    node.onConfigure = function (...args) {
      const result = originalConfigure?.apply(this, args);
      orderStageSettingsPickers(this);
      return result;
    };
  }
  orderStageSettingsPickers(node);
}

function resizeStyleNode(node, count) {
  const height = 120 + Math.max(0, count) * 42;
  const width = Math.max(node.size?.[0] || 0, 340);
  if ((node.size?.[1] || 0) < height) {
    node.setSize([width, height]);
  }
}

function nodeClassName(node) {
  return node?.comfyClass || node?.type || node?.constructor?.comfyClass || "";
}

app.registerExtension({
  name: "ArtsyStages.StyleCardPicker",
  async nodeCreated(node) {
    const className = nodeClassName(node);
    if (className === SUBSTRATE_NODE) {
      attachCardPicker(node, "substrate", { widgetName: "card", allowNone: true });
    }
    if (className === STYLE_NODE) {
      attachStyleSelector(node);
    }
    if (className === KREA2_STYLE_NODE) {
      attachStyleSelector(node, "selection", "krea2_style");
    }
    if (className === MINIMAX_H3_IMAGE_STYLE_NODE) {
      attachStyleSelector(node, "selection", "minimax_h3_image_style");
    }
    if (className === STAGE_SETTINGS_NODE) {
      attachStageSettingsPickers(node);
    }
  },
  async loadedGraphNode(node) {
    const className = nodeClassName(node);
    if (className === SUBSTRATE_NODE) {
      attachCardPicker(node, "substrate", { widgetName: "card", allowNone: true });
    }
    if (className === STYLE_NODE) {
      attachStyleSelector(node);
    }
    if (className === KREA2_STYLE_NODE) {
      attachStyleSelector(node, "selection", "krea2_style");
    }
    if (className === MINIMAX_H3_IMAGE_STYLE_NODE) {
      attachStyleSelector(node, "selection", "minimax_h3_image_style");
    }
    if (className === STAGE_SETTINGS_NODE) {
      attachStageSettingsPickers(node);
    }
  },
});
