/* scitex-live-paper / M1 DAG navigator
 *
 * - Initialises vendored mermaid (UMD global `mermaid`) and renders
 *   the <pre class="mermaid"> source block on DOMContentLoaded.
 * - After mermaid finishes painting, walks the rendered <g class="node">
 *   elements and tags each with a data-lp-node-kind attribute derived
 *   from its label prefix (the node taxonomy: Source / Input /
 *   Processing / Output / Claim). The renderer does NOT redefine that
 *   taxonomy — it just looks at the label text mermaid drew.
 * - Wires clicks:
 *     - Claim node  → dispatch `live-paper:claim` CustomEvent
 *                     (same channel as the PDF viewer / sidebar) and
 *                     navigate to `<claims_url>#claim=<id>`.
 *     - Source / Processing node → open the small in-page overlay
 *                     with the script path + hash from the embedded
 *                     provenance map.
 * - A claim's evidence graph page is not drawn here: it shows the evidence
 *   provider's drawing (contract 1.4.0, #lp-graph-drawing) through
 *   graph-figure.js (a classic script the page loads first), one button per
 *   node opening the same overlay.
 */

const graphTheme = new URLSearchParams(window.location.search).get("theme");
if (graphTheme === "light" || graphTheme === "dark") {
  document.documentElement.dataset.theme = graphTheme;
}

const PROVENANCE = (() => {
  const el = document.getElementById('lp-provenance-map');
  if (!el) return {};
  try {
    return JSON.parse(el.textContent || '{}');
  } catch {
    return {};
  }
})();

// Label prefix → kind. Matches the DAG node-class taxonomy.
const KIND_PREFIXES = [
  ['claim', 'Claim'],
  ['source', 'Source'],
  ['processing', 'Processing'],
  ['input', 'Input'],
  ['output', 'Output'],
];

const FAILURE_MARK = '⚠';

// This page's words in its own language (<html lang>); English is the source.
const JA = {
  'Node': '経路の項目', 'Claim': '数値', 'Source script': '元のスクリプト', 'Processing script': '処理のスクリプト',
  'Processing run': '処理', 'Input file': '入力ファイル', 'Output file': '出力ファイル',
  'Script': 'スクリプト', 'Script or run': 'スクリプトか処理', 'File': 'ファイル', 'Label': '名前', 'Hash': '指紋（ハッシュ）',
  'Evidence broke here': '根拠が途切れた場所', 'Minimal evidence graph': '根拠の経路',
  '(unknown)': '（不明）', '(no hash recorded)': '（指紋の記録なし）', '(unlabeled)': '（名前なし）',
  'Evidence graph viewport': '根拠の経路の図', 'Zoom in': '拡大', 'Zoom out': '縮小', 'Fit': '全体を表示',
  'Ctrl + / − / 0 to zoom · right-click for more': 'Ctrl と +・−・0 で拡大と縮小。右クリックでほかの操作',
  'Expand all stacks': 'まとまりをすべて開く', 'Collapse all': 'すべて閉じる',
  'Download SVG': 'SVG をダウンロード', 'Download PNG': 'PNG をダウンロード',
};
const word = (text) => (/^ja/i.test(document.documentElement?.lang || '') ? JA[text] ?? text : text);

function kindFromLabel(label) {
  if (!label) return null;
  const head = label.split(/<br\/?>|\n| · /, 1)[0].trim().toLowerCase();
  for (const [kind, prefix] of KIND_PREFIXES) {
    if (head === prefix.toLowerCase()) return kind;
  }
  return null;
}

function labelTextOfNode(node) {
  // mermaid 10.x renders text inside <foreignObject> spans OR <text>
  // tspans depending on theme. Concatenate either to recover the label.
  // Line breaks MUST survive: kindFromLabel keys on the first line, and
  // htmlLabels render <br/> as an element textContent drops
  // ("Inputdata/x" instead of "Input\ndata/x").
  const fo = node.querySelector('foreignObject');
  if (fo && fo.textContent) {
    const tmp = document.createElement('div');
    tmp.innerHTML = fo.innerHTML.replace(/<br\s*\/?>/gi, '\n');
    return tmp.textContent || '';
  }
  const spans = node.querySelectorAll('text tspan');
  if (spans.length) return Array.from(spans, (s) => s.textContent || '').join('\n');
  const ts = node.querySelector('text');
  return ts ? ts.textContent || '' : '';
}

