"""Run host-links.js's URL filter with Node's real module loader."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
MODULE = (
    Path(__file__).resolve().parents[2]
    / "src/scitex_live_paper/_django/static/live_paper/js/host-links.js"
)
SCRIPT = """
import fs from 'node:fs';
const source = fs.readFileSync(process.argv[1], 'utf8');
const {hostUrl} = await import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'));
process.stdout.write(JSON.stringify(JSON.parse(process.argv[2]).map(hostUrl)));
"""


@pytest.mark.skipif(NODE is None, reason="Node.js is needed to execute the real module")
def test_host_url_follows_only_same_origin_absolute_paths():
    # Arrange
    urls = [
        "/alice/demo/blob/scripts/run.py",
        "//evil.example/x",
        "https://evil.example/x",
        "javascript:alert(1)",
        "relative/path.py",
        "/a\\b",
        None,
        42,
    ]
    command = [NODE, "--input-type=module", "-e", SCRIPT, str(MODULE), json.dumps(urls)]
    # Act
    completed = subprocess.run(
        command, capture_output=True, text=True, timeout=10, check=True
    )
    # Assert
    assert json.loads(completed.stdout) == [
        "/alice/demo/blob/scripts/run.py",
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    ]


PROVENANCE_SCRIPT = """
import fs from 'node:fs';
const source = fs.readFileSync(process.argv[1], 'utf8');
const {provenanceUrl} = await import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'));
process.stdout.write(JSON.stringify(JSON.parse(process.argv[2]).map(provenanceUrl)));
"""


@pytest.mark.skipif(NODE is None, reason="Node.js is needed to execute the real module")
def test_provenance_links_only_host_pages_and_web_sources():
    # Arrange
    hrefs = [
        "/o/p/blob/scripts/plot.py",
        "https://doi.org/10.1000/x",
        "scripts/plot.py",
        "#session-abc",
        "javascript:alert(1)",
        "",
    ]
    command = [NODE, "--input-type=module", "-e", PROVENANCE_SCRIPT, str(MODULE), json.dumps(hrefs)]
    # Act
    completed = subprocess.run(command, capture_output=True, text=True, timeout=10, check=True)
    # Assert
    assert json.loads(completed.stdout) == [
        "/o/p/blob/scripts/plot.py", "https://doi.org/10.1000/x", None, None, None, None,
    ]
