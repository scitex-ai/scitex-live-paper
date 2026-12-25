"""One present state per number, from real files on its whole path (no mocks).

A paper with four claims in one project: two numbers read from
``data/sample.csv`` (0.8 and 7.9), one number at the end of a longer path
(script -> seedlings.csv -> script -> comparison.json) and one sentence that
rests on that number.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from pathlib import Path

import pytest
from scitex_live_paper import bundle as bundle_module
from scitex_live_paper.evidence import _file_state
from scitex_live_paper.evidence.live_check import check_claims

FIXTURE_PDF = (
    Path(__file__).resolve().parents[1] / "fixtures" / "bundle-min" / "manuscript.pdf"
)

SAMPLE = "data/sample.csv"
TABLE = "scripts/make_out/seedlings.csv"
RESULT = "scripts/compare_out/comparison.json"
SCRIPT = "scripts/compare.py"
SAMPLE_NUMBERS, SEEDLING_CLAIMS = ("A_MEAN", "B_MEAN"), ("DIFF", "TALLER")

FILES = {
    SAMPLE: "group,value\na,0.8\nb,7.9\n",
    "scripts/read_sample.py": "print('read')\n",
    "scripts/make.py": "print('make')\n",
    SCRIPT: "print('compare')\n",
    "config/PATH.yaml": "out: seedlings\n",
    TABLE: "plant,group,height_mm\n1,A,46.3\n40,B,53.2\n",
    RESULT: '{"difference_mm": 6.9}\n',
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _graph(project: Path, *runs):
    """The evidence graph of a claim: each run as ``(script, inputs, outputs)``, the claim last."""
    nodes, edges, ids = [{"id": "c", "kind": "claim", "label": "the claim"}], [], {}

    def file_node(name, kind):
        if name not in ids:
            ids[name] = f"f{len(ids)}"
            nodes.append(
                {
                    "id": ids[name],
                    "kind": kind,
                    "label": name,
                    "hash": sha(project / name),
                }
            )
        return ids[name]

    last = None
    for number, (script, inputs, outputs) in enumerate(runs):
        run = f"p{number}"
        nodes.append(
            {
                "id": run,
                "kind": "process",
                "label": f"run {number}",
                "script": {"file": script, "hash": sha(project / script)},
            }
        )
        edges += [
            {"source": file_node(name, "input"), "target": run} for name in inputs
        ]
        for name in outputs:
            last = file_node(name, "output")
            edges.append({"source": run, "target": last})
        last = last or run
    return {"nodes": nodes, "edges": [*edges, {"source": last, "target": "c"}]}


def make_paper(root: Path) -> Path:
    """The project of the module's docstring, its paper and its record; returns the project."""
    project = root / "paper-project"
    for name, text in FILES.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(text)
    shutil.copyfile(FIXTURE_PDF, project / "manuscript.pdf")
    path = [
        ("scripts/make.py", ["config/PATH.yaml"], [TABLE]),
        (SCRIPT, ["config/PATH.yaml", TABLE], [RESULT]),
    ]
    sample = _graph(project, ("scripts/read_sample.py", [SAMPLE], []))
    rests = {
        "nodes": [
            {"id": "c", "kind": "claim", "label": "TALLER"},
            {"id": "s", "kind": "claim", "label": "DIFF", "state": "supported"},
        ],
        "edges": [{"source": "s", "target": "c", "kind": "supports"}],
    }
    said = (
        ("A_MEAN", "value", "0.8", SAMPLE, sample),
        ("B_MEAN", "value", "7.9", SAMPLE, sample),
        ("DIFF", "statistic", "6.9", RESULT, _graph(project, *path)),
        ("TALLER", "text", "B is taller.", None, rests),
    )
    claims, entries = [], []
    for number, (name, kind, value, source, graph) in enumerate(said):
        claims.append(
            {
                "claim_id": name,
                "file_path": "manuscript.pdf",
                "claim_type": kind,
                "claim_value": value,
                "status": "verified",
                "verified_at": "2026-12-20T09:00:00+09:00",
                "anchor": {
                    "page": 1,
                    "bbox": [72, 640 - 40 * number, 200, 655 - 40 * number],
                },
                **(
                    {"source_file": source, "source_hash": sha(project / source)}
                    if source
                    else {}
                ),
            }
        )
        entries.append(
            {
                "claim_id": name,
                "state": "supported",
                "reason": "Compared with the recorded run.",
                "claim_type": kind,
                "stated_text": value,
                "stated_value": value,
                "location": {"file": "manuscript.pdf", "line": None, "label": None},
                "source": {"file": source, "locator": None},
                "graph": graph,
            }
        )
    (project / "claims.json").write_text(json.dumps({"claims": claims}))
    (project / "evidence-report.json").write_text(
        json.dumps(
            {
                "schema": "scitex-live-paper.evidence-report",
                "schema_version": "1.6.0",
                "provider": {"name": "test-provider", "version": "1"},
                "claims": entries,
            }
        )
    )
    return project