function payloadFromLabel(label) {
  // Lines are mermaid-escaped <br/> separated. The second line carries
  // the renderer's per-kind payload: source script for Source /
  // Processing, claim_id for Claim, etc.
  // A failing node's label ends with a "⚠ KIND" marker (evidence
  // contract 1.1.0); it is display-only, never part of the payload.
  const parts = label.split(FAILURE_MARK, 1)[0].split(/<br\/?>|\n/).map((s) => s.trim());
  return parts.slice(1).filter(Boolean).join(' ');
}

function failureFromLabel(label) {
  const at = (label || '').indexOf(FAILURE_MARK);
  if (at < 0) return null;
  return label.slice(at + FAILURE_MARK.length).split(/<br\/?>|\n/, 1)[0].trim() || null;
}

function emitClaimEvent(id) {
  window.dispatchEvent(
    new CustomEvent('live-paper:claim', { detail: { id } })
  );
}

function openOverlay({ title, items }) {
  const overlay = document.getElementById('lp-dag-overlay');
  if (!overlay) return;
  const titleEl = overlay.querySelector('.lp-dag-overlay-title');
  const dl = overlay.querySelector('.lp-dag-overlay-detail');
  if (titleEl) titleEl.textContent = word(title || 'Node');
  if (dl) {
    dl.innerHTML = '';
    for (const [key, value] of items) {
      const dt = document.createElement('dt');
      dt.textContent = word(key);
      const dd = document.createElement('dd');
      const code = document.createElement('code');
      code.textContent = word(value);
      dd.appendChild(code);
      dl.appendChild(dt);
      dl.appendChild(dd);
    }
  }
  overlay.removeAttribute('hidden');
}

function closeOverlay() {
  const overlay = document.getElementById('lp-dag-overlay');
  if (overlay) overlay.setAttribute('hidden', '');
}

function nodeClickHandler(kind, payload, shell, failure = null) {
  const broke = failure ? [['Evidence broke here', failure]] : [];
  return (ev) => {
    ev.preventDefault();
    if (kind === 'claim' && payload) {
      emitClaimEvent(payload);
      const claimsUrl = shell.dataset.claimsUrl || 'claims.html';
      // Same `#claim=<id>` protocol the viewer / sidebar speak.
      window.location.href = `${claimsUrl}#claim=${encodeURIComponent(payload)}`;
      return;
    }
    if (kind === 'source' || kind === 'processing') {
      const hash = PROVENANCE[payload];
      openOverlay({
        title: kind === 'source' ? 'Source script' : 'Processing script',
        items: [
          ['Script', payload || '(unknown)'],
          ['Hash', hash || '(no hash recorded)'],
          ...broke,
        ],
      });
      return;
    }
    if (kind === 'input' || kind === 'output') {
      // Per-claim evidence graphs embed {file label: hash} for files.
      const hash = PROVENANCE[payload];
      openOverlay({
        title: kind === 'input' ? 'Input file' : 'Output file',
        items: [
          ['File', payload || '(unknown)'],
          ['Hash', hash || '(no hash recorded)'],
          ...broke,
        ],
      });
      return;
    }
    // Unknown kinds: show label only.
    openOverlay({ title: 'Node', items: [['Label', payload || '(unlabeled)'], ...broke] });
  };
}

function decorateNodes(shell) {
  const nodes = document.querySelectorAll('g.node');
  nodes.forEach((node) => {
    const label = labelTextOfNode(node);
    const kind = kindFromLabel(label);
    if (!kind) return;
    node.setAttribute('data-lp-node-kind', kind);
    const payload = payloadFromLabel(label);
    const failure = failureFromLabel(label);
    if (failure) node.setAttribute('data-lp-failure', failure.toLowerCase());
    node.addEventListener('click', nodeClickHandler(kind, payload, shell, failure));
    node.style.cursor = 'pointer';
  });
}

function jsonScript(id) {
  const el = document.getElementById(id);
  if (!el) return null;
  try {
    return JSON.parse(el.textContent || 'null');
  } catch {
    return null;
  }
}

const NODE_TITLES = {
  claim: 'Claim', process: 'Processing run', input: 'Input file', output: 'Output file',
};

