// Claim order, navigation and deep links for the reader. Vanilla ES module,
// no imports and no DOM, so the rules are testable on their own.
//
// The evidence provider's review packet (`review.json`) decides each claim's
// state. Two orders matter:
//   - reading order: where a claim sits in the manuscript (PDF page, then
//     top to bottom, then left to right; claims without a PDF anchor follow
//     in registry order);
//   - inspection order: the packet's needs-inspection list (not supported,
//     not checkable, no evidence graph).

/** Evidence states, needing inspection first (the packet's order). */
export const STATE_ORDER = ["not_supported", "not_checkable", "no_evidence_graph", "declared_exception", "supported"];

/** `claim_id -> packet entry` for every claim the provider assessed. */
export function evidenceIndex(packet) {
  const index = new Map();
  for (const entry of [...(packet?.needs_inspection ?? []), ...(packet?.declared ?? []), ...(packet?.supported ?? [])]) {
    if (entry && typeof entry.claim_id === "string") index.set(entry.claim_id, entry);
  }
  return index;
}

/** Claim ids needing inspection, in the packet's order. */
export function inspectionOrder(packet) {
  return (packet?.needs_inspection ?? []).map((entry) => entry.claim_id);
}

function validAnchor(anchor) {
  return Number.isInteger(anchor?.page) && Array.isArray(anchor.bbox) && anchor.bbox.length === 4 &&
    anchor.bbox.every(Number.isFinite);
}

/** `{anchor, part}`: where the claim is first printed, the main text (part 0)
 * before the supplement (part 1; its `supplementary_anchor`), else null. */
function placeOf(claim) {
  const main = claim?.anchor ?? claim?.extras?.anchor;
  if (validAnchor(main)) return { anchor: main, part: 0 };
  const supplement = claim?.supplementary_anchor ?? claim?.extras?.supplementary_anchor;
  return validAnchor(supplement) ? { anchor: supplement, part: 1 } : null;
}

/**
 * Claim ids in reading order: the main text, then the supplement. PDF boxes
 * are `[x0, y0, x1, y1]` in bottom-left PDF units, so a higher top edge (y1)
 * reads first.
 */
export function readingOrder(claims) {
  const placed = claims.map((claim, position) => {
    const place = placeOf(claim);
    return { claim, position, anchor: place?.anchor, part: place?.part };
  });
  placed.sort((a, b) => {
    if (!a.anchor || !b.anchor) return (a.anchor ? 0 : 1) - (b.anchor ? 0 : 1) || a.position - b.position;
    return a.part - b.part || a.anchor.page - b.anchor.page || b.anchor.bbox[3] - a.anchor.bbox[3] ||
      a.anchor.bbox[0] - b.anchor.bbox[0] || a.position - b.position;
  });
  return placed.map((item) => item.claim.claim_id);
}

/**
 * The claims list order: needing inspection first (by state, then reading
 * order), then declared by hand, then supported, then claims the provider did not assess.
 */
export function listOrder(claims, index) {
  const reading = new Map(readingOrder(claims).map((id, at) => [id, at]));
  const rank = (claim) => {
    const state = index.get(claim.claim_id)?.state;
    const at = STATE_ORDER.indexOf(state);
    return at < 0 ? STATE_ORDER.length : at;
  };
  return [...claims].sort((a, b) => rank(a) - rank(b) || reading.get(a.claim_id) - reading.get(b.claim_id));
}

/** The id *delta* steps from *id* in *order*, or null past either end. */
export function step(order, id, delta) {
  if (!order.length) return null;
  const at = order.indexOf(id);
  if (at < 0) return delta > 0 ? order[0] : order[order.length - 1];
  const next = at + delta;
  return next >= 0 && next < order.length ? order[next] : null;
}

/** The next claim needing inspection after *id* (wrapping), or null if none other. */
export function nextInspection(order, id) {
  if (!order.length) return null;
  const next = order[(order.indexOf(id) + 1) % order.length];
  return next === id ? null : next;
}

/** The text as it is, with {name} filled in: this file loads alone, so the reader's `t` (i18n.js) is passed in. */
const english = (text, vars = {}) => text.replace(/\{(\w+)\}/g, (match, name) => (name in vars ? String(vars[name]) : match));

/** "Claim 7 of 74 in reading order · 2 of 5 needing inspection". */
export function positionText(readingIds, inspectionIds, id, t = english) {
  const reading = readingIds.indexOf(id);
  const inspection = inspectionIds.indexOf(id);
  const where = reading < 0 ? t("Not in the claim list")
    : t("Claim {n} of {total} in reading order", { n: reading + 1, total: readingIds.length });
  const need = inspection >= 0
    ? t("{n} of {total} needing inspection", { n: inspection + 1, total: inspectionIds.length })
    : t("{n} need inspection", { n: inspectionIds.length });
  return `${where} · ${need}`;
}

/** The URL fragment of a claim deep link. */
export function claimHash(id) {
  return "#claim-" + encodeURIComponent(id);
}

