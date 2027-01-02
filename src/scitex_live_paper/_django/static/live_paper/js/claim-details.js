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
import { isAuthorInterpretation, scopeText } from "./check-scope.js";
import { renderEvidenceSummary, renderGraphNodes } from "./evidence-summary.js";
import { displayHash } from "./hash-display.js";
import { sourcePageElement } from "./source-page.js";
import { fileNameElement, hostUrl } from "./host-links.js";
import { previewButton, renderDagPane } from "./evidence-graph.js";
import { failure, retryLabel } from "./request-errors.js";
import { claimDocuments, claimPages, placementText } from "./claim-overlays.js";
import { citationSourceElement } from "./citation-source.js";
import { isGone } from "./claims-in-text.js";
import { t } from "./i18n.js";
import { presentElement, presentGroup } from "./present.js";

export { citationSourceElement };

const detailRequests = new WeakMap();

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

/** Where the claim appears: its figure, else its place in the manuscript text. */
function whereText(claim, entry) {
  // The registry's file and line are where it once stood.
  if (isGone(claim)) return null;
  // A figure claim's value is the figure (its name and caption) already.
  if (claim.figure || claim.figure_id || claim.extras?.figure_id) return null;
  const location = entry?.location;
  const file = location?.file ?? claim.file_path;
  const line = location?.file ? location.line : claim.line_number;
  if (!file) return null;
  const name = String(file).split("/").filter(Boolean).pop();
  return line != null ? t("{file}, line {n}", { file: name, n: line }) : name;
}

/**
 * Render the Selected claim pane. `evidence` (optional) is the provider's
 * assessment from the review packet: `{entry, readingOrder,
 * inspectionOrder, navigate(id)}`; without it the pane shows the
 * registry status only.
 */
