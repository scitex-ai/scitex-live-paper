// Links into the host app's project browser. Vanilla ES module, no imports.
//
// A host (e.g. the hub) may attach `{file, folder}` URLs to evidence files
// (`links` on a claim or a file preview). Only same-origin absolute paths
// are followed: a host link never sends the reader to another site, and
// anything else is shown as plain text.

/** The URL when it is a same-origin absolute path, otherwise null. */
export function hostUrl(url) {
  if (typeof url !== "string" || !url.startsWith("/") || url.startsWith("//") || url.includes("\\")) {
    return null;
  }
  return url;
}

/**
 * A project path as `<a><code>path</code></a>` to the host's file page
 * (opened in a new tab) when the host linked it, otherwise as `<code>`.
 */
export function filePathElement(doc, path, links) {
  const code = doc.createElement("code");
  code.textContent = String(path);
  const url = hostUrl(links?.file);
  if (!url) return code;
  const anchor = doc.createElement("a");
  anchor.className = "lp-host-file-link";
  anchor.href = url;
  anchor.target = "_blank";
  anchor.rel = "noopener";
  anchor.title = "Open in the project browser";
  anchor.append(code);
  return anchor;
}
