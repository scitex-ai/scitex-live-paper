import { withBundleContext } from "./_utils.js";
import { requestError } from "./request-errors.js";
import { provenanceUrl } from "./host-links.js";
import { t } from "./i18n.js";

// Port-events bus — DOM side of the contract §3 envelope.
// Vanilla ES module.
//
// Flow: any `[data-lp-port]` element (claim row, PDF overlay region,
// DAG node) emits `live-paper:evidence-request` on click; this module
// fetches `apiBase + "port/<port>/<target>"` and renders the returned
// fragment (title/html/provenance) in a popup. The core positions the
// popup and draws the chrome; the FRAGMENT comes from the port.
//
// Until adapters are injected the backend 404s and the popup says so
// loudly — never an empty popup.

export function bindPortEvents(rootEl, apiBase) {
  rootEl.addEventListener("click", (event) => {
    const hit = event.target.closest("[data-lp-port]");
    if (!hit || !rootEl.contains(hit)) return;
    const port = hit.getAttribute("data-lp-port");
    const target = hit.getAttribute("data-lp-target");
    if (!port || !target) return;
    rootEl.dispatchEvent(
      new CustomEvent("live-paper:evidence-request", {
        bubbles: true,
        detail: { port, target },
      })
    );
  });

  rootEl.addEventListener("live-paper:evidence-request", (event) => {
    const { port, target } = event.detail || {};
    if (!port || !target) return;
    fetchPortFragment(apiBase, port, target)
      .then((body) => {
        rootEl.dispatchEvent(
          new CustomEvent("live-paper:evidence-response", {
            bubbles: true,
            detail: { port, target, fragment: body },
          })
        );
        renderEvidencePopup(rootEl, body);
      })
      .catch((err) => {
        renderEvidencePopup(rootEl, {
          title: port + ":" + target,
          html: "<p class=\"lp-evidence-error\">" + escapeHtml(err?.message || t("Evidence unavailable.")) + "</p>",
          provenance: [],
          _error: String(err),
        });
      });
  });
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

/** Fetch the fragment a port renders for *target* (rejects on an error response). */
export async function fetchPortFragment(apiBase, port, target, { signal } = {}) {
  const url = apiBase + "port/" + encodeURIComponent(port) + "/" + encodeURIComponent(target);
  const response = await fetch(withBundleContext(url), { headers: { Accept: "application/json" }, signal });
  if (!response.ok) throw await requestError(response, document.getElementById("live-paper-root"));
  return response.json();
}

export function renderEvidencePopup(rootEl, fragment) {
  closeEvidencePopup(rootEl);
  const popup = document.createElement("div");
  popup.className = "lp-evidence-popup";
  popup.setAttribute("role", "dialog");

  const title = document.createElement("div");
  title.className = "lp-evidence-title";
  title.textContent = fragment.title || t("Evidence");
  popup.appendChild(title);

  appendFragment(popup, fragment);
  if (fragment.recipe_path && rootEl.dataset.openWithUrl && rootEl.dataset.viewProject) {
    addRecipeLinks(rootEl, popup, fragment.recipe_path);
  }

  const close = document.createElement("button");
  close.className = "lp-evidence-close";
  close.type = "button";
  close.textContent = t("Close");
  close.addEventListener("click", () => closeEvidencePopup(rootEl));
  popup.appendChild(close);

  rootEl.appendChild(popup);
  return popup;
}

/**
 * Append a port fragment's body (`html`) and its provenance list to
 * *container*. Linked entries open the host's file page (or an adapter's web
 * source) in a new tab; the rest are recorded facts shown as text. Used by
 * the popup and by the Selected claim pane's figure.
 */
export function appendFragment(container, fragment) {
  const body = document.createElement("div");
  body.className = "lp-evidence-body";
  body.innerHTML = fragment.html || "";
  container.appendChild(body);

  const provenance = Array.isArray(fragment.provenance) ? fragment.provenance : [];
  if (provenance.length > 0) {
    const list = document.createElement("ul");
    list.className = "lp-evidence-provenance";
    for (const link of provenance) {
      const item = document.createElement("li");
      const url = provenanceUrl(link.href);
      const entry = document.createElement(url ? "a" : "span");
      if (url) {
        entry.href = url;
        entry.target = "_blank";
        entry.rel = "noopener";
      }
      entry.textContent = link.label || link.href || "(provenance)";
      item.appendChild(entry);
      list.appendChild(item);
    }
    container.appendChild(list);
  } else {
    const note = document.createElement("p");
    note.className = "lp-evidence-no-provenance";
    note.textContent = fragment._error || t("No provenance links.");
    container.appendChild(note);
  }
  return body;
}

async function addRecipeLinks(rootEl, popup, path) {
  const url = new URL(rootEl.dataset.openWithUrl, window.location.origin);
  if (url.origin !== window.location.origin) return;
  url.searchParams.set("project", rootEl.dataset.viewProject);
  url.searchParams.set("path", path);

  const actions = document.createElement("ul");
  actions.className = "lp-evidence-provenance";
  actions.setAttribute("aria-label", t("Source recipe"));
  actions.hidden = true;
  popup.appendChild(actions);
  try {
    const response = await fetch(url, { headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error("Recipe lookup failed");
    const { data: entries } = await response.json();
    for (const entry of entries) {
      const destination = new URL(entry.url, window.location.origin);
      if (destination.origin !== window.location.origin) continue;
      const item = document.createElement("li");
      const link = document.createElement("a");
      link.href = destination.href;
      link.textContent = t("Open recipe in {app}", { app: entry.label });
      item.appendChild(link);
      actions.appendChild(item);
    }
  } catch {
    // Keep the published figure and its provenance available when Hub is unavailable.
  }
  if (!actions.childElementCount) {
    const item = document.createElement("li");
    item.textContent = t("Source recipe unavailable.");
    actions.appendChild(item);
  }
  actions.hidden = false;
}

export function closeEvidencePopup(rootEl) {
  const open = rootEl.querySelector(":scope > .lp-evidence-popup");
  if (open) open.remove();
}
