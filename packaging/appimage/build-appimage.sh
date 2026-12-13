#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Builds Rearview-x86_64.AppImage with python-appimage
# (https://github.com/niess/python-appimage).
#
#   pip install --user python-appimage build
#   packaging/appimage/build-appimage.sh
#
# python-appimage looks its Python base image up through GitHub's API without
# a token, which is easily rate limited. To avoid that, download the image
# yourself and pass it in:
#   gh release download python3.12 -R niess/python-appimage \
#     -p 'python3.12.*-manylinux_2_28_x86_64.AppImage'
#   chmod +x python3.12.*-manylinux_2_28_x86_64.AppImage
#   BASE_IMAGE=$PWD/python3.12.15-cp312-cp312-manylinux_2_28_x86_64.AppImage \
#     packaging/appimage/build-appimage.sh
#
# Notes:
# - GPU Screen Recorder and ffmpeg are NOT bundled. GPU Screen Recorder's fast
#   capture path needs a helper with special permissions that cannot live
#   inside an AppImage, so users install both from their distribution.
# - The bundled pip PySide6 ships its own Qt, so the AppImage uses Qt's
#   default style instead of Breeze, and KDE's Share menu (Purpose) is not
#   available. The distro package looks and integrates natively.
# - The preview needs QtMultimedia, which is in PySide6-Addons. Addons also
#   carries large modules Rearview does not use (WebEngine, 3D, ...); they are
#   removed before packing.
# - Needs rsvg-convert (librsvg) for the icon.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
PYVER="${PYVER:-3.12}"
APP_ID=io.github.nucume.Rearview

python -m build --wheel --outdir "$WORK/dist" "$ROOT"
WHEEL="$(ls "$WORK"/dist/rearview-*.whl)"
PYSIDE="$(python - <<'EOF'
import json, urllib.request
with urllib.request.urlopen("https://pypi.org/pypi/PySide6-Essentials/json") as r:
    print(json.load(r)["info"]["version"])
EOF
)"

RECIPE="$WORK/Rearview"
mkdir -p "$RECIPE"
printf '%s\n' "$WHEEL" "PySide6-Essentials==$PYSIDE" "PySide6-Addons==$PYSIDE" \
  > "$RECIPE/requirements.txt"
cp "$ROOT/data/$APP_ID.desktop" "$RECIPE/rearview.desktop"
cp "$ROOT/data/$APP_ID.metainfo.xml" "$RECIPE/rearview.appdata.xml"
rsvg-convert -w 256 -h 256 "$ROOT/src/rearview/data/$APP_ID.svg" -o "$RECIPE/$APP_ID.png"
cat > "$RECIPE/entrypoint.sh" <<'EOF'
{{ python-executable }} -s -m rearview "$@"
EOF

cd "$WORK"
if [ -n "${BASE_IMAGE:-}" ]; then
  python -m python_appimage build app -b "$BASE_IMAGE" --no-packaging "$RECIPE"
else
  python -m python_appimage build app -p "$PYVER" --no-packaging "$RECIPE"
fi
APPDIR="$WORK/Rearview-$(uname -m)"

# The AppImage's own icon (file managers show it).
ln -sfn "$APP_ID.png" "$APPDIR/.DirIcon"

# Drop the parts of PySide6-Addons that Rearview never loads.
SP="$(echo "$APPDIR"/opt/python*/lib/python*/site-packages)"
QT="$SP/PySide6/Qt"
for mod in WebEngine WebEngineCore WebEngineWidgets WebEngineQuick WebChannel WebChannelQuick \
           WebSockets WebView HttpServer Pdf PdfWidgets PdfQuick 3DCore 3DRender 3DInput \
           3DLogic 3DAnimation 3DExtras Quick3D Charts ChartsQml Graphs GraphsWidgets \
           DataVisualization DataVisualizationQml Bluetooth Nfc Positioning PositioningQuick \
           Location SerialPort SerialBus Sensors SensorsQuick RemoteObjects \
           RemoteObjectsQml Scxml ScxmlQml StateMachine StateMachineQml TextToSpeech \
           SpatialAudio Designer UiTools Help Sql Test VirtualKeyboard; do
  rm -rf "$SP/PySide6/Qt$mod".* "$QT/lib/libQt6$mod".so* "$QT/qml/Qt$mod" \
         "$QT/qml/QtQuick/$mod"
done
rm -rf "$QT"/qml/Qt3D "$QT"/qml/QtQuick3D "$QT"/qml/QtWebEngine "$QT"/qml/QtCharts \
       "$QT"/qml/QtGraphs "$QT"/qml/QtLocation "$QT"/qml/QtPositioning \
       "$QT"/libexec/QtWebEngineProcess "$QT"/resources/qtwebengine* \
       "$QT"/translations/qtwebengine_locales "$QT"/plugins/designer \
       "$QT"/plugins/sqldrivers "$QT"/plugins/position "$QT"/plugins/geoservices \
       "$QT"/plugins/sensors "$QT"/plugins/texttospeech "$QT"/plugins/canbus \
       "$SP"/PySide6/{designer,assistant,linguist,lupdate,lrelease,qmlls,Designer.app} \
       "$SP"/PySide6/scripts/deploy* "$SP"/PySide6/examples
rm -rf "$SP"/build "$SP"/build-*.dist-info "$SP"/pyproject_hooks* "$SP"/packaging \
       "$SP"/packaging-*.dist-info

cd "$ROOT"
python - "$APPDIR" "$ROOT/Rearview-$(uname -m).AppImage" <<'EOF'
import sys
from python_appimage.appimage import build_appimage
build_appimage(sys.argv[1], destination=sys.argv[2])
EOF
echo "Built: $(ls "$ROOT"/Rearview-*.AppImage)"
