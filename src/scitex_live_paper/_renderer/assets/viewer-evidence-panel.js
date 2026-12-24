/* scitex-live-paper / PDF viewer: the evidence panel and the claims list.
 *
 * Loaded before viewer.js as a CLASSIC script (it also runs on file://).
 * window.LivePaperViewerEvidence.bind() returns the setter viewer.js calls
 * with the loaded claims, or null when the page carries no evidence packet.
 * Every value from the data is inserted as text, never HTML.
 */
(function () {
  "use strict";

/**
 * The evidence panel (#lp-claim-panel), when the page carries the evidence
 * packet (#lp-claims-data) and the shared panel script (paper-panel.js,
 * window.LivePaperPanel): the same panel as the annotated paper page and the
 * hub reader -- state, stated vs source value, where the evidence broke and
 * the minimal evidence graph. Returns the same setter as bindClaimPanel, or
 * null when the page has no evidence.
 */
function bind() {
  const panel = document.getElementById("lp-claim-panel");
  const dataEl = document.getElementById("lp-claims-data");
  const Panel = window.LivePaperPanel;
  if (!panel || !dataEl || !Panel) return null;
  let entries = [];
  try {
    entries = JSON.parse(dataEl.textContent || "[]");
  } catch (err) {
    console.error("[live-paper] unreadable evidence data", err);
    return null;
  }
  const citations = readCitations();
  let kind = "claims";
  const byId = new Map(entries.map((e) => [e.claim_id, e]));
  let current = null;
  let anchored = new Set();
  const ctx = {
    titleEl: panel.querySelector(".lp-claim-panel-title"),
    body: panel.querySelector(".lp-claim-panel-body"),
    readingOrder: entries.map((e) => e.claim_id),
    inspectionOrder: entries.filter((e) => e.needs_inspection).map((e) => e.claim_id),
    inText: (id) => anchored.has(id),
    isCurrent: (id) => current === id && !panel.hidden,
    navigate: (id) => {
      open(id);
      // viewer.js opens the document the claim is printed in (main text or
      // supplement) and brings its mark into view.
      if (window.LivePaperViewer) {
        void window.LivePaperViewer.goToClaim(id);
        return;
      }
      const anchor = document.querySelector(
        `.lp-claim-anchor[data-claim-id="${CSS.escape(id)}"]`,
      );
      anchor?.scrollIntoView({ block: "center", behavior: "smooth" });
    },
  };
  let placements = new Map();

  // A tab at the right edge brings the pane back once it is closed.
  const reopen = document.createElement("button");
  reopen.type = "button";
  reopen.className = "lp-viewer-claims-tab";
  reopen.textContent = `Claims (${entries.length})`;
  reopen.hidden = true;
  reopen.addEventListener("click", () => showList());
  document.body.append(reopen);

  function show() {
    panel.hidden = false;
    reopen.hidden = true;
    document.body.classList.add("lp-viewer-panel-open");
  }

  /** Every claim, grouped by state (needing inspection first), as the hub
   *  reader's claims pane shows them; a claim opens its evidence. */
  function showList() {
    Panel.cancel();
    current = null;
    ctx.titleEl.textContent = `Claims (${entries.length})`;
    panel.dataset.support = "";
    const list = kind === "citations" && citations.items.length
      ? citationList(citations)
      : claimList(entries, (id) => ctx.navigate(id));
    ctx.body.replaceChildren(...listHead(entries.length, citations, kind, (next) => {
      kind = next;
      showList();
    }), list);
    show();
  }

  function open(id) {
    const entry = byId.get(id);
    if (!entry) return;
    current = id;
    Panel.render(ctx, entry);
    // Which document the claim is printed in (with a supplement).
    const placement = placements.get(id);
    if (placement) {
      const where = document.createElement("p");
      where.className = "lp-claim-panel-document";
      where.textContent = "Printed in: " + placement;
      ctx.body.prepend(where);
    }
    const back = document.createElement("button");
    back.type = "button";
    back.className = "lp-viewer-claims-back";
    back.textContent = "← All claims";
    back.addEventListener("click", showList);
    ctx.body.prepend(back);
    panel.dataset.support = entry.state || "";
    show();
  }

  function close() {
    if (current !== null) return showList();
    Panel.cancel();
    panel.hidden = true;
    reopen.hidden = false;
    document.body.classList.remove("lp-viewer-panel-open");
  }

  window.addEventListener("live-paper:claim", (ev) => open(ev?.detail?.id));
  panel.querySelector(".lp-claim-panel-close")?.addEventListener("click", close);
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !panel.hidden) close();
  });
  // Reading order follows the anchors on the pages (page, then top to
  // bottom): the main text first, then the supplement.
  return (claims) => {
    const placedIn = (key) => claims
      .filter((c) => c?.[key] && Array.isArray(c[key].bbox) && byId.has(c.claim_id))
      .sort((a, b) => a[key].page - b[key].page || b[key].bbox[3] - a[key].bbox[3]);
    const placed = [...placedIn("anchor"), ...placedIn("supplementary_anchor")];
    anchored = new Set(placed.map((c) => c.claim_id));
    const supplement = claims.some((c) => c?.supplementary_anchor);
    placements = new Map(supplement ? claims.map((c) => [c?.claim_id, placementText(c)]) : []);
    const order = [...new Set(placed.map((c) => c.claim_id))];
    for (const e of entries) if (!anchored.has(e.claim_id)) order.push(e.claim_id);
    ctx.readingOrder.splice(0, ctx.readingOrder.length, ...order);
    // Open beside the pages from the start, as in the hub reader; a narrow
    // screen keeps the paper first (the tab opens the list).
    if (window.matchMedia("(max-width: 760px)").matches) {
      panel.hidden = true;
      reopen.hidden = false;
    } else if (current === null) {
      showList();
    }
  };
}

