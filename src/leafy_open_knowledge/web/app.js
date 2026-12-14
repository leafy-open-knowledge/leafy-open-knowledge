const byId = (id) => document.getElementById(id);
const numberFormat = new Intl.NumberFormat(undefined);
let selectedTaxonId = null;

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function announce(message) {
  byId("live-status").textContent = message;
}

function showError(container, message) {
  container.replaceChildren(element("div", "error", message));
}

async function getJson(url) {
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "The request could not be completed.");
  return payload;
}

async function loadHealth() {
  try {
    const data = await getJson("/api/health");
    byId("source-label").textContent = data.source_title || "World Flora Online";
    document.querySelector(".pulse").classList.add("online");
    byId("stat-taxa").textContent = numberFormat.format(data.counts.taxa);
    byId("stat-names").textContent = numberFormat.format(data.counts.names);
    byId("stat-synonyms").textContent = numberFormat.format(data.counts.synonyms);
    byId("stat-release").textContent = "WFO release " + data.release;
    byId("stat-license").textContent = data.license || "Licence not specified";
  } catch (error) {
    byId("source-label").textContent = "Database unavailable";
    document.querySelector(".pulse").classList.remove("online");
    byId("result-count").textContent = "Connection error";
    showError(byId("results"), error.message + " Check the local database path and restart the explorer.");
  }
}

function statusLabel(status) {
  if (status === "accepted") return ["Accepted in WFO", "status"];
  if (status === "synonym") return ["WFO synonym", "status synonym"];
  return ["Unlinked in WFO", "status unlinked"];
}

function renderResults(data) {
  const container = byId("results");
  container.replaceChildren();
  byId("result-count").textContent = numberFormat.format(data.count) + (data.count === 1 ? " match" : " matches");
  if (!data.results.length) {
    const empty = element("div", "empty-state");
    empty.append(element("span", "empty-icon", "⌕"));
    empty.append(element("h3", "", "No matching names"));
    empty.append(element("p", "", "Try a shorter scientific-name prefix or check the spelling."));
    container.append(empty);
    announce("No matching scientific names.");
    return;
  }
  for (const result of data.results) {
    const [label, statusClass] = statusLabel(result.relation_status);
    const button = element("button", "result-card");
    button.type = "button";
    button.disabled = !result.taxon_id;
    button.setAttribute("aria-pressed", "false");
    const symbol = element("span", "result-symbol", "✳");
    symbol.setAttribute("aria-hidden", "true");
    const copy = element("span", "result-copy");
    copy.append(element("span", "result-name", result.scientific_name));
    const meta = [result.rank || "rank not supplied", result.authorship || ""].filter(Boolean).join(" · ");
    copy.append(element("span", "result-meta", meta));
    button.append(symbol, copy, element("span", statusClass, label));
    if (result.taxon_id) {
      button.addEventListener("click", () => {
        for (const item of container.querySelectorAll(".result-card")) item.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-pressed", "true");
        loadTaxon(result.taxon_id);
      });
    }
    container.append(button);
  }
  announce(data.count + " scientific-name matches.");
}

async function searchNames(query) {
  const trimmed = query.trim();
  if (trimmed.length < 2) {
    byId("result-count").textContent = "Enter at least 2 characters";
    return;
  }
  byId("result-count").textContent = "Searching…";
  byId("results").replaceChildren(element("div", "loading", "Searching the botanical index…"));
  try {
    const data = await getJson("/api/search?q=" + encodeURIComponent(trimmed) + "&limit=50");
    renderResults(data);
  } catch (error) {
    byId("result-count").textContent = "Search unavailable";
    showError(byId("results"), error.message);
  }
}

function renderTaxon(data) {
  const container = byId("details");
  container.replaceChildren();
  const record = element("div", "detail-record");
  const taxon = data.taxon;
  record.append(element("p", "eyebrow", "World Flora Online · accepted concept"));
  record.append(element("h2", "", taxon.scientific_name));
  if (taxon.authorship) record.append(element("p", "detail-authorship", taxon.authorship));
  const tags = element("div", "detail-tags");
  tags.append(element("span", "", taxon.rank || "Rank not supplied"));
  tags.append(element("span", "", taxon.relation_status || "Accepted in WFO"));
  record.append(tags);

  const idSection = element("div", "detail-section");
  idSection.append(element("h3", "", "Stable source identifier"));
  idSection.append(element("code", "", taxon.taxon_id));
  record.append(idSection);

  const pathSection = element("div", "detail-section");
  pathSection.append(element("h3", "", "Taxonomic path"));
  const pathList = element("div", "taxonomy-path");
  for (const item of data.taxonomy_path || []) {
    const row = element("div", "path-item");
    row.append(element("span", "path-rank", item.rank || "Rank not supplied"));
    row.append(element("span", "path-name", item.scientific_name));
    pathList.append(row);
  }
  pathSection.append(pathList);
  record.append(pathSection);

  const synonyms = data.synonyms || [];
  const synonymSection = element("div", "detail-section");
  synonymSection.append(element("h3", "", "Source-listed synonyms · " + numberFormat.format(synonyms.length)));
  if (synonyms.length) {
    const list = element("div", "synonym-list");
    for (const synonym of synonyms) list.append(element("div", "synonym-item", synonym.scientific_name));
    synonymSection.append(list);
  } else {
    synonymSection.append(element("p", "detail-authorship", "No synonym usages are listed for this taxon in the returned records."));
  }
  record.append(synonymSection);

  const source = element("div", "source-box");
  source.append(element("strong", "", "Source: World Flora Online Plant List 2026-06. "));
  source.append(document.createTextNode("The accepted/synonym relationship is specific to this source release. "));
  const link = element("a", "", "Open WFO record ↗");
  link.href = "https://list.worldfloraonline.org/" + encodeURIComponent(taxon.taxon_id) + "-2026-06";
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  source.append(link);
  record.append(source);
  container.append(record);
  announce("Taxonomic details loaded for " + taxon.scientific_name + ".");
}

async function loadTaxon(taxonId) {
  selectedTaxonId = taxonId;
  const container = byId("details");
  container.replaceChildren(element("div", "loading", "Loading taxonomic record…"));
  try {
    const data = await getJson("/api/taxon?id=" + encodeURIComponent(taxonId));
    if (selectedTaxonId !== taxonId) return;
    renderTaxon(data);
  } catch (error) {
    showError(container, error.message);
  }
}

byId("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  searchNames(byId("search-input").value);
});

byId("results").addEventListener("click", (event) => {
  const suggestion = event.target.closest("[data-query]");
  if (!suggestion) return;
  const query = suggestion.dataset.query;
  byId("search-input").value = query;
  searchNames(query);
});

loadHealth();
