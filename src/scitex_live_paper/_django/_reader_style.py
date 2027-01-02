"""Resolve Live Paper appearance for the current viewer request."""

from pathlib import Path

import scitex_logging
import yaml
from scitex_config._ecosystem import local_state
from scitex_sdk.host import (
    AccessError,
    CapabilityUnavailable,
    project_access,
)

from .._files._project_access import open_article_file
from .._types import RendererTheme

_PACKAGE = "live-paper"
_CONFIG = "config.yaml"
_THEMES = ("auto", "light", "dark")
_log = scitex_logging.getLogger(__name__)


def _read_theme(path: Path, *, opener=None) -> RendererTheme | None:
    try:
        with (opener() if opener is not None else path.open("rb")) as stream:
            config = yaml.safe_load(stream.read())
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError, yaml.YAMLError):
        _log.warning("Live Paper style config could not be read: %s", path)
        return None
    if config is None or (isinstance(config, dict) and "theme" not in config):
        return None
    if isinstance(config, dict) and config["theme"] in _THEMES:
        return config["theme"]
    _log.warning("Live Paper theme must be auto, light or dark: %s", path)
    return None


def standalone_theme(bundle: Path) -> RendererTheme:
    project = local_state.find_project_scope(_PACKAGE, start=bundle)
    if project is not None:
        theme = _read_theme(project / _CONFIG)
        if theme is not None:
            return theme
    return _read_theme(local_state.user_path(_PACKAGE, _CONFIG)) or "auto"


def hosted_theme(request, selection) -> RendererTheme:
    """Use only the authorized workspace this viewer actually selected."""
    if getattr(selection, "scope", None) != "project":
        return "auto"
    try:
        access = project_access(request, remember=False)
        if access.id != selection.id:
            return "auto"
        project = local_state.find_project_scope(_PACKAGE, start=access.root)
        if project is None or project.parents[1] != access.root:
            return "auto"
        relative = (project / _CONFIG).relative_to(access.root)
        return _read_theme(
            relative, opener=lambda: open_article_file(access.root / relative)
        ) or "auto"
    except (AccessError, CapabilityUnavailable, OSError, RuntimeError):
        return "auto"
