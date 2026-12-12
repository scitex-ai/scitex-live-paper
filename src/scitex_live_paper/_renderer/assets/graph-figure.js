/* scitex-live-paper / claim evidence graph figure (contract 1.4.0).
 *
 * live-paper displays claim graphs; it never draws them. The evidence
 * provider (or a graph-render adapter) supplies an SVG drawing plus a box
 * per node; this shows the drawing as an <img> (a data: URI, so it can run
 * no script and load nothing) and lays one <button> over each node box.
 * Buttons carry the node's label as their accessible name, so the graph is
 * operable by keyboard and screen reader.
 *
 * A CLASSIC script that also works when imported for its side effect from
 * an ES module (the SPA bundle, dag.js): it defines
 * window.LivePaperGraphFigure.build(drawing, options) -> { root, buttons }.
 *
 *   drawing: { src, width, height, engine, nodes: [{ id, index, box, label }] }
 *   options: { alt, onSelect(node, button), onPreview(node, button) }
 */
(function () {
  'use strict';

  // Every style is set through the CSSOM (element.style), never a <style>
  // element or style="" markup, so hosts with a strict CSP need no change
  // and no stylesheet has to ship with the figure.
  var PRESSED = '3px solid #1769aa';
  var HOVER = '2px solid rgba(23, 105, 170, 0.55)';

  function pct(value, total) {
    return (100 * value / total).toFixed(3) + '%';
  }

  function outline(button) {
    var pressed = button.getAttribute('aria-pressed') === 'true';
    // '' falls back to the browser's own focus ring for keyboard focus.
    button.style.outline = pressed ? PRESSED : (button.dataset.hover ? HOVER : '');
  }

  function build(drawing, options) {
    var opts = options || {};
    var root = document.createElement('div');
    root.className = 'lp-graph-figure';
    root.style.position = 'relative';
    // The whole graph in its pane: never wider than the pane or the drawing,
    // never taller than --lp-graph-max-height. graph-controls.js, where it
    // runs, sets --lp-graph-width on an ancestor (that fit times the zoom).
    var w = drawing.width;
    var h = drawing.height;
    // ...nor narrower than 3/4 of the drawing (labels stay legible; a very
    // tall graph scrolls inside its capped pane), as graph-controls.js.
    root.style.width = 'var(--lp-graph-width, min(100%, ' + w + 'px, max(calc(var(--lp-graph-max-height, 60vh) * ' +
      (w / h).toFixed(4) + '), ' + Math.round(0.75 * w) + 'px)))';
    root.style.maxWidth = 'none';
    root.style.marginInline = 'auto';
    root.style.aspectRatio = drawing.width + ' / ' + drawing.height;
    root.style.background = '#ffffff';
    root.dataset.engine = drawing.engine || '';

    var img = document.createElement('img');
    img.className = 'lp-graph-image';
    img.src = drawing.src;
    img.alt = opts.alt || 'Minimal evidence graph';
    img.width = Math.round(drawing.width);
    img.height = Math.round(drawing.height);
    img.style.display = 'block';
    img.style.width = '100%';
    img.style.height = 'auto';
    img.draggable = false;
    root.appendChild(img);

    var buttons = [];
    (drawing.nodes || []).forEach(function (node) {
      var box = node.box;
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'lp-graph-node';
      button.dataset.nodeId = node.id;
      button.dataset.nodeIndex = String(node.index);
      button.setAttribute('aria-label', node.label);
      button.setAttribute('aria-pressed', 'false');
      button.title = node.label;
      button.style.position = 'absolute';
      button.style.left = pct(box[0], drawing.width);
      button.style.top = pct(box[1], drawing.height);
      button.style.width = pct(box[2], drawing.width);
      button.style.height = pct(box[3], drawing.height);
      button.style.margin = '0';
      button.style.padding = '0';
      button.style.border = '0';
      button.style.borderRadius = '6px';
      button.style.background = 'transparent';
      button.style.cursor = 'pointer';
      button.style.outlineOffset = '2px';
      button.addEventListener('pointerenter', function () { button.dataset.hover = '1'; outline(button); });
      button.addEventListener('pointerleave', function () { delete button.dataset.hover; outline(button); });
      new MutationObserver(function () { outline(button); })
        .observe(button, { attributes: true, attributeFilter: ['aria-pressed'] });
      if (opts.onSelect) {
        button.addEventListener('click', function () { opts.onSelect(node, button); });
      }
      if (opts.onPreview) {
        button.addEventListener('focus', function () { opts.onPreview(node, button); });
      }
      root.appendChild(button);
      buttons.push(button);
    });
    return { root: root, buttons: buttons };
  }

  /** Mark *selected* (a button or null) pressed and every other one not. */
  function press(buttons, selected) {
    buttons.forEach(function (button) {
      button.setAttribute('aria-pressed', String(button === selected));
    });
  }

  window.LivePaperGraphFigure = { build: build, press: press };
})();
