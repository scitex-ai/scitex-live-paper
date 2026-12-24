import { withBundleContext } from "./_utils.js";
import { applyLiveStatus, liveState } from "./claim-summary.js";
import { bindTriggers, markChecked, parseTriggers } from "./live-triggers.js";
import { localClock } from "./local-time.js";

// Live verification (api/live-status). On the host's triggers (live-triggers.js:
// by default on open, when the tab becomes visible or focused, and from the
// 再確認 button), the server re-hashes each claim's cited source -- only files
// whose size or mtime changed. The reader re-draws only when the answer's `digest`
// changes: a banner over the paper when the evidence chain is broken or a
// source has a newer version, and a state chip on each claim row. A "Rebuild"
// button (when the host gives `rebuild_url`) asks the host for a NEW paper
// version from the newer sources; this version is never overwritten.
// Vanilla ES module.

const MESSAGES = {
  en: {
    verified: "Verified",
    unchanged: "Source unchanged",
    source_changed: "Source changed",
    source_missing: "Source missing",
    value_mismatch: "Value differs",
    unchecked: "Not checkable",
    unavailable: "Not re-checked here",
    no_file: "No file to re-check",
    broken: (n) => `The evidence chain is broken (${n} claim${n === 1 ? "" : "s"}):`,
    // "Verified" here is the number the counters below show, less what was not looked at again.
    intact: (n, total, time) => (n.compared === total ? `All ${total} claims checked against their sources (${time}).`
      : [n.unchanged && n.compared && `${n.compared + n.unchanged} claims verified: ${n.compared} checked against the source, ${n.unchanged} by the unchanged source file only`,
        n.unchanged && !n.compared && `${n.unchanged} claim${n.unchanged === 1 ? "" : "s"} verified by the unchanged source file only`,
        n.compared && !n.unchanged && `${n.compared} claim${n.compared === 1 ? "" : "s"} checked against the source`,
        n.only_unchanged && `${n.only_unchanged}: the source is unchanged, the number itself was not compared`,
        n.failed && `${n.failed} did not match when the paper was made`,
        n.unconfirmed && `${n.unconfirmed} not confirmed when the paper was made`,
        n.exception && `${n.exception} declared by the author as outside the check`,
        n.unchecked && `${n.unchecked} not checkable`,
        n.unavailable && `${n.unavailable} not re-checked here, because the source files are not included in this copy`,
        n.unrecorded && `${n.unrecorded} not re-checked, because the paper keeps no record of the source's content`,
        n.no_file && `${n.no_file} cite no file of their own (they rest on other claims)`].filter(Boolean).join("; ") + ` (${time}).`),
    update: (n) => `New numbers are available: ${n} source${n === 1 ? "" : "s"} changed in the project.`,
    hash: (from, to) => `content ${from} → ${to}`,
    removed: "removed from the project",
    value: (stated, source) => `stated ${stated}, source ${source}`,
    rebuild: "Rebuild",
    rebuilding: "Requesting…",
    requested: "Rebuild requested. It is made as a new version; this one stays as it is.",
    failed: "The rebuild could not be requested.",
    unanswered: (time) => (time
      ? `The re-check gave no answer. These are the states of ${time}.`
      : "The live check gave no answer. These are the states of the time of writing."),
  },
  ja: {
    verified: "確認済み",
    unchanged: "元資料は同じ",
    source_changed: "元資料が変わった",
    source_missing: "元資料がない",
    value_mismatch: "数値が一致しない",
    unchecked: "確認できない",
    unavailable: "ここでは再確認なし",
    no_file: "再確認の対象外",
    broken: (n) => `根拠のつながりが切れています（${n}件）：`,
    intact: (n, total, time) => (n.compared === total ? `${total}件すべてを元資料で確認済み（${time}）`
      : [n.unchanged && n.compared && `${n.compared + n.unchanged}件を確認済み（${n.compared}件は元資料と照合、${n.unchanged}件は元資料が変わっていないことだけ）`,
        n.unchanged && !n.compared && `${n.unchanged}件を確認済み（元資料が変わっていないことだけ）`,
        n.compared && !n.unchanged && `${n.compared}件を元資料で確認済み`,
        n.only_unchanged && `${n.only_unchanged}件は元資料が変わっていないことだけを確認（数値は照合していません）`,
        n.failed && `${n.failed}件は、論文を作ったときの確認で一致していません`,
        n.unconfirmed && `${n.unconfirmed}件は、論文を作ったときに確かめられていません`,
        n.exception && `${n.exception}件は、著者の申告により確認の対象外です`,
        n.unchecked && `${n.unchecked}件は確認できません`,
        n.unavailable && `${n.unavailable}件は、元資料がこの配布版に含まれないため、ここでは再確認していません`,
        n.unrecorded && `${n.unrecorded}件は、元資料の中身の記録が論文にないため、再確認していません`,
        n.no_file && `${n.no_file}件は、ほかの数値などを根拠とし、直接のファイルがないため対象外です`].filter(Boolean).join("、") + `（${time}）`),
    update: (n) => `新しい数値があります（元資料 ${n}件が更新されました）`,
    hash: (from, to) => `内容 ${from} → ${to}`,
    removed: "プロジェクトから削除されました",
    value: (stated, source) => `記事 ${stated}、元資料 ${source}`,
    rebuild: "作り直す",
    rebuilding: "依頼中…",
    requested: "作り直しを依頼しました。新しい版として作られ、この版はそのまま残ります。",
    failed: "作り直しを依頼できませんでした。",
    unanswered: (time) => (time
      ? `再確認できませんでした。${time} 時点の状態です。`
      : "再確認できませんでした。記事を作った時点の状態です。"),
  },
};

