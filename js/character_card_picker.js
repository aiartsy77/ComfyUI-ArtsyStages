import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { fetchCardCatalog } from "./card_catalog.js";
import {
  bindFavoriteStar,
  bindFilterChips,
  bindPreviewImage,
  bindSearchClear,
  confirmDelete,
  confirmDialog,
  createChoiceButton,
  createLazyImageLoader,
  favoriteStarHtml,
  renderRowsBatched,
  fitCompactNode,
  hideWidget,
  openPickerDialog,
  stopNodeDrag,
  updateChoiceButton,
} from "./picker_ui.js";

const ILLUSTRIOUS_NODE_CLASS = "ArtsyStages_LoadCharacterCard";
const KREA2_NODE_CLASS = "ArtsyStages_SelectKrea2Character";
const MINIMAX_H3_IMAGE_NODE_CLASS = "ArtsyStages_SelectMinimaxH3ImageCharacter";

const PICKER_CONFIGS = {
  [ILLUSTRIOUS_NODE_CLASS]: {
    nodeClass: ILLUSTRIOUS_NODE_CLASS,
    apiBase: "/artsy_stages/character_cards",
    dialogTitle: "Select character card",
    emptyDetail: "Click to choose, filter, or manage cards",
    configuredPathHint: "/data/cards/illustrious/characters",
    pathKey: "character_cards",
    templateHint: "from character_card.yaml: id, name, lora, trigger, tags, traits, body, clothing, accessories, extra, and locations.",
  },
  [KREA2_NODE_CLASS]: {
    nodeClass: KREA2_NODE_CLASS,
    apiBase: "/artsy_stages/krea2_character_cards",
    dialogTitle: "Select Krea 2 character",
    emptyDetail: "Click to choose a Krea 2 character card",
    configuredPathHint: "/data/cards/krea2/characters",
    pathKey: "krea2_character_cards",
    templateHint: "Natural-language traits, body, and clothing plus a krea2/characters LoRA path in lora.",
  },
  [MINIMAX_H3_IMAGE_NODE_CLASS]: {
    nodeClass: MINIMAX_H3_IMAGE_NODE_CLASS,
    apiBase: "/artsy_stages/minimax_h3_image_character_cards",
    dialogTitle: "Select MiniMax H3 character",
    emptyDetail: "Click to choose a MiniMax H3 character card",
    configuredPathHint: "/data/cards/minimax_h3_image/characters",
    pathKey: "minimax_h3_image_character_cards",
    templateHint: "Natural-language traits, body, and clothing plus a minimax_h3_image/characters LoRA path in lora.",
  },
};

const STYLE_ID = "artsy-stages-character-card-css";
const QUEUE_SELECTION_WARN_COUNT = 10;
const QUEUE_SELECTION_MAX_COUNT = 100;

const characterPickerPrefsCache = {};

function characterPickerStorageKey(nodeClass) {
  return `artsy-stages-character-card-picker:${nodeClass}`;
}

function loadCharacterPickerPrefs(nodeClass) {
  if (characterPickerPrefsCache[nodeClass]) {
    return characterPickerPrefsCache[nodeClass];
  }
  let parsed = {};
  try {
    const raw = sessionStorage.getItem(characterPickerStorageKey(nodeClass));
    if (raw) {
      parsed = JSON.parse(raw);
    }
  } catch {
    parsed = {};
  }
  characterPickerPrefsCache[nodeClass] = parsed;
  return parsed;
}

function saveCharacterPickerPrefs(nodeClass, prefs) {
  characterPickerPrefsCache[nodeClass] = prefs;
  try {
    sessionStorage.setItem(characterPickerStorageKey(nodeClass), JSON.stringify(prefs));
  } catch {
    /* ignore quota / private mode */
  }
}

function pickerConfigForNode(node) {
  const names = [node?.comfyClass, node?.type, node?.constructor?.comfyClass];
  if (names.includes(KREA2_NODE_CLASS)) {
    return PICKER_CONFIGS[KREA2_NODE_CLASS];
  }
  if (names.includes(MINIMAX_H3_IMAGE_NODE_CLASS)) {
    return PICKER_CONFIGS[MINIMAX_H3_IMAGE_NODE_CLASS];
  }
  return PICKER_CONFIGS[ILLUSTRIOUS_NODE_CLASS];
}

