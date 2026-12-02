#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DIST_DIR="${ROOT}/dist"
APPDIR="${ROOT}/build/OnionAggregate.AppDir"
ARCH="$(uname -m)"
OUT_APPIMAGE="${DIST_DIR}/OnionAggregate-${ARCH}.AppImage"
UPDATE_INFO="gh-releases-zsync|jvrcruzGAMES|OnionAggregate|latest|OnionAggregate-*${ARCH}.AppImage.zsync"

if [[ ! -f "${DIST_DIR}/OnionAggregate" ]]; then
  echo "Error: ${DIST_DIR}/OnionAggregate not found. Run PyInstaller first." >&2
  exit 1
fi

rm -rf "${APPDIR}"
mkdir -p "${APPDIR}/usr/bin" \
         "${APPDIR}/usr/share/icons/hicolor/512x512/apps" \
         "${APPDIR}/usr/share/applications"

cp "${DIST_DIR}/OnionAggregate" "${APPDIR}/usr/bin/OnionAggregate"
chmod +x "${APPDIR}/usr/bin/OnionAggregate"

cp "${ROOT}/packaging/linux/AppRun" "${APPDIR}/AppRun"
chmod +x "${APPDIR}/AppRun"

cp "${ROOT}/packaging/linux/onion-aggregate.desktop" "${APPDIR}/onion-aggregate.desktop"
cp "${ROOT}/packaging/linux/onion-aggregate.desktop" "${APPDIR}/usr/share/applications/onion-aggregate.desktop"

cp "${ROOT}/assets/icon.png" "${APPDIR}/onion-aggregate.png"
cp "${ROOT}/assets/icon.png" "${APPDIR}/.DirIcon"
cp "${ROOT}/assets/icon.png" "${APPDIR}/usr/share/icons/hicolor/512x512/apps/onion-aggregate.png"

APPIMAGETOOL="${APPIMAGETOOL:-appimagetool}"
ARCH="${ARCH}" "${APPIMAGETOOL}" -u "${UPDATE_INFO}" "${APPDIR}" "${OUT_APPIMAGE}"
echo "Built Linux AppImage with embedded update info: ${OUT_APPIMAGE}"
