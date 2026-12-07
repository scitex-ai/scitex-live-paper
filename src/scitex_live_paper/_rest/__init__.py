#!/usr/bin/env python3
"""The Live Paper Web API and MCP tools, declared once (scitex-sdk ``ApiPlugin``).

Published under the ``scitex.apis`` entry point as ``live-paper``; any SciTeX
host serves it at ``/api/v1/live-paper/`` through ``scitex_sdk.app.api_serve``
with no Live-Paper-specific host code, and the same operations are MCP tools
named ``live_paper_<resource>_<verb>``. This package is the single source of
truth for them: a host lists them on the Live Paper page and in its API docs
by reading this plugin, never by restating it.

==========================  ====================================================  ==========================
operation                   REST                                                  scope
==========================  ====================================================  ==========================
live_paper_papers_list      GET  /api/v1/live-paper/papers?project=               live-paper:papers:read
live_paper_papers_download  POST /api/v1/live-paper/papers/download               live-paper:papers:read
live_paper_claims_list      GET  /api/v1/live-paper/claims?project=               live-paper:claims:read
live_paper_claims_get       GET  /api/v1/live-paper/claims/{claim_id}?project=    live-paper:claims:read
live_paper_citations_list   GET  /api/v1/live-paper/citations?project=            live-paper:citations:read
live_paper_comments_list    GET  /api/v1/live-paper/comments?project=             live-paper:comments:read
live_paper_comments_get     GET  /api/v1/live-paper/comments/{comment_id}         live-paper:comments:read
live_paper_comments_create  POST /api/v1/live-paper/comments                      live-paper:comments:write
==========================  ====================================================  ==========================

Every operation reads the project's paper bundle (see
:func:`scitex_live_paper.project_bundle.project_bundle_dir`). Only
``comments.create`` writes: it appends to the bundle's comment sidecar and
needs project write access, the write scope and an ``Idempotency-Key``.
``papers.download`` answers JSON with a short-lived ``download_url`` the host
signs (:func:`scitex_sdk.host.download_link`); the bytes stream from the host
with their content type and an attachment ``Content-Disposition``.
"""

from __future__ import annotations

from scitex_sdk.app.api_ops import ApiOperation, build_plugin
from scitex_sdk.app.api_plugin import ApiError, ApiField

NO_PAPER = ApiError(
    "live-paper.paper_not_found",
    404,
    "The project has no Live Paper bundle yet; compile its manuscript first",
)
BAD_PAPER = ApiError(
    "live-paper.invalid_bundle", 422, "The project's Live Paper bundle is malformed"
)
OUTSIDE = ApiError(
    "live-paper.bundle_outside_project",
    403,
    "The paper bundle or one of its members is a link or outside the project",
)
NO_CLAIM = ApiError("live-paper.claim_not_found", 404, "No such claim in this paper")
NO_FORMAT = ApiError(
    "live-paper.format_unavailable", 404, "The paper has no file in this format"
)
NO_COMMENT = ApiError(
    "live-paper.comment_not_found", 404, "No such comment on this paper"
)
BAD_COMMENT = ApiError(
    "live-paper.invalid_comment",
    400,
    "The comment needs a body and exactly one anchor (claim, page or quote)",
)
#: What ``papers.download`` hands out (``bundle`` is a zip of the bundle).
DOWNLOAD_FORMATS = ("pdf", "tex", "claims", "bundle")


