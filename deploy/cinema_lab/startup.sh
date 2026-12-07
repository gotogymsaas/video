#!/usr/bin/env bash
set -euo pipefail
cd "${APP_PATH:-$(pwd)}"
export PATH="$PWD/bin:$PATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export CINEMA_DATA_DIR="${CINEMA_DATA_DIR:-/home/cinema-lab-data}"
export CINEMA_MODEL_DIR="$PWD/research_bundle"
test -n "${CINEMA_CSRF_SECRET:-}" && test -n "${CINEMA_ORIGIN:-}"
if [ "${CINEMA_AUTH_MODE:-}" = lab_basic ]; then test -n "${CINEMA_LAB_PASSWORD_SHA256:-}"; else test -n "${CINEMA_TENANT_ID:-}" && test -n "${CINEMA_ALLOWED_OIDS:-}"; fi
chmod +x "$PWD/bin/ffmpeg" "$PWD/bin/ffprobe"
command -v ffmpeg
command -v ffprobe
ffmpeg -version >/dev/null
ffprobe -version >/dev/null
python -m qaf_video.studio_api.build_icons
python -m qaf_video.studio_api.lab worker &
worker=$!
gunicorn --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 4 --timeout 120 qaf_video.studio_api.lab:application &
web=$!
trap 'kill "$worker" "$web" 2>/dev/null || true; wait || true' EXIT
trap 'exit 143' TERM INT
wait -n "$worker" "$web"
