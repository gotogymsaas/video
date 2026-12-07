#!/usr/bin/env bash
# Private operator-only pilot: no Microsoft user login, no public wildcard.
set -euo pipefail
RG=rg-gotogym-video
APP=gotogym-cinema-studio
PLAN=plan-gotogym-video
HOST=gotogym-cinema-studio.azurewebsites.net
ZIP="${1:?verified deployment zip}"
BROWSER_IP="${2:?your browser network public IPv4}"
SCM_IP="${3:?Cloud Shell outbound public IPv4}"
MODE="${4:-upload}"
case "$MODE" in upload|resume) ;; *) echo "Invalid mode"; exit 1;; esac
test -s "$ZIP"
python -c 'import ipaddress,sys; assert all(ipaddress.ip_address(a).version==4 and ipaddress.ip_address(a).is_global for a in sys.argv[1:])' "$BROWSER_IP" "$SCM_IP"
test "$(az webapp show -g "$RG" -n "$APP" --query publicNetworkAccess -o tsv)" = Disabled
test "$(az appservice plan show -g "$RG" -n "$PLAN" --query sku.capacity -o tsv)" = 1
test "$(az appservice plan show -g "$RG" -n "$PLAN" --query sku.name -o tsv)" = B1
test "$(az webapp show -g "$RG" -n "$APP" --query httpsOnly -o tsv)" = true
ID=$(az webapp show -g "$RG" -n "$APP" --query id -o tsv)
AUTH=$(az rest --method get --url "https://management.azure.com$ID/config/authsettingsV2/list?api-version=2023-12-01" --query properties.platform.enabled -o tsv)
if [ "$AUTH" = true ]; then echo "Existing Azure authentication enabled; not modifying it"; exit 1; fi
RULES=$(az webapp config access-restriction show -g "$RG" -n "$APP" -o json)
python -c 'import json,sys; d=json.loads(sys.argv[1]); assert not any(r.get("action","").lower()=="allow" and not (r.get("ipAddress")=="Any" and r.get("priority")==2147483647 and r.get("name")=="Allow all") for k in ("ipSecurityRestrictions","scmIpSecurityRestrictions") for r in (d.get(k) or [])), "Review existing explicit Allow rules first"' "$RULES"
umask 077
PWFILE="$HOME/.cinema-lab-password"
if [ "$MODE" = resume ]; then test -s "$PWFILE"; fi
if [ ! -s "$PWFILE" ]; then python -c 'import secrets;print(secrets.token_urlsafe(32))' > "$PWFILE"; fi
chmod 600 "$PWFILE"
if [ "$MODE" = upload ]; then
HASH=$(python -c 'import hashlib,sys;from pathlib import Path;print(hashlib.sha256(Path(sys.argv[1]).read_text().strip().encode()).hexdigest())' "$PWFILE")
SECRET=$(python -c 'import secrets;print(secrets.token_hex(32))')
az webapp config appsettings set -g "$RG" -n "$APP" --settings \
 SCM_DO_BUILD_DURING_DEPLOYMENT=true CINEMA_DATA_DIR=/home/cinema-lab-data \
 CINEMA_AUTH_MODE=lab_basic CINEMA_LAB_PASSWORD_SHA256="$HASH" CINEMA_CSRF_SECRET="$SECRET" \
 CINEMA_ORIGIN="https://$HOST" -o none
unset HASH SECRET
az webapp config set -g "$RG" -n "$APP" --startup-file "bash startup.sh" --always-on true -o none
else
  test "$(az webapp config appsettings list -g "$RG" -n "$APP" --query "[?name=='CINEMA_AUTH_MODE'].value | [0]" -o tsv)" = lab_basic
  echo "Resume: preserve existing configuration and credential; no new upload."