export function renderClaimDetail(sidebarEl, claim, apiBase, { refresh = false, evidence, documents = false } = {}) {
  const selection = sidebarEl.querySelector("#lp-selection-panel");
  sidebarEl.querySelector("#lp-selection-tab").click();
  const active = selection.querySelector(".lp-claim-detail");
  if (!refresh && active?.dataset.claimId === claim.claim_id) return active;
  removeClaimDetail(sidebarEl);
  const pane = el("div", "lp-claim-detail");
  pane.dataset.claimId = claim.claim_id;
  pane.setAttribute("role", "region");
  pane.setAttribute("aria-label", t("Claim detail"));

  // Visible: the value and where it appears, the verdict, the source file and
  // the graph. Everything else is in one collapsed "Details".
  const gone = isGone(claim);
  const entry = gone ? null : evidence?.entry; // no verdict on what the paper does not state
  const figureId = claim.figure_id ?? claim.extras?.figure_id;
  // The title is the value and where it appears; what the claim is (its
  // registered description, without `[...]` tags) is a short second line,
  // and the full registration text is in Details.
  const figureClaim = Boolean(claim.figure?.label);
  const stated = figureClaim ? null : displayValue(claim.claim_value, claim.label);
  const value = el("p", "lp-claim-detail-value",
    stated || claimText(claim) || claim.file_path || "(no value)");
  // Printed on several pages: the pages are named below. One line of the
  // source would name the first place, also when a later one was pressed.
  const severalPages = !gone && claimDocuments(claim).some((document) => claimPages(claim, document).length > 1);
  const where = severalPages ? null : whereText(claim, entry);
  if (where) value.append(el("span", "lp-claim-detail-where", " — " + where));
  pane.appendChild(value);
  // With a supplement: which document (and page) the claim is printed in.
  const placement = documents || severalPages ? placementText(claim) : null;
  if (gone) {
    pane.append(el("p", "lp-claim-detail-gone", t("Registered, but not in this version of the text")));
  } else if (documents || severalPages) {
    const line = el("p", "lp-claim-detail-document", t(placement ? "Printed in: {places}" : "Not marked in the PDFs", { places: placement }));
    line.dataset.documents = claimDocuments(claim).join(" ");
    pane.appendChild(line);
  }
  const description = figureClaim ? null : withoutTags(claim.label);
  if (description && description !== stated) {
    const line = el("p", "lp-claim-detail-description", description);
    line.title = description;
    pane.appendChild(line);
  }

  const more = el("details", "lp-claim-more");
  more.append(el("summary", null, t("Details")));
  const header = el("p", "lp-claim-detail-header");
  header.append(t("Claim") + " ", el("code", "lp-claim-detail-id", claim.claim_id || "(no id)"));
  more.append(header);
  if (typeof claim.label === "string" && claim.label.trim() && claim.label.trim() !== description) {
    more.append(el("p", "lp-claim-detail-label", claim.label.trim()));
  }

  const holds = presentGroup(claim) === "verified";
  if (!gone) pane.append(presentElement(claim, sidebarEl));
  if (entry) {
    const links = claim.source_file === entry.source?.file ? claim.links?.source_file : undefined;
    renderEvidenceSummary(pane, entry, { ...evidence, sourceLinks: links, figure: claim.figure, scope: holds ? scopeText(claim, entry) : null, holds, more });
  } else if (!gone) {
    const status = el("p", "lp-claim-detail-status", t("When the paper was made: {verdict}", { verdict: t(`status:${claim.status || "registered"}`).replace(/^status:/, "") }));
    status.dataset.status = claim.status || "registered";
    pane.appendChild(status);
  }
  if (isAuthorInterpretation(claim, entry)) {
    pane.append(el("p", "lp-claim-detail-status", t("Author interpretation")));
  }

  // Out of the checked evidence, to the app where the number was made.
  const sourcePage = sourcePageElement(pane.ownerDocument, claim.source_page);
  if (sourcePage) pane.append(sourcePage);

  const controller = new AbortController();
  detailRequests.set(pane, controller);
  renderEvidenceDetails(pane, claim, apiBase, controller.signal);
  if (figureId) pane.append(claimFigure(claim, String(figureId), apiBase, controller.signal));

  more.append(el("h4", null, t("Claim provenance")));
  const prov = el("ul", "lp-claim-detail-provenance");
  // Project files link to the host's file page when the host supplies
  // `links` (api/claims); otherwise they stay plain text.
  const links = claim.links || {};
  const rows = [
    ["source", claim.source_file, links.source_file],
    ["script", claim.producing_script],
    ["hash", claim.source_hash],
    ["session", claim.source_session],
    ["location", gone ? null : claim.file_path && claim.line_number != null
      ? claim.file_path + ":" + claim.line_number : claim.file_path, links.file_path],
  ];
  for (const [label, value, fileLinks] of rows) {
    if (!value) continue;
    const item = el("li");
    item.appendChild(el("span", "lp-claim-detail-prov-label", t(label + ": ")));
    item.appendChild(label === "hash" ? displayHash(value) : fileNameElement(document, value, fileLinks));
    prov.appendChild(item);
  }
  if (figureId) {
    // Opens the figure with its provenance (figure port popup).
    const item = el("li");
    item.appendChild(el("span", "lp-claim-detail-prov-label", t("figure: ")));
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
  box.append(el("p", "lp-claim-figure-loading", t("Loading figure…")));
  fetchPortFragment(apiBase, "figure", figureId, { signal }).then((fragment) => {
    if (signal.aborted) return;
    box.replaceChildren();
    const name = figureName(claim.figure);
    if (name) box.append(el("figcaption", "lp-claim-figure-name", name));
    const image = appendFragment(box, fragment);
    image.tabIndex = 0;
    image.setAttribute("role", "button");
    image.setAttribute("aria-label", t("Open {name} with its provenance", { name: name || t("the figure") }));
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
      t("Figure unavailable: {reason}", { reason: error.message || t("the figure port did not answer") })));
  }).finally(() => box.removeAttribute("aria-busy"));
  return box;
}

export function renderCitationDetail(sidebar, key, citation, apiBase, goToReference, meanings) {
  delete sidebar.dataset.pinnedClaim;
  removeClaimDetail(sidebar);
  sidebar.querySelector("#lp-selection-tab").click();
  const pane = el("div", "lp-claim-detail");
  pane.setAttribute("role", "region");
  pane.setAttribute("aria-label", t("Citation evidence"));
  pane.dataset.citationKey = key;
  pane.append(el("h3", "lp-evidence-preview-title", key));
  if (citation.citation_claim) {
    pane.append(citationSourceElement(citation.citation_claim, meanings));
    if (goToReference) {
      const jump = el("button", "stx-button", t("Go to bibliography entry"));
      jump.type = "button";
      jump.addEventListener("click", goToReference);
      pane.append(jump);
    }
    const close = el("button", "stx-button", t("Close"));
    close.type = "button";
    close.addEventListener("click", () => closeClaimDetail(sidebar));
    pane.append(close);
    sidebar.querySelector("#lp-selection-panel").append(pane);
    sidebar.scrollTop = 0;
    return pane;
  }
  const badge = el("p", "lp-citation-status", t("Provider status") + " · " + t(citation.status));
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
        const source = el("a", "stx-button", t("Open source"));
        source.href = url.href;
        source.target = "_blank";
        source.rel = "noopener noreferrer";
        pane.append(source);
      }
    } catch { /* The provider did not supply an absolute web URL. */ }
  }
  if (goToReference) {
    const jump = el("button", "stx-button", t("Go to bibliography entry"));
    jump.type = "button";
    jump.addEventListener("click", goToReference);
    pane.append(jump);
  }
  if (citation.claim_id) {
    const controller = new AbortController();
    detailRequests.set(pane, controller);
    renderEvidenceDetails(pane, { claim_id: citation.claim_id }, apiBase, controller.signal, true);
  } else {
    pane.append(el("p", "lp-claim-dag-empty", t("No retrieval graph is recorded for this citation.")));
  }
  const close = el("button", "stx-button", t("Close"));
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

