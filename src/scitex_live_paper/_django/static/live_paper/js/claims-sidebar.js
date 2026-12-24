import { withBundleContext } from "./_utils.js";

// Claims sidebar + per-claim Re-verify wire-up. Vanilla ES module.
// Imports the shared helpers + the bulk Re-verify-all button from the
// sibling modules so this file stays focused on per-claim rendering.

import { ensureClaimsSidebar } from "./_utils.js";
import { renderReverifyAllButton } from "./reverify-all.js";
import { claimText, shortStateLabel } from "./claim-order.js";
import { changedGroup, citationStats, claimGroup, claimKind, kindStats } from "./claim-summary.js";
import { claimsInText, inTextNotes } from "./claims-in-text.js";
import { t } from "./i18n.js";
import { verificationChip } from "./verification.js";

// `evidence` maps claim_id to the provider's review-packet entry; claims it
// assessed show that state (supported / not supported / ...) instead of the
// registry status.
export function renderClaimsSidebar(rootEl, claimsPayload, apiBase, evidence = new Map()) {
  if (!claimsPayload || !Array.isArray(claimsPayload.claims)) return;

  const sidebar = ensureClaimsSidebar(rootEl);
  sidebar.hidden = false;
  bindClaimTabs(sidebar);
  const allClaims = sidebar.querySelector("#lp-all-claims-panel");
  const claims = claimsInText(claimsPayload.claims);
  const count = claims.length;
  const notes = inTextNotes(claimsPayload.claims);
  if (notes) allClaims.querySelector("#live-paper-trace-status").after(notes);
  sidebar.querySelector("#lp-all-claims-tab").textContent = t("All claims ({n})", { n: count });
  if (!count) {
    const message = document.createElement("p");
    message.className = "lp-no-claims";
    message.textContent = claimsPayload.claims.length
      ? t("No claim is registered in this version of the text.")
      : t("No claims yet. Register a claim to link a number to its data and code.");
    const how = document.createElement("p");
    how.className = "lp-no-claims-how";
    how.textContent = t("The author can do this in SciTeX Writer: select the whole number, right-click it, " +
      "choose “Link to source” and the file it comes from. Then choose “Manuscript” beside “Compile”, and compile.");
    allClaims.append(message, how);
  }

  const reVerifyEnabled = !!claimsPayload.re_verify_enabled;
  const pinnedCommit = claimsPayload.pinned_commit || null;

  // "Re-verify all" — same visibility gate as per-claim button.
  if (reVerifyEnabled) {
    allClaims.append(renderReverifyAllButton(apiBase, pinnedCommit));
  }

  const container = document.createElement("div");
  container.className = "lp-claims-list";
  allClaims.querySelector("#lp-claim-type-results").append(container);
  return {
    feedContainer: container,
    bindClaimFilters: (setFilter) => bindClaimFilters(
      allClaims, claims, setFilter, claimsPayload.legend, claimsPayload.citations),
    renderFeedEntry: (claim) => renderClaimRow(claim, apiBase, reVerifyEnabled, pinnedCommit, evidence.get(claim.claim_id), claimsPayload.legend),
  };
}

function normalize(text) {
  return String(text ?? "").normalize("NFKC").toLowerCase().trim();
}

/**
 * Each claim-type tab reads "<Kind> (verified/total)", including empty kinds.
 */
function labelClaimTabs(tabList, claims, legend, citations) {
  const stats = kindStats(claims, legend);
  const cited = citationStats(citations);
  for (const tab of tabList.querySelectorAll(":scope > [role='tab']")) {
    const kind = tab.dataset.claimType;
    // Citations are their own kind: never in "All" (claims only), own count.
    const counts = kind === "citation" ? cited
      : kind === "all" ? stats.all
      : stats.kinds[kind] ?? { verified: 0, total: 0 };
    const name = tab.dataset.claimLabel ?? tab.textContent.trim();
    tab.dataset.claimLabel = name;
    const count = document.createElement("span");
    count.className = "lp-claim-type-count";
    count.textContent = `(${counts.verified}/${counts.total})`;
    // The tab's name stays the kind; the count is read from its description.
    count.setAttribute("aria-hidden", "true");
    tab.replaceChildren(name, " ", count);
    tab.title = t("{name}: {verified} of {total} verified", { name, ...counts });
  }
}

