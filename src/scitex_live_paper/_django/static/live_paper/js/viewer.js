import { useSharedScopedZoom } from "../../../../_renderer/assets/graph-controls.js";
// The paper's version goes after the project picker in the SDK header's
// project slot: the same companion the static pages load (one source).
import "../../../../_renderer/assets/sdk-header-slot.js";
// Live-paper SPA viewer — thin orchestrator. Loads PDF.js, runs the
// boot RPCs (ping + bundle-info + claims), mounts the PDFViewer +
// claims sidebar. The actual rendering / sidebar / re-verify logic
// lives in sibling modules so each file stays focused.
//
// Module layout (under _django/static/live_paper/js/):
//   - viewer.js          (this file — orchestrator, public global)
//   - pdf-viewer.js      (PDFViewer class + claim-anchor overlays)
//   - claim-overlays.js  (anchor bbox -> overlay regions, port attrs)
//   - port-events.js     (evidence-request bus + popup chrome)
//   - event-log.js       (overlay event-log sidecar for archive replay)
//   - claims-sidebar.js  (sidebar + per-claim Re-verify)
//   - reverify-all.js    (bulk Re-verify-all button)
//   - _utils.js          (shared helpers)
//
// Vanilla ES modules — no Vite / TS build needed. The HTML templates
// load this file with `type="module"` so dynamic + static imports
// work without ceremony.

import {
  normalizeBase,
  withBundleContext,
  fetchJson,
  fetchOrNull,
  setStatus,
  ensurePdfContainer,
  ensureClaimsSidebar,
  renderError,
} from "./_utils.js";
import { bindShare, openSharedClaim } from "./share.js";
import { bindPdfDownloads } from "./pdf-downloads.js";
import { bindMenus } from "./menus.js";
import { bindDownloadSizes } from "./download-sizes.js";
import { PDFViewer, toOverlay } from "./pdf-viewer.js";
import { claimDocument } from "./claim-overlays.js";
import { bindDocumentSwitch } from "./document-switch.js";
import { bindPdfContextMenu } from "./pdf-context-menu.js";
import { closeClaimDetail, invalidateEvidenceGraphs, renderCitationDetail, renderClaimDetail } from "./claim-details.js";
import { bindTabs, renderClaimsSidebar } from "./claims-sidebar.js";
import { renderReReviewBadge } from "./re-review-badge.js";
import { bindPortEvents } from "./port-events.js";
import { createEventLog, bindEventLog } from "./event-log.js";
import { fetchComments, showComments } from "./comments.js";
import { isMissingPaper, renderEmptyState } from "./empty-state.js";
import { hideLoading } from "./_utils.js";
import { loadReviewPacket, renderTraceSummary } from "./trace-banner.js";
import { applyPresent, startPresent } from "./present.js";
import { claimsInText, isGone, numbersInText } from "./claims-in-text.js";
import { bindClaimDeepLinks, createClaimEvidence } from "./claim-navigation.js";
import { applyClaimLegend } from "./claim-legend.js";
import {
  bindManuscriptFormats,
  bindPdfTheme,
  bindReaderLayout,
  hideEvidenceDrawer,
  isNarrowReader,
  movePickerIntoHeaderSlot,
  showEvidenceDrawer,
} from "./reader-layout.js";
import { showClaimCoverage } from "./claim-coverage.js";
import { bindClaimSupports } from "./claim-supports.js";
import { bindOpenInNewWindow, bindPdfEnlarge } from "./pdf-enlarge.js";
import { bindClaimsPane } from "./claims-pane.js";
import { bindFullScreenButton } from "./pdf-full-screen-button.js";
import { bindScrollImmersive } from "./immersive.js";
import { bindLiveStatus } from "./live-status.js";
import { localizeStatic, t } from "./i18n.js";
import { showLocalDays } from "./local-time.js";
import { renderSourceVersion } from "./source-version.js";

// PDF.js vendor bundle lives next to this module under staticfiles
// (live_paper/pdfjs/). Resolve it from `import.meta.url` — never from
// the API base: the API base moves with the mount point (standalone
// root vs hub /apps/live-paper/api/), while static files always sit
// beside this module. The old apiBase-relative join built
// /pdfjs/... (404) instead of /static/live_paper/pdfjs/....
const pdfjsUrl = new URL("../pdfjs/pdf.min.mjs", import.meta.url).href;
const pdfjsWorkerUrl = new URL(
  "../pdfjs/pdf.worker.min.mjs",
  import.meta.url
).href;

