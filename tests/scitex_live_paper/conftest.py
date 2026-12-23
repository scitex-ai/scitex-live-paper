"""Settings for every unit test of scitex-live-paper.

An evidence provider that keeps its records in a database (scitex-clew does)
may be installed on the machine that runs the tests. The address below does not
exist, so no test can read or write the records of a real project.
"""

from __future__ import annotations

import os

os.environ["SCITEX_STORE_DSN"] = (
    "postgresql://tests@/no_such_store?host=/nonexistent-scitex-live-paper-tests"
)
