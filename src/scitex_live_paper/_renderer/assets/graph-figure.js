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
 *   drawing: { src, width, height, engine, nodes: [{ id, index, box, label }],
 *              stacks?: [{ id, box, members: [node id, ...] }] }
 *   options: { alt, onSelect(node, button), onPreview(node, button),
 *              stateKey }
 *
 * Stacks. A provider may draw sibling files as ONE box ("data/raw/*.csv
 * (12)"); every member keeps its own node, all with the stacked box. Such a
 * box gets one toggle (a <button aria-expanded>, with a "+n" / "−" badge
 * drawn on it): clicking it, or Enter / Space, lays the members over the box
 * as a list, one node button per member (its path and a short hash), each
 * exactly like any other node button (same class, data attributes and
 * handlers; it is in `buttons`). Clicking again collapses it. All of this
 * is in the page: the drawing itself never changes. With options.stateKey
 * (e.g. the claim id), which stacks are open is remembered for the page's
 * life, so a graph drawn again opens as it was left. A `lp-graph-stacks`
 * event ({ detail: { expanded } }) on the figure opens or closes every stack
 * (graph-controls.js: the menu's "Expand all stacks" / "Collapse all").
 */
(function () {
  'use strict';

  /** Whether the page is in Japanese (<html lang>). */
  function ja() { return /^ja/i.test(document.documentElement.lang); }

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
    // Its own stacking context: an open stack list stays under the page's
    // sticky bars (z-index > 0) instead of covering them.
    root.style.isolation = 'isolate';
    // A size container: stack badges are sized in the drawing's units (cqw).
    root.style.containerType = 'inline-size';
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

    function nodeButton(node) {
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'lp-graph-node';
      button.dataset.nodeId = node.id;
      button.dataset.nodeIndex = String(node.index);
      button.setAttribute('aria-label', node.label);
      button.setAttribute('aria-pressed', 'false');
      button.title = node.label;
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
      return button;
    }

    var stacks = validStacks(drawing);
    var stackOf = {};
    stacks.forEach(function (stack) {
      stack.members.forEach(function (id) { stackOf[id] = stack; });
    });

    var buttons = [];
    (drawing.nodes || []).forEach(function (node) {
      var button = nodeButton(node);
      buttons.push(button);
      var stack = stackOf[node.id];
      if (stack) {
        (stack.buttons = stack.buttons || []).push({ node: node, button: button });
        return;
      }
      var box = node.box;
      button.style.position = 'absolute';
      button.style.left = pct(box[0], drawing.width);
      button.style.top = pct(box[1], drawing.height);
      button.style.width = pct(box[2], drawing.width);
      button.style.height = pct(box[3], drawing.height);
      root.appendChild(button);
    });
    // An open list may reach below the drawing: keep that much room under
    // the figure, so its pane grows (or scrolls) to show the whole list.
    function reserve() {
      var below = 0;
      root.querySelectorAll('.lp-graph-stack').forEach(function (holder) {
        if (holder.querySelector('[aria-expanded="true"]')) {
          below = Math.max(below, holder.offsetTop + holder.offsetHeight - root.clientHeight);
        }
      });
      root.style.marginBottom = below > 0 ? Math.ceil(below + 6) + 'px' : '';
    }
    var toggles = stacks.filter(function (stack) { return stack.buttons; }).map(function (stack) {
      return mountStack(root, drawing, stack, opts.stateKey, reserve);
    });
    if (toggles.length) {
      // The drawing's size changes with the pane and the zoom; the lists do not.
      if (window.ResizeObserver) new ResizeObserver(reserve).observe(root);
      root.dataset.stacks = String(toggles.length);
      root.addEventListener('lp-graph-stacks', function (event) {
        var expanded = !!(event.detail && event.detail.expanded);
        toggles.forEach(function (toggle) { toggle.set(expanded); });
      });
    }
    return { root: root, buttons: buttons };
  }

  // ------------------------------------------------------------- stacks

  /** The drawing's stacks with at least two members that are drawn nodes. */
  function validStacks(drawing) {
    if (!Array.isArray(drawing.stacks)) return [];
    var drawn = {};
    (drawing.nodes || []).forEach(function (node) { drawn[node.id] = true; });
    var taken = {};
    var out = [];
    drawing.stacks.forEach(function (stack) {
      if (!stack || typeof stack.id !== 'string' || !Array.isArray(stack.members) ||
          !Array.isArray(stack.box) || stack.box.length !== 4) return;
      var members = stack.members.filter(function (id) {
        var ok = typeof id === 'string' && drawn[id] && !taken[id];
        if (ok) taken[id] = true;
        return ok;
      });
      if (members.length > 1) out.push({ id: stack.id, box: stack.box, members: members });
    });
    return out;
  }

  /** Which stacks are open, by options.stateKey + stack id (page lifetime). */
  var opened = new Map();

  /** "data/raw/*.csv": what the members' paths share. */
  function stackName(texts) {
    var dirs = texts.map(function (t) { return t.slice(0, t.lastIndexOf('/') + 1); });
    var dir = dirs.every(function (d) { return d === dirs[0]; }) ? dirs[0] : '';
    var exts = texts.map(function (t) {
      var base = t.slice(t.lastIndexOf('/') + 1);
      var dot = base.lastIndexOf('.');
      return dot > 0 ? base.slice(dot) : '';
    });
    var ext = exts.every(function (e) { return e === exts[0]; }) ? exts[0] : '';
    return dir + '*' + ext;
  }

  /** A short form of a recorded hash ("sha256:0123…" -> "01234567"). */
  function shortHash(hash) {
    if (typeof hash !== 'string' || !hash) return '';
    return hash.slice(hash.indexOf(':') + 1).slice(0, 8);
  }

  /** Drawing units (the drawing's own px) as a length that scales with it. */
  function units(n, drawing) {
    // The figure is a size container (build): 1cqw is 1% of its width.
    return 'calc(' + n + ' * ' + (100 / drawing.width).toFixed(5) + 'cqw)';
  }

  /**
   * The "+n" / "−" badge's look on a closed stack: centred on the box's top
   * edge at its left, sized in the drawing's units (at most BADGE_FONT units,
   * never larger than 11px), so it shrinks with the drawing and its labels.
   * It reaches 0.65 x BADGE_FONT = 15.6 units into the box; the box's first
   * label starts lower (graph-layout.js: BADGE_ROOM + padding, 24 units, above
   * the title), so at any zoom the badge never covers a label. An open
   * stack's badge sits in the toggle's row after its title.
   */
  var BADGE_FONT = 24;
  function badgeStyle(drawing, expanded) {
    return expanded
      ? { position: 'static', transform: 'none', marginInlineStart: '6px', fontSize: '11px' }
      : { position: 'absolute', transform: 'translateY(-50%)', marginInlineStart: '0',
          fontSize: 'min(11px, ' + units(BADGE_FONT, drawing) + ')' };
  }

  function badge(text) {
    var mark = document.createElement('span');
    mark.className = 'lp-graph-stack-badge';
    mark.setAttribute('aria-hidden', 'true');
    mark.textContent = text;
    Object.assign(mark.style, {
      // At the box's left: never cut off where the box meets the edge of a
      // narrow screen.
      left: '0.6em', top: '0', display: 'inline-block', minWidth: '1.6em',
      padding: '0 0.4em', borderRadius: '999px', background: '#1769aa', color: '#ffffff',
      fontFamily: 'system-ui, sans-serif', fontWeight: '600', lineHeight: '1.3',
      textAlign: 'center', boxShadow: '0 1px 3px rgb(0 0 0 / 0.3)', pointerEvents: 'none',
      whiteSpace: 'nowrap',
    });
    return mark;
  }

  /**
   * The toggle over a stacked box and the member list it opens. Returns
   * { set(expanded) }; *reserve* makes room under the figure for open lists.
   */
  function mountStack(root, drawing, stack, stateKey, reserve) {
    var box = stack.box;
    var count = stack.buttons.length;
    var texts = stack.buttons.map(function (m) { return m.node.text || m.node.label; });
    var name = stackName(texts) + ' (' + count + ')';
    var key = stateKey ? stateKey + '\u0000' + stack.id : null;

    var holder = document.createElement('div');
    holder.className = 'lp-graph-stack';
    holder.dataset.stackId = stack.id;
    Object.assign(holder.style, {
      position: 'absolute', top: pct(box[1], drawing.height), zIndex: '1',
      minWidth: pct(box[2], drawing.width), height: pct(box[3], drawing.height),
    });
    // Open toward the middle of the drawing so the list stays on it.
    if (box[0] + box[2] / 2 > drawing.width * 0.6) {
      holder.style.right = pct(drawing.width - box[0] - box[2], drawing.width);
    } else {
      holder.style.left = pct(box[0], drawing.width);
    }

    var toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'lp-graph-stack-toggle';
    toggle.setAttribute('aria-expanded', 'false');
    toggle.title = ja() ? name + '：選ぶと ' + count + '件のファイルを表示' : name + ' · click to list the ' + count + ' files';
    var title = document.createElement('span');
    title.className = 'lp-graph-stack-title';
    title.textContent = name;
    var mark = badge('+' + count);
    toggle.append(title, mark);
    Object.assign(toggle.style, {
      position: 'relative', display: 'block', width: '100%', height: '100%', margin: '0',
      padding: '0', border: '0', borderRadius: '6px', background: 'transparent',
      color: '#1f2328', cursor: 'pointer', outlineOffset: '2px', textAlign: 'start',
      font: '600 12px/1.3 system-ui, sans-serif',
    });

    var list = document.createElement('div');
    list.className = 'lp-graph-stack-members';
    list.setAttribute('role', 'group');
    list.setAttribute('aria-label', name);
    list.hidden = true;
    Object.assign(list.style, {
      flexDirection: 'column', gap: '2px', padding: '2px 4px 4px',
      maxHeight: '16em', overflowY: 'auto',
    });
    stack.buttons.forEach(function (member) {
      var button = member.button;
      button.dataset.stackId = stack.id;
      Object.assign(button.style, {
        position: 'relative', display: 'flex', justifyContent: 'space-between', gap: '10px',
        alignItems: 'baseline', width: '100%', minHeight: '24px', padding: '3px 6px',
        border: '1px solid #d0d7de', background: '#f6f8fa', color: '#1f2328',
        font: '12px/1.3 system-ui, sans-serif', textAlign: 'start', whiteSpace: 'nowrap',
      });
      var label = document.createElement('span');
      label.className = 'lp-graph-stack-member-label';
      label.textContent = member.node.text || member.node.label;
      var hash = shortHash(member.node.hash);
      button.append(label);
      if (hash) {
        var code = document.createElement('code');
        code.className = 'lp-graph-stack-member-hash';
        code.textContent = hash;
        Object.assign(code.style, { font: '11px ui-monospace, monospace', opacity: '0.7' });
        button.append(code);
      }
      list.append(button);
    });

    holder.append(toggle, list);
    root.appendChild(holder);

    function pressed() {
      return stack.buttons.some(function (m) { return m.button.getAttribute('aria-pressed') === 'true'; });
    }
    function paint() {
      var expanded = toggle.getAttribute('aria-expanded') === 'true';
      // A selected member hidden in a closed stack shows on its stack's box.
      toggle.style.outline = !expanded && pressed() ? PRESSED : (toggle.dataset.hover ? HOVER : '');
    }
    function set(expanded) {
      toggle.setAttribute('aria-expanded', String(expanded));
      toggle.setAttribute('aria-label', name + (ja() ? (expanded ? '、開いています' : '、まとめています') : (expanded ? ', expanded' : ', stacked')));
      list.hidden = !expanded;
      list.style.display = expanded ? 'flex' : 'none';
      mark.textContent = expanded ? '−' : '+' + count;
      Object.assign(mark.style, badgeStyle(drawing, expanded));
      title.style.display = expanded ? 'inline' : 'none';
      toggle.style.padding = expanded ? '4px 6px' : '0';
      toggle.style.height = expanded ? 'auto' : '100%';
      Object.assign(holder.style, expanded
        ? { height: 'auto', background: '#ffffff', border: '1px solid #8c959f', borderRadius: '8px',
            boxShadow: '0 6px 18px rgb(0 0 0 / 0.18)', zIndex: '2', width: 'max-content',
            maxWidth: 'min(28em, 100%)' }
        : { height: pct(box[3], drawing.height), background: 'transparent', border: '0',
            boxShadow: 'none', zIndex: '1', width: pct(box[2], drawing.width), maxWidth: '' });
      if (key) {
        if (expanded) opened.set(key, true);
        else opened.delete(key);
      }
      paint();
      reserve();
    }
    toggle.addEventListener('click', function () {
      set(toggle.getAttribute('aria-expanded') !== 'true');
    });
    // Esc inside an open stack closes it and returns to its box.
    holder.addEventListener('keydown', function (event) {
      if (event.key !== 'Escape' || list.hidden) return;
      event.preventDefault();
      event.stopPropagation();
      set(false);
      toggle.focus();
    });
    toggle.addEventListener('pointerenter', function () { toggle.dataset.hover = '1'; paint(); });
    toggle.addEventListener('pointerleave', function () { delete toggle.dataset.hover; paint(); });
    stack.buttons.forEach(function (m) {
      new MutationObserver(paint).observe(m.button, { attributes: true, attributeFilter: ['aria-pressed'] });
    });
    set(!!(key && opened.get(key)));
    return { set: set };
  }

  /** Mark *selected* (a button or null) pressed and every other one not. */
  function press(buttons, selected) {
    buttons.forEach(function (button) {
      button.setAttribute('aria-pressed', String(button === selected));
    });
  }

  // graph-layout.js adds `layout(graph)` (a drawing from graph data).
  window.LivePaperGraphFigure = Object.assign(window.LivePaperGraphFigure || {},
    { build: build, press: press, stackName: stackName });
})();
