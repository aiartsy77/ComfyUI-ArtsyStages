import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { fetchCardCatalog } from "./card_catalog.js";
import {
  bindFavoriteStar,
  confirmDelete,
  favoriteStarHtml,
  fitCompactNode,
  hideWidget,
  openPickerDialog,
  stopNodeDrag,
} from "./picker_ui.js";

const STYLE_IDS = {
  base: "artsy-stages-character-card-css",
  extra: "artsy-stages-extra-card-css",
};
const EXTRA_NODE = "ArtsyStages_Extra";
const COMPOSE_NODES = new Set([
  "ArtsyStages_ComposeScene",
  "ArtsyStages_ComposeNaturalScene",
]);
const BUILD_PROMPT_NODE = "ArtsyStages_BuildPromptParts";
const STAGE_SETTINGS_NODE = "ArtsyStages_StageSettings";
const CARD_TYPE = "extra";

function loadStyles() {
  if (!document.getElementById(STYLE_IDS.base)) {
    const link = document.createElement("link");
    link.id = STYLE_IDS.base;
    link.rel = "stylesheet";
    link.href = new URL("./character_card_picker.css", import.meta.url).href;
    document.head.appendChild(link);
  }
  if (!document.getElementById(STYLE_IDS.extra)) {
    const link = document.createElement("link");
    link.id = STYLE_IDS.extra;
    link.rel = "stylesheet";
    link.href = new URL("./extra_cards.css", import.meta.url).href;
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

function nodeClassName(node) {
  return node?.comfyClass || node?.type || node?.constructor?.comfyClass || "";
}

export function joinExtraText(current, snippet) {
  const left = String(current || "").trim().replace(/,+\s*$/, "");
  const right = String(snippet || "").trim().replace(/^\s*,+/, "");
  if (!left) {
    return right;
  }
  if (!right) {
    return left;
  }
  return `${left}, ${right}`;
}

function suggestedId(text) {
  const cleaned = String(text || "")
    .replace(/<lora:[^>]+>/gi, " ")
    .replace(/[^A-Za-z0-9._ -]+/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 4)
    .join("_")
    .slice(0, 40);
  return cleaned || "extra";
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
    card.prompt,
    (card.tags || []).join(" "),
    card.notes,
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

function emptyExtraCard(prompt = "") {
  return { id: "", name: "", kind: "prompt", prompt, tags: [], notes: "" };
}

function collectExtraForm(editor) {
  return {
    id: editor.querySelector('[name="id"]').value.trim(),
    name: editor.querySelector('[name="name"]').value.trim(),
    kind: "prompt",
    prompt: editor.querySelector('[name="prompt"]').value,
    tags: editor
      .querySelector('[name="tags"]')
      .value.split(",")
      .map((item) => item.trim())
      .filter(Boolean),
    notes: editor.querySelector('[name="notes"]').value,
  };
}

function openExtraEditor({ title, path, folder, filename, card, yamlText, catalog, overwrite, onSaved }) {
  const backdrop = document.createElement("div");
  backdrop.className = "artsy-modal-backdrop artsy-editor-backdrop";
  const editor = document.createElement("div");
  editor.className = "artsy-editor artsy-extra-editor";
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
        <input name="filename" placeholder="extra.yaml" />
      </label>
    </div>
    <div class="artsy-editor-tabs">
      <button type="button" class="active" data-tab="form">Form</button>
      <button type="button" data-tab="yaml">YAML</button>
    </div>
    <div class="artsy-form-pane">
      <div class="artsy-form-grid">
        <label>Id<input name="id" /></label>
        <label>Name<input name="name" /></label>
      </div>
      <label>Extra<textarea name="prompt" class="artsy-extra-prompt"></textarea></label>
      <div class="hint">Store the whole extra snippet, including LoRA tags and any prompt words.</div>
      <label>Tags<input name="tags" placeholder="comma,separated,tags" /></label>
      <label>Notes<textarea name="notes" class="artsy-notes"></textarea></label>
    </div>
    <label class="artsy-yaml-label artsy-yaml-pane" hidden>YAML
      <textarea class="artsy-yaml" spellcheck="false"></textarea>
    </label>
    <div class="error" hidden></div>
    <div class="artsy-editor-actions">
      <button type="button" class="primary" data-action="save">Save</button>
      <button type="button" data-action="cancel">Cancel</button>
    </div>
  `;
  const current = card || emptyExtraCard();
  editor.querySelector('[name="folder"]').value = folder || "";
  editor.querySelector('[name="filename"]').value = filename || "extra.yaml";
  editor.querySelector('[name="id"]').value = current.id || "";
  editor.querySelector('[name="name"]').value = current.name || "";
  editor.querySelector('[name="prompt"]').value = current.prompt || "";
  editor.querySelector('[name="tags"]').value = (current.tags || []).join(", ");
  editor.querySelector('[name="notes"]').value = current.notes || "";
  const yamlInput = editor.querySelector(".artsy-yaml");
  yamlInput.value = yamlText || catalog.template_yaml || "";
  const formPane = editor.querySelector(".artsy-form-pane");
  const yamlPane = editor.querySelector(".artsy-yaml-pane");
  const errorBox = editor.querySelector(".error");
  let activeTab = "form";

  const setTab = (tab) => {
    activeTab = tab;
    for (const button of editor.querySelectorAll("[data-tab]")) {
      button.classList.toggle("active", button.dataset.tab === tab);
    }
    formPane.hidden = tab !== "form";
    yamlPane.hidden = tab !== "yaml";
  };
  for (const button of editor.querySelectorAll("[data-tab]")) {
    button.addEventListener("click", async () => {
      if (button.dataset.tab === activeTab) {
        return;
      }
      try {
        if (button.dataset.tab === "yaml") {
          const preview = await apiJson(`/artsy_stages/scene_cards/${CARD_TYPE}/preview`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ card: collectExtraForm(editor) }),
          });
          yamlInput.value = preview.yaml || "";
        }
        setTab(button.dataset.tab);
      } catch (error) {
        errorBox.hidden = false;
        errorBox.textContent = error.message;
      }
    });
  }

  const close = () => backdrop.remove();
  editor.querySelector('[data-action="cancel"]').onclick = close;
  backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop) {
      close();
    }
  });
  editor.querySelector('[data-action="save"]').onclick = async () => {
    errorBox.hidden = true;
    const chosenFolder = (editor.querySelector('[name="new_folder"]').value || editor.querySelector('[name="folder"]').value || "").trim();
    try {
      const payload = overwrite ? { path, overwrite: true } : { folder: chosenFolder, filename: editor.querySelector('[name="filename"]').value, overwrite: false };
      if (activeTab === "yaml") {
        payload.yaml = yamlInput.value;
      } else {
        payload.card = collectExtraForm(editor);
      }
      const saved = await apiJson(`/artsy_stages/scene_cards/${CARD_TYPE}/item`, {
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

export function openExtraBook({ getExtra, setExtra }) {
  loadStyles();
  let catalog = { cards: [], folders: [], template_yaml: "", directory: "", configured_path: "", config_file: "" };
  let selected = null;
  const { picker, close } = openPickerDialog({
    title: "Favorite extras",
    dialogClass: "artsy-picker-dialog-large",
  });
  picker.classList.add("artsy-scene-picker", "artsy-extra-picker");
  picker.innerHTML = `
    <div class="artsy-card-toolbar">
      <input type="search" placeholder="Filter extra snippets" />
      <button type="button" data-action="favorites" title="Show favorites only">★</button>
      <button type="button" data-action="refresh" title="Refresh">↻</button>
    </div>
    <div class="artsy-card-actions artsy-extra-actions">
      <button type="button" class="primary" data-action="join">Join</button>
      <button type="button" data-action="replace">Replace</button>
      <button type="button" data-action="save-current">Save current extra</button>
      <button type="button" data-action="new">New extra</button>
      <button type="button" data-action="edit">Edit selected</button>
      <button type="button" class="danger" data-action="delete">Delete selected</button>
    </div>
    <div class="hint">Join appends the selected snippet to the current extra. Replace overwrites it. The extra field stays editable afterwards.</div>
    <div class="artsy-card-list"></div>
    <div class="artsy-card-status">No extra selected</div>
  `;

  const filterInput = picker.querySelector('input[type="search"]');
  const listEl = picker.querySelector(".artsy-card-list");
  const statusEl = picker.querySelector(".artsy-card-status");
  const favoritesButton = picker.querySelector('[data-action="favorites"]');
  let favoritesOnly = false;
  const modal = { render: () => render() };

  const renderEmpty = () => {
    listEl.innerHTML = "";
    const empty = document.createElement("div");
    empty.className = "artsy-empty";
    empty.innerHTML = [
      "No extra snippets found.",
      "",
      "Configure the cards folder in:",
      `<code>${catalog.config_file || "config.yaml"}</code>`,
      "",
      "Set paths.extra_cards, then add .yaml/.yml cards, click <b>New extra</b>, or save the current extra.",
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
      return matchesFilter(card, keyword);
    });
    if (!(catalog.cards || []).length) {
      renderEmpty();
    } else if (!cards.length) {
      listEl.innerHTML = `<div class="artsy-empty">No extras match this filter.</div>`;
    } else {
      listEl.innerHTML = "";
      for (const card of cards) {
        const row = document.createElement("div");
        row.className = "artsy-card-row" + (selected?.path === card.path ? " selected" : "");
        const preview = (card.prompt || "").trim() || card.path;
        row.innerHTML = `
          ${favoriteStarHtml(card.favorite)}
          <div class="meta">
            <div class="name">${card.name || card.filename}</div>
            <div class="path artsy-extra-preview">${preview}${card.error ? " — " + card.error : ""}</div>
          </div>
          <div class="path">${card.id || ""}</div>
        `;
        row.addEventListener("click", () => {
          selected = card;
          render();
        });
        row.addEventListener("dblclick", () => {
          selected = card;
          applySelected("join");
        });
        bindFavoriteStar(row.querySelector(".star"), card, {
          toggle: (_card, favorite) => apiJson(`/artsy_stages/scene_cards/${CARD_TYPE}/favorite`, {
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
    statusEl.textContent = selected
      ? `Selected: ${selected.name || selected.filename} (${selected.id || selected.path})`
      : "Select an extra, then Join or Replace";
  };

  const refreshCatalog = async ({ refresh = false } = {}) => {
    catalog = await fetchCardCatalog(`/artsy_stages/scene_cards/${CARD_TYPE}`, apiJson, {
      includeTemplate: refresh || !catalog.template_yaml,
      refresh,
    });
    if (selected) {
      selected = (catalog.cards || []).find((card) => card.path === selected.path) || null;
    }
    render();
    return catalog;
  };

  const applySelected = (mode) => {
    if (!selected) {
      statusEl.textContent = "Select an extra first.";
      return;
    }
    if (selected.error) {
      statusEl.textContent = selected.error;
      return;
    }
    const snippet = String(selected.prompt || "");
    const current = getExtra();
    setExtra(mode === "replace" ? snippet : joinExtraText(current, snippet));
    close();
  };

  const openBlankEditor = (card = null, extras = {}) => {
    openExtraEditor({
      title: extras.title || "New extra",
      path: extras.path || "",
      folder: extras.folder || "",
      filename: extras.filename || "new_extra.yaml",
      card: card || emptyExtraCard(extras.prompt || ""),
      yamlText: extras.yamlText || catalog.template_yaml || "",
      catalog,
      overwrite: Boolean(extras.overwrite),
      onSaved: async (savedPath) => {
        await refreshCatalog({ refresh: true });
        selected = (catalog.cards || []).find((item) => item.path === savedPath) || selected;
        render();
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
    refreshCatalog({ refresh: true }).catch((error) => {
      statusEl.textContent = error.message;
    });
  });
  picker.querySelector('[data-action="join"]').addEventListener("click", () => applySelected("join"));
  picker.querySelector('[data-action="replace"]').addEventListener("click", () => applySelected("replace"));
  picker.querySelector('[data-action="new"]').addEventListener("click", () => openBlankEditor());
  picker.querySelector('[data-action="save-current"]').addEventListener("click", () => {
    const current = String(getExtra() || "").trim();
    if (!current) {
      statusEl.textContent = "The extra field is empty.";
      return;
    }
    const id = suggestedId(current);
    openBlankEditor({ ...emptyExtraCard(current), id, name: id.replace(/_/g, " ") }, {
      title: "Save current extra",
      filename: `${id}.yaml`,
      prompt: current,
    });
  });
  picker.querySelector('[data-action="edit"]').addEventListener("click", async () => {
    if (!selected) {
      statusEl.textContent = "Select an extra first.";
      return;
    }
    try {
      const item = await apiJson(`/artsy_stages/scene_cards/${CARD_TYPE}/item?path=${encodeURIComponent(selected.path)}`);
      openBlankEditor(item.card, {
        title: "Edit extra",
        path: item.path,
        filename: selected.filename,
        folder: selected.folder,
        yamlText: item.yaml,
        overwrite: true,
      });
    } catch (error) {
      statusEl.textContent = error.message;
    }
  });
  picker.querySelector('[data-action="delete"]').addEventListener("click", async () => {
    if (!selected) {
      statusEl.textContent = "Select an extra first.";
      return;
    }
    const confirmed = await confirmDelete({
      title: "Delete extra",
      message: `Delete ${selected.name || selected.filename}?`,
    });
    if (!confirmed) {
      return;
    }
    try {
      await apiJson(`/artsy_stages/scene_cards/${CARD_TYPE}/delete`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: selected.path }),
      });
      selected = null;
      await refreshCatalog({ refresh: true });
    } catch (error) {
      statusEl.textContent = error.message;
    }
  });

  refreshCatalog({ refresh: false }).catch((error) => {
    statusEl.textContent = error.message;
    renderEmpty();
  });
  filterInput.focus();
}

function extraControlsHtml() {
  return `
    <div class="artsy-extra-controls">
      <button type="button" data-action="favorites">Favorite extras</button>
      <button type="button" data-action="save-current">Save current</button>
    </div>
  `;
}

async function saveCurrentExtra(getExtra) {
  const current = String(getExtra() || "").trim();
  if (!current) {
    throw new Error("The extra field is empty.");
  }
  const catalog = await fetchCardCatalog(`/artsy_stages/scene_cards/${CARD_TYPE}`, apiJson, {
    includeTemplate: true,
    refresh: false,
  });
  const id = suggestedId(current);
  openExtraEditor({
    title: "Save current extra",
    folder: "",
    filename: `${id}.yaml`,
    card: { ...emptyExtraCard(current), id, name: id.replace(/_/g, " ") },
    yamlText: catalog.template_yaml || "",
    catalog,
    overwrite: false,
    onSaved: () => {},
  });
}

function bindExtraControls(root, { getExtra, setExtra }) {
  root.querySelector('[data-action="favorites"]')?.addEventListener("click", () => {
    openExtraBook({ getExtra, setExtra });
  });
  root.querySelector('[data-action="save-current"]')?.addEventListener("click", () => {
    saveCurrentExtra(getExtra).catch((error) => {
      window.alert(error.message);
    });
  });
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

export function attachWidgetExtraFavorites(node, widgetName = "extra") {
  if (!node || node[`__artsyExtraFavorites_${widgetName}`]) {
    return;
  }
  const widget = node.widgets?.find((item) => item.name === widgetName);
  if (!widget) {
    return;
  }
  node[`__artsyExtraFavorites_${widgetName}`] = true;
  loadStyles();
  const root = document.createElement("div");
  root.className = "artsy-extra-controls";
  stopNodeDrag(root);
  root.innerHTML = extraControlsHtml();
  const getExtra = () => String(widget.value || "");
  const setExtra = (value) => {
    widget.value = value;
    node.setDirtyCanvas(true, true);
    if (typeof widget.callback === "function") {
      widget.callback(value);
    }
  };
  bindExtraControls(root, { getExtra, setExtra });
  node.addDOMWidget(`${widgetName}_favorites`, "ARTSY_EXTRA_FAVORITES", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 34,
  });
  moveWidgetAfter(node, `${widgetName}_favorites`, widgetName);
  if (nodeClassName(node) === STAGE_SETTINGS_NODE) {
    const width = Math.max(node.size?.[0] || 0, 400);
    const height = Math.max(node.size?.[1] || 0, 820);
    node.setSize([width, height]);
  }
  if (!node[`__artsyExtraFavoritesConfigure_${widgetName}`]) {
    node[`__artsyExtraFavoritesConfigure_${widgetName}`] = true;
    const originalConfigure = node.onConfigure;
    node.onConfigure = function (...args) {
      const result = originalConfigure?.apply(this, args);
      moveWidgetAfter(this, `${widgetName}_favorites`, widgetName);
      return result;
    };
  }
}

export function attachComposeExtraFavorites(node) {
  if (!node || node.__artsyComposeExtraFavorites) {
    return;
  }
  const tryAttach = () => {
    const composeWidget = node.widgets?.find((widget) => widget.name === "scene_compose");
    const extraInput = composeWidget?.element?.querySelector?.('[data-role="extra"]');
    const host = extraInput?.closest(".artsy-compose");
    if (!extraInput || !host) {
      return false;
    }
    if (host.querySelector(".artsy-extra-controls")) {
      node.__artsyComposeExtraFavorites = true;
      return true;
    }
    node.__artsyComposeExtraFavorites = true;
    loadStyles();
    const controls = document.createElement("div");
    controls.innerHTML = extraControlsHtml();
    const root = controls.firstElementChild;
    extraInput.closest("label")?.insertAdjacentElement("afterend", root);
    stopNodeDrag(root);
    const extraWidget = node.widgets?.find((widget) => widget.name === "extra");
    const getExtra = () => extraInput.value;
    const setExtra = (value) => {
      extraInput.value = value;
      if (extraWidget) {
        extraWidget.value = value;
      }
      extraInput.dispatchEvent(new Event("input", { bubbles: true }));
      node.setDirtyCanvas(true, true);
    };
    bindExtraControls(root, { getExtra, setExtra });
    const width = Math.max(node.size?.[0] || 0, 360);
    const height = Math.max(node.size?.[1] || 0, 300);
    node.setSize([width, height]);
    return true;
  };
  if (!tryAttach()) {
    requestAnimationFrame(() => {
      if (!tryAttach()) {
        setTimeout(tryAttach, 50);
        setTimeout(tryAttach, 250);
      }
    });
  }
}

function attachExtraNode(node) {
  if (!node || node.__artsyExtraNode) {
    return;
  }
  node.__artsyExtraNode = true;
  loadStyles();
  const extraWidget = node.widgets?.find((widget) => widget.name === "extra");
  hideWidget(extraWidget);
  const root = document.createElement("div");
  root.className = "artsy-extra-node";
  stopNodeDrag(root);
  root.innerHTML = `
    <label>Extra
      <textarea data-role="extra" placeholder="prompt words and/or &lt;lora:...&gt; tags"></textarea>
    </label>
    ${extraControlsHtml()}
    <div class="hint">LoRA tags here are added to the LoRA stack. Retrieve a saved extra with Join or Replace.</div>
  `;
  const extraInput = root.querySelector('[data-role="extra"]');
  extraInput.value = extraWidget ? String(extraWidget.value || "") : "";
  const getExtra = () => extraInput.value;
  const setExtra = (value) => {
    extraInput.value = value;
    if (extraWidget) {
      extraWidget.value = value;
    }
    node.setDirtyCanvas(true, true);
  };
  extraInput.addEventListener("input", () => {
    if (extraWidget) {
      extraWidget.value = extraInput.value;
    }
    node.setDirtyCanvas(true, true);
  });
  bindExtraControls(root, { getExtra, setExtra });
  node.addDOMWidget("extra_ui", "ARTSY_EXTRA_NODE", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 170,
  });
  fitCompactNode(node, 360, 210, 540);
  const originalConfigure = node.onConfigure;
  node.onConfigure = function (...args) {
    const result = originalConfigure?.apply(this, args);
    extraInput.value = extraWidget ? String(extraWidget.value || "") : extraInput.value;
    return result;
  };
}

function attachForNode(node) {
  const className = nodeClassName(node);
  if (className === EXTRA_NODE) {
    attachExtraNode(node);
  }
  if (COMPOSE_NODES.has(className)) {
    attachComposeExtraFavorites(node);
  }
  if (className === BUILD_PROMPT_NODE || className === STAGE_SETTINGS_NODE) {
    attachWidgetExtraFavorites(node, "extra");
  }
}

app.registerExtension({
  name: "ArtsyStages.ExtraPicker",
  async nodeCreated(node) {
    attachForNode(node);
  },
  async loadedGraphNode(node) {
    attachForNode(node);
  },
});
