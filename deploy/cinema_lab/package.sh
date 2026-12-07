#!/usr/bin/env bash
# From repository root; package only code + verified user-installed ffmpeg binaries.
set -euo pipefail
OUT="${1:?output zip path required}"
OUT="$(realpath -m "$OUT")"
FF="${2:-$HOME/.local/opt/qaf-ffmpeg/bin}"
test -x "$FF/ffmpeg" && test -x "$FF/ffprobe"
"$FF/ffmpeg" -version >/dev/null
"$FF/ffprobe" -version >/dev/null
BUNDLE="${3:?verified research bundle directory required}"
test -f "$BUNDLE/source.json"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/bin"
cp -r qaf_video "$TMP/"
cp -r "$BUNDLE" "$TMP/research_bundle"
find "$TMP" -type d -name __pycache__ -prune -exec rm -rf {} +
cp deploy/cinema_lab/requirements.txt "$TMP/requirements.txt"
cp deploy/cinema_lab/startup.sh "$TMP/startup.sh"
cp "$FF/ffmpeg" "$FF/ffprobe" "$TMP/bin/"
chmod +x "$TMP/bin/"* "$TMP/startup.sh"
# Preserve licensing material from the installed FFmpeg distribution if present.
find "$(dirname "$FF")" -maxdepth 1 -type f \( -iname '*license*' -o -iname '*copying*' \) -exec cp {} "$TMP/bin/" \;
test ! -e "$OUT"
(cd "$TMP" && zip -qr "$OUT" .)
sha256sum "$OUT"
