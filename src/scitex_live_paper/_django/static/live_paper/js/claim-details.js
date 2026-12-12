import { withBundleContext } from "./_utils.js";

// Claim detail pane for the sidebar (slice D). Vanilla ES module.
//
// Row click (not on a button) renders a detail pane under the list:
// claim id/value, the provider's assessment (evidence-summary.js),
// provenance (source file/hash/session, anchor), and the claim's evidence
// graph (evidence-graph.js) with file previews.

import { claimText, displayValue, figureName, withoutTags } from "./claim-order.js";
import { appendFragment, fetchPortFragment } from "./port-events.js";
import { renderStatistics } from "./statistics-preview.js";
import { renderEvidenceSummary, renderGraphNodes } from "./evidence-summary.js";
import { displayHash } from "./hash-display.js";
import { fileNameElement, hostUrl } from "./host-links.js";
import { previewButton, renderDagPane } from "./evidence-graph.js";
import { failure, retryLabel } from "./request-errors.js";

const detailRequests = new WeakMap();

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

/** Where the claim appears: its figure, else its place in the manuscript text. */
function whereText(claim, entry) {
  // A figure claim's value is the figure (its name and caption) already.
  if (claim.figure || claim.figure_id || claim.extras?.figure_id) return null;
  const location = entry?.location;
  const file = location?.file ?? claim.file_path;
  const line = location?.file ? location.line : claim.line_number;
  if (!file) return null;
  const name = String(file).split("/").filter(Boolean).pop();
  return line != null ? name + ", line " + line : name;
}

/**
 * Render the Selected claim pane. `evidence` (optional) is the provider's
 * assessment from the review packet: `{entry, readingOrder,
 * inspectionOrder, navigate(id)}`; without it the pane shows the
 * registry status only.
 */
