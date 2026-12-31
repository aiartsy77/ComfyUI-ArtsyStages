import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { fetchCardCatalog } from "./card_catalog.js";
import {
  bindFavoriteStar,
  bindFilterChips,
  confirmDelete,
  createChoiceButton,
  favoriteStarHtml,
  fitCompactNode,
  hideWidget,
  openPickerDialog,
  stopNodeDrag,
  updateChoiceButton,
} from "./picker_ui.js";

const ILLUSTRIOUS_NODE_CLASS = "ArtsyStages_SelectLocation";
const KREA2_NODE_CLASS = "ArtsyStages_SelectKrea2Location";

const PICKER_CONFIGS = {
  [ILLUSTRIOUS_NODE_CLASS]: {
    nodeClass: ILLUSTRIOUS_NODE_CLASS,
    apiBase: "/artsy_stages/location_cards",
    dialogTitle: "Select location",
    emptyName: "Character locations",
    emptyDetail: "Click to choose a location card, or keep the character card list",
    configuredPathHint: "/data/cards/illustrious/locations",
    showCharacterButton: true,
    kindFilters: [
      ["", "All"],
      ["singular", "Singular"],
      ["lora", "LoRA"],
    ],
    matchesKind: (card, kind) => {
      if (kind === "singular") {
        return isSingularLocation(card);
      }
      if (kind === "lora") {
        return isLoraLocation(card);
      }
      return true;
    },
  },
  [KREA2_NODE_CLASS]: {
    nodeClass: KREA2_NODE_CLASS,
    apiBase: "/artsy_stages/krea2_location_cards",
    dialogTitle: "Select Krea 2 location",
    emptyName: "None",
    emptyDetail: "No location card",
    configuredPathHint: "/data/cards/krea2/locations",
    showCharacterButton: false,
    allowNone: true,
    kindFilters: [
      ["", "All"],
      ["prompt", "Prompt"],
      ["lora", "LoRA"],
    ],
    matchesKind: (card, kind) => {
      if (kind === "prompt") {
        return !isLoraLocation(card);
      }
      if (kind === "lora") {
        return isLoraLocation(card);
      }
      return true;
    },
  },
};

const STYLE_IDS = {
  base: "artsy-stages-character-card-css",
  scene: "artsy-stages-scene-card-css",
  location: "artsy-stages-location-card-css",
};