const BROKEN = ["source_changed", "source_missing", "value_mismatch"];

function words(node) {
  const lang = node?.closest?.("[lang]")?.getAttribute("lang") ||
    document.documentElement.lang || navigator.language || "en";
  return MESSAGES[lang.toLowerCase().startsWith("ja") ? "ja" : "en"];
}

/** The source is out of reach here: nothing was looked at again, so nothing is in doubt either. */
const isUnavailable = (claim) => claim.status === "unchecked" && claim.checked === "unavailable";
/** Supported through other claims: it cites no file that could be read again. */
const hasNoFile = (claim) => claim.status === "unchecked" && claim.checked === "no_file";

/** "Verified" only where the number was compared; an unchanged file alone says less. */
function stateWords(claim, t) {
  if (isUnavailable(claim)) return t.unavailable;
  if (hasNoFile(claim)) return t.no_file;
  if (claim.status === "unchecked" && claim.unrecorded) return t.unavailable;
  if (claim.status === "verified" && claim.checked === "source") return t.unchanged;
  return t[claim.status] ?? claim.status;
}

/** The claims in this version of the text, and those they rest on: a change in any other
 * registered claim's source is no news about this paper. */
const concerningThePaper = (status) => status.claims.filter((claim) => claim.concerns_paper !== false);

const short = (hash) => (typeof hash === "string" ? hash.slice(0, 8) : "?");

/** The banner element, placed above the paper so it shows with the pane closed. */
function bannerHost(rootEl) {
  let banner = rootEl.querySelector("#live-paper-live-status");
  if (!banner) {
    banner = document.createElement("div");
    banner.id = "live-paper-live-status";
    banner.className = "lp-live-status";
    banner.setAttribute("role", "status");
    banner.setAttribute("aria-live", "polite");
    const pane = rootEl.querySelector(".lp-manuscript-pane") || rootEl;
    pane.insertBefore(banner, pane.firstChild);
  }
  return banner;
}

/** The "all checked" line, at the top of the All claims panel. */
function intactLine(rootEl) {
  let line = rootEl.querySelector("#live-paper-live-checked");
  if (!line) {
    line = document.createElement("p");
    line.id = "live-paper-live-checked";
    line.className = "lp-live-status lp-live-checked";
    line.setAttribute("role", "status");
    const panel = rootEl.querySelector("#lp-all-claims-panel");
    if (panel) panel.insertBefore(line, panel.firstChild);
    else bannerHost(rootEl).after(line);
  }
  return line;
}

