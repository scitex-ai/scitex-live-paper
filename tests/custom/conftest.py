"""The Django settings of the package's own tests, so that this folder runs alone."""

from __future__ import annotations

import importlib.util
import os

if importlib.util.find_spec("django") is not None:
    import django

    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE", "scitex_live_paper._django.settings"
    )
    django.setup()
