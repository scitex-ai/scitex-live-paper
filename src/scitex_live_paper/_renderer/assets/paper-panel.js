/* scitex-live-paper / paper page: the evidence panel's content.
 *
 * A CLASSIC script (module scripts do not run from file://). Defines
 * window.LivePaperPanel.render(ctx, claim), used by paper.js. It fills the
 * panel with: state + reason, stated vs source value, source + locator,
 * where the evidence broke, previous / next / next-needing-inspection
 * buttons, and the claim's minimal evidence graph: the evidence provider's
 * drawing (the one the graph page shows; live-paper draws no claim graph),
 * shown by graph-figure.js as an image with one button per node. Selecting a
 * graph node (click, Enter, Space, or the node list) shows its file, hash,
 * run and failure mark.
 *
 * Every value from the data is inserted as text, never HTML; the drawing is
 * an <img> from a data: URI, so it can run no script.
 */
(function () {
  'use strict';

  var FAILURE_MARK = '⚠';
  var KIND_TITLE = {
    claim: 'Claim',
    process: 'Processing run',
    input: 'Input file',
    output: 'Output file',
    other: 'Node',
  };
  var renderSeq = 0;

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === 'text') node.textContent = v;
      else node.setAttribute(k, v === true ? '' : v);
    });
    (children || []).forEach(function (ch) {
      if (ch !== null && ch !== undefined && ch !== false) node.append(ch);
    });
    return node;
  }

  function fmt(value) {
    if (value && typeof value === 'object' && !Array.isArray(value) &&
        Object.keys(value).length === 1 && Object.prototype.hasOwnProperty.call(value, 'value')) {
      value = value.value;
    }
    if (typeof value === 'string') return value;
    try { return JSON.stringify(value); } catch (e) { return String(value); }
  }

  function present(v) { return v !== null && v !== undefined; }

  function reducedMotion() {
    return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  // ------------------------------------------------------------ ordering

  function step(order, id, delta) {
    if (!order.length) return null;
    var at = order.indexOf(id);
    if (at < 0) return delta > 0 ? order[0] : order[order.length - 1];
    var next = at + delta;
    return next >= 0 && next < order.length ? order[next] : null;
  }

  function nextInspection(order, id) {
    if (!order.length) return null;
    var next = order[(order.indexOf(id) + 1) % order.length];
    return next === id ? null : next;
  }

  // ------------------------------------------------------------- graph data

  function failureLabel(c, n) {
    var f = (c.failing_nodes || []).filter(function (x) { return x.id === n.id; })[0];
    return f ? f.failure_label : (n.failure ? n.failure.kind : null);
  }

  function nodeName(c, i) {
    var n = c.graph.nodes[i];
    var f = n.failure ? failureLabel(c, n) : null;
    return (KIND_TITLE[n.kind] || n.kind) + ' ' + n.label +
      (f ? ' — ' + FAILURE_MARK + ' evidence broke here: ' + f : '');
  }

  /** Index of the node the claim's value comes from (its source file). */
  function sourceNode(c) {
    var g = c.graph;
    var file = c.source && c.source.file;
    if (!g || !g.nodes) return null;
    var pick = function (pred) {
      for (var i = 0; i < g.nodes.length; i++) if (pred(g.nodes[i])) return i;
      return -1;
    };
    var i = file ? pick(function (n) { return n.kind === 'output' && n.label === file; }) : -1;
    if (i < 0 && file) i = pick(function (n) { return n.label === file; });
    if (i < 0) {
      var ci = pick(function (n) { return n.kind === 'claim'; });
      var claimId = ci >= 0 ? g.nodes[ci].id : null;
      var edge = (g.edges || []).filter(function (e) { return e.target === claimId; })[0];
      if (edge) i = pick(function (n) { return n.id === edge.source; });
    }
    return i >= 0 ? i : null;
  }

  function nodeDetails(c, i) {
    var g = c.graph;
    var n = g.nodes[i];
    var byNode = {};
    g.nodes.forEach(function (x) { byNode[x.id] = x; });
    var labels = function (ids) { return ids.map(function (id) { return byNode[id] ? byNode[id].label : id; }); };
    var procs = function (ids) { return ids.filter(function (id) { return byNode[id] && byNode[id].kind === 'process'; }); };
    var into = g.edges.filter(function (e) { return e.target === n.id; }).map(function (e) { return e.source; });
    var outOf = g.edges.filter(function (e) { return e.source === n.id; }).map(function (e) { return e.target; });

    var dl = el('dl');
    var row = function (term, value, plain) {
      dl.append(el('dt', { text: term }), el('dd', {}, [plain ? value : el('code', { text: value })]));
    };
    if (n.kind === 'process') {
      row('Run', n.label);
      row('Reads', labels(into).join(', ') || '(none recorded)');
      row('Writes', labels(outOf).join(', ') || '(none recorded)');
    } else if (n.kind === 'claim') {
      row('Claim', n.label);
      row('State', c.symbol + ' ' + c.label, true);
      row('Rests on', labels(into).join(', ') || '(nothing)');
    } else {
      row('File', n.label);
      row('Hash', n.hash || '(no hash recorded)');
      var producedBy = labels(procs(into));
      var readBy = labels(procs(outOf));
      if (producedBy.length) row('Produced by run', producedBy.join(', '));
      if (readBy.length) row('Read by run', readBy.join(', '));
      if (!producedBy.length && !readBy.length) row('Run', '(none in this graph)', true);
    }
    if (n.external) row('External', 'yes', true);
    if (n.failure) {
      row('Evidence broke here', FAILURE_MARK + ' ' + failureLabel(c, n) +
        (n.failure.detail ? ' — ' + n.failure.detail : ''), true);
    }
    return el('div', { class: 'lp-node-details', 'data-lp-failure': n.failure ? n.failure.kind : null }, [
      el('h4', { text: (KIND_TITLE[n.kind] || n.kind) + (n.failure ? ' — ' + FAILURE_MARK + ' evidence broke here' : '') }),
      dl,
    ]);
  }

  // ------------------------------------------------------------- sections

  function renderValues(c) {
    var src = c.source || {};
    var dl = el('dl', { class: 'lp-claim-values' });
    var row = function (term, dd) { dl.append(el('dt', { text: term }), dd); };
    var absent = function (text) { return el('dd', {}, [el('span', { class: 'lp-value-absent', text: text })]); };
    var code = function (text) { return el('dd', {}, [el('code', { text: text })]); };
    // stated_display / value_check come from the renderer (_values.py), so
    // the panel, the graph page and the paper text agree on both.
    var stated = present(c.stated_display) ? c.stated_display : (present(c.stated_value) ? fmt(c.stated_value) : null);
    row('Stated value', present(stated) ? code(stated) : absent('not stated'));
    if (src.value_reported) {
      var check = c.value_check;
      var differs = !!check && check.relation === 'differs';
      row('Source value', el('dd', {
        class: differs ? 'lp-value-differs' : null,
        'data-value-relation': check ? check.relation : null,
      }, [
        el('code', { text: fmt(src.value) }),
        check ? el('strong', { class: 'lp-value-relation', text: ' ' + check.symbol + ' ' + check.text }) : null,
      ]));
    } else {
      row('Source value', absent('not reported by the evidence provider'));
    }
    row('Source', src.file ? el('dd', {}, [fileName(src.file)]) : absent('none linked'));
    row('Locator', present(c.source_place) ? code(c.source_place) : absent('none'));
    if (c.location && c.location.file) {
      row('In the text', code(c.location.file + (c.location.line ? ':' + c.location.line : '')));
    }
    var st = c.provider_status;
    if (st && st.name) row('Provider verdict', code(st.name + (present(st.code) ? ' (' + st.code + ')' : '')));
    return dl;
  }

  function renderBroke(c, select) {
    var nodes = (c.graph && c.graph.nodes) || [];
    var items = (c.failing_nodes || []).map(function (f) {
      var idx = nodes.findIndex(function (n) { return n.id === f.id; });
      var btn = null;
      if (idx >= 0) {
        btn = el('button', { type: 'button', class: 'lp-failing-node-show', text: 'Show' });
        btn.addEventListener('click', function () { select(idx, true); });
      }
      return el('li', { class: 'lp-failing-node', 'data-failure': f.failure, 'data-node-id': f.id }, [
        el('span', { class: 'lp-failure-badge', text: FAILURE_MARK + ' ' + f.failure_label }), ' ',
        fileName(f.label), f.detail ? ' — ' + plain(f.detail) : '', ' ', btn,
      ]);
    });
    var n = items.length;
    return el('div', { class: 'lp-claim-evidence-broke', role: 'group', 'aria-label': 'Where the evidence broke' }, [
      el('p', {
        class: 'lp-claim-evidence-broke-title',
        text: 'Where the evidence broke:',
      }),
      el('ul', { class: 'lp-failing-nodes' }, items),
    ]);
  }

  function drawGraph(ctx, c, holder, select) {
    var figure = window.LivePaperGraphFigure;
    // Without the provider's drawing, draw the graph from its data.
    var drawing = c.drawing || (figure && figure.layout && c.graph ? figure.layout(c.graph) : null);
    if (!drawing) {
      holder.textContent = 'No drawing of this graph is available; its nodes are listed below.';
      return;
    }
    if (!figure) {
      holder.textContent = 'The graph figure script did not load; the graph’s nodes are listed below.';
      return;
    }
    var built = figure.build(drawing, {
      alt: 'Minimal evidence graph of claim ' + c.claim_id,
      stateKey: c.claim_id,
      onSelect: function (node) { select(node.index, false); },
    });
    built.buttons.forEach(function (button) {
      var i = Number(button.dataset.nodeIndex);
      var n = c.graph.nodes[i];
      button.setAttribute('data-lp-node-index', String(i));
      if (n) button.setAttribute('data-lp-node-kind', n.kind);
      if (n && n.failure) button.setAttribute('data-lp-failure', n.failure.kind);
      button.setAttribute('aria-label', nodeName(c, i));
    });
    holder.textContent = '';
    holder.append(built.root);
    holder.setAttribute('data-lp-rendered', '');
  }

  // ---------------------------------------------------------------- panel

  /** Prose without the `|code|` fragments some providers write. */
  function plain(text) {
    return String(present(text) ? text : '').replace(/\|([^|\n]+)\|/g, '$1').replace(/\s+/g, ' ').trim();
  }

  /** A file's name, its full path on hover. */
  function fileName(path) {
    var name = String(path).split('/').filter(Boolean).pop() || String(path);
    return el('code', { text: name, title: String(path) });
  }

  /** "✓ Supported: matches the recorded run" -- the verdict as one sentence. */
  function verdict(c) {
    var label = String(c.label || c.state || '').trim();
    var sentence = label ? label.charAt(0).toUpperCase() + label.slice(1).toLowerCase() : '';
    var reason = plain(c.reason);
    return [c.symbol, sentence + (reason ? ': ' + reason : '')].filter(Boolean).join(' ');
  }

  /** "0.91 — paper.tex, line 2": the value and where it appears. */
  function valueLine(c) {
    var stated = present(c.stated_display) ? c.stated_display
      : (present(c.stated_value) ? fmt(c.stated_value) : (c.stated_text || c.claim_id));
    var line = el('p', { class: 'lp-claim-panel-value', text: plain(stated) });
    var where = c.location && c.location.file;
    if (where) {
      var name = String(where).split('/').filter(Boolean).pop();
      line.append(el('span', {
        class: 'lp-claim-panel-where', title: String(where),
        text: ' — ' + name + (c.location.line ? ', line ' + c.location.line : ''),
      }));
    }
    return line;
  }

  /**
   * Fill the panel for claim *c*: the value and where it appears, the verdict
   * as one sentence, the source file, where the evidence broke, the graph and
   * the claim navigation. The rest is in one collapsed "Details".
   * ctx: {titleEl, body, readingOrder, inspectionOrder, inText(id),
   *       isCurrent(id), navigate(id)}
   */
  function render(ctx, c) {
    renderSeq++;
    ctx.titleEl.textContent = 'Claim';
    var body = ctx.body;
    body.textContent = '';

    var more = el('details', { class: 'lp-claim-panel-more' }, [el('summary', { text: 'Details' })]);
    // Node selection is shared by the graph, the node list, and the
    // "where the evidence broke" list; it opens Details to show the node.
    var refs = { graph: null, list: null, details: el('div', { class: 'lp-node-details-host', 'aria-live': 'polite' }) };
    function select(i, focusList) {
      if (!c.graph || !c.graph.nodes[i]) return;
      more.open = true;
      [refs.graph, refs.list].forEach(function (root) {
        if (!root) return;
        root.querySelectorAll('[data-lp-node-index]').forEach(function (x) {
          x.setAttribute('aria-pressed', x.getAttribute('data-lp-node-index') === String(i) ? 'true' : 'false');
        });
      });
      refs.details.textContent = '';
      refs.details.append(nodeDetails(c, i));
      var btn = refs.list && refs.list.querySelector('[data-lp-node-index="' + i + '"]');
      if (focusList && btn) btn.focus();
      refs.details.scrollIntoView({ block: 'nearest', behavior: reducedMotion() ? 'auto' : 'smooth' });
    }

    body.append(valueLine(c));
    body.append(el('p', { class: 'lp-claim-panel-verdict lp-claim-verdict', 'data-support': c.state, text: verdict(c) }));
    if (c.source && c.source.file) {
      body.append(el('p', { class: 'lp-claim-panel-source' }, ['Source: ', fileName(c.source.file)]));
    }
    if (c.failing_nodes && c.failing_nodes.length) body.append(renderBroke(c, select));

    if (c.graph) {
      refs.graph = el('div', {
        class: 'lp-claim-graph', role: 'group',
        'aria-label': 'Minimal evidence graph (Details lists the same nodes)',
      });
      body.append(refs.graph);
      drawGraph(ctx, c, refs.graph, select);
    } else {
      body.append(el('p', {
        class: 'lp-dag-empty',
        text: 'No evidence graph for this claim' + (c.graph_error ? ': ' + plain(c.graph_error) : '') + '.',
      }));
    }

    var navBtn = function (label, cls, target) {
      var b = el('button', { type: 'button', class: cls, text: label });
      if (target === null) b.disabled = true;
      else {
        b.setAttribute('data-target-claim', target);
        b.addEventListener('click', function () { ctx.navigate(target); });
      }
      return b;
    };
    body.append(el('div', { class: 'lp-claim-panel-nav', role: 'group', 'aria-label': 'Claim navigation' }, [
      navBtn('← Previous', 'lp-prev-claim', step(ctx.readingOrder, c.claim_id, -1)),
      navBtn('Next →', 'lp-next-claim', step(ctx.readingOrder, c.claim_id, 1)),
      navBtn(FAILURE_MARK + ' Next needing inspection', 'lp-next-inspection',
        nextInspection(ctx.inspectionOrder, c.claim_id)),
      c.graph_url ? el('a', { href: c.graph_url, class: 'lp-graph-page-link', text: 'Full graph' }) : null,
    ]));

    // Details: everything a reviewer may want, nothing a reader must read.
    var ri = ctx.readingOrder.indexOf(c.claim_id);
    var ii = ctx.inspectionOrder.indexOf(c.claim_id);
    var nInsp = ctx.inspectionOrder.length;
    more.append(el('p', {}, ['Claim ', el('code', { text: c.claim_id })]));
    more.append(el('p', {
      class: 'lp-claim-panel-position',
      text: 'Claim ' + (ri + 1) + ' of ' + ctx.readingOrder.length + ' in reading order · ' +
        (ii >= 0 ? (ii + 1) + ' of ' + nInsp + ' needing inspection' : 'supported (' + nInsp + ' need inspection)') +
        (ctx.inText(c.claim_id) ? '' : ' · not found in the rendered text'),
    }));
    // A figure claim states `\ref{fig:...}`: quote its caption instead.
    var quoted = c.figure ? c.figure.caption : c.stated_text;
    if (quoted) more.append(el('p', { class: 'lp-claim-panel-quote' }, [el('q', { text: plain(quoted) })]));
    more.append(el('p', { class: 'lp-claim-panel-reason' }, [el('strong', { text: 'Reason: ' }), plain(c.reason)]));
    more.append(el('h4', { text: 'Stated vs source' }), renderValues(c));
    if (c.details && c.details.length) {
      more.append(el('ul', { class: 'lp-claim-evidence-details' },
        c.details.map(function (d) { return el('li', { text: plain(d) }); })));
    }
    if (c.graph) {
      if (c.graph.summary) more.append(el('p', { class: 'lp-graph-summary', text: plain(c.graph.summary) }));
      refs.list = el('ul', { class: 'lp-graph-node-list', 'aria-label': 'Graph nodes' },
        c.graph.nodes.map(function (n, i) {
          var b = el('button', {
            type: 'button', 'data-lp-node-index': String(i), 'aria-pressed': 'false',
            'data-lp-failure': n.failure ? n.failure.kind : null, title: n.label,
          }, [
            el('span', { class: 'lp-node-kind', text: KIND_TITLE[n.kind] || n.kind }),
            el('span', { class: 'lp-node-label', text: String(n.label).split('/').filter(Boolean).pop() || n.label }),
            n.failure ? el('span', { class: 'lp-failure-badge', text: FAILURE_MARK + ' ' + failureLabel(c, n) }) : null,
          ]);
          b.addEventListener('click', function () { select(i, false); });
          return el('li', {}, [b]);
        }));
      var srcIdx = sourceNode(c);
      var srcBtn = null;
      if (srcIdx !== null) {
        srcBtn = el('button', { type: 'button', class: 'lp-source-node-btn', text: 'Source node details' });
        srcBtn.addEventListener('click', function () { select(srcIdx, true); });
      }
      more.append(el('h4', { text: 'Runs and files' }), srcBtn, refs.list, refs.details);
    }
    body.append(more);
    body.scrollTop = 0;
  }

  window.LivePaperPanel = {
    render: render,
    /** Drop any graph still being drawn (the panel closed or moved on). */
    cancel: function () { renderSeq++; },
  };
})();
