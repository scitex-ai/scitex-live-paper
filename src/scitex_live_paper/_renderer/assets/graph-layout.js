/* scitex-live-paper / a claim graph drawn from its data (contract 1.5.0).
 *
 * A provider may send a claim's evidence graph as data only (no
 * `graph.rendering`): the reader draws it. layout(graph) -> drawing, in the
 * exact form graph-figure.js shows (an SVG data: URI plus a box per node and
 * the stacked boxes), so the figure's node buttons, stack toggles, badges,
 * zoom and legibility floor apply unchanged.
 *
 * A small layered layout, read left to right toward the claim: inputs, runs,
 * outputs, claim, each node in the column after its furthest predecessor,
 * columns ordered by their neighbours' positions (barycentre sweeps). Sibling
 * files of one kind that share a folder, an extension and their neighbours
 * are one stacked box ("data/raw/*.csv (12)", its first members listed).
 * Text is SVG text at 11-12 px, which graph-controls.js reads to keep it
 * legible. Deterministic; no dependencies.
 *
 * A CLASSIC script, loaded after graph-figure.js (or imported for its side
 * effect from an ES module): it adds window.LivePaperGraphFigure.layout.
 */
(function () {
  'use strict';

  // In the page's language; English is the source.
  var JA = typeof document !== 'undefined' && /^ja/i.test(document.documentElement?.lang || '');
  var KIND_WORD = JA ? { process: '処理', input: '入力', output: '出力', claim: '数値' }
    : { process: 'Run', input: 'Input', output: 'Output', claim: 'Claim' };
  var KIND_LINE = JA ? KIND_WORD
    : { process: 'Processing', input: 'Input', output: 'Output', claim: 'Claim' };
  var FILL = { input: '#f6f8fa', output: '#f6f8fa', process: '#e8f1fb', claim: '#e6f4ea', other: '#f6f8fa' };
  var STROKE = { input: '#57606a', output: '#57606a', process: '#1769aa', claim: '#1a7f37', other: '#57606a' };
  var TITLE_PX = 12;
  var LINE_PX = 11;
  var LINE_H = 16;
  var PAD = 10;
  var COL_GAP = 72;
  var ROW_GAP = 20;
  /** Member lines a stacked box lists before "+n more". */
  var SHOWN = 5;
  /** Sibling entries (boxes or rows) before single files merge into wider groups. */
  var SHOWN_GROUPS = 8;
  var MAX_CHARS = 42;
  /** Room above a stacked box's title for its "+n" badge (graph-figure.js:
   *  the badge, centred on the box's top edge, reaches 15.6 units in). */
  var BADGE_ROOM = 14;
  /** Room above the drawing's top box for the badge's upper half. */
  var BADGE_OVER = 8;

  function nodeText(node) {
    var script = node.script && typeof node.script === 'object' ? node.script : null;
    return String((script && script.file) || node.label || node.id);
  }

  function nodeHash(node) {
    var script = node.script && typeof node.script === 'object' ? node.script : null;
    var hash = (script && script.hash) || node.hash;
    return typeof hash === 'string' ? hash : null;
  }

  /** The accessible name, as the server names a drawn node (evidence/_drawing.py). */
  function nodeLabel(node) {
    var failure = node.failure && typeof node.failure === 'object' ? node.failure : null;
    return (KIND_WORD[node.kind] || 'Node') + ' ' + nodeText(node) +
      (failure ? ' (evidence broke here: ' + failure.kind + ')' : '');
  }

  function folder(path) {
    return path.slice(0, path.lastIndexOf('/') + 1);
  }

  function extension(path) {
    var base = path.slice(path.lastIndexOf('/') + 1);
    var dot = base.lastIndexOf('.');
    return dot > 0 ? base.slice(dot) : '';
  }

  /** A long path as its last three parts ("…/units/full-0/*.json"). */
  function lastParts(path) {
    var parts = path.split('/').filter(Boolean);
    return parts.length > 3 ? '…/' + parts.slice(-3).join('/') : path;
  }

  function shorten(text) {
    return text.length <= MAX_CHARS ? text : '…' + text.slice(text.length - MAX_CHARS + 1);
  }

  function escapeXml(text) {
    return String(text).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }

  function commonFolder(paths) {
    var parts = paths.map(function (p) { return folder(p).split('/').filter(Boolean); });
    var shared = [];
    for (var i = 0; parts.every(function (q) { return i < q.length && q[i] === parts[0][i]; }); i++) {
      shared.push(parts[0][i]);
    }
    return shared.length ? shared.join('/') + '/' : '';
  }

  /**
   * Sibling files as groups, in their order: [{ id, label, members: [id] }].
   * *items* are { id, kind, text } of one node's inputs (or of files with the
   * same neighbours). Files of one kind group by their folder
   * ("data/raw/*.csv"); files at the top level, by their type ("*.csv"). When that still leaves more than *limit* entries,
   * single files of one kind with the same name (or extension) merge under
   * their common folder ("runs/**\/result.json"). A group of one is a plain
   * file (label null). Shared by the chain list and the layout.
   */
  function groupSiblings(items, limit) {
    var groups = [];
    var byKey = {};
    items.forEach(function (item) {
      var groupable = item.kind === 'input' || item.kind === 'output';
      // Files at the top of the project group only with files of their own type.
      var dir = folder(item.text);
      var key = !groupable ? 'node|' + item.id
        : item.kind + '|' + dir + (dir ? '' : '|' + extension(item.text));
      if (!byKey[key]) groups.push(byKey[key] = { members: [] });
      byKey[key].members.push(item);
    });
    if (groups.length > limit) {
      var merged = [];
      var byName = {};
      groups.forEach(function (group) {
        var only = group.members.length === 1 ? group.members[0] : null;
        if (!only || (only.kind !== 'input' && only.kind !== 'output')) {
          merged.push(group);
          return;
        }
        var base = only.text.slice(only.text.lastIndexOf('/') + 1);
        var key = only.kind + '|' + base;
        if (!byName[key]) merged.push(byName[key] = { members: [], name: base });
        byName[key].members.push(only);
      });
      groups = merged;
    }
    return groups.map(function (group) {
      var ids = group.members.map(function (m) { return m.id; });
      if (ids.length < 2) return { id: ids[0], label: null, members: ids };
      var texts = group.members.map(function (m) { return m.text; });
      var label = group.name
        ? commonFolder(texts) + '**/' + group.name
        : window.LivePaperGraphFigure.stackName(texts);
      return { id: 'stack:' + ids[0], label: label, members: ids };
    });
  }

  /** The graph's units: a node, or a stack of sibling files with the same neighbours. */
  function unitsOf(nodes, byId) {
    var sets = {};
    var order = [];
    nodes.forEach(function (n) {
      var info = byId[n.id];
      var key = [info.preds.slice().sort().join(','), info.succs.slice().sort().join(',')].join('|');
      if (!sets[key]) order.push(sets[key] = []);
      sets[key].push({ id: n.id, kind: n.kind, text: nodeText(n) });
    });
    var units = [];
    order.forEach(function (items) {
      groupSiblings(items, SHOWN_GROUPS).forEach(function (group) {
        var unit = { id: group.id, label: group.label, members: group.members };
        group.members.forEach(function (id) { byId[id].unit = unit; });
        units.push(unit);
      });
    });
    return units;
  }

  /** Columns of units: each after its furthest predecessor, ordered by neighbours. */
  function columnsOf(units, byId) {
    var unitOf = function (id) { return byId[id].unit; };
    var layerOf = new Map();
    var visiting = new Set();
    function layer(unit) {
      if (layerOf.has(unit)) return layerOf.get(unit);
      if (visiting.has(unit)) return 0; // a cycle: break it here
      visiting.add(unit);
      var best = 0;
      unit.members.forEach(function (id) {
        byId[id].preds.forEach(function (p) {
          var from = unitOf(p);
          if (from !== unit) best = Math.max(best, layer(from) + 1);
        });
      });
      visiting.delete(unit);
      layerOf.set(unit, best);
      return best;
    }
    var columns = [];
    units.forEach(function (unit) {
      var l = layer(unit);
      (columns[l] = columns[l] || []).push(unit);
    });
    columns = columns.filter(Boolean);
    function sweep(forward) {
      var order = forward ? columns : columns.slice().reverse();
      for (var c = 1; c < order.length; c++) {
        var prev = new Map();
        order[c - 1].forEach(function (u, i) { prev.set(u, i); });
        var score = new Map();
        order[c].forEach(function (u, i) {
          var near = [];
          u.members.forEach(function (id) {
            (forward ? byId[id].preds : byId[id].succs).forEach(function (o) {
              if (prev.has(unitOf(o))) near.push(prev.get(unitOf(o)));
            });
          });
          score.set(u, near.length ? near.reduce(function (a, b) { return a + b; }, 0) / near.length : i);
        });
        order[c].sort(function (a, b) { return score.get(a) - score.get(b); });
      }
    }
    sweep(true);
    sweep(false);
    sweep(true);
    return columns;
  }

  /** A box's text: a title, a kind line, and for a stack its first members. */
  function linesOf(unit, byId) {
    var first = byId[unit.members[0]].node;
    if (unit.members.length > 1) {
      var texts = unit.members.map(function (id) { return nodeText(byId[id].node); });
      var shown = texts.slice(0, SHOWN).map(function (t) { return t.slice(t.lastIndexOf('/') + 1); });
      if (texts.length > SHOWN) shown.push(JA ? 'ほか ' + (texts.length - SHOWN) + '件' : '+' + (texts.length - SHOWN) + ' more');
      return { title: shorten(lastParts(unit.label || window.LivePaperGraphFigure.stackName(texts)) +
        ' (' + texts.length + ')'),
        kind: KIND_LINE[first.kind] || 'Node', rest: shown.map(shorten) };
    }
    var hash = nodeHash(first);
    var kind = (KIND_LINE[first.kind] || 'Node') + (first.script ? (JA ? ' · スクリプト' : ' · Script') : '') +
      (hash && first.kind !== 'claim' ? ' · ' + hash.slice(hash.indexOf(':') + 1).slice(0, 6) : '');
    return { title: shorten(nodeText(first)), kind: kind, rest: [] };
  }

  /** Each unit's box ({text, x, y, w, h}) and the drawing's size. */
  function place(columns, byId) {
    var geometry = new Map();
    var x = PAD;
    var columnX = [];
    columns.forEach(function (column, c) {
      var width = 0;
      column.forEach(function (unit) {
        var text = linesOf(unit, byId);
        var widest = Math.max(text.title.length * TITLE_PX, text.kind.length * LINE_PX,
          Math.max.apply(null, [0].concat(text.rest.map(function (r) { return r.length * LINE_PX; }))));
        var w = Math.max(150, Math.min(360, Math.ceil(widest * 0.6) + 2 * PAD));
        var top = unit.members.length > 1 ? BADGE_ROOM : 0;
        geometry.set(unit, { text: text, w: w, top: top, h: 2 * PAD + top + LINE_H * (2 + text.rest.length) });
        width = Math.max(width, w);
      });
      columnX[c] = x;
      x += width + COL_GAP;
    });
    var heights = columns.map(function (column) {
      return column.reduce(function (sum, u) { return sum + geometry.get(u).h; }, 0) +
        ROW_GAP * (column.length - 1);
    });
    var stacked = columns.some(function (column) {
      return column.some(function (u) { return u.members.length > 1; });
    });
    var over = stacked ? BADGE_OVER : 0;
    var height = Math.max.apply(null, heights) + 2 * PAD + over;
    columns.forEach(function (column, c) {
      var y = PAD + over + (height - 2 * PAD - over - heights[c]) / 2;
      column.forEach(function (unit) {
        var g = geometry.get(unit);
        g.x = columnX[c];
        g.y = y;
        y += g.h + ROW_GAP;
      });
    });
    return { geometry: geometry, width: x - COL_GAP + PAD, height: height };
  }

  function svgOf(units, byId, placed) {
    var geometry = placed.geometry;
    var parts = [];
    var drawn = new Set();
    units.forEach(function (unit) {
      var from = geometry.get(unit);
      unit.members.forEach(function (id) {
        byId[id].succs.forEach(function (s) {
          var target = byId[s].unit;
          var key = unit.id + '>' + target.id;
          if (target === unit || drawn.has(key)) return;
          drawn.add(key);
          var to = geometry.get(target);
          var x1 = from.x + from.w, y1 = from.y + from.h / 2, x2 = to.x, y2 = to.y + to.h / 2;
          var bend = Math.max(24, (x2 - x1) / 2);
          parts.push('<path d="M' + x1 + ' ' + y1 + ' C' + (x1 + bend) + ' ' + y1 + ' ' + (x2 - bend) + ' ' +
            y2 + ' ' + (x2 - 6) + ' ' + y2 + '" fill="none" stroke="#8c959f" stroke-width="1.2" ' +
            'marker-end="url(#lp-arrow)"/>');
        });
      });
    });
    units.forEach(function (unit) {
      var g = geometry.get(unit);
      var node = byId[unit.members[0]].node;
      // node.present: what holds now of the claim itself (evidence/_present_packet.py).
      var failed = node.present === 'changed' || node.present === 'mismatch' ||
        unit.members.some(function (id) { return byId[id].node.failure; });
      var kind = node.present && node.present !== 'unchanged' ? 'other' : node.kind;
      var stroke = failed ? '#cf222e' : (STROKE[kind] || STROKE.other);
      var fill = failed ? '#ffebe9' : (FILL[kind] || FILL.other);
      var cx = g.x + g.w / 2;
      if (unit.members.length > 1) {
        // A second sheet behind: this box stands for several files.
        parts.push('<rect x="' + (g.x + 4) + '" y="' + (g.y - 4) + '" width="' + g.w + '" height="' + g.h +
          '" rx="6" fill="' + fill + '" stroke="' + stroke + '" stroke-width="1"/>');
      }
      parts.push('<rect x="' + g.x + '" y="' + g.y + '" width="' + g.w + '" height="' + g.h + '" rx="6" fill="' +
        fill + '" stroke="' + stroke + '" stroke-width="' + (node.kind === 'claim' ? 2 : 1.2) + '"/>');
      var ty = g.y + g.top + PAD + 12;
      parts.push('<text x="' + cx + '" y="' + ty + '" font-size="' + TITLE_PX +
        '" font-weight="600" text-anchor="middle" fill="#1f2328">' + escapeXml(g.text.title) + '</text>');
      parts.push('<text x="' + cx + '" y="' + (ty + LINE_H) + '" font-size="' + LINE_PX +
        '" text-anchor="middle" fill="#57606a">' + escapeXml(g.text.kind) + '</text>');
      g.text.rest.forEach(function (line, i) {
        parts.push('<text x="' + cx + '" y="' + (ty + LINE_H * (i + 2)) + '" font-size="' + LINE_PX +
          '" text-anchor="middle" fill="#1f2328">' + escapeXml(line) + '</text>');
      });
    });
    return '<svg xmlns="http://www.w3.org/2000/svg" width="' + placed.width + '" height="' + placed.height +
      '" viewBox="0 0 ' + placed.width + ' ' + placed.height +
      '" font-family="system-ui, -apple-system, Segoe UI, sans-serif">' +
      '<defs><marker id="lp-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" ' +
      'orient="auto"><path d="M0 0 L8 4 L0 8 z" fill="#8c959f"/></marker></defs>' +
      '<rect width="100%" height="100%" fill="#ffffff"/>' + parts.join('') + '</svg>';
  }

  /** A drawing of *graph* ({nodes, edges}, contract node fields), or null. */
  function layout(graph) {
    var nodes = (graph && Array.isArray(graph.nodes) ? graph.nodes : []).filter(function (n) {
      return n && typeof n.id === 'string';
    });
    if (!nodes.length) return null;
    var byId = {};
    nodes.forEach(function (n, i) { byId[n.id] = { node: n, index: i, preds: [], succs: [] }; });
    (graph.edges || []).forEach(function (e) {
      if (!e || !byId[e.source] || !byId[e.target] || e.source === e.target) return;
      byId[e.source].succs.push(e.target);
      byId[e.target].preds.push(e.source);
    });
    var units = unitsOf(nodes, byId);
    var placed = place(columnsOf(units, byId), byId);
    var drawingNodes = [];
    var stacks = [];
    units.forEach(function (unit) {
      var g = placed.geometry.get(unit);
      var box = [g.x, g.y, g.w, g.h];
      if (unit.members.length > 1) stacks.push({ id: unit.id, box: box, members: unit.members.slice() });
      unit.members.forEach(function (id) {
        var info = byId[id];
        var entry = { id: id, index: info.index, box: box, label: nodeLabel(info.node) };
        if (unit.members.length > 1) {
          entry.stack = unit.id;
          entry.text = nodeText(info.node);
          entry.hash = nodeHash(info.node);
        }
        drawingNodes.push(entry);
      });
    });
    return {
      src: 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svgOf(units, byId, placed)),
      width: placed.width,
      height: placed.height,
      engine: 'live-paper layout',
      nodes: drawingNodes,
      stacks: stacks,
    };
  }

  window.LivePaperGraphFigure = Object.assign(window.LivePaperGraphFigure || {},
    { layout: layout, groupSiblings: groupSiblings });
})();
