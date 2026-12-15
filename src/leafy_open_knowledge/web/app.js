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
      const counts = data.vernacular.counts || {};
      const sources = data.vernacular.sources || [];
      const pending = (data.vernacular.review_status_counts || {}).pending || 0;
      byId("stat-vernacular").textContent =
        numberFormat.format(counts.assertions || 0) + " names · " +
        sources.length + " sources · " + numberFormat.format(pending) + " pending review";
      const sourceSelect = byId("source-filter");
      sourceSelect.replaceChildren(element("option", "", "All sources"));
      sourceSelect.options[0].value = "";
      for (const source of sources) {
        const sourceOption = document.createElement("option");
        sourceOption.value = source.provider;
        sourceOption.textContent = source.provider + " · " + numberFormat.format(source.assertion_count);
        sourceSelect.append(sourceOption);
      }
      sourceSelect.disabled = false;
      await loadLanguages();
    } else {
      byId("stat-vernacular").textContent = "Common-name index not configured";
      option.textContent = "Common name (index required)";
      byId("source-filter").disabled = true;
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

function relationLabel(result) {
  const provider = result.taxon_provider || "source";
  if (result.relation_status === "accepted") return "accepted in " + provider;
  if (result.relation_status === "synonym") return "synonym in " + provider;
  return "unlinked in " + provider;
}

function evidenceLabel(result) {
  if (result.evidence_class === "source_attested") {
    return result.review_status === "verified" ? "Source-attested · reviewed" : "Source record · pending review";
  }
  if (result.evidence_class === "community_contributed") {
    return result.review_status === "verified" ? "Community claim · reviewed" : "Community claim · pending review";
  }
  if (result.evidence_class === "expert_verified") return "Expert verified";
  if (result.evidence_class === "attested") return "Attested · verified";
  if (result.evidence_class === "machine_translated") return "Machine translated";
  if (result.evidence_class === "machine_transliterated") return "Machine transliterated";
  return "Evidence status not classified";
}

function renderVernacularResults(data) {
  const container = byId("results");
  container.replaceChildren();
  byId("result-count").textContent = numberFormat.format(data.count) + (data.count === 1 ? " result" : " results");
  if (!data.results.length) {
    const empty = element("div", "empty-state");
    empty.append(element("span", "empty-icon", "⌕"));
    empty.append(element("h3", "", "No matching common names"));
    empty.append(element("p", "", "Try another spelling, language or source."));
    container.append(empty);
    announce("No matching common names.");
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
    const source = result.source_provider || "source unavailable";
    copy.append(element("span", "result-meta",
      language + " · " + scientific + " · " + relationLabel(result) + " · " + source));
    const statusClass = result.review_status === "verified" ? "status" : "status pending";
    button.append(symbol, copy, element("span", statusClass, evidenceLabel(result)));
    button.addEventListener("click", () => {
      for (const item of container.querySelectorAll(".result-card")) item.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-pressed", "true");
      loadVernacularRecord(result);
    });
    container.append(button);
  }
  announce(data.count + " sourced common-name results. Each result shows its own evidence and review status.");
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
  byId("results").replaceChildren(element("div", "loading", "Searching source-attributed plant names…"));
  const language = byId("language-filter").value;
  const source = byId("source-filter").value;
  const params = new URLSearchParams({ q: trimmed, limit: "50" });
  if (language) params.set("lang", language);
  if (source) params.set("source", source);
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
    if (url.protocol !== "https:" || !["www.wikidata.org", "list.worldfloraonline.org", "data.canadensys.net", "creativecommons.org", "www.creativecommons.org"].includes(url.hostname)) return;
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
  const source = assertion.source_provider || "Unknown source";
  const taxonProvider = assertion.taxon_provider || "source";
  section.append(element("h3", "", source + " · " + evidenceLabel(assertion)));
  section.append(element("p", "evidence-name", assertion.name_verbatim));
  const language = assertion.language_tag || "Language tag not supplied";
  section.append(element("p", "detail-authorship", language + " · " + assertion.usage_type));
  const badges = element("div", "detail-tags");
  badges.append(element("span", assertion.review_status === "verified" ? "" : "pending-tag",
    assertion.review_status === "verified" ? "Leafy review complete" : "Pending Leafy review"));
  badges.append(element("span", "", relationLabel(assertion)));
  if (assertion.is_preferred === true) badges.append(element("span", "", "Preferred in source"));
  if (assertion.is_preferred === false) badges.append(element("span", "", "Alternative form in source"));
  section.append(badges);
  if (assertion.scientific_name_at_source) {
    section.append(element("p", "detail-authorship", taxonProvider + " source name: " + assertion.scientific_name_at_source));
  }
  section.append(element("p", "detail-authorship",
    taxonProvider + " taxon ID: " + assertion.taxon_id + " · release " + assertion.taxon_release));
  if (assertion.accepted_taxon_id) {
    section.append(element("p", "detail-authorship",
      "Accepted target in " + taxonProvider + ": " + assertion.accepted_taxon_id));
  }
  if (assertion.dataset_scope && assertion.dataset_scope.length) {
    section.append(element("p", "detail-authorship", "Dataset scope: " + assertion.dataset_scope.join(", ")));
  }
  section.append(element("p", "evidence-citation", assertion.source_citation || "Source citation not supplied."));
  section.append(element("p", "detail-authorship",
    "Dataset: " + (assertion.source_dataset || "not supplied") +
    (assertion.source_release ? " · " + assertion.source_release : "") +
    " · Licence: " + assertion.license +
    " · " + assertion.source_reference_count + " source reference(s)."));
  if (assertion.match_method) {
    section.append(element("p", "detail-authorship", "Taxon link method: " + assertion.match_method));
  }
  addSourceLink(section, assertion.source_url, "Open source taxon record ↗");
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
  const provider = assertion.taxon_provider || assertion.source_provider || "Source";
  record.append(element("p", "eyebrow", (assertion.source_provider || "Source") + " · source assertion"));
  record.append(element("h2", "", assertion.name_verbatim));
  const message = targetUnavailable
    ? "A linked taxon record could not be loaded from this source."
    : assertion.relation_status === "unlinked"
      ? "No accepted target is recorded in this source release."
      : "This source-specific taxon identifier is retained as published; no crosswalk to another taxonomy is asserted.";
  record.append(element("p", "detail-authorship", message));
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
  if (target && assertion.taxon_provider === "World Flora Online" && /^wfo-/.test(target)) {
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
  byId("source-filter").hidden = !vernacular;
  byId("source-filter-label").hidden = !vernacular;
  byId("source-filter").disabled = !vernacular || !vernacularEnabled;
  byId("search-input").placeholder = vernacular ? "Try дуб, Eiche, 纤细…" : "Try Quercus, Rosa, Acer…";
  byId("search-hint").textContent = vernacular
    ? "Source-aware common-name search · evidence and review status shown · BCP 47 language tags"
    : "Scientific-name prefix search · Accepted names, synonyms and unresolved names";
  byId("result-count").textContent = "Ready when you are";
});

byId("language-filter").addEventListener("change", () => {
  if (byId("search-mode").value === "vernacular" && byId("search-input").value.trim().length >= 2) {
    searchVernacularNames(byId("search-input").value);
  }
});

byId("source-filter").addEventListener("change", () => {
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