function bindClaimFilters(panel, claims, setFilter, legend, citations) {
  const citationItems = Array.isArray(citations?.items) ? citations.items : [];
  const controls = panel.querySelector(".lp-claim-filters");
  const search = controls.querySelector("input");
  const tabList = controls.querySelector(".lp-claim-type-tabs");
  const results = panel.querySelector("#lp-claim-type-results");
  const status = results.querySelector(".lp-claim-filter-status");
  const feed = results.querySelector(".lp-claims-list");
  const citationList = renderCitationList(citationItems);
  results.append(citationList);
  const index = claims.map((claim) => ({
    id: claim.claim_id,
    type: claimKind(claim),
    text: normalize([claim.claim_id, claim.claim_value, claimText(claim), claim.source_file, claim.file_path].join(" ")),
  }));
  const relabel = () => {
    labelClaimTabs(tabList, claims, legend, citations);
    const byId = new Map(claims.map((claim) => [claim.claim_id, claim]));
    for (const row of feed?.querySelectorAll(".lp-claim[data-claim-id]") ?? []) {
      markChangedRow(row, byId.get(row.dataset.claimId), legend);
    }
  };
  relabel();
  // The live check may move claims out of "verified" (viewer.js).
  panel.addEventListener("live-paper:claims-changed", relabel);
  let type = "all";
  bindTabs(tabList, (tab) => {
    type = tab.dataset.claimType;
    results.setAttribute("aria-labelledby", tab.id);
    update();
  });

  function update() {
    const terms = normalize(search.value).split(/\s+/).filter(Boolean);
    const showCitations = type === "citation";
    citationList.hidden = !showCitations;
    if (feed) feed.hidden = showCitations;
    if (showCitations) {
      let shown = 0;
      for (const row of citationList.children) {
        row.hidden = !terms.every((term) => row.dataset.search.includes(term));
        if (!row.hidden) shown += 1;
      }
      status.textContent = terms.length
        ? (shown ? t("{shown} of {total} citations", { shown, total: citationItems.length }) : t("No citations match these filters."))
        : citations?.summary ?? (citationItems.length ? "" : t("No citations."));
      return;
    }
    if (type === "all" && !terms.length) {
      setFilter(null);
      status.textContent = "";
      return;
    }
    const matched = new Set(index.filter((entry) =>
      (type === "all" || type === entry.type) && terms.every((term) => entry.text.includes(term))
    ).map((entry) => entry.id));
    setFilter((entry) => matched.has(entry.id));
    status.textContent = matched.size
      ? t("{shown} of {total} claims", { shown: matched.size, total: claims.length })
      : t("No claims match these filters.");
  }

  search.addEventListener("input", update);
  controls.hidden = false;
  update();
}

/**
 * The Citations tab's list: one row per citation claim (key, reference,
 * state). A row opens the citation's source view (`live-paper:citation`).
 */
export function renderCitationList(items) {
  const list = document.createElement("div");
  list.className = "lp-claims-list lp-citations-list";
  list.hidden = true;
  for (const item of items) {
    const row = document.createElement("div");
    row.className = "lp-claim lp-claim-selectable lp-citation-row";
    row.dataset.citationKey = item.cite_key;
    row.dataset.status = item.status;
    row.dataset.search = normalize([item.cite_key, item.reference, item.doi].join(" "));
    row.tabIndex = 0;
    row.setAttribute("role", "button");
    const open = () => row.dispatchEvent(new CustomEvent("live-paper:citation", {
      bubbles: true, detail: { key: item.cite_key },
    }));
    row.addEventListener("click", open);
    row.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      open();
    });
    const text = document.createElement("span");
    text.className = "lp-claim-value";
    const key = document.createElement("strong");
    key.textContent = item.cite_key;
    text.append(key);
    if (item.reference) text.append(" ", item.reference);
    const badge = document.createElement("span");
    badge.className = "lp-claim-status";
    badge.dataset.status = item.status;
    badge.textContent = item.status;
    if (item.reason) badge.title = item.reason;
    row.append(text, badge);
    list.append(row);
  }
  return list;
}