fi
az webapp config access-restriction set -g "$RG" -n "$APP" --default-action Deny --scm-default-action Deny --use-same-restrictions-for-scm-site false -o none
az webapp config access-restriction show -g "$RG" -n "$APP" -o json | python -c 'import json,sys; d=json.load(sys.stdin); assert d.get("ipSecurityRestrictionsDefaultAction")=="Deny" and d.get("scmIpSecurityRestrictionsDefaultAction")=="Deny"; assert not any(r.get("action","").lower()=="allow" for k in ("ipSecurityRestrictions","scmIpSecurityRestrictions") for r in d.get(k) or []), "Unexpected existing Allow rule"'
STAMP=$(date +%s)
SCM_RULE="cinema-scm-$STAMP"
PROBE_RULE="cinema-probe-$STAMP"
BROWSER_RULE="cinema-browser-$STAMP"
success=0
cleanup(){
  az webapp config access-restriction remove -g "$RG" -n "$APP" --rule-name "$SCM_RULE" --scm-site true -o none 2>/dev/null || true
  az webapp config access-restriction remove -g "$RG" -n "$APP" --rule-name "$PROBE_RULE" -o none 2>/dev/null || true
  if [ "$success" != 1 ]; then
    az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Disabled -o none || true
    az webapp config access-restriction remove -g "$RG" -n "$APP" --rule-name "$BROWSER_RULE" -o none 2>/dev/null || true
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
az webapp config access-restriction add -g "$RG" -n "$APP" --rule-name "$SCM_RULE" --action Allow --priority 100 --ip-address "$SCM_IP/32" --scm-site true -o none
az webapp config access-restriction add -g "$RG" -n "$APP" --rule-name "$PROBE_RULE" --action Allow --priority 100 --ip-address "$SCM_IP/32" -o none
az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Enabled -o none
# Use Kudu's documented asynchronous ZIP API. The Azure CLI identity is
# only for deployment administration, not Cinema's end-user login.
SCM="https://$APP.scm.azurewebsites.net"
DIAG="$HOME/cinema-deploy-$STAMP"
mkdir -m 700 "$DIAG"
kudu_curl(){
  local token
  token=$(az account get-access-token --query accessToken -o tsv) || return
  test -n "$token" || return 1
  printf 'header = "Authorization: Bearer %s"\n' "$token" | curl --config - --silent --show-error "$@"
}
if [ "$MODE" = resume ]; then
  echo "===== RECOVER EXISTING DEPLOYMENT (NO UPLOAD) ====="
  POLL="$SCM/api/deployments/latest"
else
echo "===== CHECK PREVIOUS KUDU DEPLOYMENTS ====="
kudu_curl --fail --max-time 60 "$SCM/api/deployments" > "$DIAG/previous.json"
python - "$DIAG/previous.json" <<'PY'
import json,sys
rows=json.load(open(sys.argv[1]))
assert isinstance(rows,list), "Unexpected Kudu history response"
for row in rows[:5]:
    print({k:row.get(k) for k in ("id","status","status_text","complete","received_time")})
if any(r.get("status") in (0,1,2) and not r.get("complete") for r in rows):
    raise SystemExit("Earlier deployment still active; do not upload again. Review history.")
PY
echo "===== ASYNC ZIP UPLOAD ====="
code=$(kudu_curl --max-time 600 --request POST --header "Content-Type: application/zip" \
  --data-binary "@$ZIP" --dump-header "$DIAG/upload.headers" --output "$DIAG/upload.body" \
  --write-out '%{http_code}' "$SCM/api/zipdeploy?isAsync=true") || {
    echo "Upload response lost; deployment may still be active. Inspect $DIAG; do not retry blindly."
    exit 1
}
if [ "$code" != 202 ]; then
  echo "Kudu upload HTTP $code. Inspect $DIAG/upload.body and deployment history."
  exit 1
fi
POLL=$(python - "$DIAG/upload.headers" "$SCM" <<'PY'
import sys
from urllib.parse import urljoin,urlsplit
from pathlib import Path
lines=Path(sys.argv[1]).read_text().splitlines()
loc=[l.split(":",1)[1].strip() for l in lines if l.lower().startswith("location:")]
assert loc, "Kudu did not return deployment status location"
u=urljoin(sys.argv[2]+"/",loc[-1])
a,b=urlsplit(u),urlsplit(sys.argv[2])
if not (a.scheme=="https" and a.netloc==b.netloc and a.path.startswith("/api/deployments/")):
    print("Unexpected Kudu Location; use resume mode without uploading again",file=sys.stderr)
    raise SystemExit(1)
print(u)
PY
)
fi
echo "===== KUDU BUILD STATUS ====="
done_ok=0
for i in $(seq 1 90); do
  code=$(kudu_curl --max-time 30 --output "$DIAG/status.json" --write-out '%{http_code}' "$POLL") || code=000
  case "$code" in
    200|202)
      state=$(python - "$DIAG/status.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
print(d.get("status","unknown"))
PY
)
      echo "Kudu status: $state (HTTP $code)"
      case "$state" in
        4)
          if [ "$MODE" = resume ]; then
            # Never accept an old successful record while a known deployment is active.
            kudu_curl --fail --max-time 30 "$SCM/api/deployments" > "$DIAG/history.json"
            if ! python - "$DIAG/history.json" <<'PY'
