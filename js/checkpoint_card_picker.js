import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { dropCardCatalog } from "./card_catalog.js";
import {
  bindFavoriteStar,
  confirmDelete,
  createChoiceButton,
  favoriteStarHtml,
  fitCompactNode,
  hideWidget,
  openPickerDialog,
  stopNodeDrag,
  updateChoiceButton,
} from "./picker_ui.js";

const NODE_CLASS = "ArtsyStages_SelectCheckpointCard";
const MINIMAX_H3_IMAGE_NODE_CLASS = "ArtsyStages_SelectMinimaxH3ImageCheckpointCard";
const FIXED_CHECKPOINT_FAMILIES = {
  [MINIMAX_H3_IMAGE_NODE_CLASS]: "minimax_h3_image",
};
const STYLE_ID = "artsy-stages-character-card-css";

function checkpointFamilyForNode(node) {
  const names = [node?.comfyClass, node?.type, node?.constructor?.comfyClass];
  for (const [nodeClass, family] of Object.entries(FIXED_CHECKPOINT_FAMILIES)) {
    if (names.includes(nodeClass)) {
      return family;
    }
  }
  const familyWidget = node.widgets?.find((widget) => widget.name === "family");
  const fromWidget = familyWidget ? String(familyWidget.value || "").trim() : "";
  if (fromWidget) {
    return fromWidget;
  }
  const named = node.widgets_values_named?.family;
  return named ? String(named).trim() : "";
}

function checkpointPathHint(family) {
  if (family === "minimax_h3_image") {
    return "paths.minimax_h3_image_checkpoint_cards: /data/cards/minimax_h3_image/checkpoints";
  }
  return "paths.checkpoint_cards: /data/cards/krea2/checkpoints";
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
    card.family,
    card.checkpoint,
    card.sampler,
    card.scheduler,
    (card.tags || []).join(" "),
    card.notes,
  ]
    .join(" ")
    .toLowerCase();
  return haystack.includes(keyword);
}

function cardDetail(card) {
  if (!card) {
    return "";
  }
  return `${card.checkpoint || card.path} · ${card.sampler || "?"}/${card.scheduler || "?"} · ${card.steps || "?"} steps · CFG ${card.cfg ?? "?"}`;
}

