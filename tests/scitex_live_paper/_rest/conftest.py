"""Django for the tests that ask a small host, as in ``../_django``."""

from __future__ import annotations

import os

import pytest

django = pytest.importorskip("django")

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "scitex_live_paper._django.settings")
django.setup()
