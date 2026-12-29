/** Shared compact card-choice UI and picker dialog helpers. */

import { app } from "../../scripts/app.js";

app.registerExtension({
  name: "ArtsyStages.PickerUi",
});

export function stopNodeDrag(element) {
  for (const eventName of ["pointerdown", "mousedown", "dblclick", "wheel", "keydown"]) {
    element.addEventListener(eventName, (event) => event.stopPropagation());
  }
}

export function confirmDelete({ title, message }) {
  return confirmDialog({ title, message, confirmLabel: "Delete", danger: true });
}

export function confirmDialog({ title, message, confirmLabel = "Confirm", cancelLabel = "Cancel", danger = false }) {
  return new Promise((resolve) => {
    const backdrop = document.createElement("div");
    backdrop.className = "artsy-modal-backdrop artsy-editor-backdrop";
    const dialog = document.createElement("div");
    dialog.className = "artsy-editor artsy-confirm";
    stopNodeDrag(dialog);
    const confirmClass = danger ? "danger" : "primary";
    dialog.innerHTML = `
      <h3></h3>
      <div class="artsy-confirm-message"></div>
      <div class="artsy-editor-actions">
        <button type="button" class="${confirmClass}" data-action="confirm"></button>
        <button type="button" data-action="cancel"></button>
      </div>
    `;
    dialog.querySelector("h3").textContent = title;
    dialog.querySelector(".artsy-confirm-message").textContent = message;
    dialog.querySelector('[data-action="confirm"]').textContent = confirmLabel;
    dialog.querySelector('[data-action="cancel"]').textContent = cancelLabel;
    const finish = (confirmed) => {
      backdrop.remove();
      resolve(confirmed);
    };
    dialog.querySelector('[data-action="confirm"]').addEventListener("click", () => finish(true));
    dialog.querySelector('[data-action="cancel"]').addEventListener("click", () => finish(false));
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop) {
        finish(false);
      }
    });
    backdrop.appendChild(dialog);
    document.body.appendChild(backdrop);
  });
}

export function hideWidget(widget) {
  if (!widget) {
    return;
  }
  widget.hidden = true;
  widget.computeSize = () => [0, -4];
  widget.draw = () => {};
  if (widget.element) {
    widget.element.style.display = "none";
  }
}

export function fitCompactNode(node, width, height, oldMinHeight) {
  const apply = () => {
    const currentWidth = node.size?.[0] || 0;
    const currentHeight = node.size?.[1] || 0;
    if (!currentHeight || currentHeight >= oldMinHeight - 40) {
      node.setSize([Math.max(currentWidth, width), height]);
      return;
    }
    if (currentWidth < width || currentHeight < height) {
      node.setSize([Math.max(currentWidth, width), Math.max(currentHeight, height)]);
    }
  };
  // Graph restore can reapply the old embedded-picker size after nodeCreated.
  apply();
  queueMicrotask(apply);
  requestAnimationFrame(apply);
  setTimeout(apply, 50);
  setTimeout(apply, 250);
}

export function createChoiceButton() {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "artsy-card-choice";
  button.innerHTML = `
    <span class="artsy-card-choice-text">
      <span class="name">No card selected</span>
      <span class="path">Click to choose a card</span>
    </span>
    <span class="artsy-card-choice-caret" aria-hidden="true">▾</span>
  `;
  return button;
}

export function updateChoiceButton(button, { name, detail, emptyName, emptyDetail }) {
  const nameEl = button.querySelector(".name");
  const pathEl = button.querySelector(".path");
  if (name) {
    nameEl.textContent = name;
    pathEl.textContent = detail || "";
    button.classList.remove("empty");
    return;
  }
  nameEl.textContent = emptyName || "No card selected";
  pathEl.textContent = emptyDetail || "Click to choose a card";
  button.classList.add("empty");
}

export function favoriteStarHtml(favorite) {
  const on = Boolean(favorite);
  return `<button type="button" class="star${on ? " is-favorite" : ""}" title="${on ? "Unfavorite" : "Favorite"}" aria-pressed="${on ? "true" : "false"}">${on ? "★" : "☆"}</button>`;
}