/** The claim a `#claim-<id>` fragment names, if it is one of *ids*. */
export function claimIdFromHash(hash, ids) {
  if (typeof hash !== "string" || !hash.startsWith("#claim-")) return null;
  let id = hash.slice(7);
  try {
    id = decodeURIComponent(id);
  } catch { /* A malformed escape is taken literally. */ }
  return ids.includes(id) ? id : null;
}

/** Short state names for the claims list, where the full label does not fit. */
const SHORT_STATE = {
  supported: "Supported",
  not_supported: "Not supported",
  not_checkable: "Not checkable",
  no_evidence_graph: "No graph",
  declared_exception: "Declared by hand",
};

/** "✓ Supported" for a packet entry (its full label stays in the pane). */
export function shortStateLabel(entry) {
  const name = SHORT_STATE[entry?.state] ?? entry?.label ?? entry?.state ?? "";
  return entry?.symbol ? `${entry.symbol} ${name}` : name;
}

/** Count pairs a manuscript states as `a/b` (as `_renderer/_values.py`). */
const FRACTION_KEYS = [["n", "N"], ["k", "n"], ["numerator", "denominator"], ["count", "total"]];

function scalarText(value) {
  if (value === null || value === undefined) return "null";
  if (typeof value === "number" || typeof value === "string" || typeof value === "boolean") return String(value);
  return displayValue(value) ?? "";
}

/**
 * A claim value as the manuscript states it, never as JSON: the reader-side
 * twin of `display_value` in `_renderer/_values.py`. `{"value": 5000}` reads
 * `5000`; a multi-value claim reads as its stated text when that text holds
 * every value, else `51/51` for a count pair, else `key = value` pairs.
 * Returns null when there is no value.
 */
export function displayValue(value, statedText) {
  if (value && typeof value === "object" && !Array.isArray(value)) {
    const keys = Object.keys(value);
    if (keys.length === 1 && keys[0] === "value") return displayValue(value.value, statedText);
    if (!keys.length) return null;
    const parts = keys.map((key) => scalarText(value[key]));
    if (typeof statedText === "string" && parts.every((part) => part && statedText.includes(part))) {
      return statedText.trim();
    }
    for (const [top, bottom] of FRACTION_KEYS) {
      if (keys.length === 2 && keys.includes(top) && keys.includes(bottom)) {
        return `${scalarText(value[top])}/${scalarText(value[bottom])}`;
      }
    }
    return keys.map((key) => `${key} = ${scalarText(value[key])}`).join(", ");
  }
  if (Array.isArray(value)) return value.map(scalarText).join(", ");
  if (value === null || value === undefined) return null;
  return scalarText(value);
}

/**
 * Where in its source file a value stands, in plain words; null for no place:
 * `{value: {pointer: "/n_rows"}}` reads "/n_rows", `{row: 2, column: "gdp"}`
 * "row 2, column gdp" (as `place_text` in evidence/_packet.py says it).
 */
export function placeText(locator) {
  if (locator === null || locator === undefined) return null;
  if (typeof locator !== "object") return String(locator);
  const places = Object.entries(locator);
  if (!places.length) return null;
  if (places.some(([, place]) => place && typeof place === "object")) {
    if (places.length === 1 && ["value", "."].includes(places[0][0])) return placeText(places[0][1]);
    return places.map(([name, place]) => `${name}: ${placeText(place)}`).join("; ");
  }
  if (places.length === 1 && ["pointer", "value"].includes(places[0][0])) return String(places[0][1]);
  return places.map(([name, place]) => `${name} ${place}`).join(", ");
}

/** The caption's first sentence (its title), or the whole caption. */
function captionTitle(caption) {
  const found = /^(.+?[.!?])(\s|$)/.exec(caption);
  return found ? found[1] : caption;
}

/**
 * A figure as the reader names it: "Figure N" when `api/claims` numbered it
 * (`figure.number`, as LaTeX numbers it), else its label ("fig:<name>").
 */
export function figureName(figure) {
  if (!figure) return null;
  return Number.isInteger(figure.number) ? `Figure ${figure.number}` : (figure.label || null);
}

/**
 * A claim as the reader names it. A figure claim (`api/claims` adds
 * `figure: {label, caption?, number?}`) reads as its name and caption title,
 * e.g. "Figure 1 — MNIST classification.", never as the raw
 * `\ref{fig:01_overview}` it states; any other claim reads as its `label`
 * (what a writer claim is plus its value) when the bundle supplies one, else
 * as its value.
 */
export function claimText(claim) {
  const figure = claim?.figure;
  if (figure?.label) {
    const name = figureName(figure);
    return figure.caption ? `${name} — ${captionTitle(figure.caption)}` : name;
  }
  return withoutTags(claim?.label) || claim?.claim_value || null;
}

/**
 * Text without the leading `[...]` tags a registration may carry
 * (`[batch_a] [dev, tool 1.2] Sufficiency: 51/51` reads
 * `Sufficiency: 51/51`); null for no text.
 */
export function withoutTags(text) {
  if (typeof text !== "string") return null;
  return text.replace(/^\s*(?:\[[^\]\n]*\]\s*)+/, "").trim() || null;
}