/** The source recorded for a number, without loading the full evidence pane. */
export function renderNumberSource(panel, claim) {
  const title = displayValue(claim.claim_value, claim.label) || claimText(claim) || claim.claim_id;
  panel.append(el("h2", "lp-evidence-preview-title", title));
  const sourcePage = sourcePageElement(panel.ownerDocument, claim.source_page);
  if (sourcePage) panel.append(sourcePage);
  const file = claim.source_file || claim.producing_script;
  if (file) {
    const line = el("p");
    line.append(fileNameElement(panel.ownerDocument, file, claim.source_file ? claim.links?.source_file : undefined));
    panel.append(line);
  } else if (!sourcePage) {
    panel.append(el("p", "", t("No provenance links.")));
  }
}

export function renderEvidencePreview(panel, claim, apiBase, signal) {
  panel.append(el("h2", "lp-evidence-preview-title", claimText(claim) ?? claim.claim_id));
  renderEvidenceDetails(panel, claim, apiBase, signal);
}

function renderEvidenceDetails(panel, claim, apiBase, signal, requireClaim = false) {
  const graph = el("div", "lp-claim-dag");
  graph.append(el("p", "lp-claim-dag-loading", t("Loading evidence graph…")));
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
    destination.replaceChildren(el("p", null, t("Loading evidence…")));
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
          destination.append(previewButton(t("Archive contents"), () => load(reference)));
        }
        return;
      }
      destination.replaceChildren(
        el("code", null, result.file),
        el("span", "lp-source-preview-status", result.truncated
          ? t("Matches recorded hash · excerpt") : t("Matches recorded hash")),
      );
      // Not UTF-8: say how the bytes were read (evidence/preview.py).
      if (result.encoding) {
        const name = { cp932: "Shift_JIS (cp932)", euc_jp: "EUC-JP" }[result.encoding] ?? result.encoding;
        destination.append(el("span", "lp-source-preview-status", t("Text encoding: {name}", { name })));
      }
      appendSourceLinks(destination, result.links);
      if (result.member) {
        const back = previewButton(t("Archive contents"), () => load(reference));
        destination.append(el("p", null, result.member), back);
      }
      renderSourceContent(destination, result, (options) => load(reference, { ...options, destination }));
    }).catch((error) => {
      if (!current.signal.aborted && !signal.aborted) {
        destination.replaceChildren(
          el("code", null, reference.script_file || reference.label),
          el("p", null, error.message || t("File preview unavailable.")),
        );
      }
    });
  }
}

function appendSourceLinks(preview, links, { current = false } = {}) {
  const actions = el("div", "lp-source-actions");
  const choices = [
    [links?.file, current ? t("Open current file") : t("Open file")],
    [links?.folder, t("Open containing folder")],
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
    if (result.page) {
      const place = `${t("Page")} ${result.page} / ${result.page_count}`;
      image.alt = `${result.file}, ${place}`;
      panel.append(el("p", "lp-source-page", place));
      if (result.text_layer === false) {
        panel.append(el("p", "lp-source-page-note",
          t("This page is an image. The file is unchanged; compare the number yourself.")));
      }
      // A dense page is unreadable at pane width: the page is its own zoom button.
      const button = el("button", "lp-source-page-image");
      button.type = "button";
      const zoom = (on) => {
        button.setAttribute("aria-pressed", String(on));
        button.title = on ? t("Fit page to width") : t("Enlarge page");
      };
      button.addEventListener("click", () => zoom(button.getAttribute("aria-pressed") !== "true"));
      zoom(false);
      button.append(image);
      const frame = el("div", "lp-source-page-frame");
      frame.append(button);
      panel.append(frame);
      return;
    }
    panel.append(image);
  } else if (result.kind === "text") {
    const code = el("code", result.language ? "language-" + result.language : "nohighlight", result.text);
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
    panel.append(el("p", null, t("First archive entries")), list);
  } else if (result.kind === "metadata") {
    const size = result.size.toLocaleString();
    const identity = el("details");
    identity.append(el("summary", null, t("Recorded hash")), displayHash(result.hash));
    panel.append(el("p", null, `${result.description} · ${size} bytes`), identity);
  }
}

export { invalidateEvidenceGraphs, renderDagPane } from "./evidence-graph.js";
