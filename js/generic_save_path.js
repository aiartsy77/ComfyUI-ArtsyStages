/** Sync Resolve Generic Save Path mode combo with the selected profile. */

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const GENERIC_SAVE_NODE = "ArtsyStages_ResolveGenericSavePath";

function nodeClassName(node) {
  return node?.comfyClass || node?.type || node?.constructor?.comfyClass || "";
}

function widgetByName(node, name) {
  return node.widgets?.find((widget) => widget.name === name);
}

async function fetchModes(profile) {
  const params = new URLSearchParams();
  if (profile) {
    params.set("profile", profile);
  }
  const response = await api.fetchApi(`/artsy_stages/generic_save_modes?${params.toString()}`);
  if (!response.ok) {
    return null;
  }
  return response.json();
}

function applyModeChoices(node, payload) {
  const modeWidget = widgetByName(node, "mode");
  if (!modeWidget || !payload?.modes?.length) {
    return;
  }
  const choices = payload.modes;
  modeWidget.options.values = choices;
  const current = String(modeWidget.value ?? "");
  if (!choices.includes(current)) {
    const fallback = choices.includes(payload.default) ? payload.default : choices[0];
    modeWidget.value = fallback;
    modeWidget.callback?.(fallback);
  }
}

function bindProfileWidget(node) {
  if (node.__artsyGenericSaveBound) {
    return;
  }
  node.__artsyGenericSaveBound = true;
  const profileWidget = widgetByName(node, "profile");
  if (!profileWidget) {
    return;
  }
  const refresh = async () => {
    const payload = await fetchModes(profileWidget.value);
    if (payload) {
      applyModeChoices(node, payload);
    }
  };
  const prior = profileWidget.callback;
  profileWidget.callback = async (value) => {
    prior?.(value);
    await refresh();
  };
  refresh();
}

app.registerExtension({
  name: "ArtsyStages.genericSavePath",
  nodeCreated(node) {
    if (nodeClassName(node) !== GENERIC_SAVE_NODE) {
      return;
    }
    bindProfileWidget(node);
  },
});