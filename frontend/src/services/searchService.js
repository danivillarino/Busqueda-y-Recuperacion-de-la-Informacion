const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000/api").replace(
  /\/$/,
  "",
);

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      headers: {
        Accept: "application/json",
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...options.headers,
      },
      ...options,
    });
  } catch {
    throw new Error("No pudimos conectar con FastAPI. Revisa que el backend esté activo.");
  }

  const contentType = response.headers.get("content-type") || "";
  const body = contentType.includes("application/json")
    ? await response.json()
    : null;
  if (!response.ok) {
    const detail = body?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).join(", ")
      : detail || `La API respondió con el estado ${response.status}.`;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return body;
}

function appendList(params, name, values) {
  for (const value of values || []) {
    if (value) params.append(name, value);
  }
}

export async function searchDocuments(
  query,
  page = 1,
  pageSize = 10,
  options = {},
) {
  const mode = options.searchType || "normal";
  const path =
    mode === "boolean"
      ? "/search/boolean"
      : mode === "weighted"
        ? "/search/weighted"
        : mode === "facets"
          ? "/search/facets"
          : "/search";
  const params = new URLSearchParams({
    query,
    page: String(page),
    page_size: String(pageSize),
  });
  if (mode === "boolean") {
    params.set("operator", options.operator || "AND");
  }
  if (mode === "weighted") {
    const weights = options.fieldWeights || {};
    params.set("title_weight", String(weights.title ?? 5));
    params.set("description_weight", String(weights.description ?? 3));
    params.set("content_weight", String(weights.content ?? 1));
  }
  if (options.sortBy) params.set("sort_by", options.sortBy);
  appendList(params, "category", options.filters?.category);
  appendList(params, "domain", options.filters?.domain);
  if (options.filters?.language) params.set("language", options.filters.language);
  return request(`${path}?${params.toString()}`);
}

export async function getSearchSuggestions(prefix, limit = 10) {
  const params = new URLSearchParams({ prefix, limit: String(limit) });
  return request(`/search/suggestions?${params.toString()}`);
}

export async function getSpellingSuggestions(query) {
  const params = new URLSearchParams({ query });
  return request(`/search/spellcheck?${params.toString()}`);
}

export async function checkApiHealth() {
  return request("/health");
}

export async function runCrawler(startUrls, maxPages = 10, maxDepth = 1) {
  return request("/crawler/run", {
    method: "POST",
    body: JSON.stringify({
      start_urls: startUrls,
      max_pages: maxPages,
      max_depth: maxDepth,
    }),
  });
}