function bindClaimTabs(sidebar) {
  bindTabs(sidebar.querySelector(".lp-claims-tabs"), (selected, refresh) => {
    const commentsWasHidden = sidebar.querySelector("#lp-comments-panel").hidden;
    for (const tab of sidebar.querySelectorAll(".lp-claims-tabs > [role='tab']")) {
      sidebar.querySelector("#" + tab.getAttribute("aria-controls")).hidden = tab !== selected;
    }
    sidebar.scrollTop = 0;
    if (commentsWasHidden && selected.id === "lp-comments-tab") {
      sidebar.dispatchEvent(new CustomEvent("live-paper:comments-tab", { bubbles: true }));
    }
    if (refresh && selected.id === "lp-selection-tab") {
      sidebar.dispatchEvent(new CustomEvent("live-paper:selection-tab", { bubbles: true }));
    }
  });
}

export function bindTabs(tabList, onSelect) {
  const tabs = [...tabList.querySelectorAll(":scope > [role='tab']:not([hidden])")];
  function select(tab, refresh) {
    for (const button of tabs) {
      const active = button === tab;
      button.setAttribute("aria-selected", String(active));
      button.tabIndex = active ? 0 : -1;
    }
    onSelect(tab, refresh);
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", (event) => select(tab, event.isTrusted));
    tab.addEventListener("keydown", (event) => {
      const direction = { ArrowLeft: -1, ArrowRight: 1 };
      if (!(event.key in direction) && !["Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1
        : (index + direction[event.key] + tabs.length) % tabs.length;
      select(tabs[next], true);
      tabs[next].focus();
    });
  });
}

/** A registry status ("verified", "registered", ...) in the reader's language. */
function statusLabel(status) {
  const label = t(`status:${status}`);
  return label.startsWith("status:") ? status : label;
}

/** The group a row's stored badge speaks for: the provider's verdict on the claim, else its status. */
const BADGE_GROUPS = {
  "verification-verified": "verified", supported: "verified",
  "verification-contradicted": "failed", not_supported: "failed",
  "verification-unverifiable": "suspect", not_checkable: "suspect", no_evidence_graph: "suspect",
};

/** Whether the row's stored badge says what the counters say of its claim. */
function badgeHolds(badge, claim, group) {
  const status = badge?.dataset.status;
  if (!claim.live || !status) return true;
  // "Registered" tells less than the check that was just made.
  if (status === "registered" && claim.live.status === "verified") return false;
  return (BADGE_GROUPS[status] ?? group) === group;
}

/** A row shows one badge: the stored one where it still holds, else the live one (css/live-status.css). */
function markChangedRow(row, claim, legend) {
  const group = changedGroup(claim, legend?.display_groups);
  if (group) row.dataset.liveGroup = group;
  else delete row.dataset.liveGroup;
  if (claim?.live) {
    const holds = !group && badgeHolds(row.querySelector(":scope > .lp-claim-status"), claim,
      claimGroup(claim, legend?.display_groups));
    row.dataset.badge = holds ? "stored" : "live";
  }
  row.querySelector(":scope > .lp-claim-rests")?.remove();
  if (!group || !claim.rests_on_broken) return;
  const note = document.createElement("span");
  note.className = "lp-claim-rests";
  note.textContent = t("Rests on a changed number", {}, row);
  row.append(note);
}

export function renderClaimRow(claim, apiBase, reVerifyEnabled, pinnedCommit, entry, legend) {
  const li = document.createElement("div");
  li.className = "lp-claim";
  li.dataset.claimId = claim.claim_id;
  li.dataset.status = claim.status || "registered";
  li.classList.add("lp-claim-selectable");
  li.addEventListener("click", function (event) {
    // Buttons (Re-verify) keep their own handlers — row click opens detail.
    if (event.target.closest("button")) return;
    li.dispatchEvent(new CustomEvent("live-paper:claim", {
      bubbles: true, detail: { id: claim.claim_id, navigate: true },
    }));
  });

  const valueSpan = document.createElement("span");
  valueSpan.className = "lp-claim-value";
  valueSpan.textContent =
    claimText(claim) || claim.file_path || "(no value)";
  li.appendChild(valueSpan);

  const statusBadge = document.createElement("span");
  statusBadge.className = "lp-claim-status";
  const verified = verificationChip(entry, li);
  if (verified) {
    // The provider's honest verdict (verified at level N / link not provable /
    // does not match) wins over the contract state when it gives one.
    li.dataset.evidenceState = entry.state;
    li.dataset.verification = entry.verification.verdict;
    statusBadge.dataset.status = verified.status;
    statusBadge.textContent = verified.text;
    statusBadge.title = verified.title;
  } else if (entry) {
    li.dataset.evidenceState = entry.state;
    statusBadge.dataset.status = entry.state;
    // The list is narrow: a short state name, the full label on hover.
    // "✓ Supported" -> "✓ 根拠あり" in a Japanese reader (claim-order.js stays DOM-free).
    statusBadge.textContent = shortStateLabel(entry)
      .replace(/(Not supported|Not checkable|No graph|Supported)$/, (name) => t(name));
    const full = (entry.symbol ? entry.symbol + " " : "") + (entry.label || entry.state);
    statusBadge.title = entry.reason ? `${full}: ${String(entry.reason).slice(0, 240)}` : full;
  } else {
    statusBadge.dataset.status = claim.status || "registered";
    statusBadge.textContent = statusLabel(claim.status || "registered");
  }
  li.appendChild(statusBadge);

  // Re-verify button — only visible when PaperState.re_verify_enabled
  // (accepted/published + pinned_commit set). Hosts on draft/preprint
  // bundles see the claim row WITHOUT a button.
  if (reVerifyEnabled) {
    const btn = document.createElement("button");
    btn.className = "lp-claim-reverify";
    btn.type = "button";
    btn.textContent = t("Re-verify");
    btn.dataset.claimId = claim.claim_id;
    btn.addEventListener("click", function () {
      void reverifyClaim(li, claim.claim_id, pinnedCommit, apiBase);
    });
    li.appendChild(btn);
  }
  markChangedRow(li, claim, legend);

  return li;
}

export async function reverifyClaim(rowEl, claimId, pinnedCommit, apiBase) {
  const statusBadge = rowEl.querySelector(".lp-claim-status");
  const btn = rowEl.querySelector(".lp-claim-reverify");
  if (btn) {
    btn.disabled = true;
    btn.textContent = t("Verifying…");
  }
  if (statusBadge) {
    statusBadge.dataset.status = "verifying";
    statusBadge.textContent = t("verifying");
  }

  try {
    const body = { claim_id: claimId };
    if (pinnedCommit) body.pinned_commit = pinnedCommit;

    const res = await fetch(withBundleContext(apiBase + "claim/verify"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const payload = await res.json();
    if (res.ok) rowEl.dispatchEvent(new CustomEvent("live-paper:evidence-updated", { bubbles: true }));

    let nextStatus;
    let statusNote = "";
    if (res.status === 200 && payload.ok === true) {
      nextStatus = payload.status || "verified";
    } else if (res.status === 200 && payload.fallback === true) {
      nextStatus = payload.status || "stale";
      statusNote = payload.reason || "";
      console.info("[live-paper] re-verify fallback:", payload.reason);
    } else {
      nextStatus = "error";
      statusNote = payload.reason || payload.error || ("HTTP " + res.status);
      console.error("[live-paper] re-verify failed", res.status, payload);
    }

    rowEl.dataset.status = nextStatus;
    if (statusBadge) {
      statusBadge.dataset.status = nextStatus;
      statusBadge.textContent = nextStatus;
      // Beta-5: the reason was console-only — hover now tells the user why.
      if (statusNote) statusBadge.title = String(statusNote).slice(0, 240);
      else statusBadge.removeAttribute("title");
    }
  } catch (err) {
    console.error("[live-paper] re-verify network error", err);
    if (statusBadge) {
      statusBadge.dataset.status = "error";
      statusBadge.textContent = t("error");
      statusBadge.title = String((err && err.message) || err).slice(0, 240);
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = t("Re-verify");
    }
  }
}
