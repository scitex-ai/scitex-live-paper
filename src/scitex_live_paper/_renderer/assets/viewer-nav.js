/* scitex-live-paper / PDF viewer: the "Pages & bookmarks" rail.
 *
 * The hub reader shows a left rail with page thumbnails and the PDF's
 * bookmarks (its outline); the static viewer and its one-file export had
 * none. This CLASSIC script (it also runs on file://) defines
 * window.LivePaperViewerNav.build(rail, pdfDoc, pageEls), called by
 * viewer.js once the page boxes exist:
 *
 * - Pages: one button per page with a thumbnail drawn when it scrolls into
 *   the rail; the page in view is marked (aria-current).
 * - Bookmarks: the PDF outline, nested; a bookmark scrolls to its page (and
 *   to its position on the page when the PDF says where).
 * - A toggle collapses the rail; Esc collapses it too. Narrow screens start
 *   collapsed so the paper comes first.
 *
 * Every title from the PDF is inserted as text, never HTML.
 */
(function () {
  'use strict';

  var THUMB_W = 112;
  var THUMB_H = 146;

  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { node.setAttribute(k, attrs[k]); });
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function scrollToPage(pageEl, fraction) {
    if (!pageEl) return;
    var top = pageEl.getBoundingClientRect().top + window.scrollY - 12;
    if (typeof fraction === 'number' && isFinite(fraction)) {
      top += Math.max(0, Math.min(1, fraction)) * pageEl.getBoundingClientRect().height;
    }
    window.scrollTo({ top: top });
  }

  function drawThumbnail(pdfDoc, number, canvas) {
    return pdfDoc.getPage(number).then(function (page) {
      var view = page.getViewport({ scale: 1 });
      var viewport = page.getViewport({ scale: Math.min(THUMB_W / view.width, THUMB_H / view.height) });
      canvas.width = Math.ceil(viewport.width);
      canvas.height = Math.ceil(viewport.height);
      return page.render({ canvasContext: canvas.getContext('2d'), viewport: viewport }).promise;
    });
  }

  /** {page (1-based), fraction from the page top} for an outline destination. */
  function outlineTarget(pdfDoc, dest) {
    var resolved = typeof dest === 'string' ? pdfDoc.getDestination(dest) : Promise.resolve(dest);
    return resolved.then(function (d) {
      if (!Array.isArray(d)) return null;
      var ref = d[0];
      var index = Number.isInteger(ref) ? Promise.resolve(ref) : ref ? pdfDoc.getPageIndex(ref) : Promise.resolve(-1);
      return index.then(function (i) {
        if (i < 0 || i >= pdfDoc.numPages) return null;
        var mode = d[1] && d[1].name;
        var top = mode === 'XYZ' ? d[3] : mode === 'FitH' ? d[2] : null;
        if (typeof top !== 'number') return { page: i + 1, fraction: null };
        return pdfDoc.getPage(i + 1).then(function (page) {
          var height = page.getViewport({ scale: 1 }).height;
          return { page: i + 1, fraction: 1 - top / height };
        });
      });
    }).catch(function () { return null; });
  }

  function outlineList(pdfDoc, items, go) {
    var list = el('ul', { class: 'lp-viewer-nav-bookmarks' });
    return items.reduce(function (done, item) {
      return done.then(function () {
        return outlineTarget(pdfDoc, item.dest).then(function (target) {
          var row = el('li');
          var title = target
            ? el('button', { type: 'button' }, item.title)
            : el('span', {}, item.title);
          if (target) title.addEventListener('click', function () { go(target); });
          row.append(title);
          list.append(row);
          if (item.items && item.items.length) {
            return outlineList(pdfDoc, item.items, go).then(function (sub) { row.append(sub); });
          }
        });
      });
    }, Promise.resolve()).then(function () { return list; });
  }

  function build(rail, pdfDoc, pageEls) {
    if (!rail || !pdfDoc) return;
    // Built again for another document (main text / supplement): drop the
    // old observers and keep the rail open or minimized as the reader left it.
    var wasOpen = rail.hasAttribute('data-built') ? !rail.hasAttribute('data-collapsed') : null;
    (rail._lpObservers || []).forEach(function (o) { o.disconnect(); });
    rail.setAttribute('data-built', '');
    var title = el('span', { class: 'lp-viewer-nav-title' }, 'Pages & bookmarks');
    var toggle = el('button', { type: 'button', class: 'lp-viewer-nav-toggle', 'aria-controls': 'lp-viewer-nav-content' });
    var tabs = el('div', { class: 'lp-viewer-nav-tabs', role: 'group', 'aria-label': 'Show' });
    var pagesTab = el('button', { type: 'button' }, 'Pages');
    var marksTab = el('button', { type: 'button' }, 'Bookmarks');
    tabs.append(pagesTab, marksTab);
    var content = el('div', { class: 'lp-viewer-nav-content', id: 'lp-viewer-nav-content' });
    var pagePanel = el('ol', { class: 'lp-viewer-nav-pages' });
    var markPanel = el('div', { class: 'lp-viewer-nav-marks' }, 'Loading bookmarks…');
    content.append(pagePanel, markPanel);
    var head = el('div', { class: 'lp-viewer-nav-head' });
    head.append(title, toggle);
    rail.replaceChildren(head, tabs, content);
    rail.hidden = false;

    function go(target) { scrollToPage(pageEls[target.page - 1], target.fraction); }

    function show(pages) {
      pagePanel.hidden = !pages;
      markPanel.hidden = pages;
      pagesTab.setAttribute('aria-pressed', String(pages));
      marksTab.setAttribute('aria-pressed', String(!pages));
    }
    pagesTab.addEventListener('click', function () { show(true); });
    marksTab.addEventListener('click', function () { show(false); });
    show(true);

    function setOpen(open) {
      rail.toggleAttribute('data-collapsed', !open);
      document.body.classList.toggle('lp-viewer-nav-open', open);
      title.hidden = tabs.hidden = content.hidden = !open;
      toggle.textContent = open ? '‹' : '›';
      toggle.title = open ? 'Minimize pages & bookmarks' : 'Show pages & bookmarks';
      toggle.setAttribute('aria-label', toggle.title);
      toggle.setAttribute('aria-expanded', String(open));
    }
    toggle.addEventListener('click', function () { setOpen(rail.hasAttribute('data-collapsed')); });
    rail.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && !rail.hasAttribute('data-collapsed')) {
        setOpen(false);
        toggle.focus();
      }
    });
    setOpen(wasOpen === null ? !window.matchMedia('(max-width: 760px)').matches : wasOpen);

    var buttons = [];
    var thumbs = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        thumbs.unobserve(entry.target);
        drawThumbnail(pdfDoc, Number(entry.target.dataset.page), entry.target).catch(function () {});
      });
    }, { root: content, rootMargin: '100px 0px' });
    for (var n = 1; n <= pdfDoc.numPages; n++) {
      (function (page) {
        var row = el('li');
        var button = el('button', { type: 'button', 'data-page': String(page) });
        var canvas = el('canvas', { 'aria-hidden': 'true', 'data-page': String(page) });
        canvas.width = THUMB_W;
        canvas.height = THUMB_H;
        button.append(canvas, el('span', {}, 'Page ' + page));
        button.addEventListener('click', function () { go({ page: page, fraction: null }); });
        row.append(button);
        pagePanel.append(row);
        buttons.push(button);
        thumbs.observe(canvas);
      })(n);
    }

    // The page in view is marked in the rail.
    var visible = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var page = Number(entry.target.dataset.page);
        buttons.forEach(function (b, i) {
          if (i + 1 === page) b.setAttribute('aria-current', 'page');
          else b.removeAttribute('aria-current');
        });
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    pageEls.forEach(function (p) { visible.observe(p); });
    rail._lpObservers = [thumbs, visible];

    pdfDoc.getOutline().then(function (items) {
      return outlineList(pdfDoc, items || [], go);
    }).then(function (list) {
      markPanel.replaceChildren(list);
      if (!list.childElementCount) markPanel.textContent = 'This PDF has no bookmarks.';
    }).catch(function () { markPanel.textContent = 'Bookmarks unavailable.'; });
  }

  // Keep the side panes below the header row: --lp-viewer-top follows the
  // header's bottom edge as the page scrolls (0 once it has scrolled away).
  function syncTop() {
    var header = document.querySelector('[data-stx-app-header]');
    var bottom = header ? Math.max(0, header.getBoundingClientRect().bottom) : 0;
    document.body.style.setProperty('--lp-viewer-top', Math.round(bottom) + 'px');
  }
  window.addEventListener('scroll', syncTop, { passive: true });
  window.addEventListener('resize', syncTop);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', syncTop);
  else syncTop();

  window.LivePaperViewerNav = { build: build };
})();
