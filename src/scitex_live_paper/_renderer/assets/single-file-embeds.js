/* scitex-live-paper / single-file viewer: serve the embedded files.
 *
 * Only in the ONE-file viewer (`render --single-file-viewer`). The packer
 * puts each file the viewer loads -- the PDF, claims.json, the anchors map,
 * PDF.js and its worker -- in a base64 block:
 *
 *   <script type="application/octet-stream" data-lp-embed="pdfUrl"
 *           data-lp-mime="application/pdf">JVBERi0...</script>
 *
 * This CLASSIC script (it runs on file://, where nothing may be fetched from
 * disk) turns every block into a blob: URL and writes it into the matching
 * data-*-url of #live-paper-pdf-host, before the viewer module starts. The
 * viewer then loads exactly as it does over http, from the blob URLs: PDF.js
 * by import(), its worker as a module Worker, the JSON by fetch().
 */
(function () {
  'use strict';
  var host = document.getElementById('live-paper-pdf-host');
  if (!host) return;
  document.querySelectorAll('script[data-lp-embed]').forEach(function (block) {
    var raw = atob((block.textContent || '').replace(/\s+/g, ''));
    var bytes = new Uint8Array(raw.length);
    for (var i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    var blob = new Blob([bytes], { type: block.getAttribute('data-lp-mime') || '' });
    host.dataset[block.getAttribute('data-lp-embed')] = URL.createObjectURL(blob);
    block.remove(); // the bytes now live in the blob; free the text
  });
})();
