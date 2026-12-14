const byId = (id) => document.getElementById(id);
const numberFormat = new Intl.NumberFormat(undefined);
let detailRequest = 0;
let vernacularEnabled = false;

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

    vernacularEnabled = data.vernacular && data.vernacular.status === "ready";
    const option = byId("vernacular-option");
    option.disabled = !vernacularEnabled;
    if (vernacularEnabled) {
      byId("stat-vernacular").textContent =
        numberFormat.format(data.vernacular.counts.assertions) + " community claims · pending review";
      await loadLanguages();
    } else {
      byId("stat-vernacular").textContent = "Common-name index not configured";
      option.textContent = "Common name (index required)";
    }
  } catch (error) {
    byId("source-label").textContent = "Database unavailable";
    document.querySelector(".pulse").classList.remove("online");
    byId("result-count").textContent = "Connection error";
    showError(byId("results"), error.message + " Check the local database paths and restart the explorer.");
  }
}

async function loadLanguages() {
  try {
    const data = await getJson("/api/languages");
    const select = byId("language-filter");
    select.replaceChildren(element("option", "", "All languages"));
    select.options[0].value = "";
    for (const language of data.languages) {
      const option = document.createElement("option");
      option.value = language.language_tag;
      option.textContent = language.language_tag + " · " + numberFormat.format(language.assertion_count);
      select.append(option);
    }
    select.disabled = false;
  } catch (error) {
    byId("search-hint").textContent = "Common-name index is available, but its language list could not be loaded: " + error.message;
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
    button.setAttribute("aria-pressed", "false");
    const symbol = element("span", "result-symbol", "✳");
    symbol.setAttribute("aria-hidden", "true");
    const copy = element("span", "result-copy");
    copy.append(element("span", "result-name", result.scientific_name));
    const meta = [result.rank || "rank not supplied", result.authorship || ""].filter(Boolean).join(" · ");
    copy.append(element("span", "result-meta", meta));
    button.append(symbol, copy, element("span", statusClass, label));
    button.addEventListener("click", () => {
      for (const item of container.querySelectorAll(".result-card")) item.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-pressed", "true");
      loadTaxon(result.taxon_id);
    });
    container.append(button);
  }
  announce(data.count + " scientific-name matches.");
}