const root = document.getElementById("live-paper-root");
if (!root) {
  console.error("[live-paper] root element missing");
} else {
  boot(root);
}

async function boot(rootEl) {
  // Every drop-down menu closes on an outside press or Escape (menus.js).
  bindMenus(rootEl.ownerDocument);
  // The page's fixed words in the shell's language (i18n.js; <html lang>).
  localizeStatic(rootEl.ownerDocument);
  // Days and times in the reader's own zone (local-time.js).
  showLocalDays(rootEl.ownerDocument);
  if (rootEl.dataset.scopedZoomUrl) {
    try {
      const { bindScopedZoom } = await import(rootEl.dataset.scopedZoomUrl);
      useSharedScopedZoom(bindScopedZoom);
    } catch (error) {
      console.warn("[live-paper] shared scoped zoom is unavailable", error);
    }
  }
  const apiBase = normalizeBase(rootEl.getAttribute("data-api-base") || "/api/");
  // Project picker into the canonical AppHeader slot (stats
  // pattern): the header component mounts on DOMContentLoaded, which
  // runs after this module — move now if the slot exists, else once
  // when it appears.
  movePickerIntoHeaderSlot(rootEl);
  // Empty state first: the mount wrapper renders the shell with a
  // reason when no bundle resolved (HTTP 200, no RPCs to boot
  // against). Guidance now, viewer later.
  const emptyReason = rootEl.getAttribute("data-empty-reason") || "";
  if (emptyReason) {
    hideLoading(rootEl);
    renderEmptyState(rootEl, emptyReason);
    return;
  }
  bindReaderLayout(rootEl);
  bindClaimsPane(rootEl);
  bindPdfTheme(rootEl);
  // CCT 3000 overlay wiring: port bus serves evidence popups for
  // overlay regions; the event log records the session for the
  // archive sidecar (PDF + event-log). Both bind once at boot.
  bindPortEvents(rootEl, apiBase);
  const eventLog = createEventLog();
  bindEventLog(rootEl, eventLog);
  rootEl._livePaperEventLog = eventLog;
  // Everything the first page needs starts now, side by side, instead of one
  // round trip after another: the PDF itself, the PDF.js worker, the two
  // modules and the boot RPCs below.
  preloadPdf(withBundleContext(apiBase + "pdf?doc_type=manuscript"));
  const workerPort = startPdfWorker();
  const factoryUrl = rootEl.dataset.pdfFactory;
  const modules = Promise.all([
    factoryUrl ? import(factoryUrl) : Promise.reject(new Error("SDK PDF factory URL missing")),
    import(pdfjsUrl),
  ]);
  modules.catch(() => {});
  const pingRequest = fetchJson(apiBase + "ping");
  const dashboardRequest = fetchOrNull(apiBase + "dashboard");
  pingRequest.catch(() => {});
  dashboardRequest.catch(() => {});
  let pdfjs;
  let createPdfViewer;
  try {
    let factory;
    [factory, pdfjs] = await modules;
    ({ createPdfViewer } = factory);
    pdfjs.GlobalWorkerOptions.workerSrc = pdfjsWorkerUrl;
    if (workerPort && !pdfjs.GlobalWorkerOptions.workerPort) pdfjs.GlobalWorkerOptions.workerPort = workerPort;
  } catch (err) {
    console.error("[live-paper] PDF.js failed to load", err);
    renderError("PDF.js bundle not available at " + pdfjsUrl);
    return;
  }

  // Boot RPCs — prefer the merged `dashboard` endpoint (one round-trip
  // returning bundle-info + claims in one go). Falls back to the
  // 3-call path if dashboard isn't served by the backend yet (so SPA
  // bundles built after this PR keep working against develop snapshots
  // that haven't picked up `api/dashboard`).
  let bundleInfo = null;
  let claimsPayload = null;

  try {
    const ping = await pingRequest;
    if (!ping || ping.ok !== true) {
      throw new Error("ping returned non-ok: " + JSON.stringify(ping));
    }

    const dash = await dashboardRequest;
    if (dash && dash.bundle && dash.claims) {
      bundleInfo = dash.bundle;
      claimsPayload = dash.claims;
    } else {
      // Fallback: separate calls. Keeps old backends working + lets
      // the SPA boot in environments where the dashboard endpoint
      // isn't reachable (e.g. an early hub-side wrapper that hasn't
      // re-deployed).
      bundleInfo = await fetchJson(apiBase + "bundle-info");
      claimsPayload = await fetchJson(apiBase + "claims");
    }

    setStatus(bundleInfo);
    applyClaimLegend(rootEl, claimsPayload?.legend);
    // The bundle's legend wording is English: a Japanese reader keeps its own.
    const key = rootEl.querySelector(".lp-claim-legend");
    if (key) localizeStatic(key);
    // Only a stage the bundle states (state.yaml) marks the pages: an unstated
    // one is a default the reader is never told.
    rootEl.dataset.paperStage = bundleInfo.paper_state?.stage_stated ? bundleInfo.paper_state.stage : "";
    renderReReviewBadge(rootEl, bundleInfo);
    // Which version of the sources the paper shows (source-version.json).
    renderSourceVersion(rootEl, bundleInfo.source_version, numbersInText(claimsPayload));
    // Stash for the Archive action (archive.js reads it lazily at
    // click time, so the button renders even when boot RPCs fail).
    rootEl._livePaperBundle = bundleInfo;
  } catch (err) {
    console.error("[live-paper] boot RPCs failed", err);
    // Missing paper (unpinned bundle, resolver 404) gets guidance,
    // not a raw JSON dump — same empty state as the mount wrapper.
    if (isMissingPaper(String((err && err.message) || err))) {
      hideLoading(rootEl);
      renderEmptyState(rootEl, String((err && err.message) || err));
    } else {
      setStatus({ error: String(err) });
    }
  }

  // The provider's review packet: evidence state per claim, the banner's
  // state counters, and the reading / inspection orders the claim pane
  // navigates. The claims list shows claims needing inspection first.
  const { packet, failure: packetFailure } = bundleInfo
    ? await loadReviewPacket(apiBase) : { packet: null, failure: null };
  startPresent(claimsPayload?.claims);
  let shownPacket = [packet, packetFailure];
  const showSummary = () => renderTraceSummary(rootEl, apiBase, shownPacket[0], claimsPayload, shownPacket[1]);
  showSummary();
  const evidence = createClaimEvidence(claimsInText(claimsPayload?.claims), packet);
  // Claims no longer in the text come last: they are shown apart (claims-in-text.js).
  const gone = (claimsPayload?.claims ?? []).filter(isGone);
  if (claimsPayload) claimsPayload.claims = [...evidence.ordered, ...gone];
  const links = bindClaimDeepLinks([...evidence.reading, ...gone.map((claim) => claim.claim_id)], (id) => {
    navigateToClaim(id);
    showEvidenceDrawer(rootEl);
  });

  // Claims sidebar — best-effort; if the claims payload didn't land
  // (boot RPC raised), the PDF viewer still mounts.
  let sidebarOptions;
  if (claimsPayload) {
    try {
      sidebarOptions = renderClaimsSidebar(rootEl, claimsPayload, apiBase, evidence.index);
    } catch (err) {
      console.warn("[live-paper] claims sidebar render failed", err);
    }
  }

  /** The claim whose pane is on view, or undefined (another tab: it is drawn anew when it is opened). */
  function shownDetail() {
    return rootEl.querySelector("#lp-selection-panel:not([hidden]) .lp-claim-detail")?.dataset.claimId;
  }

  // What the live check finds goes into the counts, the tabs and the PDF marks alike.
  let paintMarks = null; // once the PDF viewer is there
  rootEl.addEventListener("live-paper:live-status", (event) => {
    const claims = claimsPayload?.claims ?? [];
    const open = shownDetail();
    const before = JSON.stringify(claims.find((claim) => claim.claim_id === open)?.present);
    applyPresent(claims, event.detail);
    const claim = claims.find((entry) => entry.claim_id === open);
    // The open pane says the same as the rest (its chain too, which has its files' own states).
    if (claim && (event.detail || JSON.stringify(claim.present) !== before)) showClaim(ensureClaimsSidebar(rootEl), claim, true);
    showSummary();
    rootEl.querySelector("#lp-all-claims-panel")?.dispatchEvent(new CustomEvent("live-paper:claims-changed"));
    paintMarks?.();
  });

  // Live verification: re-check every claim's source now and while open
  // (live-status.js); the banner and row chips change as the sources do.
  if (bundleInfo) {
    void bindLiveStatus(rootEl, apiBase, {
      triggers: bundleInfo.live_check_triggers,
      levels: bundleInfo.live_check_levels,
      nothingToCheck: numbersInText(claimsPayload) === 0,
    });
  }

  rootEl.addEventListener("live-paper:evidence-updated", async () => {
    invalidateEvidenceGraphs();
    // The HTML view was drawn on the server: drawn anew, it says what holds now.
    rootEl.querySelector("#lp-format-panel-html iframe[src]")?.contentWindow?.location.reload();
    const { packet: next, failure } = await loadReviewPacket(apiBase);
    if (next) evidence.update(next);
    // The open pane stays open, with what holds now.
    const open = claimsPayload?.claims?.find((claim) => claim.claim_id === shownDetail());
    if (open) showClaim(ensureClaimsSidebar(rootEl), open, true);
    else closeClaimDetail(ensureClaimsSidebar(rootEl));
    if (next || failure) {
      shownPacket = [next, failure];
      showSummary();
    }
  });

  // Explicit selections from the list, pane or links request PDF navigation.
  function navigateToClaim(id) {
    rootEl.dispatchEvent(new CustomEvent("live-paper:claim", { detail: { id, navigate: true } }));
  }

  // The bundle's PDFs: the manuscript and, when bundled, its supplement.
  const documents = bundleInfo?.documents ?? claimsPayload?.documents ?? [];
  const hasSupplement = documents.some((doc) => (doc?.doc_type ?? doc) === "supplementary");

  /** A claim's mark: in the shown document when it is printed there, else in
   * the document it is printed in (the viewer switches to it). A reader of the
   * HTML manuscript stays in it: the PDF opens only for another claim that the
   * HTML does not print. */
  function showClaimInText(claim, { opened }) {
    const inHtml = showInHtml(claim.claim_id);
    if (inHtml || (inHtml === false && opened)) return;
    const overlay = toOverlay(claim, claimDocument(claim, viewer.docType));
    if (!overlay) return;
    showPdf();
    void viewer.goToClaim(overlay);
  }

  function showClaim(sidebar, claim, refresh) {
    renderClaimDetail(sidebar, claim, apiBase, {
      refresh,
      // With a supplement the pane says which document the claim is in.
      documents: hasSupplement,
      evidence: {
        entry: evidence.index.get(claim.claim_id),
        readingOrder: evidence.reading,
        inspectionOrder: evidence.inspection,
        navigate: navigateToClaim,
      },
    });
  }

  rootEl.addEventListener("live-paper:selection-tab", (event) => {
    const sidebar = event.target;
    const id = sidebar.querySelector(".lp-claim-detail")?.dataset.claimId;
    const claim = claimsPayload?.claims?.find((entry) => entry.claim_id === id);
    if (claim) showClaim(sidebar, claim, true);
  });

  // The PDF and the claim list both open the evidence sidebar.
  rootEl.addEventListener("live-paper:claim", (event) => {
    const id = event && event.detail ? event.detail.id : null;
    const claims =
      claimsPayload && Array.isArray(claimsPayload.claims)
        ? claimsPayload.claims
        : [];
    const claim = claims.find((c) => c && c.claim_id === id);
    if (!claim) return;
    try {
      const sidebar = ensureClaimsSidebar(rootEl);
      if (event.detail?.preview &&
          (sidebar.dataset.pinnedClaim || !sidebar.querySelector("#lp-comments-panel").hidden)) return;
      if (!event.detail?.preview) {
        sidebar.removeAttribute("data-document-focused");
        sidebar.dataset.pinnedClaim = id;
        links.record(id);
      }
      if (event.detail?.navigate && !event.detail?.preview &&
          sidebar.querySelector(".lp-claim-detail")?.dataset.claimId === id) {
        showClaimInText(claim, { opened: true });
        return;
      }
      showClaim(sidebar, claim, !event.detail?.preview);
      if (event.detail?.navigate && !event.detail?.preview) showClaimInText(claim, { opened: false });
    } catch (err) {
      console.warn("[live-paper] anchor detail render failed", err);
    }
  });

  // Citation marks: the compile's per-citation verdicts, with each citation
  // claim (claims.json `citations`) taking over its key -- its state colours
  // the mark and its source view opens on click.
  const citationMeanings = claimsPayload?.citations?.meanings ?? {};
  const citationMarks = { ...(claimsPayload?.citation_verification ?? {}) };
  for (const item of claimsPayload?.citations?.items ?? []) {
    citationMarks[item.cite_key] = {
      ...(citationMarks[item.cite_key] ?? {}),
      status: item.status,
      citation_claim: item,
    };
  }
  rootEl.addEventListener("live-paper:citation", (event) => {
    const key = event?.detail?.key;
    if (!key || !Object.hasOwn(citationMarks, key)) return;
    renderCitationDetail(ensureClaimsSidebar(rootEl), key, citationMarks[key], apiBase, null, citationMeanings);
  });

  const pdfContainer = ensurePdfContainer(rootEl);
  const navigation = rootEl.querySelector("#live-paper-navigation");
  const { showPdf, showInHtml } = bindManuscriptFormats(rootEl, navigation);
  const viewer = new PDFViewer({
    ...sidebarOptions,
    showPdf,
    evidencePane: true,
    citationVerification: citationMarks,
    citationMeanings,
    onCitationSelect(key, citation, goToReference) {
      const sidebar = ensureClaimsSidebar(rootEl);
      showEvidenceDrawer(rootEl);
      renderCitationDetail(sidebar, key, citation, apiBase, goToReference, citationMeanings);
    },
    navigation: {
      container: navigation,
      // A narrow reader (phone) has no room for a page rail beside the
      // paper: start it minimized; the reader opens it from its toggle.
      initiallyOpen: !isNarrowReader(rootEl),
    },
    container: pdfContainer,
    pdfjs: pdfjs,
    createPdfViewer,
    workerSrc: pdfjsWorkerUrl,
    apiBase: apiBase,
  });
  // Overlay regions paint from the same claims payload as the
  // sidebar, so sidebar rows and PDF regions never disagree.
  if (claimsPayload && Array.isArray(claimsPayload.claims)) {
    paintMarks = () => viewer.setClaims(claimsInText(claimsPayload.claims));
    paintMarks();
  }
  bindDocumentSwitch(rootEl, pdfContainer, viewer, documents);
  // Comment badges + region markers (provider item 4):
  // best-effort — the viewer works fine with zero comments.
  try {
    viewer.setComments(await fetchComments(apiBase));
  } catch (err) {
    console.warn("[live-paper] comments boot fetch failed", err);
  }
  let commentTarget;
  function openComments(sidebar, { page, note, focus }) {
    const panel = sidebar.querySelector("#lp-comments-panel");
    const ready = showComments(panel, {
      apiBase,
      page,
      note,
      document: viewer.docType,
      claimId: sidebar.querySelector("#lp-selection-panel .lp-claim-detail")?.dataset.claimId,
      onComments: (comments) => viewer.setComments(comments),
    });
    if (focus) void ready.then(() => {
      if (!panel.hidden) panel.querySelector("textarea")?.focus();
    });
  }
  rootEl.addEventListener("live-paper:comments-tab", (event) => {
    openComments(event.target, commentTarget ?? { page: viewer.currentPage() });
  });
  const download = rootEl.querySelector("#live-paper-download-pdf");
  if (bundleInfo && download) {
    download.href = withBundleContext(apiBase + "pdf?download=1");
    bindPdfDownloads(rootEl, viewer.claims, download.href);
  }
  // This reader as ONE offline html file (endpoint beside apiBase, like
  // review.json); the server answers with the file as a download.
  const single = rootEl.querySelector("[data-single-file-download]");
  if (bundleInfo && single) {
    single.href = withBundleContext(
      new URL("../single-file.html", new URL(apiBase, location.href)).href,
    );
    // Without a number in the text it is a plain HTML view.
    if (numbersInText(claimsPayload) === 0) {
      single.title = t("This reader with the PDF (and its supplement), as one HTML file that opens offline");
      single.querySelector(".lp-download-label").textContent = t("HTML view (offline, one file)");
    }
    single.hidden = false;
  }
  // The evidence bundle as one zip, for verifiers (endpoint beside it too);
  // where no number names a source it holds no evidence, so it is not offered.
  const zip = rootEl.querySelector("[data-bundle-download]");
  const holdsEvidence = !claimsPayload || claimsInText(claimsPayload.claims).some((claim) =>
    claim.source_file || claim.source_session || evidence.index.has(claim.claim_id));
  if (bundleInfo && zip && holdsEvidence) {
    zip.href = withBundleContext(new URL("../bundle.zip", new URL(apiBase, location.href)).href);
    zip.hidden = false;
  }
  // A download chosen from the menu closes it, as the PDF exports do.
  for (const link of [single, zip]) {
    link?.addEventListener("click", () => {
      const menu = link.closest("details");
      if (menu) menu.open = false;
    });
  }
  // Each download's size on the button and in the menu (download-sizes.js).
  if (bundleInfo && download) bindDownloadSizes(rootEl, withBundleContext(apiBase + "download-sizes"));
  const menuUrl = rootEl.dataset.pdfContextMenu;
  if (menuUrl) {
    import(menuUrl).then(({ ContextMenu }) => {
      viewer.stopContextMenu = bindPdfContextMenu(ContextMenu, viewer, {
        revealSidebar: () => showEvidenceDrawer(rootEl),
        commentOnPage(page, note) {
          const sidebar = ensureClaimsSidebar(rootEl);
          showEvidenceDrawer(rootEl);
          const tab = sidebar.querySelector("#lp-comments-tab");
          if (tab.getAttribute("aria-selected") === "true") {
            openComments(sidebar, { page, note, focus: true });
          } else {
            commentTarget = { page, note, focus: true };
            tab.click();
            commentTarget = null;
          }
          tab.focus({ preventScroll: true });
        },
      });
    }).catch((error) => console.warn("[live-paper] PDF actions unavailable", error));
  }
  // Through the document queue, so a claim jump asked for while the first
  // document loads waits for it (pdf-viewer.js showDocument).
  if (await viewer.showDocument("manuscript")) {
    viewer.fullScreen = bindPdfEnlarge(rootEl, viewer);
    bindOpenInNewWindow(rootEl, viewer);
    bindFullScreenButton(rootEl, viewer);
    bindScrollImmersive(rootEl, () => isNarrowReader(rootEl));
    bindClaimSupports(rootEl, viewer, apiBase);
    void showClaimCoverage(apiBase, viewer, rootEl.querySelector("#live-paper-coverage"), {
      // On a phone the pane covers the paper: close it so the mark shows.
      locate(target) {
        if (isNarrowReader(rootEl)) hideEvidenceDrawer(rootEl);
        void viewer.goTo(target);
      },
    });
  }
  const shareStatus = bindShare(rootEl);
  openSharedClaim(rootEl, viewer.claims, shareStatus, (id) => {
    const claim = viewer.claims.find((entry) => entry.claim_id === id);
    if (claim) showClaimInText(claim, { opened: false });
  });
  if (new URL(location.href).searchParams.get("shared") !== "1") links.openFromHash();
}

/** Fetch the manuscript while the modules and boot RPCs load; PDF.js's own
 * request (same URL, same credentials mode) is then served from it. */
function preloadPdf(href) {
  const link = document.createElement("link");
  link.rel = "preload";
  link.as = "fetch";
  link.crossOrigin = "anonymous";
  link.href = href;
  document.head.append(link);
}

/** Start the PDF.js worker (a 1.3 MB module) now rather than on the first getDocument. */
function startPdfWorker() {
  try {
    return new Worker(pdfjsWorkerUrl, { type: "module" });
  } catch {
    return null; // PDF.js then starts its own worker from workerSrc
  }
}

// Legacy native-adapter global for existing standalone automation.
// New consumers use the generic public rich PDF provider, not this adapter.
window.LivePaperPDFViewer = PDFViewer;