OPERATIONS = (
    ApiOperation(
        "live-paper",
        "papers",
        "list",
        "scitex_live_paper._rest._handlers:list_papers",
        summary=(
            "The project's paper: manuscript, claim counts by status, "
            "lifecycle stage, reproduction receipt, the marks' legend and "
            "the formats it can be downloaded in"
        ),
        project_scoped=True,
        paginated=True,
        errors=(BAD_PAPER, OUTSIDE),
    ),
    ApiOperation(
        "live-paper",
        "papers",
        "download",
        "scitex_live_paper._rest._handlers:download_paper",
        summary=(
            "A short-lived download link for the compiled PDF, the LaTeX "
            "source, claims.json or the whole bundle as a zip"
        ),
        params=(
            ApiField(
                "format",
                "string",
                False,
                "pdf (default), tex, claims (claims.json) or bundle (zip)",
                enum=DOWNLOAD_FORMATS,
            ),
        ),
        item=False,
        read_only=True,
        project_scoped=True,
        errors=(NO_PAPER, BAD_PAPER, OUTSIDE, NO_FORMAT),
    ),
    ApiOperation(
        "live-paper",
        "claims",
        "list",
        "scitex_live_paper._rest._handlers:list_claims",
        summary=(
            "Claims registered in the paper, each with its value, status, "
            "source file and page"
        ),
        params=(
            ApiField(
                "status",
                "string",
                False,
                "Only claims in this status, e.g. verified, suspect, failed",
            ),
            ApiField(
                "q", "string", False, "Text in the claim id, label or source file"
            ),
            ApiField(
                "type",
                "string",
                False,
                "Only claims of this type, e.g. value, statistic, figure",
            ),
        ),
        project_scoped=True,
        paginated=True,
        default_limit=50,
        max_limit=200,
        errors=(NO_PAPER, BAD_PAPER, OUTSIDE),
    ),
    ApiOperation(
        "live-paper",
        "claims",
        "get",
        "scitex_live_paper._rest._handlers:get_claim",
        summary=(
            "One claim traced to its source: data file, hash, session, "
            "producing script, PDF anchor and the evidence trace"
        ),
        project_scoped=True,
        errors=(NO_PAPER, BAD_PAPER, OUTSIDE, NO_CLAIM),
    ),
    ApiOperation(
        "live-paper",
        "citations",
        "list",
        "scitex_live_paper._rest._handlers:list_citations",
        summary=(
            "Citations in the paper, each with its verification status "
            "against the bibliography source"
        ),
        params=(ApiField("status", "string", False, "Only citations in this status"),),
        project_scoped=True,
        paginated=True,
        default_limit=50,
        max_limit=200,
        errors=(NO_PAPER, BAD_PAPER, OUTSIDE),
    ),
    ApiOperation(
        "live-paper",
        "comments",
        "list",
        "scitex_live_paper._rest._handlers:list_comments",
        summary=(
            "Comments on the paper, oldest first, each anchored to a claim, "
            "a page region or a quoted passage"
        ),
        params=(
            ApiField("claim_id", "string", False, "Only comments on this claim"),
            ApiField("page", "integer", False, "Only comments on this page"),
        ),
        project_scoped=True,
        paginated=True,
        default_limit=50,
        max_limit=200,
        errors=(NO_PAPER, BAD_PAPER, OUTSIDE),
    ),
    ApiOperation(
        "live-paper",
        "comments",
        "get",
        "scitex_live_paper._rest._handlers:get_comment",
        summary="One comment with its anchor, author and time",
        project_scoped=True,
        errors=(NO_PAPER, BAD_PAPER, OUTSIDE, NO_COMMENT),
    ),
    ApiOperation(
        "live-paper",
        "comments",
        "create",
        "scitex_live_paper._rest._handlers:create_comment",
        summary=(
            "Add a comment anchored to a claim, a page (optionally a region) "
            "or a quoted passage; the caller is its author"
        ),
        params=(
            ApiField("body", "string", True, "The comment text"),
            ApiField(
                "target",
                "object",
                True,
                'The anchor: {"claim_id": id}, {"page": n} with an optional '
                '"bbox": [x0, y0, x1, y1], or {"quote": text}',
            ),
            ApiField("kind", "string", False, "A free label, e.g. question"),
        ),
        project_scoped=True,
        errors=(NO_PAPER, BAD_PAPER, OUTSIDE, BAD_COMMENT),
    ),
)

PLUGIN = build_plugin("live-paper", "SciTeX Live Paper API", "1", OPERATIONS)

__all__ = ["DOWNLOAD_FORMATS", "OPERATIONS", "PLUGIN"]

# EOF