def check(
    project: Path, *, bundle: Path | None = None, alone: bool = False, **options
) -> dict:
    """``check_claims`` on the paper as it lies on disk now."""
    bundle = bundle or project
    report = bundle / "evidence-report.json"
    options.setdefault("wait", 20.0)
    return check_claims(
        bundle_module.load(bundle),
        project_root=None if alone else project,
        report=json.loads(report.read_text()) if report.is_file() else None,
        **options,
    )


def states(status: dict, field: str = "state") -> dict:
    return {c["claim_id"]: c["present"][field] for c in status["claims"]}


def rewrite_report(project: Path, change) -> None:
    path = project / "evidence-report.json"
    report = json.loads(path.read_text())
    change(report)
    path.write_text(json.dumps(report))


def node_of(report: dict, claim_id: str, label: str) -> dict:
    claim = next(c for c in report["claims"] if c["claim_id"] == claim_id)
    return next(n for n in claim["graph"]["nodes"] if n["label"] == label)


@pytest.fixture
def paper(tmp_path):
    return make_paper(tmp_path)


def expected(seedlings: str, sample: str = "unchanged") -> dict:
    return {
        **dict.fromkeys(SAMPLE_NUMBERS, sample),
        **dict.fromkeys(SEEDLING_CLAIMS, seedlings),
    }


def test_every_number_is_unchanged_when_every_file_on_its_path_is(paper):
    # Arrange
    groups = {"verified"}
    # Act
    status = check(paper)
    # Assert
    assert (
        states(status),
        set(states(status, "group").values()),
        status["chain"],
        status["pending"],
    ) == (expected("unchanged"), groups, "intact", False)


@pytest.mark.parametrize(
    "changed", [RESULT, TABLE, SCRIPT, "config/PATH.yaml", "scripts/make.py"]
)
def test_a_change_anywhere_on_the_path_changes_the_numbers_behind_it_and_no_other(
    paper, changed
):
    # Arrange
    (paper / changed).write_text(FILES[changed].replace("2", "3") + "\n")
    # Act
    status = check(paper)
    # Assert
    assert (states(status), status["chain"]) == (expected("changed"), "broken")


def test_the_sentence_names_the_changed_file_in_both_languages(paper):
    # Arrange
    (paper / TABLE).write_text(FILES[TABLE].replace("53.2", "93.2"))
    # Act
    say = states(check(paper), "say")["DIFF"]
    # Assert
    assert say == {
        "en": "The source table seedlings.csv has changed since the record. This number needs to be calculated again.",
        "ja": "元の表 seedlings.csv が、記録のあとに変わっています。この数字は、もう一度計算が必要です。",
    }


def test_a_file_changed_and_changed_back_is_unchanged(paper):
    # Arrange
    (paper / TABLE).write_text("other\n")
    between = states(check(paper))["DIFF"]
    # Act
    (paper / TABLE).write_text(FILES[TABLE])
    after = states(check(paper))["DIFF"]
    # Assert
    assert (between, after) == ("changed", "unchanged")


def _missing(project):
    (project / TABLE).unlink()


def _pipe(project):
    (project / TABLE).unlink()
    os.mkfifo(project / TABLE)


def _device(project):
    (project / TABLE).unlink()
    (project / TABLE).symlink_to("/dev/zero")


def _folder(project):
    (project / TABLE).unlink()
    (project / TABLE).mkdir()


def _link_out(project):
    outside = project.parent / "outside.csv"
    outside.write_text(FILES[TABLE])  # the very content of the record
    (project / TABLE).unlink()
    (project / TABLE).symlink_to(outside)


