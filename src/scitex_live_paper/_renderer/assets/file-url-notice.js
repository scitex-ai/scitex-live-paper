/* Reveal the "needs a local web server" notice on file:// pages.
 *
 * The viewer, claims and graph pages load ES-module scripts, which browsers
 * refuse on file:// pages, so opened from disk they would stay blank. This
 * classic (non-module) script still runs there and shows how to serve the
 * folder. It is an external file, not inline, so pages served under a
 * Content-Security-Policy without 'unsafe-inline' load it too.
 */
(function () {
  if (window.location.protocol !== "file:") return;
  var notice = document.getElementById("lp-file-url-notice");
  if (notice) notice.hidden = false;
})();
