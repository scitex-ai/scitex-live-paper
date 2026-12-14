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
      const anchor = document.querySelector(
        `.lp-claim-anchor[data-claim-id="${CSS.escape(id)}"]`,
      );
      anchor?.scrollIntoView({ block: "center", behavior: "smooth" });
    },
  };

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
    ctx.body.replaceChildren(claimList(entries, (id) => ctx.navigate(id)));
    show();
  }

  function open(id) {
    const entry = byId.get(id);
    if (!entry) return;
    current = id;
    Panel.render(ctx, entry);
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
  // Reading order follows the anchors on the pages (page, then top to bottom).
  return (claims) => {
    const placed = claims
      .filter((c) => c?.anchor && Array.isArray(c.anchor.bbox) && byId.has(c.claim_id))
      .sort((a, b) => a.anchor.page - b.anchor.page || b.anchor.bbox[3] - a.anchor.bbox[3]);
    anchored = new Set(placed.map((c) => c.claim_id));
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

/** A stated text for the list, without LaTeX syntax: `\ref{fig:a}` -> `fig:a`,
   *  `\textbf{x}` -> `x`, other commands and braces dropped (text only). */
  function plainText(text) {
    let out = String(text).replace(/\\([_%&#$])/g, "$1");
    for (let i = 0; i < 3; i += 1) {
      out = out.replace(/\\[a-zA-Z]+\*?(?:\[[^\]]*\])?\{([^{}]*)\}/g, "$1");
    }
    return out.replace(/\\[a-zA-Z]+\*?/g, "").replace(/[{}]/g, "").replace(/\s+/g, " ").trim();
  }

  const STATE_ORDER = ["not_supported", "not_checkable", "no_evidence_graph", "supported"];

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
      text.textContent = plainText(e.stated_text || "");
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

  window.LivePaperViewerEvidence = { bind: bind };
})();