@pytest.mark.parametrize(
    ("spoil", "reason"),
    [
        (_missing, "missing"),
        (_pipe, "unreadable"),
        (_device, "outside"),
        (_folder, "unreadable"),
        (_link_out, "outside"),
    ],
)
def test_a_file_that_cannot_be_read_inside_the_project_is_not_checked(
    paper, spoil, reason
):
    # Arrange
    spoil(paper)
    # Act
    status = check(paper)
    # Assert: neutral, never green and never red.
    assert (
        states(status),
        states(status, "group")["DIFF"],
        [f["reason"] for f in status["claims"][2]["present"]["files"]],
        status["chain"],
    ) == (expected("not_checked"), "unchecked", [reason], "intact")


def test_a_link_that_stays_inside_the_project_is_followed(paper):
    # Arrange
    (paper / "data" / "kept.csv").write_text(FILES[TABLE])
    (paper / TABLE).unlink()
    (paper / TABLE).symlink_to(paper / "data" / "kept.csv")
    # Act
    found = states(check(paper))
    # Assert
    assert found == expected("unchanged")


@pytest.mark.parametrize(
    "place",
    [
        "../outside.csv",
        "{root}/../outside.csv",
        "{parent}/outside.csv",
        "/etc/hostname",
    ],
)
def test_a_path_leading_out_of_the_project_is_never_read_nor_shown(paper, place):
    # Arrange: the report names a file outside, with its true hash.
    outside = paper.parent / "outside.csv"
    outside.write_text("secret\n")
    named = place.format(root=paper, parent=paper.parent)
    rewrite_report(
        paper,
        lambda r: node_of(r, "DIFF", TABLE).update(label=named, hash=sha(outside)),
    )
    # Act
    status = check(paper)
    # Assert
    assert (
        states(status)["DIFF"],
        [f["reason"] for f in status["claims"][2]["present"]["files"]],
        str(paper.parent) in json.dumps(status),
    ) == ("not_checked", ["outside"], False)


def _program_of_the_comparison(paper, **script):
    """The step that compares, with ``script`` as given; without the field when nothing is."""

    def change(report):
        graph = next(c for c in report["claims"] if c["claim_id"] == "DIFF")["graph"]
        node = next(n for n in graph["nodes"] if (n.get("script") or {}).get("file") == SCRIPT)
        node.pop("script")
        node.update(script)

    rewrite_report(paper, change)


def test_a_step_that_names_no_program_keeps_the_number_green_and_says_so(paper):
    # Arrange
    _program_of_the_comparison(paper)
    # Act
    present = check(paper)["claims"][2]["present"]
    # Assert
    assert (present["state"], present["group"], present["say"]["en"].split(". ")[1]) == (
        "unchanged",
        "verified",
        "One step names no program, so its program was not checked.",
    )


def test_a_number_that_rests_on_such_a_step_says_so_too(paper):
    # Arrange
    _program_of_the_comparison(paper)
    # Act
    present = check(paper)["claims"][3]["present"]
    # Assert
    assert (present["state"], present["step_count"]) == ("unchanged", 1)


@pytest.mark.parametrize("script", [None, {}, {"file": None, "hash": None}, {"file": SCRIPT}])
def test_a_run_whose_script_is_not_known_is_not_checked(paper, script):
    # Arrange
    _program_of_the_comparison(paper, script=script)
    # Act
    found = states(check(paper))["DIFF"]
    # Assert
    assert found == "not_checked"


def test_a_step_that_names_no_program_hides_no_changed_file(paper):
    # Arrange
    _program_of_the_comparison(paper)
    (paper / TABLE).write_text("other\n")
    # Act
    found = states(check(paper))["DIFF"]
    # Assert
    assert found == "changed"


def _outside_by_the_record(paper, **more):
    rewrite_report(
        paper,
        lambda r: node_of(r, "DIFF", TABLE).update(label="/scratch/runs/seedlings.csv", external=True, **more),
    )


def test_a_file_the_record_itself_puts_outside_the_project_leaves_the_record_standing(paper):
    # Arrange
    _outside_by_the_record(paper)
    # Act
    present = check(paper)["claims"][2]["present"]
    # Assert
    assert (present["state"], present["group"], present["say"]["en"]) == (
        "as_recorded",
        "recorded",
        "As of the record of 2026-12-20. The result file comparison.json was read again now and holds this value;"
        " not every file behind it can be read here.",
    )


