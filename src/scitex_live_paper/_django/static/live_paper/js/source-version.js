import { readerLanguage, t } from "./i18n.js";

// The paper's source version in its header (bundle-info `source_version`, from
// the bundle's source-version.json): one sentence in the reader's language,
// e.g. 「この記事は 2026-12-17 版（コミット abc1234、2026-12-17 01:38）の資料から作成」,
// with links to that commit and to the history before it when the repository
// has a web address. Nothing when the bundle has no such file. Vanilla ES module.

function link(href, text) {
  const a = document.createElement("a");
  a.href = href;
  a.textContent = text;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

/** Draw *version* (bundle-info `source_version`) above the paper, or remove the line. */
export function renderSourceVersion(rootEl, version) {
  rootEl.querySelector("#live-paper-source-version")?.remove();
  if (!version) return null;
  const lang = readerLanguage(rootEl);
  const sentence = version.summary?.[lang] ?? version.summary?.en ??
    (version.short ? t("This article was built from the sources at commit {short}", { short: version.short }, rootEl) : "");
  if (!sentence) return null;
  const line = document.createElement("p");
  line.id = "live-paper-source-version";
  line.className = "lp-source-version";
  line.dataset.dirty = version.dirty ? "true" : "false";
  line.append(sentence);
  const links = [];
  if (version.commit_url) links.push(link(version.commit_url, t("Commit", {}, rootEl)));
  if (version.history_url) links.push(link(version.history_url, t("History", {}, rootEl)));
  for (const a of links) line.append(" ", a);
  const status = rootEl.querySelector(".live-paper-status");
  const anchor = status?.querySelector("#live-paper-bundle-header");
  if (anchor) anchor.after(line);
  else (status ?? rootEl).prepend(line);
  return line;
}