export function bindFavoriteStar(starButton, card, { toggle, onChanged, onError }) {
  const paint = (favorite) => {
    card.favorite = Boolean(favorite);
    starButton.textContent = card.favorite ? "★" : "☆";
    starButton.title = card.favorite ? "Unfavorite" : "Favorite";
    starButton.setAttribute("aria-pressed", card.favorite ? "true" : "false");
    starButton.classList.toggle("is-favorite", card.favorite);
  };
  starButton.addEventListener("click", async (event) => {
    event.preventDefault();
    event.stopPropagation();
    const previous = Boolean(card.favorite);
    const next = !previous;
    paint(next);
    onChanged?.(card);
    if (card.__favoriteBusy) {
      card.__favoriteQueued = next;
      return;
    }
    card.__favoriteBusy = true;
    let desired = next;
    try {
      while (true) {
        card.__favoriteQueued = undefined;
        const result = await toggle(card, desired);
        const confirmed = typeof result?.favorite === "boolean" ? result.favorite : desired;
        if (typeof card.__favoriteQueued === "boolean" && card.__favoriteQueued !== confirmed) {
          desired = card.__favoriteQueued;
          card.favorite = desired;
          onChanged?.(card);
          continue;
        }
        card.favorite = confirmed;
        onChanged?.(card);
        break;
      }
    } catch (error) {
      card.favorite = previous;
      card.__favoriteQueued = undefined;
      onError?.(error);
      onChanged?.(card);
    } finally {
      card.__favoriteBusy = false;
    }
  });
  for (const eventName of ["mousedown", "dblclick"]) {
    starButton.addEventListener(eventName, (event) => {
      event.preventDefault();
      event.stopPropagation();
    });
  }
}

export function openPickerDialog({ title, onClose, dialogClass }) {
  const backdrop = document.createElement("div");
  backdrop.className = "artsy-modal-backdrop artsy-picker-backdrop";
  const dialog = document.createElement("div");
  dialog.className = "artsy-picker-dialog";
  if (dialogClass) {
    dialog.classList.add(dialogClass);
  }
  stopNodeDrag(dialog);
  dialog.innerHTML = `
    <div class="artsy-picker-header">
      <h3></h3>
      <button type="button" data-action="close" title="Close">×</button>
    </div>
    <div class="artsy-card-picker artsy-picker-body"></div>
    <div class="artsy-picker-footer">
      <button type="button" class="primary" data-action="done">Done</button>
    </div>
  `;
  dialog.querySelector("h3").textContent = title;
  const picker = dialog.querySelector(".artsy-picker-body");
  let closed = false;
  const close = () => {
    if (closed) {
      return;
    }
    closed = true;
    backdrop.remove();
    document.removeEventListener("keydown", onKeyDown);
    if (onClose) {
      onClose();
    }
  };
  const onKeyDown = (event) => {
    if (
      event.key === "Escape" &&
      !document.querySelector(".artsy-editor-backdrop") &&
      !document.querySelector(".artsy-image-preview-backdrop")
    ) {
      close();
    }
  };
  dialog.querySelector('[data-action="close"]').addEventListener("click", close);
  dialog.querySelector('[data-action="done"]').addEventListener("click", close);
  backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop) {
      close();
    }
  });
  document.addEventListener("keydown", onKeyDown);
  backdrop.appendChild(dialog);
  document.body.appendChild(backdrop);
  return { backdrop, dialog, picker, close };
}

export function bindSearchClear(wrap, input, { onChange } = {}) {
  if (!wrap || !input) {
    return { refresh() {} };
  }
  const clearButton = wrap.querySelector('[data-action="clear-search"]');
  const refresh = () => {
    if (clearButton) {
      clearButton.hidden = !input.value;
    }
  };
  input.addEventListener("input", refresh);
  clearButton?.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    input.value = "";
    refresh();
    input.focus();
    onChange?.();
  });
  refresh();
  return { refresh };
}

