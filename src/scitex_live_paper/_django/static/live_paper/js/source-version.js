import { readerLanguage, t } from "./i18n.js";
import { inLocalTime, localMoment } from "./local-time.js";

// The paper's source version in its header (bundle-info `source_version`, from
// the bundle's source-version.json): one sentence in the reader's language,
// e.g. 「この記事は 2026-12-17 版（コミット abc1234、2026-12-17 01:38）の資料から作成」,
// with links to that commit and to the history before it when the repository
// has a web address. Its times are the reader's own (local-time.js). The
// bundle's sentence may speak of the numbers' sources; for a paper without a
// number the reader writes its own, which says that none is connected. Nothing when the bundle has no such file. Vanilla ES module.

function link(href, text) {
  const a = document.createElement("a");
  a.href = href;
  a.textContent = text;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

/** The line of a paper without a number: what it was built from, and that no number is connected. */
function withoutNumbers(version, node) {
  const none = t("No number is connected to data yet.", {}, node);
  if (!version.short) return none;
  const at = localMoment(version.committed_at);
  const built = at
    ? "This article was built from the {day} version of the project (commit {short}, {time})"
    : "This article was built from commit {short}";
  const later = version.dirty ? " and later changes that are not committed." : ".";
  const sentence = t(built + later, { short: version.short, day: at?.day, time: at?.stamp }, node);
  return sentence + (readerLanguage(node) === "ja" ? "" : " ") + none;
}

/** Draw *version* (bundle-info `source_version`) above the paper, or remove the line.
 * *numbers*: how many registered numbers the text has (null: not known). */
export function renderSourceVersion(rootEl, version, numbers = null) {
  rootEl.querySelector("#live-paper-source-version")?.remove();
  if (!version) return null;
  const lang = readerLanguage(rootEl);
  const sentence = numbers === 0 ? withoutNumbers(version, rootEl) : inLocalTime(version.summary?.[lang] ?? version.summary?.en ??
    (version.short ? t("This article was built from the sources at commit {short}", { short: version.short }, rootEl) : ""), version.committed_at);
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
