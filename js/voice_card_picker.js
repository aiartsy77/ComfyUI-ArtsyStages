import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import { dropCardCatalog } from "./card_catalog.js";
import {
  bindFavoriteStar,
  bindFilterChips,
  bindSearchClear,
  createChoiceButton,
  favoriteStarHtml,
  fitCompactNode,
  hideWidget,
  openPickerDialog,
  renderRowsBatched,
  stopNodeDrag,
  updateChoiceButton,
} from "./picker_ui.js";

const NODE_CLASS = "ArtsyStages_SelectVoiceCard";
const STYLE_ID = "artsy-stages-voice-card-css";
const PREFS_KEY = "artsy_voice_card_picker_prefs";
const TRANSCRIPT_PREVIEW_LEN = 120;
const SORT_OPTIONS = [
  { value: "name", label: "Name" },
  { value: "card_mtime", label: "Card date" },
];
const SAMPLE_KIND_FILTERS = [
  { value: "", label: "All kinds" },
  { value: "source", label: "Source" },
  { value: "cloned", label: "Cloned" },
  { value: "generated", label: "Generated" },
];

function loadStyles() {
  if (document.getElementById(STYLE_ID)) {
    return;
  }
  const link = document.createElement("link");
  link.id = STYLE_ID;
  link.rel = "stylesheet";
  link.href = new URL("./character_card_picker.css", import.meta.url).href;
  document.head.appendChild(link);
  const voiceLink = document.createElement("link");
  voiceLink.rel = "stylesheet";
  voiceLink.href = new URL("./voice_card_picker.css", import.meta.url).href;
  document.head.appendChild(voiceLink);
}

