#!/usr/bin/env bash
# Recover the existing Oryx build without depending on its missing manifest.
set -Eeuo pipefail
umask 077
mkdir -p /home/LogFiles
exec > >(tee -a /home/LogFiles/cinema-bootstrap.log) 2>&1
trap 'echo "Cinema bootstrap failed: line $LINENO, exit $?"' ERR
echo "===== CINEMA BOOTSTRAP $(date -u +%FT%TZ) ====="
ARCHIVE=/home/site/wwwroot/output.tar.zst
CHECKS=/home/site/cinema-release-v1.sha256
test -s "$ARCHIVE"
test -s "$CHECKS"
command -v zstd
command -v tar
PY=$(command -v python3)
"$PY" -c 'import sys;print(sys.version);assert sys.version_info[:2]==(3,11)'
ROOT=$(mktemp -d /tmp/cinema-release.XXXXXXXX)
worker=""
web=""
cleanup(){
  for pid in "$worker" "$web"; do
    if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; fi
  done
  wait || true
  rm -rf "$ROOT"
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
echo "Extracting existing build"
tar --zstd -xf "$ARCHIVE" -C "$ROOT"
cd "$ROOT"
sha256sum -c "$CHECKS"
# Verify the small, versioned UI/auth overlay after verifying the original archive.
(cd /home/site && sha256sum -c cinema-cinematic-v2.sha256)
cp /home/site/cinema-cinematic-v2-lab.py qaf_video/studio_api/lab.py
cp /home/site/cinema-cinematic-v2-assembly.py qaf_video/studio_api/cinematic_assembly.py
cp /home/site/cinema-cinematic-v2-app.js qaf_video/studio_api/web/app.js
cp /home/site/cinema-cinematic-v2-index.html qaf_video/studio_api/web/index.html
export PATH="$ROOT/bin:$PATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export CINEMA_DATA_DIR="/home/cinema-lab-data"
export CINEMA_MODEL_DIR="$ROOT/research_bundle"
export PYTHONPATH="$ROOT"
if [ -d "$ROOT/antenv/lib/python3.11/site-packages" ]; then
  export PYTHONPATH="$ROOT/antenv/lib/python3.11/site-packages:$PYTHONPATH"
elif [ -d "$ROOT/.python_packages/lib/site-packages" ]; then
  export PYTHONPATH="$ROOT/.python_packages/lib/site-packages:$PYTHONPATH"
else
  echo "Build has no recognized Python 3.11 dependency directory"
  exit 1
fi
case "$CINEMA_AUTH_MODE" in
  lab_basic) test -n "$CINEMA_LAB_PASSWORD_SHA256" ;;
  lab_ip) test "$CINEMA_IP_GATE_CONFIRMED" = 1; test "$WEBSITE_SITE_NAME" = gotogym-cinema-studio ;;
  *) echo "Unsupported lab auth mode"; exit 1 ;;
esac
test -n "$CINEMA_CSRF_SECRET"
test "$CINEMA_ORIGIN" = https://gotogym-cinema-studio.azurewebsites.net
chmod +x "$ROOT/bin/ffmpeg" "$ROOT/bin/ffprobe"
ffmpeg -version >/dev/null
ffprobe -version >/dev/null
"$PY" -c 'import numpy,PIL,gunicorn;print("Dependencies OK",numpy.__version__,PIL.__version__,gunicorn.__version__)'
"$PY" -m qaf_video.studio_api.build_icons
"$PY" -c 'from qaf_video.studio_api.research_film import preflight; r=preflight(); assert r["available"] and r["artifacts_verified"]==14,r; print("14 original artifacts verified")'
"$PY" -c 'from qaf_video.studio_api.lab import lock; import contextlib; exec("with lock(\"bootstrap\",nonblocking=True):\n print(\"Persistent storage lock OK\")")'
"$PY" -c 'from qaf_video.studio_api.lab import payload; p=payload(dict(purpose="x"*4000,duration=5,format="horizontal",style="cinematic")); assert len(p["purpose"])==4000 and len(p["scenes"])==1; print("Cinematic v2 verified; separate imported footage mode")'
echo "Starting render worker and Gunicorn"
"$PY" -m qaf_video.studio_api.lab worker &
worker=$!
"$PY" -m gunicorn --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 4 --timeout 120 --error-logfile - qaf_video.studio_api.lab:application &
web=$!
wait -n "$worker" "$web"
