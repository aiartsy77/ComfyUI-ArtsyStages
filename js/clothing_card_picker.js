import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { fetchCardCatalog } from "./card_catalog.js";
import {
  bindFavoriteStar,
  bindPreviewImage,
  confirmDelete,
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

const NODE_CLASS = "ArtsyStages_SelectClothing";
const STYLE_IDS = {
  base: "artsy-stages-character-card-css",
  scene: "artsy-stages-scene-card-css",
  style: "artsy-stages-style-card-css",
  clothing: "artsy-stages-clothing-card-css",
};

function loadStyles() {
  const sheets = [
    [STYLE_IDS.base, "./character_card_picker.css"],
    [STYLE_IDS.scene, "./scene_cards.css"],
    [STYLE_IDS.style, "./style_cards.css"],
    [STYLE_IDS.clothing, "./clothing_cards.css"],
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
    card.lora_path,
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
    clothing: {
      upper_body: "",
      lower_body: "",
      extra_front: "",
      extra_rear: "",
      footwear: "",
      lora: "",
    },
    extra: "",
    extra_negative: "",
    tags: [],
    notes: "",
  };
}

function collectForm(editor) {
  const clothing = emptyCard().clothing;
  clothing.upper_body = editor.querySelector('[name="upper_body"]').value;
  clothing.lower_body = editor.querySelector('[name="lower_body"]').value;
  clothing.extra_front = editor.querySelector('[name="extra_front"]').value;
  clothing.extra_rear = editor.querySelector('[name="extra_rear"]').value;
  clothing.footwear = editor.querySelector('[name="footwear"]').value;
  clothing.lora = editor.querySelector('[name="lora"]').value.trim();
  return {
    id: editor.querySelector('[name="id"]').value.trim(),
    name: editor.querySelector('[name="name"]').value.trim(),
    clothing,
    extra: editor.querySelector('[name="extra"]').value,
    extra_negative: editor.querySelector('[name="extra_negative"]').value,
    tags: editor
      .querySelector('[name="tags"]')
      .value.split(",")
      .map((item) => item.trim())
      .filter(Boolean),
    notes: editor.querySelector('[name="notes"]').value,
  };
}

function fillForm(editor, card) {
  const clothing = card.clothing || {};
  const setValue = (name, value) => {
    const field = editor.querySelector(`[name="${name}"]`);
    if (field) {
      field.value = value ?? "";
    }
  };
  setValue("id", card.id || "");
  setValue("name", card.name || "");
  setValue("upper_body", clothing.upper_body || "");
  setValue("lower_body", clothing.lower_body || "");
  setValue("extra_front", clothing.extra_front || "");
  setValue("extra_rear", clothing.extra_rear || "");
  setValue("footwear", clothing.footwear || "");
  setValue("lora", clothing.lora || "");
  setValue("extra", card.extra || "");
  setValue("extra_negative", card.extra_negative || "");
  setValue("tags", (card.tags || []).join(", "));
  setValue("notes", card.notes || "");
}

function loraPreviewUrl(loraPath) {
  if (!loraPath) {
    return "";
  }
  return api.apiURL(`/artsy_stages/loras/preview?path=${encodeURIComponent(loraPath)}`);
}

function clothingThumbHtml(card) {
  if (!card.lora_path) {
    return `<div class="thumb empty"></div>`;
  }
  return `<img class="thumb" alt="" decoding="async" data-src="${loraPreviewUrl(card.lora_path)}" />`;
}

function bindClothingThumb(image, { title } = {}) {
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

function openNewCardChoice({ onBlank, onFromLora }) {
  const backdrop = document.createElement("div");
  backdrop.className = "artsy-modal-backdrop artsy-editor-backdrop";
  const dialog = document.createElement("div");
  dialog.className = "artsy-editor artsy-confirm";
  stopNodeDrag(dialog);
  dialog.innerHTML = `
    <h3>New clothing card</h3>
    <div class="artsy-confirm-message">Create a blank card, or prefill the clothing LoRA from a file already installed in ComfyUI.</div>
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
    title: "Choose clothing LoRA",
  });
  picker.innerHTML = `
    <div class="artsy-card-toolbar">
      <input type="search" placeholder="Filter LoRAs" />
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
            const resolved = await apiJson(
              `/artsy_stages/clothing_cards/from_lora?path=${encodeURIComponent(lora.path)}`,
            );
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

function applyLoraToCard(card, loraCard) {
  const next = {
    ...emptyCard(),
    ...card,
    clothing: { ...emptyCard().clothing, ...(card.clothing || {}) },
  };
  if (!next.id) {
    next.id = loraCard.id || "";
  }
  if (!next.name) {
    next.name = loraCard.name || "";
  }
  next.clothing.lora = loraCard.clothing?.lora || next.clothing.lora;
  const trigger = (loraCard.extra || "").trim();
  if (trigger && !(next.extra || "").toLowerCase().includes(trigger.toLowerCase())) {
    next.extra = [next.extra, trigger].filter(Boolean).join(", ");
  }
  return next;
}

function openEditor({ title, path, folder, filename, card, yamlText, catalog, overwrite, onSaved }) {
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
        <input name="filename" placeholder="clothing.yaml" />
      </label>
    </div>
    <div class="artsy-editor-tabs">
      <button type="button" class="active" data-tab="form">Form</button>
      <button type="button" data-tab="yaml">YAML</button>
    </div>
    <div class="artsy-form-pane artsy-clothing-form">
      <div class="artsy-form-grid">
        <label>Id<input name="id" /></label>
        <label>Name<input name="name" /></label>
      </div>
      <label>Upper body<textarea name="upper_body"></textarea></label>
      <label>Lower body<textarea name="lower_body"></textarea></label>
      <label>Extra front<textarea name="extra_front"></textarea></label>
      <label>Extra rear<textarea name="extra_rear"></textarea></label>
      <label>Footwear<textarea name="footwear"></textarea></label>
      <div class="artsy-clothing-lora-row">
        <label>LoRA<input name="lora" placeholder="<lora:Satin_nightdress:1>" /></label>
        <button type="button" data-action="choose-lora">Choose LoRA</button>
      </div>
      <label>Extra<textarea name="extra"></textarea></label>
      <label>Extra negative<textarea name="extra_negative"></textarea></label>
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
        const preview = await apiJson("/artsy_stages/clothing_cards/preview", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ card: currentCard }),
        });
        yamlInput.value = preview.yaml || "";
        currentCard = preview.card || currentCard;
      } else if (tab === "form" && activeTab === "yaml") {
        const preview = await apiJson("/artsy_stages/clothing_cards/preview", {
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
  editor.querySelector('[data-action="choose-lora"]').onclick = () => {
    openLoraBrowser({
      onSelect: (loraCard) => {
        currentCard = applyLoraToCard(collectForm(editor), loraCard);
        fillForm(editor, currentCard);
      },
    }).catch((error) => {
      errorBox.hidden = false;
      errorBox.textContent = error.message;
    });
  };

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
      const saved = await apiJson("/artsy_stages/clothing_cards/item", {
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

function attachPicker(node) {
  if (node.__artsyClothingPicker) {
    return;
  }
  node.__artsyClothingPicker = true;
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

  const selectedPath = () => (cardWidget ? String(cardWidget.value || "") : "");
  const selectedCard = () => (catalog.cards || []).find((card) => card.path === selectedPath());

  const renderChoice = () => {
    const current = selectedCard();
    updateChoiceButton(choiceButton, {
      name: current?.name || current?.filename || selectedPath(),
      detail: current ? current.path : selectedPath(),
      emptyName: "No clothing selected",
      emptyDetail: "Click to choose, filter, or manage clothing cards",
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
    catalog = await fetchCardCatalog("/artsy_stages/clothing_cards", apiJson, {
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
    const { picker, close: closeModal } = openPickerDialog({
      title: "Select clothing",
      onClose: () => {
        pickerOpen = false;
        rowRenderJob?.cancel();
        lazyThumbs?.disconnect();
      },
    });

    picker.innerHTML = `
      <div class="artsy-card-toolbar">
        <input type="search" placeholder="Filter clothing cards" />
        <button type="button" data-action="favorites" title="Show favorites only">★</button>
        <button type="button" data-action="refresh" title="Refresh">↻</button>
      </div>
      <div class="artsy-card-actions">
        <button type="button" class="primary" data-action="new">New card</button>
        <button type="button" data-action="edit">Edit selected</button>
        <button type="button" class="danger" data-action="delete">Delete selected</button>
      </div>
      <div class="artsy-card-list"></div>
      <div class="artsy-card-status">No card selected</div>
    `;
    picker.classList.add("artsy-clothing-picker");

    const filterInput = picker.querySelector('input[type="search"]');
    const listEl = picker.querySelector(".artsy-card-list");
    const statusEl = picker.querySelector(".artsy-card-status");
    const favoritesButton = picker.querySelector('[data-action="favorites"]');
    lazyThumbs = createLazyImageLoader({ root: listEl, rootMargin: "200px 0px" });
    let favoritesOnly = false;
    const modal = { render: () => render() };

    const updateSelectionStatus = () => {
      const current = selectedCard();
      statusEl.textContent = current
        ? `Selected: ${current.name || current.filename} (${current.path})`
        : selectedPath()
          ? `Selected: ${selectedPath()}`
          : "No card selected";
    };

    const buildCardRow = (card) => {
      const row = document.createElement("div");
      row.className = "artsy-card-row" + (card.path === selectedPath() ? " selected" : "");
      row.innerHTML = `
        ${favoriteStarHtml(card.favorite)}
        ${clothingThumbHtml(card)}
        <div class="meta">
          <div class="name">${card.name || card.filename}</div>
          <div class="path">${card.prompt || card.path}${card.error ? " — " + card.error : ""}</div>
          <div class="artsy-badge-row">${(card.tags || []).map((tag) => `<span class="artsy-badge">${tag}</span>`).join("")}</div>
        </div>
        <div class="path">${card.id || ""}</div>
      `;
      bindClothingThumb(row.querySelector("img.thumb"), {
        title: card.name || card.filename || "Clothing preview",
      });
      row.addEventListener("click", () => setSelectedPath(card.path, modal));
      row.addEventListener("dblclick", () => {
        setSelectedPath(card.path, modal);
        closeModal();
      });
      bindFavoriteStar(row.querySelector(".star"), card, {
        toggle: (_card, favorite) => apiJson("/artsy_stages/clothing_cards/favorite", {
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

    const renderEmpty = () => {
      listEl.innerHTML = "";
      const empty = document.createElement("div");
      empty.className = "artsy-empty";
      empty.innerHTML = [
        "No clothing cards found.",
        "",
        "Configure the cards folder in:",
        `<code>${catalog.config_file || "config.yaml"}</code>`,
        "",
        "Set:",
        "<code>paths.clothing_cards: /data/cards/illustrious/clothing</code>",
        "",
        `Current setting: <code>${catalog.configured_path || "/data/cards/illustrious/clothing"}</code>`,
        `Resolved folder: <code>${catalog.directory || ""}</code>`,
        "",
        "Add .yaml/.yml cards, or click <b>New card</b>.",
      ].join("<br>");
      listEl.appendChild(empty);
    };

    const render = () => {
      rowRenderJob?.cancel();
      const keyword = filterInput.value.trim().toLowerCase();
      const cards = (catalog.cards || []).filter((card) => {
        if (favoritesOnly && !card.favorite) {
          return false;
        }
        return matchesFilter(card, keyword);
      });
      if (!(catalog.cards || []).length) {
        renderEmpty();
        statusEl.textContent = "Loading clothing cards…";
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

    const openBlankEditor = (card = null, extras = {}) => {
      openEditor({
        title: "New clothing card",
        path: "",
        folder: extras.folder || "",
        filename: extras.filename || "new_clothing.yaml",
        card: card || catalog.template || emptyCard(),
        yamlText: extras.yamlText || catalog.template_yaml || "",
        catalog,
        overwrite: false,
        onSaved: async (path) => {
          await refreshCatalog(modal, { refresh: true });
          setSelectedPath(path, modal);
        },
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
      openNewCardChoice({
        onBlank: () => openBlankEditor(),
        onFromLora: () => {
          openLoraBrowser({
            onSelect: (card) => {
              const folder = card.folder || card.creator || "";
              openBlankEditor(card, {
                folder: (catalog.folders || []).includes(folder) ? folder : "",
                filename: card.filename || "new_clothing.yaml",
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
      const path = selectedPath();
      if (!path) {
        statusEl.textContent = "Select a card to edit.";
        return;
      }
      try {
        const item = await apiJson(`/artsy_stages/clothing_cards/item?path=${encodeURIComponent(path)}`);
        const parts = path.split("/");
        const filename = parts.pop();
        openEditor({
          title: "Edit clothing card",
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
        });
      } catch (error) {
        statusEl.textContent = error.message;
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
        title: "Delete clothing card?",
        message: `This removes ${label} from disk. This cannot be undone.`,
      });
      if (!confirmed) {
        return;
      }
      try {
        await apiJson("/artsy_stages/clothing_cards/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path }),
        });
        if (cardWidget) {
          cardWidget.value = "";
        }
        await refreshCatalog(modal, { refresh: true });
      } catch (error) {
        statusEl.textContent = error.message;
      }
    });

    if (catalog.cards?.length) {
      render();
    } else {
      listEl.innerHTML = `<div class="artsy-empty">Loading clothing cards…</div>`;
      statusEl.textContent = "Loading clothing cards…";
      refreshCatalog(modal, { refresh: false }).catch((error) => {
        statusEl.textContent = error.message;
        renderEmpty();
      });
    }
    filterInput.focus();
  };

  choiceButton.addEventListener("click", openModal);

  node.addDOMWidget("card_picker", "ARTSY_CLOTHING_CARD_PICKER", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 46,
  });
  // Keep the card picker above the optional weight and color overrides.
  const pickerIndex = node.widgets.findIndex((widget) => widget.name === "card_picker");
  if (pickerIndex > 0) {
    const [pickerWidget] = node.widgets.splice(pickerIndex, 1);
    const cardIndex = node.widgets.findIndex((widget) => widget.name === "card");
    node.widgets.splice(cardIndex + 1, 0, pickerWidget);
  }

  fitCompactNode(node, 320, 220, 520);
  renderChoice();
  refreshCatalog(null, { refresh: false }).catch((error) => {
    updateChoiceButton(choiceButton, {
      name: "Could not load cards",
      detail: error.message,
    });
  });
}

function isClothingNode(node) {
  const names = [node?.comfyClass, node?.type, node?.constructor?.comfyClass];
  return names.includes(NODE_CLASS) || names.includes("SelectClothing");
}

app.registerExtension({
  name: "ArtsyStages.ClothingCardPicker",
  async nodeCreated(node) {
    if (!isClothingNode(node)) {
      return;
    }
    attachPicker(node);
  },
  async loadedGraphNode(node) {
    if (!isClothingNode(node)) {
      return;
    }
    attachPicker(node);
  },
});