export function renderClaimDetail(sidebarEl, claim, apiBase, { refresh = false, evidence } = {}) {
  const selection = sidebarEl.querySelector("#lp-selection-panel");
  sidebarEl.querySelector("#lp-selection-tab").click();
  const active = selection.querySelector(".lp-claim-detail");
  if (!refresh && active?.dataset.claimId === claim.claim_id) return active;
  removeClaimDetail(sidebarEl);
  const pane = el("div", "lp-claim-detail");
  pane.dataset.claimId = claim.claim_id;
  pane.setAttribute("role", "region");
  pane.setAttribute("aria-label", "Claim detail");

  // Visible: the value and where it appears, the verdict, the source file and
  // the graph. Everything else is in one collapsed "Details".
  const entry = evidence?.entry;
  const figureId = claim.figure_id ?? claim.extras?.figure_id;
  // The title is the value and where it appears; what the claim is (its
  // registered description, without `[...]` tags) is a short second line,
  // and the full registration text is in Details.
  const figureClaim = Boolean(claim.figure?.label);
  const stated = figureClaim ? null : displayValue(claim.claim_value, claim.label);
  const value = el("p", "lp-claim-detail-value",
    stated || claimText(claim) || claim.file_path || "(no value)");
  const where = whereText(claim, entry);
  if (where) value.append(el("span", "lp-claim-detail-where", " — " + where));
  pane.appendChild(value);
  const description = figureClaim ? null : withoutTags(claim.label);
  if (description && description !== stated) {
    const line = el("p", "lp-claim-detail-description", description);
    line.title = description;
    pane.appendChild(line);
  }

  const more = el("details", "lp-claim-more");
  more.append(el("summary", null, "Details"));
  const header = el("p", "lp-claim-detail-header");
  header.append("Claim ", el("code", "lp-claim-detail-id", claim.claim_id || "(no id)"));
  more.append(header);
  if (typeof claim.label === "string" && claim.label.trim() && claim.label.trim() !== description) {
    more.append(el("p", "lp-claim-detail-label", claim.label.trim()));
  }

  if (entry) {
    const links = claim.source_file === entry.source?.file ? claim.links?.source_file : undefined;
    renderEvidenceSummary(pane, entry, { ...evidence, sourceLinks: links, figure: claim.figure, more });
  } else {
    const status = el("p", "lp-claim-detail-status", "Status: " + (claim.status || "registered"));
    status.dataset.status = claim.status || "registered";
    pane.appendChild(status);
  }
  const relation = claim.extras?.evidence_relation ?? claim.extras?.metadata?.evidence_relation;
  if (relation === "author_interpretation") {
    pane.append(el("p", "lp-claim-detail-status", "Author interpretation"));
  }

  const controller = new AbortController();
  detailRequests.set(pane, controller);
  renderEvidenceDetails(pane, claim, apiBase, controller.signal);
  if (figureId) pane.append(claimFigure(claim, String(figureId), apiBase, controller.signal));

  more.append(el("h4", null, "Claim provenance"));
  const prov = el("ul", "lp-claim-detail-provenance");
  // Project files link to the host's file page when the host supplies
  // `links` (api/claims); otherwise they stay plain text.
  const links = claim.links || {};
  const rows = [
    ["source", claim.source_file, links.source_file],
    ["script", claim.producing_script],
    ["hash", claim.source_hash],
    ["session", claim.source_session],
    ["location", claim.file_path && claim.line_number != null
      ? claim.file_path + ":" + claim.line_number : claim.file_path, links.file_path],
  ];
  for (const [label, value, fileLinks] of rows) {
    if (!value) continue;
    const item = el("li");
    item.appendChild(el("span", "lp-claim-detail-prov-label", label + ": "));
    item.appendChild(label === "hash" ? displayHash(value) : fileNameElement(document, value, fileLinks));
    prov.appendChild(item);
  }
  if (figureId) {
    // Opens the figure with its provenance (figure port popup).
    const item = el("li");
    item.appendChild(el("span", "lp-claim-detail-prov-label", "figure: "));
    const show = el("button", "lp-claim-figure-link", String(figureId));
    show.type = "button";
    show.addEventListener("click", () => show.dispatchEvent(new CustomEvent("live-paper:evidence-request",
      { bubbles: true, detail: { port: "figure", target: String(figureId) } })));
    item.appendChild(show);
    prov.appendChild(item);
  }
  if (prov.childElementCount) more.append(prov);
  else more.lastElementChild.remove();
  if (entry) renderGraphNodes(more, entry);
  pane.append(more);

  pane.ownerDocument.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !event.defaultPrevented && !selection.hidden) closeClaimDetail(sidebarEl);
  }, { signal: controller.signal });

  selection.append(pane);
  sidebarEl.scrollTop = 0;
  return pane;
}

/**
 * A figure claim's figure, shown in the pane: the figure port's fragment
 * (the same one its popup shows) with its provenance links below it. The
 * image opens the popup for a larger view.
 */
function claimFigure(claim, figureId, apiBase, signal) {
  const box = el("figure", "lp-claim-figure");
  box.dataset.figureId = figureId;
  box.setAttribute("aria-busy", "true");
  box.append(el("p", "lp-claim-figure-loading", "Loading figure…"));
  fetchPortFragment(apiBase, "figure", figureId, { signal }).then((fragment) => {
    if (signal.aborted) return;
    box.replaceChildren();
    const name = figureName(claim.figure);
    if (name) box.append(el("figcaption", "lp-claim-figure-name", name));
    const image = appendFragment(box, fragment);
    image.tabIndex = 0;
    image.setAttribute("role", "button");
    image.setAttribute("aria-label", "Open " + (name || "the figure") + " with its provenance");
    const open = () => image.dispatchEvent(new CustomEvent("live-paper:evidence-request",
      { bubbles: true, detail: { port: "figure", target: figureId } }));
    image.addEventListener("click", open);
    image.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      open();
    });
  }).catch((error) => {
    if (signal.aborted) return;
    box.replaceChildren(el("p", "lp-claim-figure-error",
      "Figure unavailable: " + (error.message || "the figure port did not answer")));
  }).finally(() => box.removeAttribute("aria-busy"));
  return box;
}

/** A web link (http/https only) opening in a new tab, or null. */
function externalLink(href, text, className) {
  try {
    const url = new URL(href);
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;
    const link = el("a", className, text);
    link.href = url.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  } catch {
    return null;
  }
}

