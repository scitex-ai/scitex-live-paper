"""Static pages name figure claims as the text does and list the citations.

WHY THIS FILE EXISTS. Rendering a real manuscript showed two reader defects:
a figure claim's panel title read ``\\ref{fig:<name>}`` (raw LaTeX) on the
annotated page and in the one-file viewer, and the one-file viewer listed no
citations while the hub reader shows "N claims · K citations". Rendered here
from the reference provider's report, a synthetic scitex-writer caption and a
synthetic ``claims.json`` with citation claims; nothing is mocked.
"""

from __future__ import annotations

import copy
import html as html_module
import json
import re
import sys
from pathlib import Path

import pytest
from scitex_live_paper._cli.render import render_site

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evidence"))
from _reference_provider import ref_bundle, ref_project, ref_report  # noqa: F401

CAPTION = "doc/contents/figures/caption_and_media/01_overview.tex"
BODY = "doc/contents/results.tex"


def _citation(key, status, doi=None):
    return {
        "claim_id": key,
        "claim_type": "citation",
        "cite_key": key,
        "status": status,
        "checked": True,
        "reason": f"why {key} is {status}",
        "reference": f"Author, A. (2020). Title of {key}. Journal.",
        **({"doi": doi, "link": f"https://doi.org/{doi}"} if doi else {}),
    }


@pytest.fixture
def figure_site(tmp_path, ref_bundle, ref_project, ref_report):  # noqa: F811
    """A site whose report has one figure claim and whose bundle has citations."""
    (ref_project / CAPTION).parent.mkdir(parents=True)
    (ref_project / CAPTION).write_text(
        "\\caption{\\textbf{An overview.} Two panels.}\n\\label{fig:overview}\n"
    )
    (ref_project / BODY).write_text(
        "\\section{Results}\nSee Figure~\\ref{fig:overview}.\n"
    )
    report = copy.deepcopy(ref_report)
    figure = copy.deepcopy(report["claims"][0])
    figure.update(
        claim_id="fig:overview",
        claim_type="figure",
        stated_text="\\ref{fig:overview}",
        stated_value="\\ref{fig:overview}",
        location={"file": CAPTION, "line": 2, "label": "01_overview.tex:L2"},
    )
    report["claims"].append(figure)
    report_file = tmp_path / "report.json"
    report_file.write_text(json.dumps(report))
    claims = json.loads((ref_bundle / "claims.json").read_text())
    (ref_bundle / "claims.json").write_text(
        json.dumps(
            {
                "claims": claims,
                "citations": [
                    _citation("Smith2020", "verified", "10.1000/x1"),
                    _citation("Doe2021", "suspect"),
                    {"claim_type": "citation", "cite_key": "Bad", "status": "nonsense"},
                ],
            }
        )
    )
    out = tmp_path / "site"
    render_site(ref_bundle, out, evidence_report=report_file, evidence_root=ref_project)
    return out


def _data(page: str, element_id: str):
    found = re.search(
        rf'<script id="{element_id}" type="application/json">(.*?)</script>',
        page,
        re.DOTALL,
    )
    return json.loads(html_module.unescape(found.group(1))) if found else None


def test_figure_claim_reads_as_its_figure_number_on_every_page(figure_site):
    # Arrange
    viewer = (figure_site / "viewer.html").read_text()
    paper = (figure_site / "paper.html").read_text()
    # Act
    in_viewer = next(
        e for e in _data(viewer, "lp-claims-data") if e["claim_id"] == "fig:overview"
    )
    in_paper = next(
        e for e in _data(paper, "lp-claims-data") if e["claim_id"] == "fig:overview"
    )
    graph_pages = [
        p.read_text()
        for p in figure_site.glob("claim-graph-*.html")
        if "fig:overview" in p.read_text()
    ]
    # Assert
    assert (
        in_viewer["stated_display"],
        in_viewer["figure"],
        in_paper["stated_display"],
        '<span class="lp-claim-nav-text">Figure 1</span>' in paper,
        any(
            "Figure 1" in page and "\\ref{fig:overview}</p>" not in page
            for page in graph_pages
        ),
    ) == (
        "Figure 1",
        {
            "label": "fig:overview",
            "name": "Figure 1",
            "number": 1,
            "caption": "An overview. Two panels.",
        },
        "Figure 1",
        True,
        True,
    )


def test_one_file_viewer_carries_the_citation_claims(figure_site):
    # Arrange
    viewer = (figure_site / "viewer.html").read_text()
    # Act
    citations = _data(viewer, "lp-citations-data")
    # Assert: well-formed citations only, as the hub reader lists them
    assert (
        [(i["cite_key"], i["status"], i["link"]) for i in citations["items"]],
        citations["counts"]["total"],
    ) == (
        [
            ("Smith2020", "verified", "https://doi.org/10.1000/x1"),
            ("Doe2021", "suspect", None),
        ],
        2,
    )
