#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Builds Rearview-x86_64.AppImage with python-appimage
# (https://github.com/niess/python-appimage). Untested first draft.
#
#   pip install --user python-appimage build
#   packaging/appimage/build-appimage.sh
#
# Notes:
# - GPU Screen Recorder is NOT bundled. Its fast capture path needs a helper
#   with special permissions that cannot live inside an AppImage, so users
#   install it from their distribution.
# - The bundled pip PySide6 ships its own Qt, so the AppImage uses Qt's
#   default style instead of Breeze. The distro package looks native.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
PYVER="${PYVER:-3.12}"

python -m build --wheel --outdir "$WORK/dist" "$ROOT"
WHEEL="$(ls "$WORK"/dist/rearview-*.whl)"

RECIPE="$WORK/recipe"
mkdir -p "$RECIPE"
echo "$WHEEL" > "$RECIPE/requirements.txt"
cp "$ROOT/data/io.github.nucume.Rearview.desktop" "$RECIPE/rearview.desktop"
cp "$ROOT/data/io.github.nucume.Rearview.metainfo.xml" "$RECIPE/rearview.appdata.xml"
cp "$ROOT/src/rearview/data/io.github.nucume.Rearview.svg" "$RECIPE/io.github.nucume.Rearview.svg"
cat > "$RECIPE/entrypoint.sh" <<'EOF'
{{ python-executable }} -s -m rearview "$@"
EOF

cd "$ROOT"
python -m python_appimage build app -p "$PYVER" "$RECIPE"
echo "Built: $(ls "$ROOT"/*.AppImage)"