const MATCH_TEXT = { true: "match", false: "differs" };
const FIELD_NAMES = { title: "Title", authors: "First author", year: "Year" };

/**
 * The source view of a citation claim (claims API `citations.items[]`): the
 * formatted reference, the DOI link, the state and its reason, and the
 * registry's comparison of the entry with the resolved record, field by field.
 * `meanings` (state -> plain line) comes from the registry's legend.
 */
export function citationSourceElement(item, meanings = {}) {
  const box = el("div", "lp-citation-source");
  const badge = el("p", "lp-citation-status");
  badge.dataset.status = item.status;
  badge.append(el("strong", "", item.status));
  const meaning = meanings[item.status];
  if (meaning) badge.append(" — " + meaning);
  box.append(badge);
  if (item.reference) box.append(el("p", "lp-citation-reference", item.reference));
  if (item.doi) {
    const doi = el("p", "lp-citation-doi", "DOI ");
    doi.append(externalLink(item.link || "https://doi.org/" + item.doi, item.doi, "lp-citation-doi-link")
      ?? document.createTextNode(item.doi));
    box.append(doi);
  }
  if (item.reason) box.append(el("p", "lp-citation-reason", item.reason));
  if (item.fields?.length) {
    const table = el("table", "lp-citation-fields");
    table.setAttribute("aria-label", "Entry compared with the resolved record");
    const head = el("tr");
    for (const name of ["Field", "In the bibliography", "In the resolved record", ""]) head.append(el("th", "", name));
    table.append(el("thead"));
    table.tHead.append(head);
    const body = el("tbody");
    for (const field of item.fields) {
      const row = el("tr");
      row.dataset.match = String(field.match);
      row.append(
        el("th", "", FIELD_NAMES[field.field] ?? field.field),
        el("td", "", field.entry ?? "—"),
        el("td", "", field.source ?? "—"),
      );
      const verdict = el("td", "lp-citation-match", MATCH_TEXT[field.match] ?? "not compared");
      if (field.note) verdict.title = field.note;
      row.append(verdict);
      body.append(row);
    }
    table.append(body);
    box.append(table);
  }
  const facts = [];
  if (item.resolver) facts.push("Looked up in " + item.resolver);
  if (item.checked_at) facts.push("checked " + item.checked_at.replace("T", " ").replace(/\+00:00$/, " UTC"));
  if (facts.length) box.append(el("p", "lp-citation-facts", facts.join(", ")));
  const entry = [];
  if (item.bib_file) entry.push("Entry in " + item.bib_file);
  if (item.file_path) entry.push("cited in " + item.file_path + (item.line_number ? ":" + item.line_number : ""));
  if (entry.length) box.append(el("p", "lp-citation-facts", entry.join(" · ")));
  if (item.bib_entry_sha256) {
    const hash = el("p", "lp-citation-facts", "SHA-256 ");
    hash.append(displayHash(item.bib_entry_sha256));
    box.append(hash);
  }
  return box;
}

