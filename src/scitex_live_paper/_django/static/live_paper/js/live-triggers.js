// When the reader re-checks its sources (live-status.js). The host chooses
// (BundleContext.live_check_triggers, sent in bundle-info as canonical names):
//   "open"            check once when the paper opens
//   "visible"         when the tab becomes visible again
//   "focus"           when the window gets focus
//   "button"          a 再確認 (Re-check) button in the claims pane
//   "interval:<sec>"  every <sec> seconds while the tab is visible
// Default (no list from the host): open, visible, focus, button -- no fixed
// interval. The server only re-hashes files whose size or mtime changed, so
// these checks are cheap. Vanilla ES module.

import { t as tr } from "./i18n.js";
import { localClock } from "./local-time.js";

export const DEFAULT_TRIGGERS = ["open", "visible", "focus", "button"];

const LABELS = {
  en: { recheck: "Re-check", checking: "Checking…", checked: (time) => `Checked ${time}` },
  ja: { recheck: "再確認", checking: "確認中…", checked: (time) => `最終確認 ${time}` },
};

/** The levels 1-4 as something to choose; their results have names of their own (verification.js). */
const CHOICES = ["Comparing the records", "Comparing with the source", "Running it again",
  "Running it again in a clean environment"];

function labels(node) {
  const lang = node?.closest?.("[lang]")?.getAttribute("lang") ||
    document.documentElement.lang || navigator.language || "en";
  return LABELS[lang.toLowerCase().startsWith("ja") ? "ja" : "en"];
}

/** `{open, visible, focus, button, intervalMs}` from the host's list (or the default). */
export function parseTriggers(list) {
  const names = Array.isArray(list) ? list : DEFAULT_TRIGGERS;
  const parsed = { open: false, visible: false, focus: false, button: false, intervalMs: 0 };
  for (const raw of names) {
    const name = String(raw).trim().toLowerCase();
    if (name === "manual") parsed.button = true;
    else if (name in parsed && name !== "intervalMs") parsed[name] = true;
    else if (name.startsWith("interval")) {
      const seconds = Number(name.split(":")[1] || 30);
      if (Number.isFinite(seconds) && seconds >= 5) parsed.intervalMs = seconds * 1000;
    }
  }
  return parsed;
}

/**
 * How deep a 再確認 goes: levels 1-4, those the host allows (*allowed*) to
 * choose, the others shown as coming soon and disabled. Default: the deepest
 * allowed of 1 and 2.
 */
function levelSelect(rootEl, allowed) {
  const select = document.createElement("select");
  select.className = "lp-live-recheck-level";
  for (let level = 1; level <= 4; level += 1) {
    const option = document.createElement("option");
    option.value = String(level);
    const open = allowed.includes(level);
    option.disabled = !open;
    option.textContent = tr(CHOICES[level - 1], {}, rootEl) + (open ? "" : " " + tr("(coming soon)", {}, rootEl));
    select.append(option);
  }
  select.value = String(Math.max(...allowed.filter((n) => n <= 2), 1));
  // Its name stands beside it, so a level is not read as the paper's result.
  const label = document.createElement("label");
  label.className = "lp-live-recheck-kind";
  const name = document.createElement("span");
  name.textContent = tr("Check by", {}, rootEl);
  label.append(name, select);
  return { label, select };
}

/** The pane's 再確認 row: a level, a button and when the sources were last checked. */
function recheckRow(rootEl, check, allowed) {
  let row = rootEl.querySelector("#live-paper-live-recheck");
  if (row) return row;
  const t = labels(rootEl);
  row = document.createElement("div");
  row.id = "live-paper-live-recheck";
  row.className = "lp-live-recheck";
  const { label, select } = levelSelect(rootEl, allowed);
  const button = document.createElement("button");
  button.type = "button";
  button.className = "stx-button lp-live-recheck-button";
  button.textContent = t.recheck;
  const when = document.createElement("span");
  when.className = "lp-live-recheck-when";
  button.addEventListener("click", async () => {
    button.disabled = true;
    button.textContent = labels(rootEl).checking;
    try {
      await check({ force: true, level: Number(select.value) });
    } finally {
      button.disabled = false;
      button.textContent = labels(rootEl).recheck;
    }
  });
  row.append(label, button, when);
  const panel = rootEl.querySelector("#lp-all-claims-panel");
  if (panel) panel.insertBefore(row, panel.firstChild);
  else rootEl.append(row);
  return row;
}

/** Show when the sources were last checked, beside the 再確認 button. */
export function markChecked(rootEl, checkedAt) {
  const when = rootEl.querySelector("#live-paper-live-recheck .lp-live-recheck-when");
  if (!when || !checkedAt) return;
  when.textContent = labels(rootEl).checked(localClock(checkedAt, rootEl));
}

/**
 * Wire *check* (an async function) to the chosen triggers. Returns a stop
 * function that removes every listener and timer.
 */
export function bindTriggers(rootEl, check, triggers) {
  const stops = [];
  const whenVisible = () => {
    if (!document.hidden) void check();
  };
  if (triggers.visible) {
    document.addEventListener("visibilitychange", whenVisible);
    stops.push(() => document.removeEventListener("visibilitychange", whenVisible));
  }
  if (triggers.focus) {
    window.addEventListener("focus", whenVisible);
    stops.push(() => window.removeEventListener("focus", whenVisible));
  }
  if (triggers.intervalMs) {
    const timer = setInterval(whenVisible, triggers.intervalMs);
    stops.push(() => clearInterval(timer));
  }
  if (triggers.button) {
    const row = recheckRow(rootEl, check, triggers.levels ?? [1, 2]);
    stops.push(() => row.remove());
  }
  return () => stops.forEach((stop) => stop());
}
