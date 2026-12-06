"""First-party static assets for the renderer (CSS + JS overlay).

The CLI copies these into the output site directory; nothing is served from
a CDN. Third-party bundles (PDF.js, Mermaid) are not here: they ship once,
under ``_django/static/live_paper/``, and the renderer copies them from
there (see :mod:`scitex_live_paper._vendor`).
"""