def test_a_changed_file_outweighs_one_outside_the_project(paper):
    # Arrange
    _outside_by_the_record(paper)
    (paper / SCRIPT).write_text("print(1)\n")
    # Act
    found = states(check(paper))["DIFF"]
    # Assert
    assert found == "changed"


@pytest.mark.parametrize("limits", [{"max_file": 40}, {"max_total": 60}])
def test_a_file_over_the_limit_is_not_checked(paper, limits):
    # Arrange
    (paper / TABLE).write_text(FILES[TABLE] + "x" * 100)
    # Act
    present = check(paper, **limits)["claims"][2]["present"]
    # Assert: too large to be read, so not even the change is claimed.
    assert (present["state"], {f["reason"] for f in present["files"]}) == (
        "not_checked",
        {"too_large"},
    )


def test_a_path_without_a_hash_somewhere_is_not_checked(paper):
    # Arrange
    rewrite_report(paper, lambda r: node_of(r, "DIFF", TABLE).pop("hash"))
    # Act
    found = states(check(paper))
    # Assert
    assert found == expected("not_checked")


def test_a_changed_file_outweighs_one_that_was_not_checked(paper):
    # Arrange
    (paper / TABLE).unlink()
    (paper / SCRIPT).write_text("print('other')\n")
    # Act
    found = states(check(paper))
    # Assert
    assert found == expected("changed")


def test_without_a_report_nothing_is_green(paper):
    # Arrange: the cited files are there and unchanged, but the path is not known.
    (paper / "evidence-report.json").unlink()
    # Act
    status = check(paper)
    # Assert
    assert (set(states(status).values()), set(states(status, "group").values())) == (
        {"not_checked"},
        {"unchecked"},
    )


def test_a_claim_the_report_does_not_know_is_not_checked(paper):
    # Arrange
    rewrite_report(paper, lambda r: r["claims"].pop(0))
    # Act
    found = states(check(paper))
    # Assert
    assert found == {**expected("unchanged"), "A_MEAN": "not_checked"}


def test_a_report_of_another_version_of_the_paper_is_not_trusted(paper):
    # Arrange: the result was made again and the paper cites it, the report is the old one.
    (paper / RESULT).write_text('{"difference_mm": 5.4}\n')
    claims = json.loads((paper / "claims.json").read_text())
    claims["claims"][2]["source_hash"] = sha(paper / RESULT)
    (paper / "claims.json").write_text(json.dumps(claims))
    # Act
    present = check(paper)["claims"][2]["present"]
    # Assert
    assert (present["state"], present["reason"], present["group"]) == (
        "not_checked",
        "outdated",
        "unchecked",
    )


def test_claims_that_rest_only_on_each_other_are_not_green(paper):
    # Arrange
    def circle(report):
        for name, other in (("DIFF", "TALLER"), ("TALLER", "DIFF")):
            claim = next(c for c in report["claims"] if c["claim_id"] == name)
            claim["graph"] = {
                "nodes": [
                    {"id": "c", "kind": "claim", "label": name},
                    {"id": "s", "kind": "claim", "label": other},
                ],
                "edges": [{"source": "s", "target": "c", "kind": "supports"}],
            }

    rewrite_report(paper, circle)
    claims = json.loads((paper / "claims.json").read_text())
    for key in ("source_file", "source_hash"):
        claims["claims"][2].pop(key)
    (paper / "claims.json").write_text(json.dumps(claims))
    # Act
    found = states(check(paper))
    # Assert
    assert found == expected("not_checked")


def test_a_copy_without_its_files_is_as_of_the_record_with_its_day(paper, tmp_path):
    # Arrange: the paper, its claims and its report travel alone.
    alone = tmp_path / "public"
    alone.mkdir()
    for name in ("manuscript.pdf", "claims.json", "evidence-report.json"):
        shutil.copyfile(paper / name, alone / name)
    # Act
    status = check(alone, alone=True)
    present = status["claims"][2]["present"]
    # Assert
    assert (
        set(states(status).values()),
        set(states(status, "group").values()),
        present["as_of"],
        present["say"]["ja"].startswith("2026-12-20 の記録のとおりです。"),
    ) == ({"as_recorded"}, {"recorded"}, "2026-12-20", True)


