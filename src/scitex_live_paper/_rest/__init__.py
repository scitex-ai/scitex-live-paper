#!/usr/bin/env python3
"""The Live Paper Web API and MCP tools, declared once (scitex-sdk ``ApiPlugin``).

Published under the ``scitex.apis`` entry point as ``live-paper``; any SciTeX
host serves it at ``/api/v1/live-paper/`` through ``scitex_sdk.app.api_serve``
with no Live-Paper-specific host code, and the same operations are MCP tools
named ``live_paper_<resource>_<verb>``. This package is the single source of
truth for them: a host lists them on the Live Paper page and in its API docs
by reading this plugin, never by restating it.

======================  ===============================================  ==========================
operation               REST                                             scope
======================  ===============================================  ==========================
live_paper_papers_list  GET /api/v1/live-paper/papers?project=           live-paper:papers:read
live_paper_claims_list  GET /api/v1/live-paper/claims?project=           live-paper:claims:read
live_paper_claims_get   GET /api/v1/live-paper/claims/{claim_id}?project=  live-paper:claims:read
======================  ===============================================  ==========================

All three read the project's paper bundle (see
:func:`scitex_live_paper.bundle.project_bundle_dir`) and never write.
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

OPERATIONS = (
    ApiOperation(
        "live-paper",
        "papers",
        "list",
        "scitex_live_paper._rest._handlers:list_papers",
        summary=(
            "The project's paper: manuscript, claim counts by status, "
            "lifecycle stage and reproduction receipt"
        ),
        project_scoped=True,
        paginated=True,
        errors=(BAD_PAPER, OUTSIDE),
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
            "producing script and PDF anchor"
        ),
        project_scoped=True,
        errors=(NO_PAPER, BAD_PAPER, OUTSIDE, NO_CLAIM),
    ),
)

PLUGIN = build_plugin("live-paper", "SciTeX Live Paper API", "1", OPERATIONS)

__all__ = ["OPERATIONS", "PLUGIN"]

# EOF