/** Where a claim is printed: "Main text, page 3", "Supplementary, page 2", both, or null. */
function placementText(claim) {
  const places = [];
  if (Number.isInteger(claim?.anchor?.page)) places.push("Main text, page " + claim.anchor.page);
  if (Number.isInteger(claim?.supplementary_anchor?.page)) {
    places.push("Supplementary, page " + claim.supplementary_anchor.page);
  }
  return places.length ? places.join("; ") : null;
}

/** A stated text for the list, without LaTeX syntax: `\ref{fig:a}` -> `fig:a`,
   *  `\textbf{x}` -> `x`, other commands and braces dropped (text only). */
  function plainText(text) {
    let out = String(text).replace(/\\([_%&#$])/g, "$1");
    for (let i = 0; i < 3; i += 1) {
      out = out.replace(/\\[a-zA-Z]+\*?(?:\[[^\]]*\])?\{([^{}]*)\}/g, "$1");
    }
    return out.replace(/\\[a-zA-Z]+\*?/g, "").replace(/[{}]/g, "").replace(/\s+/g, " ").trim();
  }

  const STATE_ORDER = ["not_supported", "not_checkable", "no_evidence_graph", "declared_exception", "supported"];

/** The claim list: one group per state, each claim as a button (text only). */
function claimList(entries, onOpen) {
  const groups = new Map();
  for (const e of entries) {
    if (!groups.has(e.state)) groups.set(e.state, []);
    groups.get(e.state).push(e);
  }
  const rank = (state) => (STATE_ORDER.includes(state) ? STATE_ORDER.indexOf(state) : 99);
  const root = document.createElement("div");
  root.className = "lp-viewer-claims-list";
  for (const [state, items] of [...groups].sort((a, b) => rank(a[0]) - rank(b[0]))) {
    const head = document.createElement("h3");
    head.textContent = `${items[0].label || state} (${items.length})`;
    const list = document.createElement("ul");
    for (const e of items) {
      const item = document.createElement("button");
      item.type = "button";
      item.dataset.claimId = e.claim_id;
      item.dataset.support = e.state || "";
      const symbol = document.createElement("span");
      symbol.className = "lp-viewer-claims-symbol";
      symbol.textContent = e.symbol || "";
      const id = document.createElement("code");
      id.textContent = e.claim_id;
      const text = document.createElement("span");
      text.className = "lp-viewer-claims-text";
      // A figure claim reads as its name ("Figure 1"), never its `\ref`.
      text.textContent = e.figure?.name || plainText(e.stated_text || "");
      item.append(symbol, id, text);
      item.addEventListener("click", () => onOpen(e.claim_id));
      const row = document.createElement("li");
      row.append(item);
      list.append(row);
    }
    root.append(head, list);
  }
  return root;
}

/** The citation claims the page carries (#lp-citations-data), or none. */
function readCitations() {
  const none = { items: [], summary: null, meanings: {} };
  const dataEl = document.getElementById("lp-citations-data");
  if (!dataEl) return none;
  try {
    const data = JSON.parse(dataEl.textContent || "null");
    return data && Array.isArray(data.items) ? { ...none, ...data } : none;
  } catch (err) {
    console.error("[live-paper] unreadable citation data", err);
    return none;
  }
}

function plural(count, word) {
  return `${count} ${count === 1 ? word : word + "s"}`;
}

/**
 * The list's head, as in the hub reader: "N claims · K citations" and, when
 * the paper has citations, a Claims / Citations switch (citations are their
 * own kind, never counted among the claims).
 */
function listHead(claimCount, citations, kind, onKind) {
  const count = citations.items.length;
  const totals = document.createElement("p");
  totals.className = "lp-viewer-claims-totals";
  totals.textContent = [plural(claimCount, "claim"), count ? plural(count, "citation") : null]
    .filter(Boolean).join(" · ");
  if (!count) return [totals];
  const tabs = document.createElement("div");
  tabs.className = "lp-viewer-claims-kinds";
  tabs.setAttribute("role", "group");
  tabs.setAttribute("aria-label", "Show claims or citations");
  for (const [value, label] of [["claims", `Claims (${claimCount})`], ["citations", `Citations (${count})`]]) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.kind = value;
    button.textContent = label;
    button.setAttribute("aria-pressed", String(kind === value));
    button.addEventListener("click", () => {
      if (kind === value) return;
      onKind(value);
      document.querySelector(`.lp-viewer-claims-kinds [data-kind="${value}"]`)?.focus();
    });
    tabs.append(button);
  }
  return [totals, tabs];
}

/**
 * The citations list: one row per citation claim with its key, state,
 * reference, the reason for its state and its DOI link (https only, from
 * the sanitised data). Text only.
 */
function citationList(citations) {
  const root = document.createElement("div");
  root.className = "lp-viewer-claims-list lp-viewer-citations-list";
  if (citations.summary) {
    const summary = document.createElement("p");
    summary.className = "lp-viewer-citations-summary";
    summary.textContent = citations.summary;
    root.append(summary);
  }
  const list = document.createElement("ul");
  for (const item of citations.items) {
    const row = document.createElement("li");
    row.className = "lp-viewer-citation";
    row.dataset.citationKey = item.cite_key;
    row.dataset.status = item.status || "";
    const head = document.createElement("p");
    head.className = "lp-viewer-citation-head";
    const key = document.createElement("code");
    key.textContent = item.cite_key;
    const status = document.createElement("span");
    status.className = "lp-viewer-citation-status";
    status.dataset.status = item.status || "";
    status.textContent = item.status || "";
    const meaning = citations.meanings?.[item.status];
    if (meaning) status.title = meaning;
    head.append(key, " ", status);
    row.append(head);
    if (item.reference) {
      const reference = document.createElement("p");
      reference.className = "lp-viewer-citation-reference";
      reference.textContent = item.reference;
      row.append(reference);
    }
    if (item.reason) {
      const reason = document.createElement("p");
      reason.className = "lp-viewer-citation-reason";
      reason.textContent = item.reason;
      row.append(reason);
    }
    if (item.link && /^https:\/\//.test(item.link)) {
      const link = document.createElement("a");
      link.href = item.link;
      link.rel = "noopener noreferrer";
      link.target = "_blank";
      link.textContent = item.doi ? `doi:${item.doi}` : item.link;
      row.append(link);
    }
    list.append(row);
  }
  root.append(list);
  return root;
}

  window.LivePaperViewerEvidence = { bind: bind };
})();
