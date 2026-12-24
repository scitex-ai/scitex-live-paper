"""The author's settings of a paper: ``<project>/.scitex/live-paper/config.yaml``.

Read beneath the paper's authorized root, without following a link. Settings
that cannot be read are no settings: the paper opens as without them, and the
log says why.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import scitex_logging
import yaml

from .._django._evidence_files import ResourceError, ResourceReader

__all__ = ["CONFIG", "read_config", "read_list"]

CONFIG = ".scitex/live-paper/config.yaml"
_MAX_BYTES = 1 << 20
_log = scitex_logging.getLogger(__name__)


def read_config(root: Path) -> Mapping[str, Any]:
    """The settings beneath *root*; empty when there are none that can be read."""
    try:
        with ResourceReader(root) as reader:
            config = yaml.safe_load(reader.read(CONFIG, limit=_MAX_BYTES))
    except ResourceError as error:
        if error.status != 404:
            _log.warning("%s could not be read: %s", CONFIG, error)
        return {}
    except (UnicodeError, ValueError, yaml.YAMLError, RecursionError):  # the last: nested too deeply
        _log.warning("%s is not valid YAML", CONFIG)
        return {}
    return config if isinstance(config, Mapping) else {}


def read_list(root: Path, key: str) -> list[Any]:
    """The list *key* of the settings beneath *root*; empty when it is none."""
    listed = read_config(root).get(key)
    if listed is None:
        return []
    if not isinstance(listed, list):
        _log.warning("%s: %s must be a list", CONFIG, key)
        return []
    return listed