export function bindFilterChips(host, { value, onChange }) {
  const paint = (next) => {
    for (const button of host.querySelectorAll("button[data-filter]")) {
      button.classList.toggle("primary", button.dataset.filter === next);
    }
  };
  host.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-filter]");
    if (!button || !host.contains(button)) {
      return;
    }
    const next = button.dataset.filter || "";
    paint(next);
    onChange?.(next);
  });
  paint(value || "");
  return {
    setValue(next) {
      paint(next || "");
    },
  };
}

/** Append picker rows in chunks so large lists do not block the UI thread. */
export function renderRowsBatched({
  container,
  items,
  batchSize = 48,
  clear = true,
  buildRow,
  onProgress,
  onDone,
}) {
  let cancelled = false;
  if (clear) {
    container.innerHTML = "";
  }
  let index = 0;
  const step = () => {
    if (cancelled) {
      return;
    }
    const end = Math.min(index + batchSize, items.length);
    const fragment = document.createDocumentFragment();
    for (; index < end; index += 1) {
      fragment.appendChild(buildRow(items[index], index));
    }
    container.appendChild(fragment);
    onProgress?.(index, items.length);
    if (index < items.length) {
      requestAnimationFrame(step);
      return;
    }
    onDone?.(items.length);
  };
  requestAnimationFrame(step);
  return {
    cancel() {
      cancelled = true;
    },
  };
}

/** Load picker thumbnails only when they scroll into view. */
export function createLazyImageLoader({ root = null, rootMargin = "160px 0px" } = {}) {
  let observer = null;

  const ensureObserver = () => {
    if (observer) {
      return observer;
    }
    observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) {
            continue;
          }
          const image = entry.target;
          observer.unobserve(image);
          const src = image.dataset.src;
          if (!src || image.dataset.loaded === "1") {
            continue;
          }
          image.dataset.loaded = "1";
          image.src = src;
          image.removeAttribute("data-src");
        }
      },
      { root, rootMargin, threshold: 0.01 },
    );
    return observer;
  };

  return {
    observe(image) {
      if (!image?.dataset?.src || image.dataset.loaded === "1") {
        return;
      }
      ensureObserver().observe(image);
    },
    observeAll(container, selector = "img.thumb[data-src]") {
      if (!container) {
        return;
      }
      for (const image of container.querySelectorAll(selector)) {
        this.observe(image);
      }
    },
    disconnect() {
      observer?.disconnect();
      observer = null;
    },
  };
}

export function bindPreviewImage(image, { title } = {}) {
  if (!image) {
    return;
  }
  image.classList.add("artsy-preview-thumb");
  image.title = title || "Click to enlarge";
  image.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    openImagePreview({ src: image.currentSrc || image.src, title: title || image.alt || "" });
  });
  for (const eventName of ["mousedown", "dblclick"]) {
    image.addEventListener(eventName, (event) => {
      event.preventDefault();
      event.stopPropagation();
    });
  }
}

export function openImagePreview({ src, title }) {
  if (!src) {
    return;
  }
  document.querySelector(".artsy-image-preview-backdrop")?.remove();
  const backdrop = document.createElement("div");
  backdrop.className = "artsy-modal-backdrop artsy-image-preview-backdrop";
  const dialog = document.createElement("div");
  dialog.className = "artsy-image-preview";
  stopNodeDrag(dialog);
  dialog.innerHTML = `
    <div class="artsy-picker-header">
      <h3></h3>
      <button type="button" data-action="close" title="Close">×</button>
    </div>
    <img alt="" />
  `;
  dialog.querySelector("h3").textContent = title || "Preview";
  const image = dialog.querySelector("img");
  image.src = src;
  const close = () => {
    backdrop.remove();
    document.removeEventListener("keydown", onKeyDown);
  };
  const onKeyDown = (event) => {
    if (event.key === "Escape") {
      event.stopPropagation();
      close();
    }
  };
  dialog.querySelector('[data-action="close"]').addEventListener("click", close);
  backdrop.addEventListener("click", (event) => {
    if (event.target === backdrop) {
      close();
    }
  });
  document.addEventListener("keydown", onKeyDown);
  backdrop.appendChild(dialog);
  document.body.appendChild(backdrop);
}