function renderVernacularResults(data) {
  const container = byId("results");
  container.replaceChildren();
  byId("result-count").textContent = numberFormat.format(data.count) + (data.count === 1 ? " claim" : " claims");
  if (!data.results.length) {
    const empty = element("div", "empty-state");
    empty.append(element("span", "empty-icon", "⌕"));
    empty.append(element("h3", "", "No matching common names"));
    empty.append(element("p", "", "Try another spelling or remove the language filter."));
    container.append(empty);
    announce("No matching common-name claims.");
    return;
  }
  for (const result of data.results) {
    const button = element("button", "result-card");
    button.type = "button";
    button.setAttribute("aria-pressed", "false");
    const symbol = element("span", "result-symbol", "✳");
    symbol.setAttribute("aria-hidden", "true");
    const copy = element("span", "result-copy");
    copy.append(element("span", "result-name", result.name_verbatim));
    const language = result.language_tag || "language not supplied";
    const scientific = result.scientific_name_at_source || "scientific name unavailable";
    copy.append(element("span", "result-meta", language + " · " + scientific + " · " + result.relation_status));
    button.append(symbol, copy, element("span", "status pending", "Community claim · pending"));
    button.addEventListener("click", () => {
      for (const item of container.querySelectorAll(".result-card")) item.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-pressed", "true");
      loadVernacularRecord(result);
    });
    container.append(button);
  }
  announce(data.count + " community-contributed name claims. All are pending review.");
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

async function searchVernacularNames(query) {
  const trimmed = query.trim();
  if (trimmed.length < 2) {
    byId("result-count").textContent = "Enter at least 2 characters";
    return;
  }
  byId("result-count").textContent = "Searching common names…";
  byId("results").replaceChildren(element("div", "loading", "Searching community-contributed plant names…"));
  const language = byId("language-filter").value;
  const params = new URLSearchParams({ q: trimmed, limit: "50" });
  if (language) params.set("lang", language);
  try {
    const data = await getJson("/api/vernacular-search?" + params.toString());
    renderVernacularResults(data);
  } catch (error) {
    byId("result-count").textContent = "Search unavailable";
    showError(byId("results"), error.message);
  }
}

function addSourceLink(container, rawUrl, label) {
  if (!rawUrl) return;
  try {
    const url = new URL(rawUrl);
    if (url.protocol !== "https:" || !["www.wikidata.org", "list.worldfloraonline.org", "creativecommons.org", "www.creativecommons.org"].includes(url.hostname)) return;
    const link = element("a", "", label);
    link.href = url.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    container.append(link);
  } catch (_) {
    return;
  }
}

function renderVernacularEvidence(assertion, container) {
  const section = element("div", "detail-section evidence-panel");
  section.append(element("h3", "", "Community-contributed name · pending review"));
  section.append(element("p", "evidence-name", assertion.name_verbatim));
  const language = assertion.language_tag || "Language tag not supplied";
  section.append(element("p", "detail-authorship", language + " · " + assertion.usage_type));
  const badges = element("div", "detail-tags");
  badges.append(element("span", "pending-tag", "Not independently verified"));
  badges.append(element("span", "", "WFO relation: " + assertion.relation_status));
  section.append(badges);
  if (assertion.scientific_name_at_source) {
    section.append(element("p", "detail-authorship", "WFO source name: " + assertion.scientific_name_at_source));
  }
  section.append(element("p", "detail-authorship", "WFO name-usage ID: " + assertion.taxon_id));
  if (assertion.accepted_taxon_id) {
    section.append(element("p", "detail-authorship", "Accepted WFO target: " + assertion.accepted_taxon_id));
  }
  section.append(element("p", "evidence-citation", assertion.source_citation || "Source citation not supplied."));
  section.append(element("p", "detail-authorship",
    "Source: " + assertion.source_provider + " · " + assertion.license +
    " · " + assertion.source_reference_count + " reference node(s)."));
  addSourceLink(section, assertion.source_url, "Open source statement ↗");
  addSourceLink(section, assertion.license_url, "Open licence terms ↗");
  container.append(section);
}

function renderTaxon(data, assertion = null) {
  const container = byId("details");
  container.replaceChildren();
  const record = element("div", "detail-record");
  const taxon = data.taxon;
  record.append(element("p", "eyebrow", "World Flora Online · accepted concept"));
  record.append(element("h2", "", taxon.scientific_name));
  if (taxon.authorship) record.append(element("p", "detail-authorship", taxon.authorship));
  const tags = element("div", "detail-tags");
  tags.append(element("span", "", taxon.rank || "Rank not supplied"));
  tags.append(element("span", "", "Accepted in WFO 2026-06"));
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
  synonymSection.append(element("h3", "", "Source-listed synonyms" + (synonyms.length === 100 ? " · first 100" : " · " + synonyms.length)));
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
  addSourceLink(source, taxon.taxon_link, "Open WFO record ↗");
  record.append(source);
  if (assertion) renderVernacularEvidence(assertion, record);
  container.append(record);
}

function renderUnlinkedVernacular(assertion, targetUnavailable = false) {
  const container = byId("details");
  container.replaceChildren();
  const record = element("div", "detail-record");
  record.append(element("p", "eyebrow", "Wikidata · source assertion"));
  record.append(element("h2", "", assertion.name_verbatim));
  record.append(element("p", "detail-authorship", targetUnavailable
    ? "An accepted WFO target is recorded, but its taxon details could not be loaded."
    : "No accepted WFO target is recorded in this release."));
  renderVernacularEvidence(assertion, record);
  container.append(record);
}

async function loadTaxon(taxonId, assertion = null) {
  const requestId = ++detailRequest;
  const container = byId("details");
  container.replaceChildren(element("div", "loading", "Loading taxonomic record…"));
  try {
    const data = await getJson("/api/taxon?id=" + encodeURIComponent(taxonId));
    if (requestId !== detailRequest) return;
    renderTaxon(data, assertion);
    announce("Taxonomic details loaded for " + data.taxon.scientific_name + ".");
  } catch (error) {
    if (requestId !== detailRequest) return;
    if (assertion) {
      renderUnlinkedVernacular(assertion, true);
      container.append(element("p", "detail-authorship", error.message));
    } else {
      showError(container, error.message);
    }
  }
}

function loadVernacularRecord(assertion) {
  const target = assertion.accepted_taxon_id ||
    (assertion.relation_status === "accepted" ? assertion.taxon_id : null);
  if (target) {
    loadTaxon(target, assertion);
  } else {
    renderUnlinkedVernacular(assertion);
  }
}

byId("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (byId("search-mode").value === "vernacular") {
    searchVernacularNames(byId("search-input").value);
  } else {
    searchNames(byId("search-input").value);
  }
});

byId("search-mode").addEventListener("change", () => {
  const vernacular = byId("search-mode").value === "vernacular";
  byId("language-filter").hidden = !vernacular;
  byId("language-label").hidden = !vernacular;
  byId("language-filter").disabled = !vernacular || !vernacularEnabled;
  byId("search-input").placeholder = vernacular ? "Try дуб, Eiche, 纤细…" : "Try Quercus, Rosa, Acer…";
  byId("search-hint").textContent = vernacular
    ? "Wikidata community claims · pending independent review · BCP 47 language tags"
    : "Scientific-name prefix search · Accepted names, synonyms and unresolved names";
  byId("result-count").textContent = "Ready when you are";
});

byId("language-filter").addEventListener("change", () => {
  if (byId("search-mode").value === "vernacular" && byId("search-input").value.trim().length >= 2) {
    searchVernacularNames(byId("search-input").value);
  }
});

byId("results").addEventListener("click", (event) => {
  const suggestion = event.target.closest("[data-query]");
  if (!suggestion) return;
  const query = suggestion.dataset.query;
  byId("search-input").value = query;
  searchNames(query);
});

loadHealth();