/**
 * A check that got no answer leaves the shown states as they are: say of when they
 * are (*since*: the last check that answered; null: none did, so the paper's own).
 */
function sayUnanswered(rootEl, since) {
  let line = rootEl.querySelector("#live-paper-live-unanswered");
  if (!line) {
    line = document.createElement("p");
    line.id = "live-paper-live-unanswered";
    line.className = "lp-live-status lp-live-unanswered";
    line.setAttribute("role", "status");
    const panel = rootEl.querySelector("#lp-all-claims-panel");
    if (panel) panel.insertBefore(line, panel.firstChild);
    else bannerHost(rootEl).after(line);
  }
  line.textContent = words(rootEl).unanswered(since && localClock(since, rootEl));
}

function claimButton(claim, text) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "lp-live-status-claim";
  button.dataset.claimId = claim.claim_id;
  button.textContent = text;
  button.addEventListener("click", () => button.dispatchEvent(new CustomEvent(
    "live-paper:claim", { bubbles: true, detail: { id: claim.claim_id, navigate: true } })));
  return button;
}

function brokenSection(status, t) {
  const section = document.createElement("div");
  section.className = "lp-live-status-broken";
  const lead = document.createElement("strong");
  const claims = concerningThePaper(status).filter((c) => BROKEN.includes(c.status));
  lead.textContent = t.broken(claims.length);
  section.append(lead);
  const list = document.createElement("ul");
  for (const claim of claims) {
    const item = document.createElement("li");
    item.dataset.status = claim.status;
    let text = `${claim.claim_id}: ${t[claim.status]}`;
    if (claim.status === "value_mismatch" && claim.source_value != null) {
      text += ` (${t.value(claim.stated_value, claim.source_value)})`;
    } else if (claim.status === "source_changed") {
      text += ` (${t.hash(short(claim.cited_hash), short(claim.current_hash))})`;
    }
    item.append(claimButton(claim, text));
    list.append(item);
  }
  section.append(list);
  return section;
}

function updateSection(status, t, rebuildUrl) {
  const changed = concerningThePaper(status).filter((c) => c.update);
  const sources = new Map();
  for (const claim of changed) {
    const entry = sources.get(claim.update.source) ?? { update: claim.update, claims: [] };
    entry.claims.push(claim.claim_id);
    sources.set(claim.update.source, entry);
  }
  const section = document.createElement("div");
  section.className = "lp-live-status-update";
  const lead = document.createElement("strong");
  lead.textContent = t.update([...sources.values()].filter((s) => s.update.state === "changed").length);
  section.append(lead);
  const list = document.createElement("ul");
  for (const [source, { update, claims }] of sources) {
    const item = document.createElement("li");
    item.dataset.state = update.state;
    const detail = update.state === "missing" ? t.removed
      : update.current_value != null ? t.value(update.cited_value, update.current_value)
      : t.hash(short(update.cited_hash), short(update.current_hash));
    item.textContent = `${source}: ${detail} — ${claims.join(", ")}`;
    list.append(item);
  }
  section.append(list);
  if (rebuildUrl && changed.some((c) => c.update.state === "changed")) {
    section.append(rebuildButton(rebuildUrl, changed, t));
  }
  return section;
}

/** Requests already sent from this page, by their content (kept across re-draws). */
const requested = new Set();

function rebuildButton(url, changed, t) {
  const wrap = document.createElement("div");
  wrap.className = "lp-live-status-rebuild";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "stx-button";
  button.textContent = t.rebuild;
  const note = document.createElement("span");
  const key = JSON.stringify(changed.map((c) => [c.claim_id, c.update.current_hash]));
  if (requested.has(key)) {
    button.disabled = true;
    note.textContent = t.requested;
  }
  button.addEventListener("click", async () => {
    button.disabled = true;
    button.textContent = t.rebuilding;
    const csrf = document.querySelector('meta[name="live-paper-csrf-token"]')?.content;
    try {
      const response = await fetch(url, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", ...(csrf ? { "X-CSRFToken": csrf } : {}) },
        body: JSON.stringify({
          claim_ids: changed.map((c) => c.claim_id),
          sources: [...new Set(changed.map((c) => c.update.source))],
        }),
      });
      note.textContent = response.ok ? t.requested : t.failed;
      if (response.ok) requested.add(key);
      else button.disabled = false;
    } catch {
      note.textContent = t.failed;
      button.disabled = false;
    }
    button.textContent = t.rebuild;
  });
  wrap.append(button, note);
  return wrap;
}

