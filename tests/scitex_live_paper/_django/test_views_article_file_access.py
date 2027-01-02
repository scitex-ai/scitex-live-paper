"""Hosted article file access is checked on the actual request."""

import base64
import hashlib
import io
import json
import re
import subprocess
import zipfile
from dataclasses import replace
from functools import partial
from shutil import copytree
from types import SimpleNamespace

import pytest
from django.middleware.csrf import get_token
from django.test import RequestFactory, override_settings
from scitex_sdk import host
from scitex_sdk.grades import Place, use_places
from scitex_sdk.local import LocalProjectStorage

from scitex_live_paper import BundleContext, BundleSource
from scitex_live_paper._django.views import api_dispatch, viewer_page
from scitex_live_paper.bundle import load
from scitex_live_paper.project_bundle import register_bundle


@pytest.fixture
def article(tmp_path, bundle_env):
    root = tmp_path / "paper"
    bundle = root / "published"
    copytree(bundle_env, bundle)
    (bundle / "supplementary.pdf").write_bytes(b"member attachment")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root, bundle


def test_hosted_direct_attachment_requires_project_authorization(article):
    # Arrange
    root, bundle = article
    request = RequestFactory().get("/api/pdf", {"doc_type": "supplementary"})
    request.user = SimpleNamespace(is_authenticated=False)
    request.live_paper_context = BundleContext(
        BundleSource.from_directory(bundle), resource_root=root
    )
    # Act
    with override_settings(SCITEX_APP_MODE="hub"):
        response = api_dispatch(request, "api/pdf")
        try:
            status = response.status_code
        finally:
            response.close()
    # Assert
    assert status == 401


class ArticleStorage(LocalProjectStorage):
    """Local project storage with the audience supplied by the test host."""

    def is_guest(self, request):
        return request.user.username == "guest"


_requires_guest_policy = pytest.mark.skipif(
    not hasattr(host, "may_open_project_file"), reason="requires SDK 0.5.44"
)


def _published_request(article, username, endpoint, **query):
    root, bundle = article
    request = RequestFactory().get(f"/{endpoint}", {"project": "paper", **query})
    request.user = SimpleNamespace(is_authenticated=True, username=username)
    request.live_paper_context = BundleContext(
        BundleSource.from_directory(bundle),
        resource_root=root,
        file_places=(Place("published", "public", members_only=False),),
    )
    return request


@pytest.fixture
def hosted_article(article):
    root, _ = article
    use_places(
        lambda: (
            Place("published", "public", members_only=False),
            Place(".scitex/live-paper/bundles.json", "public", members_only=False),
            Place("published/source.csv", "public", members_only=True),
            Place("published/supplementary.pdf", "public", members_only=True),
        )
    )
    with override_settings(
        SCITEX_APP_MODE="hub",
        SCITEX_LOCAL_PROJECT_ROOT=root.parent,
        SCITEX_PROJECT_PROVIDER="scitex_sdk.local.LocalProjectProvider",
        SCITEX_PROJECT_STORAGE=ArticleStorage,
    ):
        try:
            yield article
        finally:
            use_places()


@_requires_guest_policy
@pytest.mark.parametrize(
    ("username", "doc_type", "expected_status"),
    [
        ("guest", "manuscript", 200),
        ("guest", "supplementary", 404),
        ("member", "supplementary", 200),
    ],
)
def test_hosted_pdf_applies_sdk_file_audience(
    hosted_article, username, doc_type, expected_status
):
    # Arrange
    endpoint = "api/pdf"
    request = _published_request(hosted_article, username, endpoint, doc_type=doc_type)
    # Act
    response = api_dispatch(request, endpoint)
    try:
        status = response.status_code
    finally:
        response.close()
    # Assert
    assert status == expected_status


def _included_pdfs(request):
    response = api_dispatch(request, "bundle.zip")
    try:
        with zipfile.ZipFile(
            io.BytesIO(b"".join(response.streaming_content))
        ) as archive:
            return {
                name.rsplit("/", 1)[-1]
                for name in archive.namelist()
                if name.endswith(".pdf")
            }
    finally:
        response.close()


@_requires_guest_policy
def test_hosted_archive_excludes_member_pdf_after_member_download(hosted_article):
    # Arrange
    member = _published_request(hosted_article, "member", "bundle.zip")
    guest = _published_request(hosted_article, "guest", "bundle.zip")
    # Act
    included = _included_pdfs(member), _included_pdfs(guest)
    # Assert
    assert included == (
        {"manuscript.pdf", "supplementary.pdf"},
        {"manuscript.pdf"},
    )


