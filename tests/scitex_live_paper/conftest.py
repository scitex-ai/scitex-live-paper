"""Settings for every unit test of scitex-live-paper.

An evidence provider that keeps its records in a database (scitex-clew does)
may be installed on the machine that runs the tests. The address below does not
exist, so no test can read or write the records of a real project.
"""

from __future__ import annotations

import os

import pytest
from scitex_sdk.testing.pdfs import pdfs_only_in_turn

os.environ["SCITEX_STORE_DSN"] = (
    "postgresql://tests@/no_such_store?host=/nonexistent-scitex-live-paper-tests"
)


@pytest.fixture(autouse=True)
def _pdfs_only_in_turn():
    """PyMuPDF does not support threads: the package opens PDFs in its turn."""
    with pdfs_only_in_turn("scitex_live_paper"):
        yield