function openYamlEditor({ title, path, folder, filename, yamlText, overwrite, family, onSaved }) {
  const backdrop = document.createElement("div");
  backdrop.className = "artsy-modal-backdrop artsy-editor-backdrop";
  const editor = document.createElement("div");
  editor.className = "artsy-editor";
  stopNodeDrag(editor);
  editor.innerHTML = `
    <h3></h3>
    <label>Folder <input name="folder" /></label>
    <label>Filename <input name="filename" /></label>
    <textarea class="artsy-yaml" spellcheck="false"></textarea>
    <div class="error" hidden></div>
    <div class="artsy-editor-actions">
      <button type="button" class="primary" data-action="save">Save</button>
      <button type="button" data-action="cancel">Cancel</button>
    </div>
  `;
  editor.querySelector("h3").textContent = title;
  editor.querySelector('[name="folder"]').value = folder || "";
  editor.querySelector('[name="filename"]').value = filename || "";
  editor.querySelector(".artsy-yaml").value = yamlText || "";
  if (overwrite) {
    editor.querySelector('[name="folder"]').disabled = true;
    editor.querySelector('[name="filename"]').disabled = true;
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
    try {
      const payload = overwrite
        ? { path, overwrite: true, yaml: editor.querySelector(".artsy-yaml").value }
        : {
            folder: editor.querySelector('[name="folder"]').value,
            filename: editor.querySelector('[name="filename"]').value,
            overwrite: false,
            yaml: editor.querySelector(".artsy-yaml").value,
          };
      const saved = await apiJson("/artsy_stages/checkpoint_cards/item", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...payload, family: family || "" }),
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
  if (node.__artsyCheckpointPicker) {
    return;
  }
  node.__artsyCheckpointPicker = true;
  loadStyles();

  const cardWidget = node.widgets?.find((widget) => widget.name === "card");
  const familyWidget = node.widgets?.find((widget) => widget.name === "family");
  hideWidget(cardWidget);
  if (familyWidget && checkpointFamilyForNode(node)) {
    hideWidget(familyWidget);
  }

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
  const selectedFamily = () => checkpointFamilyForNode(node);
  const selectedCard = () => (catalog.cards || []).find((card) => card.path === selectedPath());
  const catalogUrl = () => {
    const family = selectedFamily();
    return family
      ? `/artsy_stages/checkpoint_cards?family=${encodeURIComponent(family)}`
      : "/artsy_stages/checkpoint_cards";
  };

  const renderChoice = () => {
    const current = selectedCard();
    updateChoiceButton(choiceButton, {
      name: current?.name || current?.filename || selectedPath(),
      detail: current ? cardDetail(current) : selectedPath(),
      emptyName: "No checkpoint card selected",
      emptyDetail: "Click to choose, filter, or manage cards",
    });
  };

  const setSelectedPath = (path, modal) => {
    if (cardWidget) {
      cardWidget.value = path || "";
    }
    node.setDirtyCanvas(true, true);
    renderChoice();
    modal?.render();
  };

  const refreshCatalog = async (modal, { refresh = false } = {}) => {
    if (refresh) {
      dropCardCatalog("/artsy_stages/checkpoint_cards");
    }
    const params = new URLSearchParams();
    const family = selectedFamily();
    if (family) {
      params.set("family", family);
    }
    if (refresh || !catalog.template_yaml) {
      params.set("include_template", "1");
    } else {
      params.set("include_template", "0");
    }
    if (refresh) {
      params.set("refresh", "1");
    }
    const query = params.toString();
    catalog = await apiJson(`/artsy_stages/checkpoint_cards${query ? `?${query}` : ""}`);
    if (!catalog.template_yaml && catalog.template) {
      catalog.template_yaml = "";
    }
    if (!selectedPath() && catalog.cards?.length) {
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
      title: "Select checkpoint card",
      onClose: () => {
        pickerOpen = false;
      },
    });
    picker.innerHTML = `
      <div class="artsy-card-toolbar">
        <input type="search" placeholder="Filter checkpoint cards" />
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
        "No checkpoint cards found.",
        "",
        "Configure the cards folder in:",
        `<code>${catalog.config_file || "config.yaml"}</code>`,
        "",
        "Set:",
        `<code>${checkpointPathHint(selectedFamily())}</code>`,
        "",
        `Current setting: <code>${catalog.configured_path || "/data/cards/krea2/checkpoints"}</code>`,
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
        return matchesFilter(card, keyword);
      });
      if (!(catalog.cards || []).length) {
        renderEmpty();
      } else if (!cards.length) {
        listEl.innerHTML = `<div class="artsy-empty">No cards match this filter.</div>`;
      } else {
        listEl.innerHTML = "";
        for (const card of cards) {
          const row = document.createElement("div");
          row.className = "artsy-card-row" + (card.path === selectedPath() ? " selected" : "");
          row.innerHTML = `
            ${favoriteStarHtml(card.favorite)}
            <div class="meta">
              <div class="name">${card.name || card.filename}</div>
              <div class="path">${cardDetail(card)}${card.error ? " — " + card.error : ""}</div>
            </div>
            <div class="path">${card.family || ""}</div>
          `;
          row.addEventListener("click", () => setSelectedPath(card.path, modal));
          row.addEventListener("dblclick", () => {
            setSelectedPath(card.path, modal);
            closeModal();
          });
          bindFavoriteStar(row.querySelector(".star"), card, {
            toggle: (_card, favorite) => apiJson("/artsy_stages/checkpoint_cards/favorite", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ path: card.path, favorite, family: selectedFamily() }),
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
      statusEl.textContent = current
        ? `Selected: ${current.name || current.filename} (${current.path})`
        : selectedPath()
          ? `Selected path missing: ${selectedPath()}`
          : "No card selected";
      const selectedRow = listEl.querySelector(".artsy-card-row.selected");
      selectedRow?.scrollIntoView({ block: "nearest" });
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
      openYamlEditor({
        title: "New checkpoint card",
        folder: selectedFamily() ? selectedFamily().replace(/_/g, "") : "",
        filename: "new_checkpoint.yaml",
        yamlText: catalog.template_yaml || "",
        overwrite: false,
        family: selectedFamily(),
        onSaved: async (path) => {
          await refreshCatalog(modal, { refresh: true });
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
        const family = selectedFamily();
        const familyQuery = family ? `&family=${encodeURIComponent(family)}` : "";
        const item = await apiJson(`/artsy_stages/checkpoint_cards/item?path=${encodeURIComponent(path)}${familyQuery}`);
        const parts = path.split("/");
        const filename = parts.pop();
        openYamlEditor({
          title: "Edit checkpoint card",
          path,
          folder: parts.join("/"),
          filename,
          yamlText: item.yaml || "",
          overwrite: true,
          family: selectedFamily(),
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
        title: "Delete checkpoint card?",
        message: `This removes ${label} from disk. This cannot be undone.`,
      });
      if (!confirmed) {
        return;
      }
      try {
        await apiJson("/artsy_stages/checkpoint_cards/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path, family: selectedFamily() }),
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
      listEl.innerHTML = `<div class="artsy-empty">Loading checkpoint cards…</div>`;
      statusEl.textContent = "Loading checkpoint cards…";
      refreshCatalog(modal, { refresh: false }).catch((error) => {
        statusEl.textContent = error.message;
        renderEmpty();
      });
    }
    filterInput.focus();
  };

  choiceButton.addEventListener("click", openModal);
  if (familyWidget) {
    const previous = familyWidget.callback;
    familyWidget.callback = function (...args) {
      previous?.apply(this, args);
      refreshCatalog(null, { refresh: true }).catch(() => renderChoice());
    };
  }

  node.addDOMWidget("card_picker", "ARTSY_CHECKPOINT_CARD_PICKER", root, {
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

  fitCompactNode(node, 340, 140, 280);
  renderChoice();
  refreshCatalog(null, { refresh: false }).catch((error) => {
    updateChoiceButton(choiceButton, {
      name: "Could not load cards",
      detail: error.message,
    });
  });
}

function isCheckpointNode(node) {
  const names = [node?.comfyClass, node?.type, node?.constructor?.comfyClass];
  return (
    names.includes(NODE_CLASS)
    || names.includes(MINIMAX_H3_IMAGE_NODE_CLASS)
    || names.includes("SelectCheckpointCard")
    || names.includes("SelectMinimaxH3ImageCheckpointCard")
  );
}

app.registerExtension({
  name: "ArtsyStages.CheckpointCardPicker",
  async nodeCreated(node) {
    if (!isCheckpointNode(node)) {
      return;
    }
    attachPicker(node);
  },
  async loadedGraphNode(node) {
    if (!isCheckpointNode(node)) {
      return;
    }
    attachPicker(node);
  },
});