@pytest.mark.parametrize(("report", "claim", "day"), [
    ({"checked_at": "2026-12-24T22:10:00Z"}, {"verified_at": "2026-12-20"}, "2026-12-24"),
    ({}, {"verified_at": "2026-12-20T09:00:00+09:00"}, "2026-12-20"),
    ({}, {"verified_at": None, "registered_at": "2026-12-01"}, None),  # the day it was named, not checked
])
def test_the_day_of_the_record_is_that_of_a_check(paper, tmp_path, report, claim, day):
    # Arrange
    rewrite_report(paper, lambda r: r.update(report))
    claims = json.loads((paper / "claims.json").read_text())
    claims["claims"][0].update(claim)
    alone = tmp_path / "public"
    alone.mkdir()
    (alone / "claims.json").write_text(json.dumps(claims))
    for name in ("manuscript.pdf", "evidence-report.json"):
        shutil.copyfile(paper / name, alone / name)
    # Act
    present = check(alone, alone=True)["claims"][0]["present"]
    # Assert
    assert (present["state"], present["as_of"]) == ("as_recorded", day)


def test_other_content_under_the_same_size_and_time_is_found_at_the_next_look(paper):
    # Arrange
    check(paper)
    before = (paper / TABLE).stat()
    # Act
    (paper / TABLE).write_text(FILES[TABLE].replace("53.2", "93.2"))
    os.utime(paper / TABLE, ns=(before.st_atime_ns, before.st_mtime_ns))
    # Assert: nobody can set the change time back.
    assert ((paper / TABLE).stat().st_mtime_ns, states(check(paper))) == (
        before.st_mtime_ns,
        expected("changed"),
    )


def test_a_full_check_trusts_no_remembered_hash(paper):
    # Arrange: a file system that shows no trace of the change -- what is remembered is wrong.
    check(paper)
    (paper / TABLE).write_text(FILES[TABLE].replace("53.2", "93.2"))
    check(paper)
    for identity in [
        i for i in _file_state._REMEMBERED if i[1] == TABLE and i[0] == str(paper)
    ]:
        _file_state._REMEMBERED[identity] = (
            hashlib.sha256(FILES[TABLE].encode()).hexdigest(),
            time.time(),
        )
    remembered = states(check(paper))
    # Act
    full = states(check(paper, since=time.time()))
    # Assert
    assert (remembered, full) == (expected("unchanged"), expected("changed"))


def test_opening_does_not_wait_and_shows_nothing_green_before_it_was_checked(paper):
    # Arrange
    with open(paper / TABLE, "a") as table:
        table.write("9,B,50.0\n" * 3_000_000)  # some 30 MB
    # Act
    started = time.monotonic()
    first = check(paper, wait=0.0)
    waited = time.monotonic() - started
    later = check(paper)
    # Assert
    assert (
        first["pending"],
        states(first)["DIFF"],
        states(first, "group")["DIFF"],
        waited < 1.0,
        later["pending"],
        states(later)["DIFF"],
    ) == (True, "checking", "checking", True, False, "changed")


def test_the_same_shared_graph_serves_a_claim_with_nodes_of_its_own(paper):
    # Arrange: contract 1.5.0 graph references, one node of the shared graph replaced.
    def share(report):
        report["graphs"] = {"g": report["claims"][0]["graph"]}
        for claim in report["claims"][:2]:
            claim["graph"] = {"ref": "g", "nodes": [], "edges": []}
        report["claims"][1]["graph"]["nodes"] = [
            {
                **next(
                    n for n in report["graphs"]["g"]["nodes"] if n["label"] == SAMPLE
                ),
                "hash": "0" * 64,
            }
        ]

    rewrite_report(paper, share)
    # Act
    found = states(check(paper))
    # Assert
    assert (found["A_MEAN"], found["B_MEAN"]) == ("unchanged", "not_checked")


def test_a_failure_found_when_the_paper_was_made_stays_one(paper):
    # Arrange
    claims = json.loads((paper / "claims.json").read_text())
    claims["claims"][0]["status"] = "mismatch"
    (paper / "claims.json").write_text(json.dumps(claims))
    # Act
    groups = states(check(paper), "group")
    # Assert
    assert groups == {
        "A_MEAN": "failed",
        "B_MEAN": "verified",
        "DIFF": "verified",
        "TALLER": "verified",
    }


def _group_of(paper, claim: dict, entry: dict | None = None, **options) -> str:
    """The group of the first number with *claim* over its registry record and *entry* over its report entry."""
    claims = json.loads((paper / "claims.json").read_text())
    claims["claims"][0].update(claim)
    (paper / "claims.json").write_text(json.dumps(claims))
    rewrite_report(paper, lambda r: r["claims"][0].update(entry or {}))
    return states(check(paper, **options), "group")["A_MEAN"]


