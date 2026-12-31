#!/usr/bin/env bash
# Refresh the checked-in documentation that the build packages for the Hub.
#
#   build-docs-bundle.sh src/<import_name>/_sphinx_html
#
# Needs the package's [docs] extra in the current Python. Any warning stops it.
set -euo pipefail

BUNDLE="$1"
[[ "$BUNDLE" == src/*/_sphinx_html ]] || { echo "::error::not a documentation folder: $BUNDLE"; exit 1; }

DOCTREES="$(mktemp -d)"
trap 'rm -rf "$DOCTREES"' EXIT
rm -rf "$BUNDLE"
VERSION=$(python -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')
PYTHONPATH=src python -m sphinx -b html -W --keep-going -D "release=$VERSION" \
  -d "$DOCTREES" docs/sphinx "$BUNDLE"
rm -f "$BUNDLE/.buildinfo"
rm -rf "$BUNDLE/_sources"
find "$BUNDLE" -type f \( -name '*.woff*' -o -name '*.ttf' -o -name '*.eot' -o -name '*.otf' \) -delete
python - "$BUNDLE/_static" <<'PY'
from importlib.metadata import distribution
from pathlib import Path
from shutil import copyfile
import sys

for name in ("sphinx", "sphinx-rtd-theme", "sphinx-copybutton", "sphinx-autodoc-typehints", "snowballstemmer"):
    package = distribution(name)
    license_file = next(
        entry for entry in package.files
        if entry.name.upper() in {"LICENSE", "LICENSE.RST", "COPYING"}
    )
    copyfile(package.locate_file(license_file), Path(sys.argv[1]) / f"LICENSE-{name}.txt")
PY
touch "$BUNDLE/.nojekyll"
test -s "$BUNDLE/index.html" || { echo "::error::sphinx produced no index.html"; exit 1; }
if grep -rIlE '/(home|scratch)/' "$BUNDLE"; then
  echo "::error::Documentation refers to a local path"
  exit 1
fi
