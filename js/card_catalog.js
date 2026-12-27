/** Session-wide cache for ArtsyStages card picker catalog JSON (not preview images). */

const catalogs = new Map();
const inflight = new Map();

function cloneCatalog(data) {
  if (typeof structuredClone === "function") {
    return structuredClone(data);
  }
  return JSON.parse(JSON.stringify(data));
}

export function buildCatalogQuery({ includeTemplate = true, refresh = false } = {}) {
  const params = new URLSearchParams();
  if (!includeTemplate) {
    params.set("include_template", "0");
  }
  if (refresh) {
    params.set("refresh", "1");
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}

function sessionKey(basePath, includeTemplate) {
  return `${basePath}:tpl=${includeTemplate ? "1" : "0"}`;
}

function mergeTemplate(prev, next) {
  if (!prev) {
    return next;
  }
  if (!next.template_yaml && prev.template_yaml) {
    next.template_yaml = prev.template_yaml;
  }
  if ((!next.template || !Object.keys(next.template).length) && prev.template) {
    next.template = prev.template;
  }
  return next;
}

/**
 * Fetch a card catalog once per session (shared across every picker node).
 * Pass refresh: true when the user clicks Refresh or after save/delete.
 */
export async function fetchCardCatalog(basePath, apiJson, options = {}) {
  const includeTemplate = options.includeTemplate !== false;
  const refresh = Boolean(options.refresh);
  const baseKey = basePath.split("?")[0];
  const url = `${baseKey}${buildCatalogQuery({ includeTemplate, refresh })}`;
  const key = sessionKey(baseKey, includeTemplate);

  if (!refresh && catalogs.has(key)) {
    return cloneCatalog(catalogs.get(key));
  }
  if (inflight.has(url)) {
    return cloneCatalog(await inflight.get(url));
  }
  const task = apiJson(url)
    .then((data) => {
      const merged = mergeTemplate(catalogs.get(key), data);
      catalogs.set(key, merged);
      inflight.delete(url);
      return cloneCatalog(merged);
    })
    .catch((error) => {
      inflight.delete(url);
      throw error;
    });
  inflight.set(url, task);
  return task;
}

export function dropCardCatalog(basePath) {
  const prefix = basePath.split("?")[0];
  for (const key of catalogs.keys()) {
    if (key.startsWith(prefix)) {
      catalogs.delete(key);
    }
  }
}