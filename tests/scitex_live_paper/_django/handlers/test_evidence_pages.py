"""Real mounted requests cannot turn report paths into storage authority."""

from __future__ import annotations

import copy
import gzip
import hashlib
import json
import os
import shutil
import struct
import sys
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pymupdf
import pytest
from django.test import Client, override_settings
from django.urls import include, path
from scitex_live_paper import BundleAccessDenied, BundleContext, BundleSource, mount
from scitex_live_paper._django._evidence_files import ResourceError, ResourceReader

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evidence"))
from _reference_provider import draw

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "bundle-min"


def make_report():
    report = {
        "schema": "scitex-live-paper.evidence-report",
        "schema_version": "1.2.0",
        "provider": {"name": "recorded-test-evidence", "version": "1"},
        "project_root": "/untrusted/report/root",
        "claims": [
            {
                "claim_id": "value",
                "location": {"file": "paper.tex", "line": 1},
                "state": "not_supported",
                "reason": "Recorded source value differs",
                "stated_text": "",
                "stated_value": 20,
                "source": {"file": "result.json", "locator": "/value", "value": 21},
                "graph": {
                    "nodes": [
                        {
                            "id": "output",
                            "kind": "output",
                            "label": "result.json",
                            "failure": {
                                "kind": "mismatched",
                                "detail": "20 differs from 21",
                            },
                        },
                        {"id": "claim", "kind": "claim", "label": "value"},
                    ],
                    "edges": [{"source": "output", "target": "claim"}],
                },
            }
        ],
    }
    graph = report["claims"][0]["graph"]
    graph["rendering"] = draw(graph["nodes"])  # the provider draws (contract 1.4.0)
    return report


@pytest.fixture
def evidence_host(tmp_path):
    roots, reports, contexts, calls = {}, {}, {}, []
    navigation = {}
    for name in ("alice", "bob"):
        root = tmp_path / name
        shutil.copytree(FIXTURE, root)
        (root / "paper.tex").write_text(
            r"\vclaim{value} <img src=x onerror=alert(1)> "
            + name
            + " private manuscript\n"
        )
        report = make_report()
        roots[name], reports[name] = root, report
        contexts[name] = BundleContext(
            source=BundleSource.from_directory(root),
            evidence_report=report,
            resource_root=root,
            api_base="/mounted/paper/api/",
        )

    def resolver(request, **_kwargs):
        name = request.GET.get("project")
        calls.append((name, request.path))
        if (
            name not in contexts
            or request.headers.get("Authorization") != "Bearer " + name
        ):
            raise BundleAccessDenied("Project is not accessible")
        request.live_paper_evidence_links = navigation.get(name)
        return contexts[name]

    urlconf = type(
        "EvidenceHostURLConf",
        (),
        {
            "urlpatterns": [path("mounted/paper/", include(mount(resolver=resolver)))],
        },
    )
    with override_settings(
        ROOT_URLCONF=urlconf, ALLOWED_HOSTS=["testserver", "127.0.0.1"]
    ):
        yield SimpleNamespace(
            client=Client(HTTP_AUTHORIZATION="Bearer alice"),
            roots=roots,
            reports=reports,
            contexts=contexts,
            calls=calls,
            urlconf=urlconf,
            navigation=navigation,
        )


def with_files(host, *failed):
    """Give every claim of Alice's paper a file that is there, as its record names it.

    The reader reads the files behind each number again; without one nothing is
    green. *failed*: claims the provider's record says do not hold.
    """
    root, report = host.roots["alice"], host.reports["alice"]
    data = b"n\n5\n"
    (root / "data").mkdir(exist_ok=True)
    (root / "data" / "record.csv").write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    registry = root / "claims.json"
    record = json.loads(registry.read_text())
    entries = {entry["claim_id"]: entry for entry in report["claims"]}
    for claim in record["claims"]:
        name = claim["claim_id"]
        entry = entries.get(name)
        if entry is not None and entry["state"] != "supported":
            continue
        claim.update(source_file="data/record.csv", source_hash=digest)
        if entry is None:
            entry = {"claim_id": name, "location": {"file": "paper.tex", "line": 1}, "reason": "Read again."}
            report["claims"].append(entry)
        entry["state"] = "not_supported" if name in failed else "supported"
        if claim.get("status") == "registered":  # its file is known, its number was not compared
            entry["verification"] = {"verdict": "verified", "achieved_level": 1}
        entry["graph"] = {
            "nodes": [
                {"id": "f", "kind": "output", "label": "data/record.csv", "hash": digest},
                {"id": "c", "kind": "claim", "label": name},
            ],
            "edges": [{"source": "f", "target": "c"}],
        }
    registry.write_text(json.dumps(record))