/**
 * Draw *status* into the banner and onto the claim rows. *claims* are the paper's own (the live
 * answer is kept on them, applyLiveStatus) and *displayGroups* their legend's: the headline
 * counts them as the counters below it do.
 */
export function renderLiveStatus(rootEl, status, claims = [], displayGroups = {}) {
  applyLiveStatus(claims, status);
  const stated = new Map(claims.map((claim) => [claim.claim_id, claim]));
  const t = words(rootEl);
  const banner = bannerHost(rootEl);
  const broken = status.chain === "broken";
  const updates = concerningThePaper(status).some((c) => c.update);
  banner.dataset.state = broken ? "broken" : updates ? "update" : "intact";
  const parts = [];
  if (broken) parts.push(brokenSection(status, t));
  if (updates) parts.push(updateSection(status, t, status.rebuild_url));
  banner.replaceChildren(...parts);
  banner.hidden = parts.length === 0;
  // All well: one quiet line in the claims pane, never over the paper.
  const line = intactLine(rootEl);
  const counted = status.claims.filter((c) => c.in_text !== false);
  const counts = {};
  for (const live of counted) {
    const claim = stated.get(live.claim_id) ?? { status: "verified", live };
    const state = liveState(claim, displayGroups);
    counts[state] = (counts[state] ?? 0) + 1;
    live.unrecorded = state === "unrecorded";
  }
  const { compared = 0, unavailable = 0, no_file = 0, unrecorded = 0 } = counts;
  line.dataset.state = banner.dataset.state;
  line.dataset.checked = unavailable + no_file + unrecorded === counted.length ? "unavailable"
    : compared + no_file === counted.length ? "value" : "partly";
  line.hidden = broken || updates || !counted.length;
  if (!line.hidden) {
    line.textContent = t.intact(counts, counted.length, localClock(status.checked_at, rootEl));
  }

  rootEl._livePaperLiveStatus = status;
  markRows(rootEl, rootEl);
  watchRows(rootEl);
}

/** Put each claim's live state on its rows under *scope*. */
function markRows(rootEl, scope) {
  const status = rootEl._livePaperLiveStatus;
  if (!status) return;
  const t = words(rootEl);
  const byId = new Map(status.claims.map((c) => [c.claim_id, c]));
  const rows = scope.matches?.(".lp-claim[data-claim-id]") ? [scope]
    : scope.querySelectorAll(".lp-claim[data-claim-id]");
  for (const row of rows) {
    const claim = byId.get(row.dataset.claimId);
    if (!claim) continue;
    row.dataset.liveStatus = claim.status;
    let chip = row.querySelector(".lp-claim-live");
    if (!chip) {
      chip = document.createElement("span");
      chip.className = "lp-claim-live";
      row.append(chip);
    }
    chip.dataset.status = claim.status;
    chip.dataset.checked = claim.checked ?? "";
    chip.textContent = stateWords(claim, t);
    // The check gives its reason in English only; the chip says the state.
    chip.title = t === MESSAGES.en ? claim.reason ?? "" : "";
  }
}

/** The claim list re-draws its rows (filters, order): mark new rows too. */
function watchRows(rootEl) {
  if (rootEl._livePaperRowObserver) return;
  const observer = new MutationObserver((records) => {
    for (const record of records) {
      for (const node of record.addedNodes) {
        if (node.nodeType === 1 && !node.classList.contains("lp-claim-live")) markRows(rootEl, node);
      }
    }
  });
  observer.observe(rootEl.querySelector("#live-paper-claims") || rootEl,
    { childList: true, subtree: true });
  rootEl._livePaperRowObserver = observer;
}

