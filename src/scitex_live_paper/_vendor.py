"""The single packaged copy of each third-party browser bundle.

PDF.js and Mermaid ship once, under the Django app's static directory, because
Django's app-directory static finder serves only ``<app>/static/``. The static
renderer (``_renderer``) copies the same files into exported sites; it reads
them here by path and does not import Django.

Versions and refresh instructions live in the README beside each bundle.
"""

from __future__ import annotations

from pathlib import Path

__all__ = ["MERMAID_JS", "PDFJS_DIR"]

_STATIC = Path(__file__).resolve().parent / "_django" / "static" / "live_paper"

#: ``pdf.min.mjs`` and ``pdf.worker.min.mjs`` (pdfjs-dist, Apache-2.0).
PDFJS_DIR = _STATIC / "pdfjs"
#: Mermaid UMD build (MIT).
MERMAID_JS = _STATIC / "js" / "vendor" / "mermaid.min.js"
