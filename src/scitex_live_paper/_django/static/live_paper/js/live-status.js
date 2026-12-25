import { withBundleContext } from "./_utils.js";
import { bindTriggers, markChecked, parseTriggers } from "./live-triggers.js";
import { localClock } from "./local-time.js";
import { authorHint, presentGroup } from "./present.js";

// Live verification (api/live-status). On the host's triggers (live-triggers.js:
// by default on open, when the tab becomes visible or focused, and from the
// 再確認 button), the server reads the files behind every number again -- only
// those whose size or times changed -- and says each number's ONE present state
// (evidence/_present.py, kept by present.js). This file shows the answer: a
// banner over the paper that names the files changed since the record and the
// numbers behind them, and a line in the claims pane that says how many numbers
// are in which state. Large files are read in the background: while the answer
// is `pending` the reader says "Checking…" and asks again. A "Rebuild" button
// (when the host gives `rebuild_url`) asks the host for a NEW paper version from
// the newer sources; this version is never overwritten. Vanilla ES module.

const MESSAGES = {
  en: {
    value_mismatch: "Value differs",
    changed: (files) => `Changed since the record: ${files}`,
    affected: (n, total) => `${n} of ${total} claims rest on ${n === 1 ? "it" : "this"} and need to be calculated again:`,
    mismatches: (n) => `${n} number${n === 1 ? "" : "s"} no longer agree${n === 1 ? "s" : ""} with the source:`,
    all: (n, time) => `All ${n} claims: the files they rest on are unchanged since the record (${time}).`,
    parts: {
      changed: (n) => `${n} changed since the record`,
      verified: (n) => `${n} unchanged since the record`,
      checking: (n) => `${n} being checked…`,
      recorded: (n, day) => `${n} as of the record${day ? ` of ${day}` : ""}, because files behind them cannot be read here`,
      unchecked: (n, why) => `${n} not checked${why ? ` (${why})` : ""}`,
      failed: (n) => `${n} did not match when the paper was made`,
      suspect: (n) => `${n} not confirmed when the paper was made`,
      exception: (n) => `${n} declared by the author as outside the check`,
    },
    notPublished: (n) => `of all these, ${n} ${n === 1 ? "rests" : "rest"} on files that are not published`,
    held: (n) => `for ${n} as of the record, the result file was read again now and holds the value`,
    why: { missing: "a file is missing", too_large: "a file is too large", unreadable: "a file cannot be read",
      outside: "a file lies outside the project", external: "a file lies outside the project", no_hash: "the record holds no hash of a file",
      not_included: "a file is not included in this copy", no_report: "the paper holds no record of the files",
      no_path: "the record names no file", outdated: "the record of the files belongs to another version" },
    line: (parts, time) => parts.join("; ") + ` (${time}).`,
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
    value_mismatch: "数値が一致しない",
    changed: (files) => `記録のあとに変わったファイル：${files}`,
    affected: (n, total) => `${total}件のうち ${n}件がこれを根拠にしています。もう一度計算が必要です：`,
    mismatches: (n) => `元資料の値と合わなくなった数値（${n}件）：`,
    all: (n, time) => `${n}件すべて、根拠のファイルは記録のあと変わっていません（${time}）`,
    parts: {
      changed: (n) => `${n}件は、記録のあとに根拠のファイルが変わっています`,
      verified: (n) => `${n}件は、記録のあと変わっていません`,
      checking: (n) => `${n}件を確認中…`,
      recorded: (n, day) => `${n}件は、${day ? `${day} の` : ""}記録のとおりです（根拠のファイルをここでは読めないため、いまは確認していません）`,
      unchecked: (n, why) => `${n}件は、確認できていません${why ? `（${why}）` : ""}`,
      failed: (n) => `${n}件は、論文を作ったときの確認で一致していません`,
      suspect: (n) => `${n}件は、論文を作ったときに確かめられていません`,
      exception: (n) => `${n}件は、著者の申告により確認の対象外です`,
    },
    notPublished: (n) => `このうち${n}件は、公開していないファイルに基づいています`,
    held: (n) => `記録のとおりとしたうち${n}件は、結果のファイルをいま読み直し、値と一致しました`,
    why: { missing: "ファイルが見つかりません", too_large: "ファイルが大きすぎます", unreadable: "ファイルを読めません",
      outside: "ファイルがプロジェクトの外にあります", external: "ファイルがプロジェクトの外にあります", no_hash: "ファイルの中身の記録がありません",
      not_included: "ファイルがこの公開版に含まれません", no_report: "根拠のファイルの記録が論文にありません",
      no_path: "どのファイルから来たかの記録がありません", outdated: "根拠のファイルの記録が、別の版のものです" },
    line: (parts, time) => parts.join("、") + `（${time}）`,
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

/** The order in which the line in the claims pane names the states. */
const ORDER = ["changed", "failed", "checking", "verified", "unchecked", "recorded", "suspect", "exception"];

function words(node) {
  const lang = node?.closest?.("[lang]")?.getAttribute("lang") ||
    document.documentElement.lang || navigator.language || "en";
  return MESSAGES[lang.toLowerCase().startsWith("ja") ? "ja" : "en"];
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

const fileName = (path) => String(path ?? "?").split("/").pop();

/** The files that differ from the record, by name, and the claims behind them. */
function changedSection(status, t) {
  const concerned = concerningThePaper(status);
  const changed = concerned.filter((claim) => claim.present?.state === "changed");
  const differ = concerned.filter((claim) => claim.present?.state !== "changed" && claim.status === "value_mismatch");
  const section = document.createElement("div");
  section.className = "lp-live-status-broken";
  const list = (claims, say) => {
    const box = document.createElement("ul");
    for (const claim of claims) {
      const item = document.createElement("li");
      item.dataset.status = claim.present?.state ?? claim.status;
      item.append(claimButton(claim, say(claim)));
      box.append(item);
    }
    return box;
  };
  const lead = (text) => Object.assign(document.createElement("strong"), { textContent: text });
  if (changed.length) {
    const filesOf = (claim) => [...new Set(claim.present.files.filter((file) => file.state === "changed")
      .map((file) => fileName(file.path)))];
    const names = [...new Set(changed.flatMap(filesOf))];
    const shown = names.slice(0, 5).join(t === MESSAGES.ja ? "、" : ", ") + (names.length > 5 ? " …" : "");
    const affected = document.createElement("p");
    affected.textContent = t.affected(changed.length, concerned.length);
    section.append(lead(t.changed(shown)), affected, list(changed, (claim) => {
      const values = claim.status === "value_mismatch" && claim.source_value != null
        ? ` (${t.value(claim.stated_value, claim.source_value)})` : "";
      return `${claim.claim_id}: ${filesOf(claim).join(", ")}${values}`;
    }));
  }
  if (differ.length) {
    section.append(lead(t.mismatches(differ.length)), list(differ, (claim) => `${claim.claim_id}: ${t.value_mismatch}` +
      (claim.source_value != null ? ` (${t.value(claim.stated_value, claim.source_value)})` : "")));
  }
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

/** The line at the top of All claims: how many claims are in which state now. */
function sayStates(rootEl, status, t) {
  const line = intactLine(rootEl);
  const counted = status.claims.filter((claim) => claim.in_text !== false);
  const groups = new Map();
  for (const claim of counted) {
    const group = presentGroup(claim);
    groups.set(group, [...(groups.get(group) ?? []), claim]);
  }
  const count = (group) => groups.get(group)?.length ?? 0;
  const neutral = count("recorded") + count("unchecked");
  line.dataset.checked = count("checking") ? "checking" : count("verified") === counted.length ? "value"
    : neutral === counted.length ? "unavailable" : "partly";
  line.hidden = !counted.length;
  const time = localClock(status.checked_at, rootEl);
  if (line.dataset.checked === "value") {
    line.textContent = t.all(counted.length, time);
    return;
  }
  const detail = {
    recorded: groups.get("recorded")?.map((claim) => claim.present.as_of).filter(Boolean).sort().at(-1),
    unchecked: [...new Set((groups.get("unchecked") ?? []).map((claim) => t.why[claim.present.reason]).filter(Boolean))]
      .slice(0, 2).join(t === MESSAGES.ja ? "、" : ", "),
  };
  const said = ORDER.filter(count).map((group) => t.parts[group](count(group), detail[group]));
  const held = (groups.get("recorded") ?? []).filter((claim) => claim.present.held_in).length;
  if (held) said.push(t.held(held));
  // Whatever their state: a reader must see when much of the paper is listed.
  const kept = counted.filter((claim) => claim.present?.not_published).length;
  if (kept) said.push(t.notPublished(kept));
  line.textContent = t.line(said, time);
  // Adding files is no advice for what the author keeps back on purpose.
  const open = [...(groups.get("recorded") ?? []), ...(groups.get("unchecked") ?? [])]
    .filter((claim) => !claim.present?.not_published);
  if (!open.length) return;
  const hint = document.createElement("small");
  hint.textContent = authorHint(rootEl);
  line.append(" ", hint);
}

/** Draw *status* into the banner and the line in the claims pane. */
export function renderLiveStatus(rootEl, status) {
  const t = words(rootEl);
  const banner = bannerHost(rootEl);
  const broken = status.chain === "broken";
  const updates = concerningThePaper(status).some((c) => c.update);
  banner.dataset.state = broken ? "broken" : updates ? "update" : "intact";
  const parts = [];
  if (broken) parts.push(changedSection(status, t));
  if (updates) parts.push(updateSection(status, t, status.rebuild_url));
  banner.replaceChildren(...parts);
  banner.hidden = parts.length === 0;
  // All well, or nothing known: a quiet line in the claims pane, never over the paper.
  sayStates(rootEl, status, t);
  intactLine(rootEl).dataset.state = banner.dataset.state;
  rootEl._livePaperLiveStatus = status;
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
export function bindLiveStatus(rootEl, apiBase, { triggers, levels, nothingToCheck = false } = {}) {
  const chosen = parseTriggers(triggers);
  if (nothingToCheck) chosen.button = false;
  // The levels the host allows (bundle-info live_check_levels; default 1, 2);
  // a check asks for the chosen one (the 再確認 row's selector), else the
  // deepest allowed of 1 and 2.
  chosen.levels = Array.isArray(levels) && levels.length ? levels : [1, 2];
  let level = Math.max(...chosen.levels.filter((n) => n <= 2), 1);
  let digest = null;
  let settled = null; // the digest of the last answer with nothing left to read
  let answeredAt = null;
  let stopped = false;
  let inFlight = null;
  let liveUrl = null;

  async function fetchStatus(more = "") {
    try {
      const response = await fetch(withBundleContext(`${apiBase}live-status?level=${level}${more}`),
        { headers: { Accept: "application/json" }, cache: "no-store" });
      if (response.status === 404) {
        stop(); // an older server without live verification
        unanswered();
        return null;
      }
      return response.ok ? await response.json() : null;
    } catch (error) {
      console.warn("[live-paper] live status check got no answer", error);
      return null;
    }
  }

  /** Nothing goes on "checking" when no answer comes: it is as of the record (present.js). */
  function unanswered() {
    rootEl.dispatchEvent(new CustomEvent("live-paper:live-status", { detail: null }));
  }

  function show(status) {
    answeredAt = status.checked_at;
    rootEl.querySelector("#live-paper-live-unanswered")?.remove();
    if (!status.pending) markChecked(rootEl, status.checked_at);
    if (status.digest !== digest) {
      digest = status.digest;
      renderLiveStatus(rootEl, status);
      rootEl.dispatchEvent(new CustomEvent("live-paper:live-status", { detail: status }));
    }
    if (status.pending || status.digest === settled) return;
    if (settled !== null) rootEl.dispatchEvent(new CustomEvent("live-paper:evidence-updated"));
    settled = status.digest;
  }

  /** Large files are still being read: ask again, slower and slower, until all are. */
  async function untilRead(status) {
    for (let wait = 700; status?.pending && !stopped; wait = Math.min(5000, wait * 1.5)) {
      show(status);
      await new Promise((resolve) => setTimeout(resolve, wait));
      if (stopped) return null;
      status = await fetchStatus(status.since ? `&since=${status.since}` : "");
    }
    return status;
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
        // The button trusts no remembered hash: every file is read again.
        let status = await fetchStatus(options.force ? "&full=1" : "");
        if (status && status.live_url && status.live_url !== liveUrl) {
          liveUrl = status.live_url; // learnt on the first check: read again
          await refreshLiveReport(withLevel(liveUrl, level));
          status = await fetchStatus();
        }
        status = await untilRead(status);
        if (!status) {
          unanswered();
          if (!stopped && !nothingToCheck) sayUnanswered(rootEl, answeredAt);
          return null;
        }
        show(status);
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
  if (chosen.open) return check();
  unanswered(); // checked only when asked: until then, as of the record
  return Promise.resolve(null);
}