/** *url* with `level=N` in its query (the host's own parameters kept). */
export function withLevel(url, level) {
  const target = new URL(url, location.href);
  target.searchParams.set("level", String(level));
  return target.origin === location.origin ? target.pathname + target.search : target.href;
}

/** Ask the provider to re-read the values now (it rewrites its live report). */
async function refreshLiveReport(url) {
  try {
    const response = await fetch(url, {
      credentials: "same-origin", cache: "no-store", headers: { Accept: "application/json" },
    });
    if (!response.ok) console.warn("[live-paper] live report refresh failed", response.status);
  } catch (error) {
    console.warn("[live-paper] live report refresh failed", error);
  }
}

/**
 * Check on the host's triggers (live-triggers.js; default open, visible,
 * focus and the 再確認 button). Resolves the first check's status when "open"
 * is a trigger (null otherwise, or when the server has no live-status
 * endpoint); `rootEl._livePaperStopLiveStatus()` stops every trigger.
 * With `nothingToCheck` (no number in the text) the reader is shown no check:
 * no button, no time, no word of a check that gave no answer.
 */
export function bindLiveStatus(rootEl, apiBase, { triggers, levels, nothingToCheck = false, claims = [], displayGroups = {} } = {}) {
  const chosen = parseTriggers(triggers);
  if (nothingToCheck) chosen.button = false;
  // The levels the host allows (bundle-info live_check_levels; default 1, 2);
  // a check asks for the chosen one (the 再確認 row's selector), else the
  // deepest allowed of 1 and 2.
  chosen.levels = Array.isArray(levels) && levels.length ? levels : [1, 2];
  let level = Math.max(...chosen.levels.filter((n) => n <= 2), 1);
  let digest = null;
  let answeredAt = null;
  let stopped = false;
  let inFlight = null;
  let liveUrl = null;

  async function fetchStatus() {
    try {
      const response = await fetch(withBundleContext(`${apiBase}live-status?level=${level}`),
        { headers: { Accept: "application/json" }, cache: "no-store" });
      if (response.status === 404) {
        stop(); // an older server without live verification
        return null;
      }
      return response.ok ? await response.json() : null;
    } catch (error) {
      console.warn("[live-paper] live status check got no answer", error);
      return null;
    }
  }

  async function check(options = {}) {
    if (stopped) return null;
    if (Number.isInteger(options.level) && chosen.levels.includes(options.level)) level = options.level;
    if (inFlight) return inFlight;
    inFlight = (async () => {
      try {
        // The provider re-reads the values from the current sources first
        // (its live report, at the asked level), so this check sees them;
        // then the paper's own.
        if (liveUrl) await refreshLiveReport(withLevel(liveUrl, level));
        let status = await fetchStatus();
        if (status && status.live_url && status.live_url !== liveUrl) {
          liveUrl = status.live_url; // learnt on the first check: read again
          await refreshLiveReport(withLevel(liveUrl, level));
          status = await fetchStatus();
        }
        if (!status) {
          if (!stopped && !nothingToCheck) sayUnanswered(rootEl, answeredAt);
          return null;
        }
        answeredAt = status.checked_at;
        rootEl.querySelector("#live-paper-live-unanswered")?.remove();
        markChecked(rootEl, status.checked_at);
        if (status.digest !== digest) {
          const first = digest === null;
          digest = status.digest;
          renderLiveStatus(rootEl, status, claims, displayGroups);
          rootEl.dispatchEvent(new CustomEvent("live-paper:live-status", { detail: status }));
          if (!first) rootEl.dispatchEvent(new CustomEvent("live-paper:evidence-updated"));
        }
        return status;
      } catch (error) {
        console.warn("[live-paper] live status check failed", error);
        return null;
      } finally {
        inFlight = null;
      }
    })();
    return inFlight;
  }

  const unbind = bindTriggers(rootEl, check, chosen);
  function stop() {
    stopped = true;
    unbind();
  }
  rootEl._livePaperStopLiveStatus = stop;
  rootEl._livePaperCheckLiveStatus = check;
  return chosen.open ? check() : Promise.resolve(null);
}
