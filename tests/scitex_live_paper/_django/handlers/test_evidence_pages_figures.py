"""The mounted HTML manuscript shows the bundle's figures as thumbnails."""

from __future__ import annotations

from .test_evidence_pages import evidence_host, get  # noqa: F401 - shared real host fixture

TEX = "\\vclaim{value} shown in the figure.\n\\includegraphics[width=3in]{figures/fig-t1.pdf}\n"


def _paper(host, *, figure: str | None):
    root = host.roots["alice"]
    (root / "paper.tex").write_text(TEX)
    if figure is not None:
        (root / "figz").mkdir(exist_ok=True)
        (root / "figz" / figure).write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    return get(host, "paper.html", inline="1").content.decode()


def test_includegraphics_of_a_shipped_figure_is_a_clickable_thumbnail(evidence_host):
    # Arrange
    # Act
    html = _paper(evidence_host, figure="fig-t1.svg")
    # Assert
    assert (
        'data-figure-id="fig-t1"' in html,
        'src="data:image/svg+xml;base64,' in html,
        "Figure reference — view source for details." in html,
    ) == (True, True, False)


def test_includegraphics_without_a_shipped_figure_keeps_the_note(evidence_host):
    # Arrange
    # Act
    html = _paper(evidence_host, figure=None)
    # Assert
    assert (
        "data-figure-id" in html,
        "Figure reference — view source for details." in html,
    ) == (
        False,
        True,
    )


def test_a_symlinked_figure_is_never_read(evidence_host):
    # Arrange
    root = evidence_host.roots["alice"]
    (root / "figz").mkdir(exist_ok=True)
    (root / "figz" / "fig-t1.svg").symlink_to(evidence_host.roots["bob"] / "paper.tex")
    # Act
    html = _paper(evidence_host, figure=None)
    # Assert
    assert "data-figure-id" not in html
