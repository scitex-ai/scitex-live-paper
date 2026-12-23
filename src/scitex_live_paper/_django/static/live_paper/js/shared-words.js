// The words that shared parts write in English, in the reader's language.
//
// The page list and the discussion come from Rich PDF (pdf-provider.js, a copy
// that stays byte-identical to its release) and take no wording. They write
// into the page as they work ("Page 3", "Comment posted."), so their own
// labels are followed and put into the reader's words (i18n.js). Only the
// elements named here: a bookmark is the paper's heading and a comment is a
// person's text, and neither is ever touched. Vanilla ES module.
import { readerLanguage, t } from "./i18n.js";

const LABELS = [
  ".rpdf-nav-titlebar > *", ".rpdf-nav-controls > button", ".rpdf-nav-content > div", ".rpdf-nav-pages button",
  ".rpdf-discussion > h3", ".rpdf-discussion > p", ".rpdf-discussion form > label", ".rpdf-discussion form > button",
  ".rpdf-discussion form > p",
].join(", ");
const PAGE = /^Page (\d+)$/;
const ATTRIBUTES = ["title", "aria-label"];

function word(text) {
  const page = PAGE.exec(text.trim());
  return page ? t("Page {n}", { n: page[1] }) : t(text);
}

function translate(scope) {
  for (const node of [scope, ...scope.querySelectorAll(LABELS + ", .rpdf-discussion")]) {
    for (const name of ATTRIBUTES) {
      const text = node.getAttribute(name);
      if (text && word(text) !== text) node.setAttribute(name, word(text));
    }
    if (!node.matches(LABELS)) continue;
    // Its own text only: a page button also holds its picture, a label its field.
    for (const child of node.childNodes) {
      if (child.nodeType !== Node.TEXT_NODE) continue;
      if (word(child.data) !== child.data) child.data = word(child.data);
    }
  }
}

/** Keep the shared parts inside *scope* in the reader's language. */
export function followWords(scope) {
  if (!scope || scope.dataset.lpWords || readerLanguage(scope) !== "ja") return;
  scope.dataset.lpWords = "ja";
  translate(scope);
  // A word already in Japanese is its own translation, so this settles at once.
  new MutationObserver(() => translate(scope)).observe(scope, {
    childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ATTRIBUTES,
  });
}