@pytest.mark.parametrize(("claim", "groups", "found"), [
    # the group the registry resolved wins over the raw status
    ({"status": "verified", "display_group": "exception"}, {}, "exception"),
    # else its own status map, else ours; an unknown group name is never used
    ({"status": "unsourced"}, {"unsourced": "suspect"}, "suspect"),
    ({"status": "stale"}, {"stale": "failed"}, "failed"),
    ({"status": "mismatch", "display_group": "purple"}, {"mismatch": "<b>"}, "failed"),
    ({"status": "frozen"}, {}, "verified"),
    ({"status": "suspect"}, {}, "suspect"),
    # registered means never checked: a check that compared the number decides
    ({"status": "registered"}, {}, "verified"),
    ({"status": "registered", "resolved_status": "unsourced"}, {}, "suspect"),
])
def test_what_the_paper_was_made_with_meets_files_that_hold(paper, claim, groups, found):
    # Arrange
    # Act
    group = _group_of(paper, claim, display_groups=groups)
    # Assert
    assert group == found


@pytest.mark.parametrize(("entry", "group"), [
    # only the file is known to be the recorded one: a number never compared is not confirmed
    ({"verification": {"verdict": "verified", "achieved_level": 1}}, "suspect"),
    ({"verification": {"verdict": "verified", "achieved_level": 2}}, "verified"),
    ({"state": "not_checkable", "reason": "The place cannot be read."}, "suspect"),
    ({"state": "not_supported", "reason": "The source holds 0.9."}, "failed"),
])
def test_a_registered_number_is_as_good_as_its_comparison(paper, entry, group):
    # Arrange
    # Act
    found = _group_of(paper, {"status": "registered"}, entry)
    # Assert
    assert found == group


# -- an article whose steps are no files (as SERI's articles are written) ----------------

TABLES = {"cpi": ".scitex/seri/runs/2026-10-a/cpi.csv", "jobs": ".scitex/seri/runs/2026-10-b/jobs.csv"}


def make_article(root: Path) -> tuple[Path, Path]:
    """``(project, article)``: an article with its own copies of tables kept under ``.scitex/seri/runs``.

    One number read from a table, one calculated from a table in two steps, and a figure
    drawn from a summary and a recipe that lie in the article. No step names a script.
    """
    project = root / "seri-project"
    article = project / "articles" / "2026-10" / "monthly" / "v1"
    claims, entries = [], []

    def claim(name, value, kind, source, **more):
        claims.append({"claim_id": name, "file_path": "manuscript.pdf", "claim_type": kind, "claim_value": value,
                       "status": "verified", "source_file": source, "source_hash": sha(article / source),
                       "anchor": {"page": 1, "bbox": [72, 640 - 40 * len(claims), 200, 655 - 40 * len(claims)]}, **more})

    def entry(name, kind, value, nodes, edges):
        entries.append({"claim_id": name, "claim_type": kind, "location": {"file": "manuscript.pdf", "page": 1},
                        "stated_text": value, "stated_value": value, "source": {"file": claims[-1]["source_file"]},
                        "state": "supported", "reason": "元の資料の同じ場所を読み直しました。",
                        "verification": {"verdict": "verified", "achieved_level": 2, "checked_at": "2026-12-24T01:00:00Z"},
                        "graph": {"nodes": [*nodes, {"id": name, "kind": "claim", "label": value}],
                                  "edges": [{"source": a, "target": b} for a, b in edges]}})

    def file_node(name, kind="input"):
        return {"id": name, "kind": kind, "label": name, "hash": sha(article / name)}

    for name, table in TABLES.items():
        copy = article / "sources" / Path(table).parent.name / Path(table).name
        for place in (project / table, copy):
            place.parent.mkdir(parents=True, exist_ok=True)
            place.write_text(f"month,value\n2026-10,{len(name)}.5\n")
        source = copy.relative_to(article).as_posix()
        steps = [{"id": "extract", "kind": "process", "label": 'seri.public-sources.extract {"cell": "B2"}'}]
        edges = [(source, "extract"), ("extract", name)]
        if name == "jobs":
            steps.append({"id": "calculate", "kind": "process", "label": "SERI calculates 4.5% = (a - b) / b"})
            edges += [("extract", "calculate"), ("calculate", name)]
        claim(name, f"{len(name)}.5", "statistic", source, project_source=table)
        entry(name, "statistic", f"{len(name)}.5", [file_node(source), *steps], edges)
    for name in ("figures/fig1.png", "figures/fig1.csv", "figures/fig1.yaml"):
        (article / name).parent.mkdir(exist_ok=True)
        (article / name).write_text(name)
    shutil.copyfile(FIXTURE_PDF, article / "manuscript.pdf")
    claim("figure", "図1", "figure", "figures/fig1.png")
    entry("figure", "figure", "図1", [
        file_node("figures/fig1.csv"), file_node("figures/fig1.yaml"),
        {"id": "figrecipe", "kind": "process", "label": "FigRecipe"}, file_node("figures/fig1.png", "output")],
        [("figures/fig1.csv", "figrecipe"), ("figures/fig1.yaml", "figrecipe"), ("figrecipe", "figures/fig1.png"),
         ("figures/fig1.png", "figure")])
    (article / "claims.json").write_text(json.dumps({"claims": claims}))
    (article / "evidence-report.json").write_text(json.dumps({
        "schema": "scitex-live-paper.evidence-report", "schema_version": "1.4.0",
        "provider": {"name": "seri", "version": "1"}, "project_name": "SERI", "claims": entries}))
    return project, article


