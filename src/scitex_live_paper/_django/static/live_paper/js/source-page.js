/**
 * The page of an app where a claim's number was made (`source_page` of
 * api/claims): one plain link beside the evidence.
 *
 * Live Paper has not checked what stands on that page. So the link carries no
 * tick and no level colour, stands outside the assessment, and a line under it
 * names the app. Nothing is fetched before the reader presses it.
 */
import { t } from "./i18n.js";

/** /apps/<app>, then the end or a slash; the app's name is group 1. */
const APP_PAGE = /^\/apps\/([A-Za-z0-9][A-Za-z0-9_-]{0,39})(?:\/|$)/;

/**
 * The address as this browser reads it, or null unless it is a page below
 * /apps/ on the site of *base*, the page's own address. The server has judged it already
 * (handlers/_source_page.py); this is what the browser would really open.
 */
export function sourcePageAddress(url, base) {
  if (typeof url !== "string" || !url.startsWith("/")) return null;
  if (/[^\u0021-\u007e]|\\/.test(url)) return null; // what a browser would rewrite is not read, but refused
  try {
    const here = new URL(base);
    if (here.protocol !== "https:" && here.protocol !== "http:") return null; // an offline copy has no site
    const there = new URL(url, here);
    if (there.origin !== here.origin || there.username || there.password) return null;
    // Judged again after resolving: the path as it will be asked for.
    if (/%(?:2f|5c|[01][0-9a-f]|7f)/i.test(there.pathname)) return null;
    return APP_PAGE.test(there.pathname) ? there.href : null;
  } catch {
    return null;
  }
}

/** The link and the line that names its app, or null when the claim has no such page. */
export function sourcePageElement(doc, page) {
  // The page's own address, not doc.baseURI: a <base> may name another site.
  const base = doc.defaultView?.location.href;
  const address = sourcePageAddress(page?.url, base);
  if (!address) return null;
  const [, app] = APP_PAGE.exec(new URL(address).pathname);
  const box = doc.createElement("div");
  box.className = "lp-source-page";
  const link = doc.createElement("a");
  link.className = "stx-button lp-source-page-link";
  link.href = address;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = typeof page.label === "string" && page.label ? page.label : t("Open the source page");
  const where = doc.createElement("p");
  where.className = "lp-source-page-app";
  where.textContent = t("Opens a page of the app {app} in a new tab. It is not part of this check.", { app });
  box.append(link, where);
  return box;
}