import json,sys
rows=json.load(open(sys.argv[1]))
assert isinstance(rows,list) and rows
sys.exit(1 if any(r.get("status") in (0,1,2) and not r.get("complete") for r in rows) else 0)
PY
            then echo "Another deployment is active; continue checking"; sleep 10; continue; fi
          fi
          done_ok=1; break ;;
        3) echo "Kudu build failed"; break ;;
      esac ;;
    000|429|500|502|503|504) echo "Transient polling HTTP $code" ;;
    *) echo "Unexpected Kudu status HTTP $code"; break ;;
  esac
  sleep 10
done
kudu_curl --max-time 45 "$SCM/api/deployments/latest/log" > "$DIAG/build-log.json" || true
echo "Deployment diagnostics: $DIAG"
test "$done_ok" = 1 || { echo "Build not confirmed. Network will be closed."; exit 1; }
echo "===== APPLICATION STARTUP ====="
for i in $(seq 1 40); do
  code=$(curl -sS --max-time 15 -o /dev/null -w '%{http_code}' "https://$HOST/api/v1/session" || true)
  [ "$code" = 401 ] && break
  sleep 5
done
test "$code" = 401
authcurl(){ printf 'user = "cinema:%s"\n' "$(cat "$PWFILE")" | curl --config - --fail --silent --show-error --max-time 60 "https://$HOST$1"; }
authcurl /api/v1/session | python -c 'import json,sys;d=json.load(sys.stdin);assert d["auth_mode"]=="lab_basic";print("Private application authentication OK")'
authcurl / | python -c 'import sys; s=sys.stdin.read(); assert "Cinema Lab" in s and "production-mode" in s; print("Cinema PWA HTML OK")'
authcurl /manifest.webmanifest | python -c 'import json,sys; d=json.load(sys.stdin); assert d["display"]=="standalone"; print("PWA manifest OK")'
authcurl /api/v1/models | python -c 'import json,sys;d=json.load(sys.stdin);assert d["registered_in_runtime"] is True and d["bundle"]["artifacts_verified"]==14; print("Verified research bundle:",d["bundle"]["artifacts_verified"])'
az webapp config access-restriction add -g "$RG" -n "$APP" --rule-name "$BROWSER_RULE" --action Allow --priority 110 --ip-address "$BROWSER_IP/32" -o none
success=1
echo "DEPLOYED: https://$HOST (operator IP only)"
echo "Username: cinema"
echo "Password is stored in $PWFILE. Read locally; never paste it into chat."
echo "No Microsoft login required. Finish actual 60s research render in the browser."