def get(host, endpoint="paper.html", **query):
    return host.client.get("/mounted/paper/" + endpoint, {"project": "alice", **query})


class Resources(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.urls = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        key = "src" if tag == "script" else "href" if tag == "link" else None
        if key and key in attrs:
            self.urls.append(attrs[key])


def test_manuscript_uses_trusted_root_escapes_text_and_preserves_values(evidence_host):
    # Arrange
    before = copy.deepcopy(evidence_host.reports)
    # Act
    response = get(evidence_host)
    html = response.content.decode()
    # Assert
    assert (
        response.status_code,
        "alice private manuscript" in html,
        "bob private manuscript" not in html,
        "&lt;img src=x onerror=alert(1)&gt;" in html and "<img src=x" not in html,
        'data-support="not_supported"' in html,
        "\\vclaim{value}" not in html,
        ">20<" in html and '"value": 21' in html,
        evidence_host.reports == before,
        response["Cache-Control"],
        "script-src 'self'" in response["Content-Security-Policy"],
    ) == (200, True, True, True, True, True, True, True, "private, no-store", True)


def test_all_page_assets_and_review_graph_links_keep_host_selectors(evidence_host):
    # Arrange
    resources = []
    # Act
    response = get(evidence_host, working_dir="manuscript with spaces", embed="1")
    urls = Resources(response.content.decode()).urls
    for url in urls:
        query = parse_qs(urlsplit(url).query)
        asset = evidence_host.client.get(url)
        resources.append(
            (
                query["project"],
                query["working_dir"],
                asset.status_code,
                asset["X-Content-Type-Options"],
                asset["Cache-Control"],
            )
        )
    review = get(
        evidence_host, "review.json", working_dir="manuscript with spaces"
    ).json()
    entry = review["needs_inspection"][0]
    graph = evidence_host.client.get(entry["graph_url"])
    text = get(evidence_host, "review.txt").content
    # Assert
    assert (
        len(urls) >= 8,
        resources
        == [
            (["alice"], ["manuscript with spaces"], 200, "nosniff", "private, no-store")
        ]
        * len(urls),
        review["project_root"],
        entry["stated_value"],
        entry["source"]["value"],
        graph.status_code,
        b"Where the evidence broke" in graph.content,
        b"project=alice" in graph.content and b"paper.html" in graph.content,
        b"Recorded source value differs" in text,
    ) == (True, True, ".", 20, 21, 200, True, True, True)


def test_graph_page_shows_the_claims_value_as_the_reader_pane_does(evidence_host):
    # Arrange: the report records the unrounded value; the bundle's claim, as
    # the manuscript states it, is 0.62 (what the reader's pane shows).
    evidence_host.reports["alice"]["claims"][0]["stated_value"] = 0.6246690245170765
    registry = evidence_host.roots["alice"] / "claims.json"
    claims = json.loads(registry.read_text())
    claims["claims"].append(
        {
            "claim_id": "value",
            "file_path": "paper.tex",
            "claim_type": "value",
            "claim_value": "0.62",
        }
    )
    registry.write_text(json.dumps(claims))

    # Act
    html = get(evidence_host, "graph.html", claim_id="value").content.decode()

    # Assert
    headline = html.split('class="lp-claim-evidence-headline">', 1)[1].split("<", 1)[0]
    assert (headline.strip().startswith("0.62"), "0.6246690245170765" in html) == (
        True,
        False,
    )


def test_claim_json_reuses_review_packet_entry(evidence_host):
    # Arrange
    packet = get(
        evidence_host, "review.json", working_dir="manuscript with spaces"
    ).json()
    entry = packet["needs_inspection"][0]
    # Act
    response = get(
        evidence_host,
        "claim.json",
        claim_id=entry["claim_id"],
        working_dir="manuscript with spaces",
    )
    omitted = get(evidence_host, "claim.json")
    missing = get(evidence_host, "claim.json", claim_id="unknown")
    claim = response.json()["claim"]
    # The claim's own entry also carries the drawing that review.json leaves out.
    drawing = claim["graph"].pop("rendering")
    # Assert
    assert (
        response.status_code,
        response["Content-Type"],
        response["Cache-Control"],
        {**response.json(), "claim": claim},
        drawing["media_type"],
        "rendering" in entry["graph"],
        omitted.status_code,
        missing.status_code,
        missing.json(),
    ) == (
        200,
        "application/json",
        "private, no-store",
        {
            "schema": packet["schema"],
            "schema_version": packet["schema_version"],
            "claim": entry,
        },
        "image/svg+xml",
        False,
        400,
        404,
        {"error": "claim_not_found"},
    )


@pytest.mark.parametrize(
    "endpoint",
    [
        "paper.html",
        "graph.html",
        "review.json",
        "review.txt",
        "claim.json",
        "preview.json",
        "assets",
    ],
)
def test_every_page_and_asset_runs_host_authorization(evidence_host, endpoint):
    # Arrange
    before = len(evidence_host.calls)
    # Act
    response = get(
        evidence_host, endpoint, project="bob", claim_id="value", name="assets/paper.js"
    )
    # Assert
    assert (
        response.status_code,
        len(evidence_host.calls) - before,
        b"private manuscript" not in response.content,
    ) == (403, 1, True)


@pytest.mark.parametrize(
    "name",
    ["../bob/paper.tex", "/etc/passwd", "assets/../paper.tex", "assets/author.html"],
)
def test_asset_endpoint_never_serves_report_or_author_paths(evidence_host, name):
    # Arrange
    endpoint = "assets"
    # Act
    response = get(evidence_host, endpoint, name=name)
    # Assert
    assert response.status_code == 404


@pytest.mark.parametrize(
    "location",
    ["../bob/paper.tex", "/etc/passwd", "linked/paper.tex", "linked.tex", "pipe"],
)
def test_outside_paths_symlinks_and_fifo_are_refused(evidence_host, location):
    # Arrange
    root = evidence_host.roots["alice"]
    (root / "linked").symlink_to(evidence_host.roots["bob"], target_is_directory=True)
    (root / "linked.tex").symlink_to(evidence_host.roots["bob"] / "paper.tex")
    os.mkfifo(root / "pipe")
    evidence_host.reports["alice"]["claims"][0]["location"]["file"] = location
    # Act
    response = get(evidence_host)
    # Assert
    assert (
        response.status_code,
        b"bob private manuscript" not in response.content,
    ) == (403, True)


def test_descriptor_root_survives_rename_and_refuses_component_replacement(tmp_path):
    # Arrange
    root, outside = tmp_path / "root", tmp_path / "outside"
    (root / "nested").mkdir(parents=True)
    outside.mkdir()
    (root / "nested" / "text").write_text("authorized")
    (outside / "text").write_text("refused secret")
    # Act
    with ResourceReader(root) as reader:
        root.rename(tmp_path / "moved")
        root.symlink_to(outside, target_is_directory=True)
        content = reader.read("nested/text", limit=100)
        nested = tmp_path / "moved" / "nested"
        nested.rename(tmp_path / "original-nested")
        nested.symlink_to(outside, target_is_directory=True)
        try:
            reader.read("nested/text", limit=100)
        except ResourceError as error:
            status = error.status
        else:
            status = 200
    # Assert
    assert (content, status) == (b"authorized", 403)


def test_canonical_report_and_size_failures_are_loud(evidence_host):
    # Arrange
    context = evidence_host.contexts["alice"]
    evidence_host.contexts["alice"] = BundleContext(source=context.source)
    report_path = evidence_host.roots["alice"] / "evidence-report.json"
    # Act
    missing = get(evidence_host, "review.json").status_code
    report_path.write_text(json.dumps(evidence_host.reports["alice"]))
    present = get(evidence_host).status_code
    with override_settings(SCITEX_LIVE_PAPER_MAX_REPORT_BYTES=16):
        oversized_report = get(evidence_host, "review.json").status_code
    with override_settings(SCITEX_LIVE_PAPER_MAX_TEXT_BYTES=16):
        oversized_text = get(evidence_host).status_code
    report_path.write_text('{"secret-server-path": invalid')
    response = get(evidence_host)
    # Assert
    assert (
        missing,
        present,
        oversized_report,
        oversized_text,
        response.status_code,
        b"secret-server-path" not in response.content,
    ) == (404, 200, 413, 413, 400, True)


def test_reads_preserve_source_files_and_reject_post(evidence_host):
    # Arrange
    root = evidence_host.roots["alice"]
    before = {
        str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()
    }
    statuses = []
    # Act
    for endpoint in ("paper.html", "graph.html", "review.json", "review.txt", "assets"):
        get(evidence_host, endpoint, claim_id="value", name="assets/paper.js")
        response = evidence_host.client.post(
            "/mounted/paper/" + endpoint + "?project=alice"
        )
        statuses.append(response.status_code)
    after = {
        str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()
    }
    # Assert
    assert (after, statuses) == (before, [405] * 5)


def test_report_metadata_is_escaped_in_manuscript_and_graph(evidence_host):
    # Arrange
    report = evidence_host.reports["alice"]
    report["provider"]["name"] = '<img src=x onerror="window.reportExecuted=1">'
    report["claims"][0]["reason"] = '<script src="/untrusted.js"></script>'
    observed = []
    # Act
    for endpoint in ("paper.html", "graph.html"):
        response = get(evidence_host, endpoint, claim_id="value")
        observed.append(
            (
                response.status_code,
                b'<script src="/untrusted.js"' not in response.content,
                b"<img src=x" not in response.content,
                b"&lt;script" in response.content,
            )
        )
    # Assert
    assert observed == [(200, True, True, True)] * 2


def test_compiled_html_replaces_latex_and_uses_authoritative_claim_marks(evidence_host):
    # Arrange
    root = evidence_host.roots["alice"]
    artifact = root / "manuscript-html.json"
    artifact.write_text(
        json.dumps(
            {
                "schema": "scitex-live-paper.manuscript-html/v1",
                "pdf_sha256": hashlib.sha256(
                    (root / "manuscript.pdf").read_bytes()
                ).hexdigest(),
                "html": '<h2 id="results">Results</h2><table><tr><td>'
                '<a href="#lp-claim-value" onclick="window.attack()">20</a>'
                "</td></tr></table><script>window.attack()</script>"
                '<img src="https://example.org/outside.png" onload="window.attack()">',
            }
        )
    )

    # Act
    response = get(evidence_host, "paper.html", inline="1")

    # Assert
    html = response.content.decode()
    assert (
        response.status_code,
        response["X-Frame-Options"],
        '<h2 id="manuscript-results">Results</h2>' in html,
        'href="#manuscript-results">Results</a>' in html,
        "<table><tr><td><mark" in html and 'data-support="not_supported"' in html,
        "window.attack" in html or "outside.png" in html,
        "Show LaTeX source" in html,
    ) == (200, "SAMEORIGIN", True, True, True, False, False)


def test_compiled_html_rejects_an_artifact_for_another_pdf(evidence_host):
    # Arrange
    root = evidence_host.roots["alice"]
    (root / "manuscript-html.json").write_text(
        json.dumps(
            {
                "schema": "scitex-live-paper.manuscript-html/v1",
                "pdf_sha256": "0" * 64,
                "html": "<p>Earlier manuscript</p>",
            }
        )
    )

    # Act
    response = get(evidence_host, "paper.html", inline="1")

    # Assert
    assert response.status_code == 409


def test_viewer_offers_inline_html_when_report_names_manuscript_text(evidence_host):
    # Arrange
    observed = []
    # Act
    for embed in ("0", "1"):
        response = get(evidence_host, "", embed=embed, working_dir="chosen")
        html = response.content.decode()
        observed.append(
            (
                response.status_code,
                'aria-label="Manuscript format"' in html,
                "paper.html?project=alice&amp;embed=" in html,
                "inline=1" in html,
            )
        )
    # Assert
    assert observed == [(200, True, True, True)] * 2


def test_pdf_backed_paper_redirects_to_the_bound_viewer(evidence_host):
    # Arrange
    report = evidence_host.reports["alice"]
    report["claims"][0]["location"] = {"file": "manuscript.pdf", "line": None}
    # Act
    response = evidence_host.client.get(
        "/mounted/paper/paper.html",
        {"project": "alice", "embed": "1", "working_dir": "chosen"},
        follow=True,
    )
    # Assert
    assert (
        response.redirect_chain,
        response.status_code,
        b"viewer-entry.js" in response.content,
        b"Read manuscript with evidence" in response.content,
    ) == (
        [("/mounted/paper/?project=alice&embed=1&working_dir=chosen", 302)],
        200,
        True,
        False,
    )


def test_paper_keeps_text_sources_in_a_mixed_report(evidence_host):
    # Arrange
    report = evidence_host.reports["alice"]
    pdf_claim = copy.deepcopy(report["claims"][0])
    pdf_claim.update(
        claim_id="pdf-value", location={"file": "manuscript.pdf", "line": None}
    )
    report["claims"].append(pdf_claim)
    # Act
    response = get(evidence_host)
    # Assert
    assert (response.status_code, b"alice private manuscript" in response.content) == (
        200,
        True,
    )


@pytest.mark.parametrize(
    "field,value", [("claim_id", {}), ("source", ["invalid"]), ("stated_text", 21)]
)
def test_malformed_report_fields_return_a_sanitized_contract_error(
    evidence_host, field, value
):
    # Arrange
    evidence_host.reports["alice"]["claims"][0][field] = value
    # Act
    response = get(evidence_host)
    # Assert
    assert (response.status_code, response.content) == (
        400,
        b"Invalid evidence report contract",
    )


def test_manuscript_limit_applies_across_all_source_files(evidence_host):
    # Arrange
    root = evidence_host.roots["alice"]
    original_size = (root / "paper.tex").stat().st_size
    (root / "second.tex").write_text("another source")
    claim = copy.deepcopy(evidence_host.reports["alice"]["claims"][0])
    claim.update(claim_id="second", location={"file": "second.tex", "line": 1})
    evidence_host.reports["alice"]["claims"].append(claim)
    # Act
    with override_settings(SCITEX_LIVE_PAPER_MAX_TEXT_BYTES=original_size):
        response = get(evidence_host)
    # Assert
    assert response.status_code == 413


@pytest.mark.parametrize("valid_pdf", [True, False])
def test_claim_rectangles_are_bound_to_the_downloaded_pdf(evidence_host, valid_pdf):
    # Arrange
    root = evidence_host.roots["alice"]
    claims = json.loads((root / "claims.json").read_text())["claims"]
    claim_id = claims[0]["claim_id"]
    anchor = {"page": 1, "bbox": [25, 50, 70, 80]}
    expected_hash = hashlib.sha256((root / "manuscript.pdf").read_bytes()).hexdigest()
    (root / "pdf-anchors.json").write_text(
        json.dumps(
            {
                "pdf_sha256": expected_hash if valid_pdf else "0" * 64,
                "anchors": {claim_id: anchor},
            }
        )
    )
    # Act
    response = get(evidence_host, "api/claims")
    claim = response.json()["claims"][0]
    # Assert
    assert claim["extras"].get("anchor") == (
        anchor if valid_pdf else claims[0].get("anchor")
    )


def test_dag_selector_exposes_only_the_requested_claims_references(evidence_host):
    # Arrange
    references = [
        {
            "id": "n0",
            "index": 0,
            "node_id": "output",
            "label": "result.json",
            "kind": "output",
            "script_file": None,
        }
    ]
    # Act
    chosen = get(evidence_host, "api/dag", claim_id="value").json()
    missing = get(evidence_host, "api/dag", claim_id="unregistered")
    # Assert
    assert (
        chosen["scope"],
        chosen["references"],
        "mermaid" in chosen,
        missing.status_code,
    ) == ("claim", references, False, 404)


def test_dag_lists_the_claims_chain_as_nodes_and_edges(evidence_host):
    # Arrange
    graph = evidence_host.reports["alice"]["claims"][0]["graph"]
    # Act
    chain = get(evidence_host, "api/dag", claim_id="value").json()["chain"]
    # Assert: every node in order, a run named by its script, the failing
    # node marked, and every edge.
    assert (
        [(node["id"], node["index"], node["kind"]) for node in chain["nodes"]],
        {node["file"] for node in chain["nodes"] if node["kind"] == "process"},
        [node["id"] for node in chain["nodes"] if node["failure"]],
        chain["edges"],
    ) == (
        [
            (node["id"], index, node["kind"])
            for index, node in enumerate(graph["nodes"])
        ],
        {
            node["script"]["file"]
            for node in graph["nodes"]
            if node["kind"] == "process"
        },
        [node["id"] for node in graph["nodes"] if node.get("failure")],
        [{"source": e["source"], "target": e["target"]} for e in graph["edges"]],
    )


def test_dag_hash_changes_when_reported_evidence_changes(evidence_host):
    # Arrange
    claim = evidence_host.reports["alice"]["claims"][0]
    original = get(evidence_host, "api/dag", claim_id="value")

    # Act
    claim["reason"] = "Recorded evidence was updated"
    updated = get(evidence_host, "api/dag", claim_id="value")

    # Assert
    assert (
        len(original.json()["graph_sha256"]),
        original.json()["graph_sha256"] != updated.json()["graph_sha256"],
        updated["Cache-Control"],
    ) == (64, True, "private, no-store")


def test_evidence_preview_reads_only_unchanged_nodes_in_the_selected_claim(
    evidence_host,
):
    # Arrange
    root = evidence_host.roots["alice"]
    script = root / "analysis.py"
    recorded = b"print('recorded')\n"
    script.write_bytes(recorded)
    graph = evidence_host.reports["alice"]["claims"][0]["graph"]
    graph["nodes"].append(
        {
            "id": "run",
            "kind": "process",
            "label": "run-1",
            "script": {
                "file": "analysis.py",
                "hash": hashlib.sha256(recorded).hexdigest(),
            },
        }
    )
    graph["edges"].append({"source": "run", "target": "output"})

    # Act
    ready = get(evidence_host, "preview.json", claim_id="value", node_id="run")
    unknown = get(
        evidence_host, "preview.json", claim_id="value", node_id="analysis.py"
    )
    script.write_bytes(b"print('changed')\n")
    changed = get(evidence_host, "preview.json", claim_id="value", node_id="run")
    script.unlink()
    script.symlink_to(evidence_host.roots["bob"] / "paper.tex")
    symlink = get(evidence_host, "preview.json", claim_id="value", node_id="run")
    # Assert
    assert (
        ready.status_code,
        ready.json()["text"],
        ready["Cache-Control"],
        unknown.status_code,
        changed.status_code,
        symlink.status_code,
    ) == (200, recorded.decode(), "private, no-store", 404, 409, 403)


def test_navigation_links_require_a_real_file_and_survive_a_hash_mismatch(
    evidence_host,
):
    # Arrange
    root = evidence_host.roots["alice"]
    name = "results/run #1.py"
    path = root / name
    path.parent.mkdir()
    path.write_bytes(b"print('recorded')\n")
    graph = evidence_host.reports["alice"]["claims"][0]["graph"]
    graph["nodes"].append(
        {
            "id": "script",
            "kind": "input",
            "label": name,
            "hash": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    )
    links = {
        "file": "/alice/demo/blob/results/run%20%231.py",
        "folder": "/alice/demo/results/",
    }
    evidence_host.navigation["alice"] = lambda path: (
        links if path.as_posix() == name else None
    )

    # Act
    ready = get(evidence_host, "preview.json", claim_id="value", node_id="script")
    path.write_bytes(b"print('changed')\n")
    changed = get(evidence_host, "preview.json", claim_id="value", node_id="script")
    path.unlink()
    missing = get(evidence_host, "preview.json", claim_id="value", node_id="script")
    path.symlink_to(evidence_host.roots["bob"] / "paper.tex")
    symlink = get(evidence_host, "preview.json", claim_id="value", node_id="script")

    # Assert
    assert (
        ready.status_code,
        ready.json()["links"],
        changed.status_code,
        changed.json()["links"],
        "text" in changed.json(),
        missing.status_code,
        "links" in missing.json(),
        symlink.status_code,
        "links" in symlink.json(),
    ) == (200, links, 409, links, False, 404, False, 403, False)


def test_gzip_preview_reports_original_file_metadata(evidence_host):
    # Arrange
    root = evidence_host.roots["alice"]
    content = gzip.compress(struct.pack(">IIII", 2051, 10, 2, 2) + bytes(range(40)))
    name = "original-data.gz"
    digest = hashlib.sha256(content).hexdigest()
    (root / name).write_bytes(content)
    graph = evidence_host.reports["alice"]["claims"][0]["graph"]
    graph["nodes"].append(
        {"id": "input", "kind": "input", "label": name, "hash": digest}
    )
    # Act
    response = get(evidence_host, "preview.json", claim_id="value", node_id="input")
    # Assert
    assert (response.status_code, response.json()) == (
        200,
        {
            "kind": "metadata",
            "file": name,
            "size": len(content),
            "hash": digest,
            "description": "Gzip-compressed file.",
        },
    )


def test_one_file_download_is_the_reader_with_everything_embedded(evidence_host):
    """``single-file.html``: the PDF reader with PDF.js, its worker, the PDF
    and the claims embedded, offered as a download (opens offline)."""
    # Arrange
    # Act
    response = get(evidence_host, "single-file.html")
    html = response.getvalue().decode()
    # Assert
    assert (
        response.status_code,
        response["Content-Disposition"],
        response["Cache-Control"],
        'data-lp-embed="pdfUrl"' in html,
        'data-lp-embed="claimsUrl"' in html,
        'id="lp-claims-data"' in html and 'id="lp-claim-panel"' in html,
        Resources(html).urls,
    ) == (
        200,
        # No recorded paper version: today's date and "wip" (work in progress).
        f'attachment; filename="alice_{datetime.now(UTC):%Y-%m-%d}_wip.html"',
        "private, no-store",
        True,
        True,
        True,
        [],
    )


def test_one_file_download_needs_the_same_authorization_as_the_pdf(evidence_host):
    # Arrange
    anonymous = Client()
    # Act
    pdf = anonymous.get("/mounted/paper/api/pdf", {"project": "alice"})
    single = anonymous.get("/mounted/paper/single-file.html", {"project": "alice"})
    # Assert
    assert (single.status_code, "data-lp-embed" in single.getvalue().decode()) == (
        pdf.status_code,
        False,
    )


@pytest.mark.parametrize(
    ("locator", "page"),
    [
        ({".": {"page": 2}}, 2),
        ({"page": 2}, 2),
        ({"a": {"page": 1}, "b": {"page": 2}}, 1),
        ("/value", 1),
        (None, 1),
    ],
)
def test_pdf_preview_opens_the_page_the_claim_cites(evidence_host, locator, page):
    # Arrange
    path = evidence_host.roots["alice"] / "release.pdf"
    with pymupdf.open() as document:
        document.new_page()
        document.new_page()
        path.write_bytes(document.tobytes())
    claim = evidence_host.reports["alice"]["claims"][0]
    claim["source"] = {"file": "release.pdf", "locator": locator}
    claim["graph"]["nodes"].append(
        {
            "id": "release",
            "kind": "input",
            "label": "release.pdf",
            "hash": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    )
    # Act
    view = get(evidence_host, "preview.json", claim_id="value", node_id="release")
    # Assert
    assert (view.status_code, view.json().get("page")) == (200, page)