/** Show the provider's drawing of a claim graph with one button per node. */
function mountDrawing(holder, drawing, nodes) {
  const byId = new Map((nodes || []).map((n) => [n.id, n]));
  const figure = window.LivePaperGraphFigure.build(drawing, {
    alt: word('Minimal evidence graph'),
    onSelect(node, button) {
      window.LivePaperGraphFigure.press(figure.buttons, button);
      const info = byId.get(node.id) || {};
      const items = [[info.kind === 'process' ? 'Script or run' : 'Label', info.text || '(unlabeled)']];
      if (info.kind !== 'claim') items.push(['Hash', info.hash || '(no hash recorded)']);
      if (info.failure) items.push(['Evidence broke here', info.failure]);
      openOverlay({ title: NODE_TITLES[info.kind] || 'Node', items });
    },
  });
  figure.buttons.forEach((button) => {
    const info = byId.get(button.dataset.nodeId);
    if (!info) return;
    button.setAttribute('data-lp-node-kind', info.kind);
    if (info.failure) button.setAttribute('data-lp-failure', info.failure.toLowerCase());
    // The view opens on the claim (graph-controls.js), however narrow the screen.
    if (info.kind === 'claim') button.dataset.graphFocus = '';
  });
  holder.replaceChildren(figure.root);
}

/**
 * A soft fade on a side of the graph's viewport with more of the graph
 * beyond it (the view opens on the claim, so often on the left): a hint to
 * scroll, no buttons. Kept current as the view scrolls, zooms or resizes.
 */
function fadeEdges(view) {
  const update = () => {
    // A margin, not a node: a few px of drawing beyond an edge is no "more".
    const left = view.scrollLeft > 24;
    const right = view.scrollLeft + view.clientWidth < view.scrollWidth - 24;
    view.toggleAttribute('data-more-left', left);
    view.toggleAttribute('data-more-right', right);
    const mask = left || right
      ? `linear-gradient(to right, ${left ? 'transparent, #000 48px' : '#000'}, ` +
        `${right ? '#000 calc(100% - 48px), transparent' : '#000'})`
      : '';
    view.style.maskImage = mask;
    view.style.webkitMaskImage = mask;
  };
  view.addEventListener('scroll', update, { passive: true });
  new ResizeObserver(update).observe(view);
  const figure = view.querySelector('.lp-graph-figure');
  if (figure) new ResizeObserver(update).observe(figure);
  update();
}

async function bootstrap() {
  const shell = document.querySelector('.lp-dag-shell');
  if (!shell) return;

  // The provider's drawing (contract 1.4.0), else one drawn here from the
  // graph's data (1.5.0 sends data only; graph-layout.js).
  const data = jsonScript('lp-graph-data');
  const drawing = jsonScript('lp-graph-drawing') ||
    (data && window.LivePaperGraphFigure?.layout ? window.LivePaperGraphFigure.layout(data) : null);
  const holder = shell.querySelector('#lp-dag-source');
  if (drawing && holder && window.LivePaperGraphFigure) {
    mountDrawing(holder, drawing, jsonScript('lp-graph-nodes'));
  }

  if (typeof mermaid !== 'undefined' && mermaid?.initialize) {
    // Labels are SVG text, as in the reader: an HTML label could load a picture
    // from elsewhere. `secure`: the graph's own text cannot switch that back on.
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: 'strict',
      htmlLabels: false,
      flowchart: { htmlLabels: false },
      secure: ['secure', 'securityLevel', 'startOnLoad', 'maxTextSize', 'htmlLabels', 'flowchart', 'themeCSS'],
    });
    try {
      await mermaid.run({ querySelector: 'pre.mermaid' });
    } catch (err) {
      console.error('mermaid render failed:', err);
    }
  }

  decorateNodes(shell);

  const graph = shell.querySelector("#lp-dag-source");
  if (graph?.querySelector("svg, img.lp-graph-image") && shell.dataset.graphControlsUrl) {
    try {
      const { graphControls } = await import(new URL(shell.dataset.graphControlsUrl, document.baseURI));
      if (shell.dataset.hostCoverUrl) {
        // Leave room for a host's dock over the bottom of the window (dag.css).
        const { keepClearOfHost } = await import(new URL(shell.dataset.hostCoverUrl, document.baseURI));
        keepClearOfHost(shell);
      }
      graph.setAttribute("data-graph-interactive", "");
      graph.before(graphControls(graph, undefined, word));
      fadeEdges(graph);
      requestAnimationFrame(() => graph.dispatchEvent(new Event("lp-graph-focus")));
    } catch (error) {
      console.warn("Evidence graph controls unavailable:", error);
    }
  }

  const closeBtn = document.querySelector('.lp-dag-overlay-close');
  if (closeBtn) closeBtn.addEventListener('click', closeOverlay);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', bootstrap);
} else {
  bootstrap();
}

export {
  bootstrap,
  decorateNodes,
  kindFromLabel,
  payloadFromLabel,
};
