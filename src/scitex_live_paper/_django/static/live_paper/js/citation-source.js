// The source view of a citation claim, for the claim pane (claim-details.js,
// which re-exports citationSourceElement). Vanilla ES module.

import { displayHash } from "./hash-display.js";
import { t } from "./i18n.js";
import { localStamp } from "./local-time.js";

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

/** A web link (http/https only) opening in a new tab, or null. */
function externalLink(href, text, className) {
  try {
    const url = new URL(href);
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;
    const link = el("a", className, text);
    link.href = url.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  } catch {
    return null;
  }
}

const MATCH_TEXT = { true: "match", false: "differs" };
const FIELD_NAMES = { title: "Title", authors: "First author", year: "Year" };

/**
 * The source view of a citation claim (claims API `citations.items[]`): the
 * formatted reference, the DOI link, the state and its reason, and the
 * registry's comparison of the entry with the resolved record, field by field.
 * `meanings` (state -> plain line) comes from the registry's legend.
 */
export function citationSourceElement(item, meanings = {}, { compact = false } = {}) {
  const box = el("div", "lp-citation-source");
  const badge = el("p", "lp-citation-status");
  badge.dataset.status = item.status;
  badge.append(el("strong", "", t(item.status)));
  const meaning = meanings[item.status];
  if (meaning) badge.append(" — " + meaning);
  box.append(badge);
  if (item.reference) box.append(el("p", "lp-citation-reference", item.reference));
  if (item.doi) {
    const doi = el("p", "lp-citation-doi", "DOI ");
    doi.append(externalLink(item.link || "https://doi.org/" + item.doi, item.doi, "lp-citation-doi-link")
      ?? document.createTextNode(item.doi));
    box.append(doi);
  }
  if (item.reason) box.append(el("p", "lp-citation-reason", item.reason));
  if (compact) return box;
  if (item.fields?.length) {
    const table = el("table", "lp-citation-fields");
    table.setAttribute("aria-label", t("Entry compared with the resolved record"));
    const head = el("tr");
    for (const name of ["Field", "In the bibliography", "In the resolved record", ""]) head.append(el("th", "", name && t(name)));
    table.append(el("thead"));
    table.tHead.append(head);
    const body = el("tbody");
    for (const field of item.fields) {
      const row = el("tr");
      row.dataset.match = String(field.match);
      row.append(
        el("th", "", t(FIELD_NAMES[field.field] ?? field.field)),
        el("td", "", field.entry ?? "—"),
        el("td", "", field.source ?? "—"),
      );
      const verdict = el("td", "lp-citation-match", t(MATCH_TEXT[field.match] ?? "not compared"));
      if (field.note) verdict.title = field.note;
      row.append(verdict);
      body.append(row);
    }
    table.append(body);
    box.append(table);
  }
  const facts = [];
  if (item.resolver) facts.push(t("Looked up in {name}", { name: item.resolver }));
  if (item.checked_at) facts.push(t("checked {when}", { when: localStamp(item.checked_at) }));
  if (facts.length) box.append(el("p", "lp-citation-facts", facts.join(", ")));
  const entry = [];
  if (item.bib_file) entry.push(t("Entry in {file}", { file: item.bib_file }));
  if (item.file_path) entry.push(t("cited in {file}", { file: item.file_path + (item.line_number ? ":" + item.line_number : "") }));
  if (entry.length) box.append(el("p", "lp-citation-facts", entry.join(" · ")));
  if (item.bib_entry_sha256) {
    const hash = el("p", "lp-citation-facts", "SHA-256 ");
    hash.append(displayHash(item.bib_entry_sha256));
    box.append(hash);
  }
  return box;
}