@pytest.fixture
def article(tmp_path):
    return make_article(tmp_path)


@pytest.mark.parametrize("alone", [False, True])
def test_steps_that_are_no_files_leave_an_untouched_article_green(article, alone):
    # Arrange: with its project, and as a copy that carries its own tables.
    project, folder = article
    # Act
    status = check(project, bundle=folder, alone=alone)
    # Assert
    assert (states(status), set(states(status, "group").values()), status["claims"][1]["present"]["say"]["en"]) == (
        dict.fromkeys(("cpi", "jobs", "figure"), "unchanged"), {"verified"},
        "The file it rests on is unchanged since the record. 2 steps name no program, so their programs were not checked.")


@pytest.mark.parametrize(("changed", "red"), [
    ("sources/2026-10-b/jobs.csv", "jobs"), ("figures/fig1.csv", "figure"), ("figures/fig1.png", "figure")])
def test_a_changed_file_beside_a_step_is_red(article, changed, red):
    # Arrange
    project, folder = article
    (folder / changed).write_text("other")
    # Act
    found = states(check(project, bundle=folder))
    # Assert
    assert found == {**dict.fromkeys(("cpi", "jobs", "figure"), "unchanged"), red: "changed"}


def test_a_table_updated_in_the_project_leaves_the_article_as_it_is(article):
    # Arrange
    project, folder = article
    (project / TABLES["cpi"]).write_text("month,value\n2026-10,9.9\n")
    # Act
    present = {c["claim_id"]: c["present"] for c in check(project, bundle=folder)["claims"]}
    # Assert
    assert (present["cpi"]["state"], "cpi.csv" in present["cpi"]["newer"]["ja"], "newer" in present["jobs"]) == (
        "unchanged", True, False)


def _cpi(folder, change) -> None:
    path = folder / "evidence-report.json"
    report = json.loads(path.read_text())
    change(report["claims"][0]["graph"]["nodes"])
    path.write_text(json.dumps(report))


@pytest.mark.parametrize(("change", "reason"), [
    # a step names a script, but its content was not recorded: a file that should be checked
    (lambda nodes: nodes[1].update(script={"file": "scripts/extract.py"}), "no_hash"),
    # a script is recorded with its hash and is not there
    (lambda nodes: nodes[1].update(script={"file": "scripts/extract.py", "hash": "a" * 64}), "missing"),
    # a table of the path without a hash
    (lambda nodes: nodes.insert(0, {"id": "x", "kind": "input", "label": "data/other.csv"}), "no_hash"),
    # only steps: the record names no file at all
    (lambda nodes: nodes.__delitem__(0), "no_path"),
])
def test_a_file_that_should_be_there_still_makes_the_number_grey(article, change, reason):
    # Arrange
    project, folder = article
    _cpi(folder, change)
    # Act
    present = check(project, bundle=folder)["claims"][0]["present"]
    # Assert
    assert (present["state"], present["reason"], present["group"]) == ("not_checked", reason, "unchecked")