export function renderCitationDetail(sidebar, key, citation, apiBase, goToReference, meanings) {
  delete sidebar.dataset.pinnedClaim;
  removeClaimDetail(sidebar);
  sidebar.querySelector("#lp-selection-tab").click();
  const pane = el("div", "lp-claim-detail");
  pane.setAttribute("role", "region");
  pane.setAttribute("aria-label", "Citation evidence");
  pane.dataset.citationKey = key;
  pane.append(el("h3", "lp-evidence-preview-title", key));
  if (citation.citation_claim) {
    pane.append(citationSourceElement(citation.citation_claim, meanings));
    if (goToReference) {
      const jump = el("button", "stx-button", "Go to bibliography entry");
      jump.type = "button";
      jump.addEventListener("click", goToReference);
      pane.append(jump);
    }
    const close = el("button", "stx-button", "Close");
    close.type = "button";
    close.addEventListener("click", () => closeClaimDetail(sidebar));
    pane.append(close);
    sidebar.querySelector("#lp-selection-panel").append(pane);
    sidebar.scrollTop = 0;
    return pane;
  }
  const badge = el("p", "lp-citation-status", "Provider status · " + citation.status);
  badge.dataset.status = citation.status;
  pane.append(badge);
  if (citation.reason) pane.append(el("p", "", citation.reason));
  if (citation.resolver_source) pane.append(el("p", "", "Scholar provider · " + citation.resolver_source));
  if (citation.provenance) pane.append(el("p", "", citation.provenance));
  if (citation.doi) pane.append(el("p", "", "DOI · " + citation.doi));
  if (citation.link) {
    try {
      const url = new URL(citation.link);
      if (url.protocol === "https:" || url.protocol === "http:") {
        const source = el("a", "stx-button", "Open source");
        source.href = url.href;
        source.target = "_blank";
        source.rel = "noopener noreferrer";
        pane.append(source);
      }
    } catch { /* The provider did not supply an absolute web URL. */ }
  }
  if (goToReference) {
    const jump = el("button", "stx-button", "Go to bibliography entry");
    jump.type = "button";
    jump.addEventListener("click", goToReference);
    pane.append(jump);
  }
  if (citation.claim_id) {
    const controller = new AbortController();
    detailRequests.set(pane, controller);
    renderEvidenceDetails(pane, { claim_id: citation.claim_id }, apiBase, controller.signal, true);
  } else {
    pane.append(el("p", "lp-claim-dag-empty", "No retrieval graph is recorded for this citation."));
  }
  const close = el("button", "stx-button", "Close");
  close.type = "button";
  close.addEventListener("click", () => closeClaimDetail(sidebar));
  pane.append(close);
  sidebar.querySelector("#lp-selection-panel").append(pane);
  sidebar.scrollTop = 0;
}

function removeClaimDetail(sidebarEl) {
  const open = sidebarEl.querySelector("#lp-selection-panel > .lp-claim-detail");
  if (open) {
    detailRequests.get(open)?.abort();
    open.remove();
  }
}

export function closeClaimDetail(sidebarEl) {
  delete sidebarEl.dataset.pinnedClaim;
  removeClaimDetail(sidebarEl);
  sidebarEl.querySelector("#lp-all-claims-tab").click();
}

export function renderEvidencePreview(panel, claim, apiBase, signal) {
  panel.append(el("h2", "lp-evidence-preview-title", claimText(claim) ?? claim.claim_id));
  renderEvidenceDetails(panel, claim, apiBase, signal);
}

