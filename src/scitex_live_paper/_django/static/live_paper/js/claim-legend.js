/**
 * One palette for every claim mark: the bundle's own legend.
 *
 * claims.json carries the writer's `display_palette` (group -> hex) and
 * `legend.statuses` (group, colour, label): the colours its compiled PDF uses
 * (served as the claims API's `legend`, handlers/_claim_legend.py).
 * They become `--lp-group-*` on the reader root (claim-marks.css maps every
 * claim and citation status onto those groups) and the wording of the
 * toolbar key, so the PDF marks, the claim pane and the writer's PDF agree.
 */

import { t } from "./i18n.js";
const GROUPS = ["verified", "suspect", "failed", "exception"];
const HEX = /^#?([0-9a-f]{6})$/i;
const ICON = /^data:image\/svg\+xml;base64,[A-Za-z0-9+/]+={0,2}$/;

/** `legend` is the claims API's `legend` object (`{}` when the bundle has none). */
export function applyClaimLegend(rootEl, legend) {
  const palette = legend?.display_palette ?? {};
  const statuses = Array.isArray(legend?.statuses) ? legend.statuses : [];
  for (const group of GROUPS) {
    const entry = statuses.find((item) => item?.status === group);
    const hex = HEX.exec(String(palette[group] ?? entry?.color ?? ""))?.[1];
    if (hex) rootEl.style.setProperty(`--lp-group-${group}`, "#" + hex);
    const label = typeof entry?.label === "string" ? entry.label.trim() : "";
    const row = rootEl.querySelector(`.lp-claim-legend li[data-group="${group}"] > span:last-child`);
    if (row && label) row.textContent = label.charAt(0).toUpperCase() + label.slice(1);
  }
  applyAttribution(rootEl.querySelector(".lp-claim-legend ul"), legend?.attribution);
}

/**
 * The registry's credit line ("... provided by <tool> vX.Y.Z") at the foot of
 * the Key, in small text, linked to its project page. Shown only when the
 * bundle carries one; the text and the address are the bundle's, as given.
 */
function applyAttribution(listEl, attribution) {
  if (!listEl) return;
  listEl.querySelector(".lp-claim-legend-attribution")?.remove();
  const text = typeof attribution?.text === "string" ? attribution.text.trim() : "";
  if (!text) return;
  const item = document.createElement("li");
  item.className = "lp-claim-legend-attribution";
  const url = typeof attribution.url === "string" && /^https:\/\//.test(attribution.url) ? attribution.url : "";
  const label = document.createElement(url ? "a" : "span");
  // The tool's own mark, drawn in the line's colour (a CSS mask), so it reads
  // in both themes. Only an inline base64 SVG is used; nothing is fetched.
  const icon = typeof attribution.icon === "string" && ICON.test(attribution.icon) ? attribution.icon : "";
  if (icon) {
    const mark = document.createElement("span");
    mark.className = "lp-claim-legend-attribution-icon";
    mark.setAttribute("aria-hidden", "true");
    mark.style.setProperty("--lp-attribution-icon", `url("${icon}")`);
    label.append(mark);
  }
  const credit = /^Provenance marks provided by (.+)$/.exec(text);
  label.append(credit ? t("Provenance marks provided by {tool}", { tool: credit[1] }) : text);
  if (url) {
    label.href = url;
    label.target = "_blank";
    label.rel = "noopener noreferrer";
  }
  item.append(label);
  // The project page's short address, readable where a link cannot be followed.
  const address = typeof attribution.address === "string" ? attribution.address.trim() : "";
  if (address) {
    const small = document.createElement("span");
    small.className = "lp-claim-legend-attribution-address";
    small.textContent = address;
    item.append(" ", small);
  }
  listEl.append(item);
}
