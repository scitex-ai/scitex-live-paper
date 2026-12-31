"""Sphinx configuration for the shared Live Paper architecture source."""

from html import escape
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as distribution_version
from pathlib import Path

import click
from docutils import nodes
from docutils.parsers.rst import Directive

project = "SciTeX Live Paper"
author = "Yusuke Watanabe"
copyright = "2026, Yusuke Watanabe"
try:
    release = distribution_version("scitex-live-paper")
except PackageNotFoundError:
    release = "0.0.0+source"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "myst_parser",
    "sphinx_copybutton",
    "sphinx_autodoc_typehints",
]
exclude_patterns = ["_build", "to_claude"]
html_theme = "sphinx_rtd_theme"
html_static_path = [
    "_static",
    str(
        Path(__file__).resolve().parents[2]
        / "src/scitex_live_paper/_django/static/live_paper/js/vendor"
    ),
]
html_css_files = ["architecture.css"]
html_js_files = [("mermaid-loader.mjs", {"type": "module"})]
html_theme_options = {"navigation_depth": 2}
html_context = {
    "display_github": True,
    "github_user": "scitex-ai",
    "github_repo": "scitex-live-paper",
    "github_version": "develop",
    "conf_py_path": "/docs/sphinx/",
}
myst_fence_as_directive = {"mermaid"}


class MermaidDirective(Directive):
    has_content = True

    def run(self):
        diagram = escape("\n".join(self.content))
        return [nodes.raw("", f'<pre class="mermaid">{diagram}</pre>', format="html")]


class CommandReference(Directive):
    def run(self):
        from scitex_live_paper._cli import cli

        def sections(command, parent=None, name="scitex-live-paper"):
            with click.Context(command, info_name=name, parent=parent) as context:
                title = context.command_path
                section = nodes.section(ids=[nodes.make_id(title)])
                section += nodes.title(text=title)
                section += nodes.literal_block(text=command.get_help(context))
                if isinstance(command, click.Group):
                    for subname in command.list_commands(context):
                        subcommand = command.get_command(context, subname)
                        if subcommand is not None and not subcommand.hidden:
                            section += sections(subcommand, context, subname)
                return section

        return [sections(cli)]


def setup(app):
    app.add_directive("mermaid", MermaidDirective)
    app.add_directive("live-paper-cli", CommandReference)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
