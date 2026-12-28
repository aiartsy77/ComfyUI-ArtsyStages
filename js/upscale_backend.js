/** Live upscale-backend group flags for Switchboard controllers. */

import { app } from "../../scripts/app.js";

const CONTROL_NODE = "ArtsyStages_UpscaleBackendControl";
const FLAGS_NODE = "ArtsyStages_UpscaleBackendFlags";
const BACKENDS = [
  "illustrious",
  "krea_2",
  "krea_2_turbo",
  "minimax_h3_image",
  "moss",
  "flux_dev",
  "flux_2_klein_9b",
  "flux_2_klein_base_9b",
  "flux_2_klein_4b",
  "flux_2_klein_base_4b",
];
const LABEL_TO_ID = {
  Illustrious: "illustrious",
  "Krea 2": "krea_2",
  "Krea 2 Turbo": "krea_2_turbo",
  "MiniMax H3 Image": "minimax_h3_image",
  MOSS: "moss",
  "Flux Dev": "flux_dev",
  "Flux 2 Klein 9B": "flux_2_klein_9b",
  "Flux 2 Klein Base 9B": "flux_2_klein_base_9b",
  "Flux 2 Klein 4B": "flux_2_klein_4b",
  "Flux 2 Klein Base 4B": "flux_2_klein_base_4b",
  "Flux 2 Klein 4B Base": "flux_2_klein_base_4b",
};

function nodeClassName(node) {
  return node?.comfyClass || node?.type || node?.constructor?.comfyClass || "";
}

function widgetValue(node, name) {
  return node?.widgets?.find((widget) => widget.name === name)?.value;
}

function normalizeBackend(value) {
  const text = String(value ?? "").trim();
  if (BACKENDS.includes(text)) {
    return text;
  }
  return LABEL_TO_ID[text] || "illustrious";
}

function graphNodes(graph) {
  return graph?._nodes || graph?.nodes || [];
}

function publishFlags(graph) {
  const nodes = graphNodes(graph);
  const control = nodes.find((node) => nodeClassName(node) === CONTROL_NODE);
  const flags = nodes.find((node) => nodeClassName(node) === FLAGS_NODE);
  if (!control || !flags?.outputs) {
    return;
  }
  const enabled = Boolean(widgetValue(control, "enabled"));
  const backend = normalizeBackend(widgetValue(control, "backend"));
  BACKENDS.forEach((key, index) => {
    const output = flags.outputs[index];
    if (output) {
      output._data = enabled && backend === key;
    }
  });
}

function hookControl(node) {
  if (node.__artsyUpscaleBackendLive) {
    return;
  }
  node.__artsyUpscaleBackendLive = true;
  for (const name of ["enabled", "backend"]) {
    const widget = node.widgets?.find((item) => item.name === name);
    if (!widget) {
      continue;
    }
    const original = widget.callback;
    widget.callback = function (...args) {
      const result = original?.apply(this, args);
      publishFlags(node.graph || app.graph);
      return result;
    };
  }
}

app.registerExtension({
  name: "ArtsyStages.UpscaleBackend",
  async setup() {
    setInterval(() => publishFlags(app.graph), 200);
  },
  async nodeCreated(node) {
    if (nodeClassName(node) === CONTROL_NODE) {
      hookControl(node);
      publishFlags(node.graph || app.graph);
    }
    if (nodeClassName(node) === FLAGS_NODE) {
      publishFlags(node.graph || app.graph);
    }
  },
  async loadedGraphNode(node) {
    if (nodeClassName(node) === CONTROL_NODE) {
      hookControl(node);
    }
    publishFlags(node.graph || app.graph);
  },
});