def _derived_article(hosted_article, *, kind, graph_dependency=None, project_source=None):
    """The host may return a directory, cached bundle or report snapshot."""

    root, bundle = hosted_article
    register_bundle(root, bundle, app="test")
    (bundle / "source.csv").write_text("value\n897654\n")
    (bundle / "public.csv").write_text("value\n123456\n")
    rows = [
        {
            "claim_id": name,
            "claim_type": "value",
            "file_path": "published/manuscript.pdf",
            "source_file": f"published/{name}.csv",
            "claim_value": value,
        }
        for name, value in [("source", "897654"), ("public", "123456")]
    ]
    rows[0]["figure_id"] = "private"
    # The private record's source is known only to the evidence provider.
    registry_rows = [{**rows[0], "source_file": None}, rows[1].copy()]
    if project_source is not None:
        registry_rows[1]["project_source"] = project_source
    (bundle / "claims.json").write_text(json.dumps({"claims": registry_rows}))
    figures = bundle / "figz"
    figures.mkdir(exist_ok=True)
    (figures / "private.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" />')
    (bundle / "dag.mmd").write_text("graph TD; a[897654]")
    report = {
        "schema": "scitex-live-paper.evidence-report",
        "schema_version": "1.7.0",
        "provider": {"name": "reader test"},
        "claims": [
            {
                "claim_id": row["claim_id"],
                "location": {"file": row["file_path"]},
                "source": {"file": row["source_file"], "value": row["claim_value"]},
                "stated_text": row["claim_value"],
                "stated_value": row["claim_value"],
                "state": "not_checkable",
                "reason": "Recorded claim",
                "graph": {
                    "nodes": [
                        {
                            "id": "input",
                            "kind": "input",
                            "label": row["source_file"],
                            "hash": hashlib.sha256(
                                (root / row["source_file"]).read_bytes()
                            ).hexdigest(),
                        },
                    ],
                    "edges": [],
                },
            }
            for row in rows
        ],
    }
    if graph_dependency is not None:
        graph_dependency(report)
    (bundle / "evidence-report.json").write_text(json.dumps(report))
    (bundle / "evidence-report.live.json").write_text(json.dumps(report))
    loaded = load(bundle, inside=root)

    def make_request(username, endpoint, *, body=None, **query):
        factory = RequestFactory()
        if body is None:
            req = factory.get(f"/{endpoint}", {"project": "paper", **query})
        else:
            req = factory.post(
                f"/{endpoint}?project=paper", body, content_type="application/json"
            )
            req.META["HTTP_X_CSRFTOKEN"] = get_token(req)
            req.COOKIES["csrftoken"] = req.META["CSRF_COOKIE"]
        req.user = SimpleNamespace(is_authenticated=True, username=username)
        source = {
            "preloaded": BundleSource.from_bundle(loaded),
            "directory": BundleSource.from_directory(bundle),
            "resolver": BundleSource.from_resolver(lambda: loaded),
        }[kind]
        ctx = BundleContext(
            source,
            resource_root=root,
        )
        req.live_paper_context = (
            replace(ctx, evidence_report=report) if kind != "directory" else ctx
        )
        return req

    return make_request


@pytest.fixture(params=["preloaded", "directory", "resolver"])
def derived_article(hosted_article, request):
    return _derived_article(hosted_article, kind=request.param)


def _graph_only_dependency(report, representation, kind):
    row = report["claims"][0]
    row.pop("source")
    graph = row["graph"]
    node = graph["nodes"][0]
    node["kind"] = kind
    if kind == "process":
        node["script"] = {"file": node.pop("label"), "hash": node.pop("hash")}
        node["label"] = "Generate result"
    elif kind == "script attachment":
        node["kind"] = "other"
        node["script"] = {"file": node.pop("label"), "hash": node.pop("hash")}
        node["label"] = "Recorded procedure"
    elif kind == "annotation":
        node["kind"] = "other"
        node.pop("hash")
        node["label"] = "Explanatory note"
    if representation == "shared":
        report["graphs"] = {"upstream": graph}
        row["graph"] = {"ref": "upstream"}
    elif representation == "shadowed":
        report["graphs"] = {"upstream": graph}
        row["graph"] = {
            "ref": "upstream",
            "nodes": [{"id": "input", "kind": "other", "label": "Note"}],
        }


@_requires_guest_policy
@pytest.mark.parametrize(
    ("representation", "kind", "guest_sees_value"),
    [
        ("inline", "other", False),
        ("shared", "other", False),
        ("shadowed", "other", False),
        ("inline", "input", False),
        ("inline", "output", False),
        ("inline", "process", False),
        ("inline", "script attachment", False),
        ("inline", "annotation", True),
    ],
)
@pytest.mark.parametrize("endpoint", ["api/claims", "review.json"])
def test_hosted_graph_dependencies_use_project_file_policy(
    hosted_article, representation, kind, guest_sees_value, endpoint
):
    # Arrange
    make_request = _derived_article(
        hosted_article,
        kind="preloaded",
        graph_dependency=lambda report: _graph_only_dependency(
            report, representation, kind
        ),
    )
    guest = make_request("guest", endpoint)
    member = make_request("member", endpoint)
    # Act
    guest_response = api_dispatch(guest, endpoint)
    member_response = api_dispatch(member, endpoint)
    # Assert
    assert (
        guest_response.status_code,
        b"897654" in guest_response.content,
        member_response.status_code,
        b"897654" in member_response.content,
    ) == (200, guest_sees_value, 200, True)


@_requires_guest_policy
@pytest.mark.parametrize(
    "endpoint", ["api/claims", "api/dashboard", "review.json", "review.txt"]
)
def test_guest_list_keeps_only_public_claim_values(derived_article, endpoint):
    # Arrange
    request = derived_article("guest", endpoint)
    # Act
    response = api_dispatch(request, endpoint)
    # Assert
    assert (
        response.status_code,
        b"897654" in response.content,
        b"123456" in response.content,
    ) == (200, False, True)


@_requires_guest_policy
@pytest.mark.parametrize(
    ("endpoint", "status"),
    [
        ("api/bundle-info", 200),
        ("api/claim-coverage", 200),
        ("api/claim-supports", 200),
        ("api/dag", 404),
        ("api/download-sizes", 200),
        ("api/live-status", 200),
        ("api/comments", 200),
        ("claim.json", 404),
        ("graph.html", 404),
        ("paper.html", 404),
        ("preview.json", 404),
        ("api/port/figure/private", 404),
    ],
)
def test_guest_cannot_read_restricted_claim_on_reader_surfaces(
    derived_article, endpoint, status
):
    # Arrange
    request = derived_article("guest", endpoint, claim_id="source", node_id="input")
    # Act
    response = api_dispatch(request, endpoint)
    # Assert
    assert (response.status_code, b"897654" in response.content) == (status, False)


@_requires_guest_policy
def test_member_claim_remains_visible_after_guest_request(derived_article):
    # Arrange
    endpoint = "claim.json"
    guest = derived_article("guest", endpoint, claim_id="source")
    member = derived_article("member", endpoint, claim_id="source")
    # Act
    guest_response = api_dispatch(guest, endpoint)
    member_response = api_dispatch(member, endpoint)
    # Assert
    assert (guest_response.status_code, b"897654" in member_response.content) == (
        404,
        True,
    )


@_requires_guest_policy
def test_guest_zip_contains_only_public_claim_values(derived_article):
    # Arrange
    request = derived_article("guest", "bundle.zip")
    # Act
    response = api_dispatch(request, "bundle.zip")
    with zipfile.ZipFile(io.BytesIO(b"".join(response.streaming_content))) as archive:
        payload = b"".join(
            archive.read(name)
            for name in archive.namelist()
            if name.endswith(("/claims.json", "/evidence-report.json"))
        )
    response.close()
    # Assert
    assert (b"897654" in payload, b"123456" in payload) == (False, True)


@_requires_guest_policy
@pytest.mark.parametrize(
    ("username", "expected"),
    [("guest", 0), ("member", 1)],
)
def test_search_cannot_find_a_restricted_claim(derived_article, username, expected):
    # Arrange
    from scitex_sdk.app.api_exec import ApiCall, ApiCaller

    from scitex_live_paper._rest import OPERATIONS
    from scitex_live_paper._rest._handlers import list_claims

    request = derived_article(username, "api/v1/live-paper/claims")
    operate = next(
        op for op in OPERATIONS if op.operation_id == "live-paper.claims.list"
    )
    call = ApiCall(
        operation=operate,
        caller=ApiCaller(user=request.user),
        params={"q": "897654"},
        project=host.project_access(request, remember=False),
        request=request,
        limit=50,
    )
    # Act
    page = list_claims(call)
    # Assert
    assert page.total == expected


@_requires_guest_policy
def test_guest_can_preview_a_public_source(derived_article):
    # Arrange
    endpoint = "preview.json"
    request = derived_article("guest", endpoint, claim_id="public", node_id="input")
    # Act
    response = api_dispatch(request, endpoint)
    # Assert
    assert (response.status_code, b"123456" in response.content) == (200, True)


@_requires_guest_policy
def test_guest_offline_html_embeds_only_public_claim_values(derived_article):
    # Arrange
    request = derived_article("guest", "single-file.html")
    # Act
    response = api_dispatch(request, "single-file.html")
    try:
        html = b"".join(response.streaming_content)
        parts = re.findall(rb'data-lp-embed="claimsUrl"[^>]*>([A-Za-z0-9+/=]+)', html)
        payload = b"".join(base64.b64decode(part) for part in parts)
    finally:
        response.close()
    # Assert
    assert (b"897654" in html + payload, b"123456" in payload) == (False, True)


@_requires_guest_policy
@pytest.mark.parametrize(
    ("endpoint", "body", "status"),
    [
        ("api/claim/verify", {"claim_id": "source", "pinned_commit": "paper"}, 404),
        ("api/claims/verify", {"claim_ids": ["source"], "pinned_commit": "paper"}, 200),
    ],
)
def test_guest_cannot_reverify_a_restricted_claim(
    derived_article, endpoint, body, status
):
    # Arrange
    request = derived_article("guest", endpoint, body=body)
    # Act
    response = api_dispatch(request, endpoint)
    # Assert
    assert (response.status_code, b"897654" in response.content) == (status, False)


@_requires_guest_policy
@pytest.mark.parametrize(("username", "table_status", "sees_value"), [
    ("guest", 404, False),
    ("owner", 200, True),
])
def test_published_article_and_closed_table(derived_article, username, table_status, sees_value):
    # Arrange
    pdf = derived_article(username, "api/pdf")
    table = derived_article(username, "preview.json", claim_id="source", node_id="input")
    # Act
    paper = api_dispatch(pdf, "api/pdf")
    try:
        pdf_bytes = b"".join(paper.streaming_content)
    finally:
        paper.close()
    preview = api_dispatch(table, "preview.json")
    # Assert
    assert (
        pdf_bytes.startswith(b"%PDF-"), preview.status_code, b"897654" in preview.content
    ) == (True, table_status, sees_value)


@_requires_guest_policy
@pytest.mark.parametrize(
    ("endpoint", "view"),
    [("api/pdf", partial(api_dispatch, endpoint="api/pdf")), ("viewer", viewer_page)],
)
def test_context_grant_cannot_replace_registered_guest_places(hosted_article, endpoint, view):
    # Arrange
    use_places()
    request = _published_request(hosted_article, "guest", endpoint)
    # Act
    response = view(request)
    # Assert
    assert (response.status_code, b"registered by the host" in response.content) == (
        404, True
    )

def _open_counts_graph(report, shared):
    row = report["claims"][1]
    table = "published/source.csv"
    private = {
        "id": table,
        "kind": "input",
        "label": table,
        "hash": report["claims"][0]["graph"]["nodes"][0]["hash"],
    }
    output = {**row["graph"]["nodes"][0], "id": "counts", "kind": "output"}
    graph = {
        "nodes": [
            private,
            {"id": "process", "kind": "process", "label": f"Count {table}"},
            output,
            {"id": "claim", "kind": "claim", "label": "Published total"},
        ],
        "edges": [
            {"source": table, "target": "process", "kind": f"Read {table}"},
            {"source": "process", "target": "counts"},
            {"source": "counts", "target": "claim", "kind": "supports"},
        ],
        "summary": f"Counts from {table}",
    }
    row.update(reason=f"Counted {table}", details=[table])
    if shared:
        report["graphs"] = {"upstream": graph}
        row["graph"] = {"ref": "upstream"}
    else:
        row["graph"] = graph


@pytest.fixture(params=[False, True], ids=["inline", "shared"])
def public_counts_article(hosted_article, request):
    return _derived_article(
        hosted_article,
        kind="preloaded",
        graph_dependency=lambda report: _open_counts_graph(report, request.param),
        project_source="published/source.csv",
    )


def _article_payload(make_request, endpoint, **query):
    response = api_dispatch(make_request("guest", endpoint, **query), endpoint)
    try:
        payload = (
            b"".join(response.streaming_content)
            if response.streaming
            else response.content
        )
        return response.status_code, payload
    finally:
        response.close()


def _unpack_article(payload):
    if payload.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            return b"\n".join(
                name.encode() + b"\n" + _unpack_article(archive.read(name))
                for name in archive.namelist()
            )
    parts = re.findall(
        rb'<script type="application/octet-stream" data-lp-embed="[^"]+"[^>]*>([A-Za-z0-9+/=]+)</script>',
        payload,
    )
    return payload + b"".join(base64.b64decode(part) for part in parts)


@_requires_guest_policy
@pytest.mark.parametrize("endpoint", ["claim.json", "bundle.zip", "single-file.html"])
def test_guest_artifacts_keep_public_counts_and_hide_private_table(
    public_counts_article, endpoint
):
    # Arrange
    forbidden = (
        b"source.csv",
        hashlib.sha256(b"value\n897654\n").hexdigest().encode(),
        b"897654",
    )
    # Act
    status, payload = _article_payload(
        public_counts_article, endpoint, claim_id="public"
    )
    contents = _unpack_article(payload)
    # Assert
    assert (
        status,
        b"123456" in contents,
        b"Not open to guests" in contents,
        tuple(word for word in forbidden if word in contents),
    ) == (200, True, True, ())


@_requires_guest_policy
def test_guest_can_preview_counts_but_not_redacted_nodes(public_counts_article):
    # Arrange
    _, data = _article_payload(public_counts_article, "claim.json", claim_id="public")
    claim = json.loads(data)
    graph = claim.get("claim", {}).get("graph") or {}
    ids = {node["label"]: node["id"] for node in graph.get("nodes", ())}
    # Act
    public = _article_payload(
        public_counts_article,
        "preview.json",
        claim_id="public",
        node_id=ids.get("published/public.csv", "counts"),
    )
    refused = _article_payload(
        public_counts_article,
        "preview.json",
        claim_id="public",
        node_id=ids.get("Not open to guests", "published/source.csv"),
    )
    # Assert
    assert (
        public[0],
        b"123456" in public[1],
        refused[0],
        b"source.csv" in refused[1],
    ) == (
        200,
        True,
        404,
        False,
    )


@_requires_guest_policy
def test_guest_uses_public_bundle_copy_without_linking_private_original(hosted_article):
    # Arrange
    root, bundle = hosted_article
    make_request = _derived_article(hosted_article, kind="directory")
    original = "closed/original-counts.csv"
    (root / "closed").mkdir()
    (root / original).write_text("value\n897654\n")
    registry = bundle / "claims.json"
    payload = json.loads(registry.read_text())
    payload["claims"][1]["project_source"] = original
    registry.write_text(json.dumps(payload))

    def get(endpoint, **query):
        request = make_request("guest", endpoint, **query)
        request.live_paper_evidence_links = lambda path: {"file": f"/files/{path}"}
        return api_dispatch(request, endpoint)

    # Act
    claims = get("api/claims")
    detail = json.loads(get("claim.json", claim_id="public").content)
    node_id = (
        detail.get("claim", {})
        .get("graph", {})
        .get("nodes", [{}])[0]
        .get("id", "input")
    )
    preview = get("preview.json", claim_id="public", node_id=node_id)
    content = claims.content + preview.content

    # Assert
    assert (
        claims.status_code,
        preview.status_code,
        b"123456" in preview.content,
        b"/files/published/public.csv" in content,
        original.encode() in content,
        b"project_source" in claims.content,
        b"897654" in content,
    ) == (200, 200, True, True, False, False, False)


@_requires_guest_policy
def test_public_result_does_not_authorize_a_direct_private_input(hosted_article):
    # Arrange
    def add_direct_input(report):
        _open_counts_graph(report, shared=False)
        report["claims"][1]["graph"]["edges"].append(
            {
                "source": "published/source.csv",
                "target": "c",
                "kind": "supports",
            }
        )

    request = _derived_article(
        hosted_article,
        kind="preloaded",
        graph_dependency=add_direct_input,
    )("guest", "claim.json", claim_id="public")

    # Act
    response = api_dispatch(request, "claim.json")

    # Assert
    assert (response.status_code, b"123456" in response.content) == (404, False)


@_requires_guest_policy
@pytest.mark.parametrize(
    ("edges", "expected"),
    [
        ((("counts", "read"), ("read", "claim")), (200, True, True)),
        (
            (("counts", "read"), ("read", "claim"), ("published/source.csv", "read")),
            (404, False, False),
        ),
        (
            (("counts", "read"), ("read", "format"), ("format", "claim")),
            (200, True, True),
        ),
        (
            (
                ("counts", "read"),
                ("read", "format"),
                ("format", "read"),
                ("format", "claim"),
            ),
            (200, True, True),
        ),
        (
            (("counts", "read"), ("read", "format"), ("format", "read")),
            (404, False, False),
        ),
        (
            (
                ("counts", "published/source.csv"),
                ("published/source.csv", "read"),
                ("read", "claim"),
            ),
            (404, False, False),
        ),
    ],
    ids=[
        "one-open-step",
        "private-input-bypasses-counts",
        "two-open-steps",
        "open-cycle-reaches-claim",
        "open-cycle-has-no-claim-path",
        "result-reaches-claim-only-through-private-input",
    ],
)
def test_guest_result_can_reach_claim_through_open_steps(
    hosted_article, edges, expected
):
    # Arrange
    def add_steps(report):
        _open_counts_graph(report, shared=False)
        graph = report["claims"][1]["graph"]
        graph["nodes"].extend(
            {"id": node, "kind": "process", "label": label}
            for node, label in [
                ("read", "Read the cell"),
                ("format", "Format the value"),
            ]
        )
        graph["edges"][-1:] = [
            {"source": source, "target": target} for source, target in edges
        ]

    article = _derived_article(
        hosted_article, kind="preloaded", graph_dependency=add_steps
    )
    private_hash = hashlib.sha256(b"value\n897654\n").hexdigest().encode()
    # Act
    status, payload = _article_payload(article, "claim.json", claim_id="public")
    # Assert
    assert (
        status,
        b"123456" in payload,
        b"Not open to guests" in payload,
        tuple(
            secret
            for secret in (b"source.csv", b"897654", private_hash)
            if secret in payload
        ),
    ) == (*expected, ())


def _counts_graph(report):
    _open_counts_graph(report, shared=False)


@_requires_guest_policy
@pytest.mark.parametrize(
    (
        "configure_graph",
        "private_steps",
        "report_state",
        "declared",
        "expected_state",
        "label",
    ),
    [
        (
            lambda report: None,
            False,
            "supported",
            {},
            "supported",
            "Supported by evidence",
        ),
        (
            _counts_graph,
            True,
            "supported",
            {},
            "supported",
            "Checked, part of it private",
        ),
        (
            _counts_graph,
            True,
            "not_checkable",
            {},
            "not_checkable",
            "Registered, not checkable",
        ),
        (
            _counts_graph,
            True,
            "supported",
            {"declared_exception": {"reason": "Used published/source.csv"}},
            "declared_exception",
            "Declared by hand, not re-run",
        ),
    ],
    ids=["bundle-copy", "private-steps", "unchecked", "declared"],
)
def test_guest_verdict_distinguishes_report_check_and_access(
    hosted_article,
    configure_graph,
    private_steps,
    report_state,
    declared,
    expected_state,
    label,
):
    # Arrange
    def set_verdict(report):
        configure_graph(report)
        report["claims"][1].update(
            state=report_state, reason="Used published/source.csv", **declared
        )

    article = _derived_article(
        hosted_article,
        kind="preloaded",
        graph_dependency=set_verdict,
        project_source="published/source.csv",
    )
    # Act
    status, payload = _article_payload(article, "claim.json", claim_id="public")
    claim = json.loads(payload).get("claim", {})
    # Assert
    assert (
        status,
        claim.get("state"),
        claim.get("label"),
        b"Some evidence steps are not open to guests." in payload,
        b"source.csv" in payload,
    ) == (200, expected_state, label, private_steps, False)


@_requires_guest_policy
def test_private_steps_leave_guest_live_check_as_recorded(hosted_article):
    # Arrange
    article = _derived_article(
        hosted_article, kind="preloaded", graph_dependency=_counts_graph
    )
    # Act
    _, payload = _article_payload(article, "api/live-status")
    claim = next(c for c in json.loads(payload)["claims"] if c["claim_id"] == "public")
    # Assert
    assert (claim["present"]["state"], b"source.csv" in payload) == (
        "as_recorded",
        False,
    )


@_requires_guest_policy
def test_owner_can_still_open_the_source_table(public_counts_article):
    # Arrange
    request = public_counts_article(
        "owner",
        "preview.json",
        claim_id="public",
        node_id="published/source.csv",
    )

    # Act
    response = api_dispatch(request, "preview.json")

    # Assert
    assert (response.status_code, b"897654" in response.content) == (200, True)