function loadStyles() {
  if (document.getElementById(STYLE_ID)) {
    return;
  }
  const link = document.createElement("link");
  link.id = STYLE_ID;
  link.rel = "stylesheet";
  link.href = new URL("./character_card_picker.css", import.meta.url).href;
  document.head.appendChild(link);
}

async function apiJson(path, options) {
  const response = await api.fetchApi(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}

const LORA_TAG_RE = /<lora:([^:>]+)(?::([-+]?\d*\.?\d+))?(?::([-+]?\d*\.?\d+))?>/i;

function loraPreviewUrl(loraPath) {
  if (!loraPath) {
    return "";
  }
  return api.apiURL(`/artsy_stages/loras/preview?path=${encodeURIComponent(loraPath)}`);
}

function characterThumbHtml(card) {
  if (!card.lora_path) {
    return `<div class="thumb empty"></div>`;
  }
  return `<img class="thumb" alt="" decoding="async" data-src="${loraPreviewUrl(card.lora_path)}" />`;
}

function bindCharacterThumb(image, { title } = {}) {
  if (!image) {
    return;
  }
  image.addEventListener(
    "error",
    () => {
      image.classList.add("empty");
      image.removeAttribute("src");
    },
    { once: true },
  );
  bindPreviewImage(image, { title });
}

function characterQuickFilterTagList(catalog) {
  return (catalog?.quick_filter_tags || [])
    .map((tag) => String(tag || "").trim().toLowerCase())
    .filter(Boolean);
}

function characterLoraAuthors(cards) {
  return [...new Set((cards || []).map((card) => String(card.lora_author || "").trim()).filter(Boolean))].sort(
    (a, b) => a.localeCompare(b, undefined, { sensitivity: "base" }),
  );
}

function mountCharacterQuickFilterChips(host, catalog) {
  if (!host) {
    return;
  }
  const tags = characterQuickFilterTagList(catalog);
  const tagSet = new Set(tags);
  for (const button of host.querySelectorAll("button[data-filter]")) {
    const value = button.dataset.filter || "";
    if (value && !tagSet.has(value)) {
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
    host.appendChild(button);
  }
}

function matchesCharacterChipFilter(card, chipFilter) {
  if (!chipFilter) {
    return true;
  }
  const tags = (card.tags || []).map((tag) => String(tag).toLowerCase());
  return tags.includes(chipFilter);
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
    card.lora_author,
    card.trigger,
    (card.tags || []).join(" "),
  ]
    .join(" ")
    .toLowerCase();
  return haystack.includes(keyword);
}

function formatWeight(weight) {
  const text = Number(weight).toFixed(4).replace(/0+$/, "").replace(/\.$/, "");
  return text || "0";
}

function cardLoraWeight(card) {
  const lora = String(card?.lora || "").trim();
  if (!lora) {
    return null;
  }
  const match = lora.match(LORA_TAG_RE);
  if (!match) {
    return 1;
  }
  if (match[2] == null || String(match[2]).trim() === "") {
    return 1;
  }
  const parsed = Number(match[2]);
  return Number.isFinite(parsed) ? parsed : 1;
}

function selectedWeightLabel(card, overrideWidget, weightWidget) {
  if (Boolean(overrideWidget?.value)) {
    return `weight ${formatWeight(weightWidget?.value ?? 1)} override`;
  }
  const weight = cardLoraWeight(card);
  if (weight == null) {
    return "no LoRA";
  }
  return `weight ${formatWeight(weight)}`;
}

function openEditor({ apiBase, title, path, folder, filename, yamlText, folders, overwrite, onSaved }) {
  const backdrop = document.createElement("div");
  backdrop.className = "artsy-modal-backdrop artsy-editor-backdrop";
  const editor = document.createElement("div");
  editor.className = "artsy-editor";
  stopNodeDrag(editor);

  const folderOptions = ["", ...(folders || [])]
    .filter((value, index, all) => all.indexOf(value) === index)
    .map((value) => `<option value="${value}">${value || "(cards root)"}</option>`)
    .join("");

  editor.innerHTML = `
    <h3>${title}</h3>
    <div class="artsy-editor-path">
      <label>Folder
        <select name="folder">${folderOptions}</select>
      </label>
      <label>New folder
        <input name="new_folder" placeholder="optional/subfolder" />
      </label>
      <label>Filename
        <input name="filename" placeholder="character.yaml" />
      </label>
    </div>
    <label class="artsy-yaml-label">YAML
      <textarea class="artsy-yaml" spellcheck="false"></textarea>
    </label>
    <div class="hint">Paste or edit the full card YAML. Subfolders are created as needed.</div>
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
  folderSelect.value = folder || "";
  filenameInput.value = filename || "";
  yamlInput.value = yamlText || "";
  if (overwrite) {
    filenameInput.disabled = true;
    folderSelect.disabled = true;
    newFolderInput.disabled = true;
  }

  const errorBox = editor.querySelector(".error");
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
        ? { path, yaml: yamlInput.value, overwrite: true }
        : { folder: chosenFolder, filename: filenameInput.value, yaml: yamlInput.value, overwrite: false };
      const saved = await apiJson(`${apiBase}/item`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      close();
      onSaved(saved.path);
    } catch (error) {
      errorBox.hidden = false;
      errorBox.textContent = error.message;
    }
  };

  backdrop.appendChild(editor);
  document.body.appendChild(backdrop);
  yamlInput.focus();
}

function attachPicker(node) {
  if (node.__artsyCardPicker) {
    return;
  }
  node.__artsyCardPicker = true;
  const pickerConfig = pickerConfigForNode(node);
  const { apiBase } = pickerConfig;
  loadStyles();

  const cardWidget = node.widgets?.find((widget) => widget.name === "card");
  const overrideWidget = node.widgets?.find((widget) => widget.name === "override_weight");
  const weightWidget = node.widgets?.find((widget) => widget.name === "weight");
  hideWidget(cardWidget);

  const root = document.createElement("div");
  root.className = "artsy-card-choice-host";
  stopNodeDrag(root);
  const choiceButton = createChoiceButton();
  root.appendChild(choiceButton);

  let catalog = {
    cards: [],
    folders: [],
    template: {},
    template_yaml: "",
    directory: "",
    configured_path: "",
    config_file: "",
  };
  let pickerOpen = false;

  const selectedPath = () => (cardWidget ? String(cardWidget.value || "") : "");
  const selectedCard = () => (catalog.cards || []).find((card) => card.path === selectedPath());

  const renderChoice = () => {
    const current = selectedCard();
    const path = current ? current.path : selectedPath();
    const weightLabel = current ? selectedWeightLabel(current, overrideWidget, weightWidget) : "";
    updateChoiceButton(choiceButton, {
      name: current?.name || current?.filename || selectedPath(),
      detail: path ? (weightLabel ? `${path} · ${weightLabel}` : path) : "",
      emptyName: "No character card selected",
      emptyDetail: "Click to choose, filter, or manage cards",
    });
  };

  const watchWidget = (widget) => {
    if (!widget) {
      return;
    }
    const previous = widget.callback;
    widget.callback = function (...args) {
      previous?.apply(this, args);
      renderChoice();
    };
  };
  watchWidget(overrideWidget);
  watchWidget(weightWidget);

  const setSelectedPath = (path, modal) => {
    if (cardWidget) {
      cardWidget.value = path;
    }
    node.setDirtyCanvas(true, true);
    renderChoice();
    if (modal) {
      modal.render();
    }
  };

  const refreshCatalog = async (modal, { refresh = false } = {}) => {
    catalog = await fetchCardCatalog(apiBase, apiJson, {
      includeTemplate: refresh || !catalog.template_yaml,
      refresh,
    });
    if (!selectedPath() && catalog.cards?.length) {
      setSelectedPath(catalog.cards[0].path, modal);
      return;
    }
    renderChoice();
    if (modal) {
      modal.render();
    }
  };

  const openModal = () => {
    if (pickerOpen) {
      return;
    }
    pickerOpen = true;
    let lazyThumbs = null;
    let rowRenderJob = null;
    const storedPrefs = loadCharacterPickerPrefs(pickerConfig.nodeClass);
    const { picker, close: closeModal } = openPickerDialog({
      title: pickerConfig.dialogTitle,
      onClose: () => {
        pickerOpen = false;
        rowRenderJob?.cancel();
        lazyThumbs?.disconnect();
        saveCharacterPickerPrefs(pickerConfig.nodeClass, {
          keyword: filterInput?.value || "",
          favoritesOnly,
          chipFilter: chipFilter || "",
          loraAuthor: creatorSelect ? creatorSelect.value : "",
          queuePaths: queueSelectedPaths,
        });
      },
    });

    const showFranchiseFilters = pickerConfig.nodeClass === ILLUSTRIOUS_NODE_CLASS;
    const enableQueueSelection = pickerConfig.nodeClass === ILLUSTRIOUS_NODE_CLASS;
    let queueSelectedPaths = Array.isArray(storedPrefs.queuePaths)
      ? storedPrefs.queuePaths.map((path) => String(path || "").trim()).filter(Boolean)
      : [];
    picker.innerHTML = `
      <div class="artsy-card-toolbar">
        <div class="artsy-search-wrap">
          <input type="search" placeholder="Filter cards" />
          <button type="button" class="artsy-search-clear" data-action="clear-search" title="Clear search" hidden aria-label="Clear search">×</button>
        </div>
        ${
          showFranchiseFilters
            ? `<select class="artsy-filter-select" data-role="lora-author-filter" title="LoRA author folder">
            <option value="">All LoRA authors</option>
          </select>`
            : ""
        }
        <button type="button" data-action="favorites" title="Show favorites only">★</button>
        <button type="button" data-action="refresh" title="Refresh">↻</button>
      </div>
      ${
        showFranchiseFilters
          ? `<div class="artsy-filter-chips" data-role="franchise-filters">
          <button type="button" data-filter="">All</button>
        </div>`
          : ""
      }
      <div class="artsy-card-actions">
        ${
          enableQueueSelection
            ? `<button type="button" data-action="clear-queue-selection">Clear selection</button>
        <button type="button" data-action="queue-selection">Queue Selection</button>`
            : ""
        }
        <button type="button" class="primary" data-action="new">New card</button>
        <button type="button" data-action="edit">Edit selected</button>
        <button type="button" class="danger" data-action="delete">Delete selected</button>
      </div>
      <div class="artsy-card-list"></div>
      <div class="artsy-card-status">No card selected</div>
    `;
    picker.classList.add("artsy-character-picker");
    if (enableQueueSelection) {
      picker.classList.add("artsy-character-queue-picker");
    }

    const filterInput = picker.querySelector('input[type="search"]');
    const listEl = picker.querySelector(".artsy-card-list");
    const statusEl = picker.querySelector(".artsy-card-status");
    const favoritesButton = picker.querySelector('[data-action="favorites"]');
    const franchiseFilters = picker.querySelector('[data-role="franchise-filters"]');
    const creatorSelect = picker.querySelector('[data-role="lora-author-filter"]');
    lazyThumbs = createLazyImageLoader({ root: listEl, rootMargin: "200px 0px" });
    let favoritesOnly = Boolean(storedPrefs.favoritesOnly);
    let chipFilter = String(storedPrefs.chipFilter || "").trim().toLowerCase();
    filterInput.value = storedPrefs.keyword || "";
    favoritesButton.classList.toggle("primary", favoritesOnly);
    if (creatorSelect && storedPrefs.loraAuthor) {
      creatorSelect.dataset.pendingValue = storedPrefs.loraAuthor;
    }
    const quickFilterTagSet = new Set(characterQuickFilterTagList(catalog));
    if (chipFilter && !quickFilterTagSet.has(chipFilter)) {
      chipFilter = "";
    }
    const franchiseChipControls = franchiseFilters
      ? bindFilterChips(franchiseFilters, {
          value: chipFilter,
          onChange: (next) => {
            chipFilter = next;
            render();
          },
        })
      : null;
    bindSearchClear(picker.querySelector(".artsy-search-wrap"), filterInput, {
      onChange: () => {
        persistPickerPrefs();
        render();
      },
    });
    const persistPickerPrefs = () => {
      saveCharacterPickerPrefs(pickerConfig.nodeClass, {
        keyword: filterInput.value,
        favoritesOnly,
        chipFilter,
        loraAuthor: creatorSelect ? creatorSelect.value : "",
        queuePaths: queueSelectedPaths,
      });
    };
    const queuePathSet = () => new Set(queueSelectedPaths);
    const toggleQueuePath = (path, enabled) => {
      const normalized = String(path || "").trim();
      if (!normalized) {
        return;
      }
      if (enabled) {
        if (!queuePathSet().has(normalized)) {
          queueSelectedPaths = [...queueSelectedPaths, normalized];
        }
      } else {
        queueSelectedPaths = queueSelectedPaths.filter((item) => item !== normalized);
      }
      persistPickerPrefs();
    };
    const clearQueueSelection = () => {
      queueSelectedPaths = [];
      persistPickerPrefs();
    };
    const refreshCreatorFilterOptions = () => {
      if (!creatorSelect) {
        return;
      }
      const current = creatorSelect.value;
      const authors = characterLoraAuthors(catalog.cards);
      creatorSelect.innerHTML = [
        `<option value="">All LoRA authors</option>`,
        ...authors.map(
          (author) => `<option value="${author.replace(/"/g, "&quot;")}">${author}</option>`,
        ),
      ].join("");
      const pending = creatorSelect.dataset.pendingValue || "";
      if (pending && authors.includes(pending)) {
        creatorSelect.value = pending;
        delete creatorSelect.dataset.pendingValue;
      } else {
        creatorSelect.value = authors.includes(current) ? current : "";
      }
    };
    const modal = { render: () => render() };
    const afterCatalogRefresh = () => {
      if (!showFranchiseFilters) {
        return;
      }
      mountCharacterQuickFilterChips(franchiseFilters, catalog);
      refreshCreatorFilterOptions();
      franchiseChipControls?.setValue(chipFilter);
    };
    const refreshModalCatalog = async (options) => {
      await refreshCatalog(modal, options);
      afterCatalogRefresh();
    };

    const renderEmpty = () => {
      listEl.innerHTML = "";
      const empty = document.createElement("div");
      empty.className = "artsy-empty";
      empty.innerHTML = [
        "No character cards found.",
        "",
        "Configure the cards folder in:",
        `<code>${catalog.config_file || "config.yaml"}</code>`,
        "",
        "Set:",
        `<code>paths.${pickerConfig.pathKey || "character_cards"}: ${pickerConfig.configuredPathHint}</code>`,
        "",
        `Current setting: <code>${catalog.configured_path || pickerConfig.configuredPathHint}</code>`,
        `Resolved folder: <code>${catalog.directory || ""}</code>`,
        "",
        "Add .yaml/.yml cards to that folder (subfolders are allowed),",
        `or click <b>New card</b> to create one. Use the template fields ${pickerConfig.templateHint}`,
      ].join("<br>");
      listEl.appendChild(empty);
    };

    const updateSelectionStatus = () => {
      const current = selectedCard();
      const weightLabel = selectedWeightLabel(current, overrideWidget, weightWidget);
      const nodeLabel = current
        ? `Node: ${current.name || current.filename} (${current.path}) · ${weightLabel}`
        : selectedPath()
          ? `Node: ${selectedPath()} · ${weightLabel}`
          : "No character selected for node";
      if (!enableQueueSelection) {
        statusEl.textContent = nodeLabel.replace(/^Node: /, "Selected: ");
        return;
      }
      const queueCount = queueSelectedPaths.length;
      const queueLabel = queueCount
        ? `Queue: ${queueCount} character${queueCount === 1 ? "" : "s"}`
        : "Queue: none checked";
      statusEl.textContent = `${nodeLabel} · ${queueLabel}`;
    };

    const buildCardRow = (card) => {
      const row = document.createElement("div");
      const queued = enableQueueSelection && queuePathSet().has(card.path);
      row.className = "artsy-card-row"
        + (card.path === selectedPath() ? " selected" : "")
        + (queued ? " queued" : "");
      row.innerHTML = `
        ${favoriteStarHtml(card.favorite)}
        ${enableQueueSelection ? `<input type="checkbox" ${queued ? "checked" : ""} title="Include in Queue Selection" />` : ""}
        ${characterThumbHtml(card)}
        <div class="meta">
          <div class="name">${card.name || card.filename}</div>
          <div class="path">${card.path}${card.error ? " — " + card.error : ""}</div>
        </div>
        <div class="path">${card.id || ""}</div>
      `;
      bindCharacterThumb(row.querySelector("img.thumb"), {
        title: card.name || card.filename || "Character LoRA preview",
      });
      const queueCheckbox = row.querySelector('input[type="checkbox"]');
      queueCheckbox?.addEventListener("click", (event) => {
        event.stopPropagation();
        toggleQueuePath(card.path, queueCheckbox.checked);
        row.classList.toggle("queued", queueCheckbox.checked);
        updateSelectionStatus();
      });
      row.addEventListener("click", () => setSelectedPath(card.path, modal));
      row.addEventListener("dblclick", () => {
        setSelectedPath(card.path, modal);
        closeModal();
      });
      bindFavoriteStar(row.querySelector(".star"), card, {
        toggle: (_card, favorite) => apiJson(`${apiBase}/favorite`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path: card.path, favorite }),
        }),
        onChanged: () => modal.render(),
        onError: (error) => {
          statusEl.textContent = error.message;
        },
      });
      return row;
    };

    const render = () => {
      rowRenderJob?.cancel();
      persistPickerPrefs();
      const keyword = filterInput.value.trim().toLowerCase();
      const loraAuthor = creatorSelect ? creatorSelect.value : "";
      const cards = (catalog.cards || []).filter((card) => {
        if (favoritesOnly && !card.favorite) {
          return false;
        }
        if (loraAuthor && String(card.lora_author || "").trim() !== loraAuthor) {
          return false;
        }
        if (chipFilter && !matchesCharacterChipFilter(card, chipFilter)) {
          return false;
        }
        return matchesFilter(card, keyword);
      });
      if (!(catalog.cards || []).length) {
        renderEmpty();
        updateSelectionStatus();
        return;
      }
      if (!cards.length) {
        listEl.innerHTML = `<div class="artsy-empty">No cards match this filter.</div>`;
        updateSelectionStatus();
        return;
      }
      statusEl.textContent = `Loading list… 0/${cards.length}`;
      rowRenderJob = renderRowsBatched({
        container: listEl,
        items: cards,
        batchSize: 40,
        buildRow: (card) => buildCardRow(card),
        onProgress: (done, total) => {
          lazyThumbs.observeAll(listEl);
          if (done < total) {
            statusEl.textContent = `Loading list… ${done}/${total}`;
          }
        },
        onDone: () => {
          lazyThumbs.observeAll(listEl);
          updateSelectionStatus();
        },
      });
    };

    filterInput.addEventListener("input", render);
    creatorSelect?.addEventListener("change", render);
    favoritesButton.addEventListener("click", () => {
      favoritesOnly = !favoritesOnly;
      favoritesButton.classList.toggle("primary", favoritesOnly);
      persistPickerPrefs();
      render();
    });
    picker.querySelector('[data-action="refresh"]').addEventListener("click", () => {
      refreshModalCatalog({ refresh: true }).catch((error) => {
        statusEl.textContent = error.message;
      });
    });
    if (showFranchiseFilters) {
      afterCatalogRefresh();
    }
    picker.querySelector('[data-action="new"]').addEventListener("click", () => {
      openEditor({
        apiBase,
        title: "New character card",
        path: "",
        folder: "",
        filename: "new_character.yaml",
        yamlText: catalog.template_yaml || "",
        folders: catalog.folders || [],
        overwrite: false,
        onSaved: async (path) => {
          await refreshModalCatalog({ refresh: true });
          setSelectedPath(path, modal);
        },
      });
    });
    picker.querySelector('[data-action="edit"]').addEventListener("click", async () => {
      const path = selectedPath();
      if (!path) {
        statusEl.textContent = "Select a card to edit.";
        return;
      }
      try {
        const item = await apiJson(`${apiBase}/item?path=${encodeURIComponent(path)}`);
        const parts = path.split("/");
        const filename = parts.pop();
        openEditor({
          apiBase,
          title: "Edit character card",
          path,
          folder: parts.join("/"),
          filename,
          yamlText: item.yaml || "",
          folders: catalog.folders || [],
          overwrite: true,
          onSaved: async () => {
            await refreshModalCatalog({ refresh: true });
          },
        });
      } catch (error) {
        statusEl.textContent = error.message;
      }
    });
    picker.querySelector('[data-action="clear-queue-selection"]')?.addEventListener("click", () => {
      clearQueueSelection();
      modal.render();
    });
    const queueSelectionButton = picker.querySelector('[data-action="queue-selection"]');
    queueSelectionButton?.addEventListener("click", async () => {
      if (queueSelectionButton.disabled) {
        return;
      }
      const knownPaths = new Set((catalog.cards || []).map((card) => card.path));
      const toQueue = queueSelectedPaths.filter((path) => knownPaths.has(path));
      if (!toQueue.length) {
        statusEl.textContent = "Check one or more characters to queue.";
        return;
      }
      const capped = toQueue.length > QUEUE_SELECTION_MAX_COUNT;
      const pathsToRun = toQueue.slice(0, QUEUE_SELECTION_MAX_COUNT);
      const count = pathsToRun.length;
      if (count > QUEUE_SELECTION_WARN_COUNT) {
        const parts = [
          `Queue ${count} ComfyUI job(s)? Each run uses one checked character on this node.`,
          capped
            ? `You checked ${toQueue.length}; only the first ${QUEUE_SELECTION_MAX_COUNT} will be queued.`
            : "",
          "Other graph settings (prompt, seed, checkpoint, etc.) stay the same.",
        ].filter(Boolean);
        const confirmed = await confirmDialog({
          title: "Queue selected characters?",
          message: parts.join("\n\n"),
          confirmLabel: `Queue ${count}`,
          cancelLabel: "Cancel",
        });
        if (!confirmed) {
          return;
        }
      }
      const previousPath = selectedPath();
      queueSelectionButton.disabled = true;
      let queued = 0;
      try {
        for (const path of pathsToRun) {
          queued += 1;
          const card = (catalog.cards || []).find((item) => item.path === path);
          statusEl.textContent = `Queuing ${queued}/${count}: ${card?.name || card?.filename || path}…`;
          setSelectedPath(path, null);
          await app.queuePrompt(0, 1);
        }
        const capNote = capped ? ` (capped at ${QUEUE_SELECTION_MAX_COUNT})` : "";
        statusEl.textContent = `Queued ${count} job(s)${capNote}. Node selection restored.`;
      } catch (error) {
        statusEl.textContent = error.message || String(error);
      } finally {
        setSelectedPath(previousPath, modal);
        queueSelectionButton.disabled = false;
        modal.render();
      }
    });
    picker.querySelector('[data-action="delete"]').addEventListener("click", async () => {
      const path = selectedPath();
      if (!path) {
        statusEl.textContent = "Select a card to delete.";
        return;
      }
      const current = selectedCard();
      const label = current ? `${current.name || current.filename} (${path})` : path;
      const confirmed = await confirmDelete({
        title: "Delete character card?",
        message: `This removes ${label} from disk. This cannot be undone.`,
      });
      if (!confirmed) {
        return;
      }
      try {
        await apiJson(`${apiBase}/delete`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path }),
        });
        if (cardWidget) {
          cardWidget.value = "";
        }
        await refreshModalCatalog({ refresh: true });
      } catch (error) {
        statusEl.textContent = error.message;
      }
    });

    if (catalog.cards?.length) {
      render();
    } else {
      listEl.innerHTML = `<div class="artsy-empty">Loading character cards…</div>`;
      statusEl.textContent = "Loading character cards…";
      refreshModalCatalog({ refresh: false }).catch((error) => {
        statusEl.textContent = error.message;
        renderEmpty();
      });
    }
    filterInput.focus();
  };

  choiceButton.addEventListener("click", openModal);

  node.addDOMWidget("card_picker", "ARTSY_CARD_PICKER", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 46,
  });
  // Keep the card picker above the optional LoRA weight override.
  const pickerIndex = node.widgets.findIndex((widget) => widget.name === "card_picker");
  if (pickerIndex > 0) {
    const [pickerWidget] = node.widgets.splice(pickerIndex, 1);
    const cardIndex = node.widgets.findIndex((widget) => widget.name === "card");
    node.widgets.splice(cardIndex + 1, 0, pickerWidget);
  }

  fitCompactNode(node, 320, 160, 520);
  renderChoice();
  refreshCatalog(null, { refresh: false }).catch((error) => {
    updateChoiceButton(choiceButton, {
      name: "Could not load cards",
      detail: error.message,
    });
  });
}

function isCardNode(node) {
  const names = [node?.comfyClass, node?.type, node?.constructor?.comfyClass];
  return (
    names.includes(ILLUSTRIOUS_NODE_CLASS)
    || names.includes(KREA2_NODE_CLASS)
    || names.includes(MINIMAX_H3_IMAGE_NODE_CLASS)
    || names.includes("LoadCharacterCard")
  );
}

app.registerExtension({
  name: "ArtsyStages.CharacterCardPicker",
  async nodeCreated(node) {
    if (!isCardNode(node)) {
      return;
    }
    attachPicker(node);
  },
  async loadedGraphNode(node) {
    if (!isCardNode(node)) {
      return;
    }
    attachPicker(node);
  },
});
