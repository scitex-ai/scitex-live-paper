// Friendly empty state — shown when the viewer has no paper to show.
//
// The mount wrapper renders the viewer shell with `data-empty-reason`
// (HTTP 200) when the resolver could not find a bundle, instead of a
// bare-text 404 the reader cannot act on. A host that knows the next
// step adds `data-empty-title` and one primary action
// (`data-empty-action-label` + `data-empty-action-url`, a same-origin
// path). Without host guidance the panel says only what is missing.
//
// Vanilla ES module — no build step.

import { t } from "./i18n.js";

const DEFAULT_TITLE = "No paper yet";
const DEFAULT_HELP = "Open a paper from your project to read it here.";

export function isMissingPaper(reason) {
  return /no paper selected|bundle not found|bundle path|not pinned/i.test(
    String(reason || "")
  );
}

// Same-origin path only: "/x", never "//host" or "/\host".
export function isSameOriginPath(url) {
  const text = String(url || "");
  return text.startsWith("/") && !text.startsWith("//") && !text.startsWith("/\\");
}

export function emptyGuidance(rootEl) {
  const data = (rootEl && rootEl.dataset) || {};
  const url = data.emptyActionUrl || "";
  const label = data.emptyActionLabel || "";
  return {
    title: data.emptyTitle || "",
    actionLabel: label && isSameOriginPath(url) ? label : "",
    actionUrl: label && isSameOriginPath(url) ? url : "",
  };
}

export function renderEmptyState(rootEl, reason) {
  const host =
    rootEl.querySelector(".live-paper-status") || rootEl;
  const guidance = emptyGuidance(rootEl);
  const panel = document.createElement("section");
  panel.className = "lp-empty-state";
  const title = document.createElement("h2");
  title.textContent = guidance.title || t(DEFAULT_TITLE);
  panel.appendChild(title);
  const detail = document.createElement("p");
  detail.className = "lp-empty-reason";
  detail.textContent = guidance.title
    ? String(reason || "")
    : t(DEFAULT_HELP);
  if (detail.textContent) panel.appendChild(detail);
  if (guidance.actionUrl) {
    const action = document.createElement("a");
    action.className = "stx-button stx-button--primary lp-empty-action";
    action.href = guidance.actionUrl;
    action.textContent = guidance.actionLabel;
    panel.appendChild(action);
  }
  host.appendChild(panel);
  return panel;
}