function loadStyles() {
  const sheets = [
    [STYLE_IDS.base, "./character_card_picker.css"],
    [STYLE_IDS.scene, "./scene_cards.css"],
    [STYLE_IDS.location, "./location_cards.css"],
  ];
  for (const [id, href] of sheets) {
    if (document.getElementById(id)) {
      continue;
    }
    const link = document.createElement("link");
    link.id = id;
    link.rel = "stylesheet";
    link.href = new URL(href, import.meta.url).href;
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

function cardTags(card) {
  return (card.tags || []).map((tag) => String(tag || "").trim().toLowerCase()).filter(Boolean);
}

function isSingularLocation(card) {
  return cardTags(card).includes("singular") || Number(card.count) === 1;
}

function isLoraLocation(card) {
  return Boolean(String(card.lora || "").trim()) || cardTags(card).includes("lora");
}

function locationBadges(card) {
  const badges = [...(card.tags || [])];
  if (isSingularLocation(card) && !cardTags(card).includes("singular")) {
    badges.unshift("singular");
  }
  if (isLoraLocation(card) && !cardTags(card).includes("lora")) {
    badges.unshift("lora");
  }
  return badges;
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
    card.prompt,
    (card.tags || []).join(" "),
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

function emptyCard() {
  return {
    id: "",
    name: "",
    lora: "",
    locations: [""],
    tags: [],
    notes: "",
  };
}

function locationLines(card) {
  const locations = Array.isArray(card?.locations) ? card.locations : [];
  return locations.map((item) => String(item || "").trim()).filter(Boolean).join("\n");
}

function collectForm(editor) {
  return {
    id: editor.querySelector('[name="id"]').value.trim(),
    name: editor.querySelector('[name="name"]').value.trim(),
    lora: editor.querySelector('[name="lora"]').value.trim(),
    locations: editor
      .querySelector('[name="locations"]')
      .value.split("\n")
      .map((item) => item.trim())
      .filter(Boolean),
    tags: editor
      .querySelector('[name="tags"]')
      .value.split(",")
      .map((item) => item.trim())
      .filter(Boolean),
    notes: editor.querySelector('[name="notes"]').value,
  };
}

function fillForm(editor, card) {
  const setValue = (name, value) => {
    const field = editor.querySelector(`[name="${name}"]`);
    if (field) {
      field.value = value ?? "";
    }
  };
  setValue("id", card.id || "");
  setValue("name", card.name || "");
  setValue("lora", card.lora || "");
  setValue("locations", locationLines(card));
  setValue("tags", (card.tags || []).join(", "));
  setValue("notes", card.notes || "");
}

function openEditor({ title, path, folder, filename, card, yamlText, catalog, overwrite, onSaved, apiBase }) {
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
        <input name="filename" placeholder="location.yaml" />
      </label>
    </div>
    <div class="artsy-editor-tabs">
      <button type="button" class="active" data-tab="form">Form</button>
      <button type="button" data-tab="yaml">YAML</button>
    </div>
    <div class="artsy-form-pane artsy-location-form">
      <div class="artsy-form-grid">
        <label>Id<input name="id" /></label>
        <label>Name<input name="name" /></label>
      </div>
      <label>LoRA<input name="lora" placeholder="<lora:location_lora:1>" /></label>
      <label>Locations<textarea name="locations" placeholder="one location prompt per line"></textarea></label>
      <label>Tags<input name="tags" placeholder="comma,separated,tags" /></label>
      <label>Notes<textarea name="notes" class="artsy-notes"></textarea></label>
    </div>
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
  let currentCard = card || emptyCard();
  let activeTab = "form";

  folderSelect.value = folder || "";
  filenameInput.value = filename || "";
  yamlInput.value = yamlText || "";
  fillForm(editor, currentCard);
  if (overwrite) {
    filenameInput.disabled = true;
    folderSelect.disabled = true;
    newFolderInput.disabled = true;
  }

  const setTab = async (tab) => {
    errorBox.hidden = true;
    try {
      if (tab === "yaml" && activeTab === "form") {
        currentCard = collectForm(editor);
        const preview = await apiJson(`${apiBase}/preview`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ card: currentCard }),
        });
        yamlInput.value = preview.yaml || "";
        currentCard = preview.card || currentCard;
      } else if (tab === "form" && activeTab === "yaml") {
        const preview = await apiJson(`${apiBase}/preview`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ yaml: yamlInput.value }),
        });
        currentCard = preview.card || currentCard;
        fillForm(editor, currentCard);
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
        payload.card = collectForm(editor);
      }
      const saved = await apiJson(`${apiBase}/item`, {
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

function attachPicker(node, config) {
  if (node.__artsyLocationPicker) {
    return;
  }
  node.__artsyLocationPicker = true;
  loadStyles();

  const cardWidget = node.widgets?.find((widget) => widget.name === "card");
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

  const allowNone = Boolean(config.allowNone);
  const isNoneValue = (value) => allowNone && (!value || String(value).trim().toLowerCase() === "none");
  const selectedPath = () => (cardWidget ? String(cardWidget.value || "") : "");
  const selectedCard = () => (catalog.cards || []).find((card) => card.path === selectedPath());

  const renderChoice = () => {
    const current = selectedCard();
    const noneSelected = isNoneValue(selectedPath());
    updateChoiceButton(choiceButton, {
      name: noneSelected ? "None" : current?.name || current?.filename || selectedPath(),
      detail: noneSelected ? config.emptyDetail : current ? current.path : selectedPath(),
      emptyName: config.emptyName,
      emptyDetail: config.emptyDetail,
    });
  };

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
    catalog = await fetchCardCatalog(config.apiBase, apiJson, {
      includeTemplate: refresh || !catalog.template_yaml,
      refresh,
    });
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
    const { picker, close: closeModal } = openPickerDialog({
      title: config.dialogTitle,
      onClose: () => {
        pickerOpen = false;
      },
    });

    const kindFilterButtons = config.kindFilters
      .map(([value, label]) => `<button type="button" data-filter="${value}">${label}</button>`)
      .join("");
    picker.innerHTML = `
      <div class="artsy-card-toolbar">
        <input type="search" placeholder="Filter location cards" />
        <button type="button" data-action="favorites" title="Show favorites only">★</button>
        <button type="button" data-action="refresh" title="Refresh">↻</button>
      </div>
      <div class="artsy-filter-chips" data-role="kind-filters">
        ${kindFilterButtons}
      </div>
      <div class="artsy-card-actions">
        <button type="button" class="primary" data-action="new">New card</button>
        <button type="button" data-action="edit">Edit selected</button>
        ${config.showCharacterButton ? '<button type="button" data-action="character">Use character locations</button>' : ""}
        <button type="button" class="danger" data-action="delete">Delete selected</button>
      </div>
      <div class="artsy-card-list"></div>
      <div class="artsy-card-status">No card selected</div>
    `;
    picker.classList.add("artsy-location-picker");

    const filterInput = picker.querySelector('input[type="search"]');
    const listEl = picker.querySelector(".artsy-card-list");
    const statusEl = picker.querySelector(".artsy-card-status");
    const favoritesButton = picker.querySelector('[data-action="favorites"]');
    let favoritesOnly = false;
    let kindFilter = "";
    const modal = { render: () => render() };
    bindFilterChips(picker.querySelector('[data-role="kind-filters"]'), {
      value: kindFilter,
      onChange: (next) => {
        kindFilter = next;
        render();
      },
    });

    const appendNoneRow = () => {
      const row = document.createElement("div");
      row.className = "artsy-card-row" + (isNoneValue(selectedPath()) ? " selected" : "");
      row.innerHTML = `
        <div></div>
        <div class="meta">
          <div class="name">None</div>
          <div class="path">No location card</div>
        </div>
        <div class="path">none</div>
      `;
      row.addEventListener("click", () => setSelectedPath("None", modal));
      row.addEventListener("dblclick", () => {
        setSelectedPath("None", modal);
        closeModal();
      });
      listEl.appendChild(row);
    };

    const renderEmpty = () => {
      listEl.innerHTML = "";
      if (allowNone) {
        appendNoneRow();
      }
      const empty = document.createElement("div");
      empty.className = "artsy-empty";
      empty.innerHTML = [
        "No location cards found.",
        "",
        "Configure the cards folder in:",
        `<code>${catalog.config_file || "config.yaml"}</code>`,
        "",
        "Set:",
        `<code>paths.${config.nodeClass === KREA2_NODE_CLASS ? "krea2_location_cards" : "location_cards"}: ${config.configuredPathHint}</code>`,
        "",
        `Current setting: <code>${catalog.configured_path || config.configuredPathHint}</code>`,
        `Resolved folder: <code>${catalog.directory || ""}</code>`,
        "",
        "Add .yaml/.yml cards, or click <b>New card</b>.",
      ].join("<br>");
      listEl.appendChild(empty);
    };

    const render = () => {
      const keyword = filterInput.value.trim().toLowerCase();
      const cards = (catalog.cards || []).filter((card) => {
        if (favoritesOnly && !card.favorite) {
          return false;
        }
        if (!config.matchesKind(card, kindFilter)) {
          return false;
        }
        return matchesFilter(card, keyword);
      });
      const showNone = allowNone && (!keyword || "none".includes(keyword) || "no location card".includes(keyword));
      if (!(catalog.cards || []).length) {
        renderEmpty();
      } else if (!cards.length && !showNone) {
        listEl.innerHTML = `<div class="artsy-empty">No cards match this filter.</div>`;
      } else {
        listEl.innerHTML = "";
        if (showNone) {
          appendNoneRow();
        }
        for (const card of cards) {
          const row = document.createElement("div");
          row.className = "artsy-card-row" + (card.path === selectedPath() ? " selected" : "");
          row.innerHTML = `
            ${favoriteStarHtml(card.favorite)}
            <div class="meta">
              <div class="name">${card.name || card.filename}</div>
              <div class="path">${card.prompt || card.path}${card.error ? " — " + card.error : ""}</div>
              <div class="artsy-badge-row">${locationBadges(card).map((tag) => `<span class="artsy-badge">${tag}</span>`).join("")}</div>
            </div>
            <div class="path">${card.count || ""}</div>
          `;
          row.addEventListener("click", () => setSelectedPath(card.path, modal));
          row.addEventListener("dblclick", () => {
            setSelectedPath(card.path, modal);
            closeModal();
          });
          bindFavoriteStar(row.querySelector(".star"), card, {
            toggle: (_card, favorite) => apiJson(`${config.apiBase}/favorite`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ path: card.path, favorite }),
            }),
            onChanged: () => modal.render(),
            onError: (error) => {
              statusEl.textContent = error.message;
            },
          });
          listEl.appendChild(row);
        }
      }
      const current = selectedCard();
      statusEl.textContent = isNoneValue(selectedPath())
        ? "Selected: None"
        : current
          ? `Selected: ${current.name || current.filename} (${current.path})`
          : selectedPath()
            ? `Selected: ${selectedPath()}`
            : config.emptyDetail;
    };

    const openBlankEditor = (card = null, extras = {}) => {
      openEditor({
        title: "New location card",
        path: "",
        folder: extras.folder || "",
        filename: extras.filename || "new_location.yaml",
        card: card || catalog.template || emptyCard(),
        yamlText: extras.yamlText || catalog.template_yaml || "",
        catalog,
        overwrite: false,
        onSaved: async (path) => {
          await refreshCatalog(modal, { refresh: true });
          setSelectedPath(path, modal);
        },
        apiBase: config.apiBase,
      });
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
      openBlankEditor();
    });
    if (config.showCharacterButton) {
      picker.querySelector('[data-action="character"]').addEventListener("click", () => {
        setSelectedPath("", modal);
        closeModal();
      });
    }
    picker.querySelector('[data-action="edit"]').addEventListener("click", async () => {
      const path = selectedPath();
      if (!path || isNoneValue(path)) {
        statusEl.textContent = "Select a card to edit.";
        return;
      }
      try {
        const item = await apiJson(`${config.apiBase}/item?path=${encodeURIComponent(path)}`);
        const parts = path.split("/");
        const filename = parts.pop();
        openEditor({
          title: "Edit location card",
          path,
          folder: parts.join("/"),
          filename,
          card: item.card || selectedCard(),
          yamlText: item.yaml || "",
          catalog,
          overwrite: true,
          onSaved: async () => {
            await refreshCatalog(modal, { refresh: true });
          },
          apiBase: config.apiBase,
        });
      } catch (error) {
        statusEl.textContent = error.message;
      }
    });
    picker.querySelector('[data-action="delete"]').addEventListener("click", async () => {
      const path = selectedPath();
      if (!path || isNoneValue(path)) {
        statusEl.textContent = "Select a card to delete.";
        return;
      }
      const current = selectedCard();
      const label = current ? `${current.name || current.filename} (${path})` : path;
      const confirmed = await confirmDelete({
        title: "Delete location card?",
        message: `This removes ${label} from disk. This cannot be undone.`,
      });
      if (!confirmed) {
        return;
      }
      try {
        await apiJson(`${config.apiBase}/delete`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path }),
        });
        if (cardWidget) {
          cardWidget.value = allowNone ? "None" : "";
        }
        await refreshCatalog(modal, { refresh: true });
      } catch (error) {
        statusEl.textContent = error.message;
      }
    });

    if (catalog.cards?.length) {
      render();
    } else {
      listEl.innerHTML = `<div class="artsy-empty">Loading location cards…</div>`;
      statusEl.textContent = "Loading location cards…";
      refreshCatalog(modal, { refresh: false }).catch((error) => {
        statusEl.textContent = error.message;
        renderEmpty();
      });
    }
    filterInput.focus();
  };

  choiceButton.addEventListener("click", openModal);

  node.addDOMWidget("card_picker", "ARTSY_LOCATION_CARD_PICKER", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 46,
  });
  const pickerIndex = node.widgets.findIndex((widget) => widget.name === "card_picker");
  if (pickerIndex > 0) {
    const [pickerWidget] = node.widgets.splice(pickerIndex, 1);
    const cardIndex = node.widgets.findIndex((widget) => widget.name === "card");
    node.widgets.splice(cardIndex + 1, 0, pickerWidget);
  }

  fitCompactNode(node, 320, 280, 560);
  renderChoice();
  refreshCatalog(null, { refresh: false }).catch((error) => {
    updateChoiceButton(choiceButton, {
      name: "Could not load cards",
      detail: error.message,
    });
  });
}

function pickerConfigForNode(node) {
  const names = [node?.comfyClass, node?.type, node?.constructor?.comfyClass];
  for (const nodeClass of names) {
    if (nodeClass && PICKER_CONFIGS[nodeClass]) {
      return PICKER_CONFIGS[nodeClass];
    }
  }
  if (names.includes("SelectLocation")) {
    return PICKER_CONFIGS[ILLUSTRIOUS_NODE_CLASS];
  }
  if (names.includes("SelectKrea2Location")) {
    return PICKER_CONFIGS[KREA2_NODE_CLASS];
  }
  return null;
}

app.registerExtension({
  name: "ArtsyStages.LocationCardPicker",
  async nodeCreated(node) {
    const config = pickerConfigForNode(node);
    if (!config) {
      return;
    }
    attachPicker(node, config);
  },
  async loadedGraphNode(node) {
    const config = pickerConfigForNode(node);
    if (!config) {
      return;
    }
    attachPicker(node, config);
  },
});