function readPrefs() {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

function writePrefs(prefs) {
  try {
    localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
  } catch {
    /* ignore quota errors */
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

function truncateTranscript(text, maxLen = TRANSCRIPT_PREVIEW_LEN) {
  const value = String(text || "").trim();
  if (value.length <= maxLen) {
    return value;
  }
  return `${value.slice(0, maxLen - 1)}…`;
}

function matchesFilter(card, keyword) {
  if (!keyword) {
    return true;
  }
  const haystack = [
    card.id,
    card.character,
    card.project,
    card.path,
    card.gender,
    card.sample_kind,
    card.transcript,
    (card.tags || []).join(" "),
    card.notes,
    card.audio,
  ]
    .join(" ")
    .toLowerCase();
  return haystack.includes(keyword);
}

function compareVoiceCards(left, right, sortMode, sortDescending) {
  let cmp = 0;
  if (sortMode === "card_mtime") {
    cmp = (Number(right.card_mtime) || 0) - (Number(left.card_mtime) || 0);
  } else {
    cmp = String(left.id || "").localeCompare(String(right.id || ""), undefined, { sensitivity: "base" });
  }
  if (sortDescending) {
    return cmp;
  }
  return -cmp;
}

function sortVoiceCards(cards, sortMode, sortDescending) {
  return [...cards].sort((left, right) => compareVoiceCards(left, right, sortMode, sortDescending));
}

function audioPreviewUrl(cardPath) {
  return api.apiURL(`/artsy_stages/voice_cards/audio?path=${encodeURIComponent(cardPath)}`);
}

function createAudioController() {
  let activeAudio = null;
  let activeButton = null;

  const stop = () => {
    if (activeAudio) {
      activeAudio.pause();
      activeAudio.removeAttribute("src");
      activeAudio.load();
      activeAudio = null;
    }
    if (activeButton) {
      activeButton.classList.remove("playing");
      activeButton.textContent = "▶";
      activeButton.setAttribute("aria-label", "Play sample");
      activeButton = null;
    }
  };

  const play = (card, button, { onError } = {}) => {
    if (button.classList.contains("playing")) {
      stop();
      return;
    }
    stop();
    const audio = new Audio();
    audio.preload = "none";
    audio.src = audioPreviewUrl(card.path);
    button.classList.add("playing");
    button.textContent = "⏸";
    button.setAttribute("aria-label", "Stop sample");
    activeAudio = audio;
    activeButton = button;
    audio.addEventListener("ended", stop, { once: true });
    audio.play().catch((error) => {
      stop();
      onError?.(error);
    });
  };

  return { play, stop };
}

function cardFolderLabel(card) {
  if (!card) {
    return "";
  }
  const parts = [];
  if (card.project) {
    parts.push(card.project);
  }
  if (card.character) {
    parts.push(card.character);
  }
  return parts.join("/");
}

function cardDetail(card) {
  if (!card) {
    return "";
  }
  const tags = (card.tags || []).filter(Boolean).join(", ");
  const bits = [cardFolderLabel(card), card.sample_kind || "", card.gender || "", tags].filter(Boolean);
  return bits.join(" · ");
}

function attachPicker(node) {
  if (node.__artsyVoicePicker) {
    return;
  }
  node.__artsyVoicePicker = true;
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
    directory: "",
    configured_path: "",
    config_file: "",
  };
  let pickerOpen = false;
  const audioController = createAudioController();

  const selectedPath = () => (cardWidget ? String(cardWidget.value || "") : "");
  const selectedCard = () => (catalog.cards || []).find((card) => card.path === selectedPath());

  const renderChoice = () => {
    const current = selectedCard();
    const transcript = truncateTranscript(current?.transcript, 80);
    updateChoiceButton(choiceButton, {
      name: current?.id || current?.filename || selectedPath(),
      detail: current ? (transcript ? `${transcript} — ${cardDetail(current)}` : cardDetail(current)) : selectedPath(),
      emptyName: "No voice card selected",
      emptyDetail: "Click to browse voice samples",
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
      dropCardCatalog("/artsy_stages/voice_cards");
    }
    const params = new URLSearchParams();
    if (refresh) {
      params.set("refresh", "1");
    }
    const query = params.toString();
    catalog = await apiJson(`/artsy_stages/voice_cards${query ? `?${query}` : ""}`);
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
    const storedPrefs = readPrefs();
    let sortMode = SORT_OPTIONS.some((option) => option.value === storedPrefs.sortMode)
      ? storedPrefs.sortMode
      : "name";
    let sortDescending = Object.prototype.hasOwnProperty.call(storedPrefs, "sortDescending")
      ? Boolean(storedPrefs.sortDescending)
      : sortMode === "card_mtime";
    let favoritesOnly = Boolean(storedPrefs.favoritesOnly);
    let sampleKindFilter = SAMPLE_KIND_FILTERS.some((item) => item.value === storedPrefs.sampleKindFilter)
      ? storedPrefs.sampleKindFilter
      : "";
    let renderBatch = null;

    const { picker, close: closeModal, dialog } = openPickerDialog({
      title: "Select voice card",
      dialogClass: "artsy-picker-dialog-large",
      onClose: () => {
        pickerOpen = false;
        renderBatch?.cancel();
        audioController.stop();
      },
    });
    dialog.classList.add("artsy-voice-picker");
    picker.innerHTML = `
      <div class="artsy-card-toolbar">
        <div class="artsy-search-wrap">
          <input type="search" placeholder="Filter voice cards" />
          <button type="button" class="artsy-search-clear" data-action="clear-search" title="Clear search" hidden aria-label="Clear search">×</button>
        </div>
        <button type="button" data-action="favorites" title="Show favorites only">★</button>
        <button type="button" data-action="refresh" title="Refresh">↻</button>
      </div>
      <div class="artsy-filter-chips artsy-filter-chips-with-sort" data-role="sample-kind-filter">
        ${SAMPLE_KIND_FILTERS.map(
          (item) => `<button type="button" data-filter="${item.value}">${item.label}</button>`,
        ).join("")}
        <div class="artsy-sort-controls">
          <select class="artsy-filter-select artsy-filter-sort" data-role="sort" title="Sort cards">
            ${SORT_OPTIONS.map((option) => `<option value="${option.value}">${option.label}</option>`).join("")}
          </select>
          <button type="button" class="artsy-sort-direction" data-action="sort-dir" title="Sort direction">↓</button>
        </div>
      </div>
      <div class="artsy-card-list"></div>
      <div class="artsy-card-status">No card selected</div>
    `;
    const filterInput = picker.querySelector('input[type="search"]');
    const listEl = picker.querySelector(".artsy-card-list");
    const statusEl = picker.querySelector(".artsy-card-status");
    const favoritesButton = picker.querySelector('[data-action="favorites"]');
    const sortSelect = picker.querySelector('[data-role="sort"]');
    const sortDirButton = picker.querySelector('[data-action="sort-dir"]');
    const modal = { render: () => render() };

    const persistPrefs = () => {
      writePrefs({ sortMode, sortDescending, favoritesOnly, sampleKindFilter });
    };

    bindSearchClear(picker.querySelector(".artsy-search-wrap"), filterInput, { onChange: () => render() });
    bindFilterChips(picker.querySelector('[data-role="sample-kind-filter"]'), {
      value: sampleKindFilter,
      onChange: (next) => {
        sampleKindFilter = next || "";
        persistPrefs();
        render();
      },
    });

    const paintSortUi = () => {
      if (sortSelect) {
        sortSelect.value = sortMode;
      }
      if (sortDirButton) {
        sortDirButton.textContent = sortDescending ? "↓" : "↑";
        sortDirButton.title = sortDescending ? "Descending" : "Ascending";
      }
      favoritesButton.classList.toggle("primary", favoritesOnly);
    };

    const renderEmpty = () => {
      listEl.innerHTML = "";
      const empty = document.createElement("div");
      empty.className = "artsy-empty";
      empty.innerHTML = [
        "No voice cards found.",
        "",
        "Configure the cards folder in:",
        `<code>${catalog.config_file || "config.yaml"}</code>`,
        "",
        "Set:",
        "<code>paths.voice_cards: /data/cards/voices</code>",
        "",
        `Current setting: <code>${catalog.configured_path || "/data/cards/voices"}</code>`,
        `Resolved folder: <code>${catalog.directory || ""}</code>`,
        "",
        "Add YAML cards or use <b>Save Voice Card</b> in the audio workflow.",
      ].join("<br>");
      listEl.appendChild(empty);
    };

    const render = () => {
      paintSortUi();
      renderBatch?.cancel();
      audioController.stop();
      const keyword = filterInput.value.trim().toLowerCase();
      const cards = sortVoiceCards(
        (catalog.cards || []).filter((card) => {
          if (favoritesOnly && !card.favorite) {
            return false;
          }
          if (sampleKindFilter && (card.sample_kind || "source") !== sampleKindFilter) {
            return false;
          }
          return matchesFilter(card, keyword);
        }),
        sortMode,
        sortDescending,
      );
      if (!(catalog.cards || []).length) {
        renderEmpty();
      } else if (!cards.length) {
        listEl.innerHTML = `<div class="artsy-empty">No cards match this filter.</div>`;
      } else {
        renderBatch = renderRowsBatched({
          container: listEl,
          items: cards,
          batchSize: 40,
          buildRow: (card) => {
            const row = document.createElement("div");
            row.className = `artsy-card-row artsy-voice-row${card.path === selectedPath() ? " selected" : ""}`;
            const badges = [
              card.sample_kind ? `<span class="badge">${card.sample_kind}</span>` : "",
              card.gender ? `<span class="badge">${card.gender}</span>` : "",
              ...(card.tags || []).slice(0, 2).map((tag) => `<span class="badge">${tag}</span>`),
            ].join("");
            row.innerHTML = `
              ${favoriteStarHtml(card.favorite)}
              <button type="button" class="play" aria-label="Play sample">▶</button>
              <div class="meta">
                <div class="name">${card.id || card.filename}</div>
                <div class="transcript" title="${String(card.transcript || "").replace(/"/g, "&quot;")}">${truncateTranscript(card.transcript)}</div>
                <div class="path">${cardFolderLabel(card) ? `${cardFolderLabel(card)}/` : ""}${card.path}${card.error ? " — " + card.error : ""}</div>
              </div>
              <div class="badges">${badges}</div>
            `;
            const playButton = row.querySelector(".play");
            playButton.addEventListener("click", (event) => {
              event.preventDefault();
              event.stopPropagation();
              if (card.error) {
                statusEl.textContent = card.error;
                return;
              }
              audioController.play(card, playButton, {
                onError: (error) => {
                  statusEl.textContent = error.message || "Could not play audio.";
                },
              });
            });
            row.addEventListener("click", () => setSelectedPath(card.path, modal));
            row.addEventListener("dblclick", () => {
              setSelectedPath(card.path, modal);
              closeModal();
            });
            bindFavoriteStar(row.querySelector(".star"), card, {
              toggle: (_card, favorite) => apiJson("/artsy_stages/voice_cards/favorite", {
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
          },
          onDone: () => {
            const current = selectedCard();
            statusEl.textContent = current
              ? `Selected: ${current.id || current.filename} (${current.path})`
              : selectedPath()
                ? `Selected path missing: ${selectedPath()}`
                : `${cards.length} card${cards.length === 1 ? "" : "s"}`;
            listEl.querySelector(".artsy-voice-row.selected")?.scrollIntoView({ block: "nearest" });
          },
        });
        return;
      }
      const current = selectedCard();
      statusEl.textContent = current
        ? `Selected: ${current.id || current.filename} (${current.path})`
        : selectedPath()
          ? `Selected path missing: ${selectedPath()}`
          : "No card selected";
    };

    sortSelect?.addEventListener("change", () => {
      sortMode = sortSelect.value || "name";
      if (sortMode === "card_mtime" && !Object.prototype.hasOwnProperty.call(readPrefs(), "sortDescending")) {
        sortDescending = true;
      }
      persistPrefs();
      render();
    });
    sortDirButton?.addEventListener("click", () => {
      sortDescending = !sortDescending;
      persistPrefs();
      render();
    });
    filterInput.addEventListener("input", render);
    favoritesButton.addEventListener("click", () => {
      favoritesOnly = !favoritesOnly;
      persistPrefs();
      render();
    });
    picker.querySelector('[data-action="refresh"]').addEventListener("click", () => {
      refreshCatalog(modal, { refresh: true }).catch((error) => {
        statusEl.textContent = error.message;
      });
    });

    paintSortUi();
    if (catalog.cards?.length) {
      render();
    } else {
      listEl.innerHTML = `<div class="artsy-empty">Loading voice cards…</div>`;
      statusEl.textContent = "Loading voice cards…";
      refreshCatalog(modal, { refresh: false }).catch((error) => {
        statusEl.textContent = error.message;
        renderEmpty();
      });
    }
    filterInput.focus();
  };

  choiceButton.addEventListener("click", openModal);

  node.addDOMWidget("voice_card_picker", "ARTSY_VOICE_CARD_PICKER", root, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => 52,
  });
  const pickerIndex = node.widgets.findIndex((widget) => widget.name === "voice_card_picker");
  if (pickerIndex > 0) {
    const [pickerWidget] = node.widgets.splice(pickerIndex, 1);
    const cardIndex = node.widgets.findIndex((widget) => widget.name === "card");
    node.widgets.splice(cardIndex + 1, 0, pickerWidget);
  }

  fitCompactNode(node, 360, 150, 280);
  renderChoice();
  refreshCatalog(null, { refresh: false }).catch((error) => {
    updateChoiceButton(choiceButton, {
      name: "Could not load cards",
      detail: error.message,
    });
  });
}

function isVoiceNode(node) {
  const names = [node?.comfyClass, node?.type, node?.constructor?.comfyClass];
  return names.includes(NODE_CLASS) || names.includes("SelectVoiceCard");
}

app.registerExtension({
  name: "ArtsyStages.VoiceCardPicker",
  async nodeCreated(node) {
    if (!isVoiceNode(node)) {
      return;
    }
    attachPicker(node);
  },
  async loadedGraphNode(node) {
    if (!isVoiceNode(node)) {
      return;
    }
    attachPicker(node);
  },
});