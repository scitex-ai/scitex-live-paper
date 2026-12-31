"""Serve command: run the standalone Django dev server pinned to a bundle."""

from __future__ import annotations

from pathlib import Path

try:
    import click
except ImportError as exc:  # pragma: no cover - defensive
    raise RuntimeError(
        "scitex-live-paper CLI requires click — install the package "
        "(or `pip install click>=8.0`)"
    ) from exc

from .spec import spec_command_kwargs

__all__ = ["serve_cmd", "register"]


@click.command(
    "serve",
    **spec_command_kwargs(
        summary="Run the standalone Django dev server pinned to a bundle.",
        description=(
            "Requires the [server] extra. The viewer mounts at / and the "
            "catch-all API dispatcher mounts at /<endpoint> (e.g. "
            "/api/ping, /api/bundle-info).",
        ),
        examples=(
            ("{prog} serve bundle/", "Serve on 127.0.0.1:8765."),
            (
                "{prog} serve data/live_paper/bundle/ --project-root .",
                "Show the page as a host with the whole project shows it.",
            ),
            (
                "{prog} serve bundle/ --host 0.0.0.0 --port 8000",
                "Serve on all interfaces, port 8000.",
            ),
        ),
    ),
)
@click.argument(
    "bundle_path",
    type=click.Path(exists=True, file_okay=False, dir_okay=True, resolve_path=True),
)
@click.option(
    "--project-root",
    type=click.Path(exists=True, file_okay=False, dir_okay=True, resolve_path=True),
    default=None,
    help=(
        "The project the bundle lies in. Its result files, settings and AI "
        "reviews are then read, as on a host. Without it only the bundle is read."
    ),
)
@click.option(
    "--host",
    default="127.0.0.1",
    show_default=True,
    help="Interface to bind the dev server to.",
)
@click.option(
    "--port",
    default=8765,
    show_default=True,
    type=int,
    help="Port to bind the dev server to.",
)
def serve_cmd(bundle_path: str, project_root: str | None, host: str, port: int) -> None:
    """Run the standalone Django dev server pinned to BUNDLE_PATH.

    Requires the ``[server]`` extra. The viewer mounts at ``/`` and the
    catch-all API dispatcher mounts at ``/<endpoint>`` (e.g. ``/api/ping``,
    ``/api/bundle-info``).
    """
    try:
        from scitex_live_paper._django._server import serve as _serve  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - exercised only without [server]
        raise click.ClickException(
            "the `serve` command requires the [server] extra — "
            "install with: pip install 'scitex-live-paper[server]'"
        ) from exc
    if project_root and not Path(bundle_path).is_relative_to(project_root):
        raise click.BadParameter(
            f"{bundle_path} is not inside the project {project_root}", param_hint="--project-root"
        )
    # pragma: no cover reason — `_serve(...)` delegates to the SDK
    # `run_standalone` launcher and binds a TCP port. The no-mocks
    # doctrine prohibits patching it for a coverage hit; this line
    # only fires from the live `scitex-live-paper serve` CLI.
    _serve(bundle_path, project_root=project_root, host=host, port=port)  # pragma: no cover


def register(group) -> None:
    """Attach the ``serve`` command to ``group``."""
    group.add_command(serve_cmd)