function renderEvidenceDetails(panel, claim, apiBase, signal, requireClaim = false) {
  const graph = el("div", "lp-claim-dag");
  graph.append(el("p", "lp-claim-dag-loading", "Loading evidence graph…"));
  panel.append(graph);
  const preview = el("div", "lp-source-preview");
  preview.setAttribute("aria-live", "polite");
  preview.hidden = true;
  panel.append(preview);
  const requests = new WeakMap();
  let references = [];
  const statistics = claim.claim_type === "statistic" && el("div", "lp-statistics-selection");
  if (statistics) panel.insertBefore(statistics, graph);

  renderDagPane(graph, claim.claim_id, apiBase, {
    signal,
    selectReference: (reference) => load(reference),
    onReferences(nodes) {
      references = nodes || [];
      if (statistics) {
        const source = references.find((node) => node.label === claim.source_file);
        if (source) load(source, { destination: statistics });
      }
    },
    requireClaim,
  });

  function previewUrl(reference, member) {
    const url = new URL("../preview.json", new URL(apiBase, location.href));
    url.searchParams.set("claim_id", claim.claim_id);
    url.searchParams.set("node_id", reference.node_id);
    if (member !== undefined) url.searchParams.set("member", member);
    return withBundleContext(url.href);
  }

  function loadPlot(file, name, target, title, checksum, requestSignal) {
    if (typeof file !== "string" || !/^[\w.-]+\.(png|jpe?g)$/i.test(name)) return;
    const path = file.slice(0, file.lastIndexOf("/") + 1) + name;
    const reference = references.find((item) => item.label === path);
    if (!reference) return;
    fetch(previewUrl(reference), { signal: requestSignal }).then(async (response) => {
      if (!response.ok) return;
      const image = await response.json();
      if (image.kind !== "image" || requestSignal.aborted) return;
      const recorded = image.hash?.replace(/^sha256:/i, "").toLowerCase();
      if (typeof checksum === "string" && (!recorded || !checksum.startsWith(recorded))) return;
      renderSourceContent(target, { ...image, file: title || name });
    }).catch(() => {});
  }

  function load(reference, { member, destination = preview } = {}) {
    requests.get(destination)?.abort();
    const current = new AbortController();
    requests.set(destination, current);
    const requestSignal = AbortSignal.any([signal, current.signal]);
    destination.hidden = false;
    destination.replaceChildren(el("p", null, "Loading evidence…"));
    fetch(previewUrl(reference, member), {
      signal: requestSignal,
      headers: { Accept: "application/json" },
    }).then(async (response) => {
      const raw = await response.text();
      let result = null;
      try {
        result = JSON.parse(raw);
      } catch { /* A proxy's error page, not JSON. */ }
      if (current.signal.aborted || signal.aborted) return;
      if (!response.ok || !result) {
        const error = failure(response.status, result, destination);
        destination.replaceChildren(
          el("code", null, reference.script_file || reference.label),
          el("p", "lp-request-error", error.message),
        );
        if (error.retry) {
          destination.append(previewButton(retryLabel(destination),
            () => load(reference, { member, destination })));
        }
        appendSourceLinks(destination, result?.links, { current: true });
        return;
      }
      if (result.kind === "statistics") {
        destination.replaceChildren();
        renderStatistics(destination, result.statistics,
          (name, target, title, checksum) => {
            if (!result.member) loadPlot(result.file, name, target, title, checksum, requestSignal);
          });
        appendSourceLinks(destination, result.links);
        if (result.member) {
          destination.append(previewButton("Archive contents", () => load(reference)));
        }
        return;
      }
      destination.replaceChildren(
        el("code", null, result.file),
        el("span", "lp-source-preview-status", result.truncated
          ? "Matches recorded hash · excerpt" : "Matches recorded hash"),
      );
      appendSourceLinks(destination, result.links);
      if (result.member) {
        const back = previewButton("Archive contents", () => load(reference));
        destination.append(el("p", null, result.member), back);
      }
      renderSourceContent(destination, result, (options) => load(reference, { ...options, destination }));
    }).catch((error) => {
      if (!current.signal.aborted && !signal.aborted) {
        destination.replaceChildren(
          el("code", null, reference.script_file || reference.label),
          el("p", null, error.message || "File preview unavailable."),
        );
      }
    });
  }
}

function appendSourceLinks(preview, links, { current = false } = {}) {
  const actions = el("div", "lp-source-actions");
  const choices = [
    [links?.file, current ? "Open current file" : "Open file"],
    [links?.folder, "Open containing folder"],
  ];
  for (const [link, label] of choices) {
    const url = hostUrl(link);
    if (!url) continue;
    const action = el("a", "stx-button", label);
    action.href = url;
    action.target = "_blank";
    action.rel = "noopener";
    actions.append(action);
  }
  if (actions.childElementCount) preview.append(actions);
}

function renderSourceContent(panel, result, load) {
  if (result.kind === "image") {
    const image = el("img");
    image.src = `data:${result.media_type};base64,${result.data}`;
    image.alt = result.file;
    panel.append(image);
  } else if (result.kind === "text") {
    const code = el("code", result.language ? "language-" + result.language : null, result.text);
    const block = el("pre");
    block.append(code);
    panel.append(block);
    if (result.language) window.hljs?.highlightElement(code);
  } else if (result.kind === "archive") {
    const list = el("ul", "lp-archive-preview");
    for (const item of result.members) {
      const row = el("li");
      row.append(previewButton(item.name, () => load({ member: item.id })));
      list.append(row);
    }
    panel.append(el("p", null, "First archive entries"), list);
  } else if (result.kind === "metadata") {
    const size = result.size.toLocaleString();
    const identity = el("details");
    identity.append(el("summary", null, "Recorded hash"), displayHash(result.hash));
    panel.append(el("p", null, `${result.description} · ${size} bytes`), identity);
  }
}

export { invalidateEvidenceGraphs, renderDagPane } from "./evidence-graph.js";
