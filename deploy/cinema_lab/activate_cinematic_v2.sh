#!/usr/bin/env bash
# Private pilot update: no resource creation, no full ZIP, no auth-mode change.
set -Eeuo pipefail
umask 077
DIAG=$(mktemp -d "$HOME/cinema-v2-activation.XXXXXXXX")
echo "Diagnostics: $DIAG"
trap 'rc=$?; echo "Resume failed at line $LINENO (exit $rc); diagnostics: $DIAG" >&2' ERR
RG=rg-gotogym-video
APP=gotogym-cinema-studio
HOST="$APP.azurewebsites.net"
SCM="https://$APP.scm.azurewebsites.net"
HERE=$(cd "$(dirname "$0")/../.." && pwd)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
ID=$(az webapp show -g "$RG" -n "$APP" --query id -o tsv)
ARM="https://management.azure.com$ID"
URL="$ARM/config/web?api-version=2024-11-01"
test "$(az webapp show -g "$RG" -n "$APP" --query httpsOnly -o tsv)" = true
test "$(az webapp show -g "$RG" -n "$APP" --query publicNetworkAccess -o tsv)" = Enabled
test "$(az webapp config appsettings list -g "$RG" -n "$APP" --query "[?name=='CINEMA_AUTH_MODE'].value | [0]" -o tsv)" = lab_ip
test "$(az webapp config appsettings list -g "$RG" -n "$APP" --query "[?name=='CINEMA_IP_GATE_CONFIRMED'].value | [0]" -o tsv)" = 1
PREVIOUS=$(az webapp config show -g "$RG" -n "$APP" --query appCommandLine -o tsv)
V1='bash /home/site/cinema-ip-bootstrap.sh'
V2='bash /home/site/cinema-cinematic-bootstrap.sh'
case "$PREVIOUS" in "$V1"|"$V2") ;; *) echo "Unknown startup; aborting without modifications"; exit 1;; esac
printf '%s\n' "$PREVIOUS" > "$DIAG/startup-before.txt"
echo "Current startup: $PREVIOUS"
az rest --method get --url "$ARM/privateEndpointConnections?api-version=2024-11-01" -o json | python3 -c 'import json,sys;assert json.load(sys.stdin)["value"]==[]'
az rest --method get --url "$ARM/deployments?api-version=2024-11-01" -o json | python3 -c 'import json,sys;assert not any(str(r["properties"].get("status")) in ("0","1","2") for r in json.load(sys.stdin)["value"])'
az rest --method get --url "$URL" --query properties -o json > "$TMP/before.json"
IP=$(curl -4 -fsS --max-time 15 https://api.ipify.org)
python3 - "$TMP" "$IP" <<'PY'
import json,sys,ipaddress
from pathlib import Path
t=Path(sys.argv[1]); ip=ipaddress.ip_address(sys.argv[2]); assert ip.version==4 and ip.is_global
p=json.loads((t/"before.json").read_text())
assert p["ipSecurityRestrictionsDefaultAction"]=="Deny" and p["scmIpSecurityRestrictionsDefaultAction"]=="Deny"
assert p["scmIpSecurityRestrictionsUseMain"] is False
a=[r for r in p["ipSecurityRestrictions"] if r["action"]=="Allow"]
assert len(a)==1 and a[0]["name"]=="cinema-operator" and not a[0].get("headers")
n=ipaddress.ip_network(a[0]["ipAddress"],strict=True); assert n.version==4 and n.prefixlen==32 and n.network_address.is_global
assert not any(r["action"]=="Allow" for r in p.get("scmIpSecurityRestrictions") or [])
keys=("ipSecurityRestrictions","scmIpSecurityRestrictions","ipSecurityRestrictionsDefaultAction","scmIpSecurityRestrictionsDefaultAction","scmIpSecurityRestrictionsUseMain")
orig={k:p[k] for k in keys}
(t/"original.json").write_text(json.dumps({"properties":orig}))
def rule(name,priority):return dict(name=name,ipAddress=str(ip)+"/32",priority=priority,action="Allow")
temp=dict(orig)
temp["ipSecurityRestrictions"]=a+([rule("cinema-update-probe",110)] if ip not in n else [])
temp["scmIpSecurityRestrictions"]=[rule("cinema-update-scm",100)]
(t/"temporary.json").write_text(json.dumps({"properties":temp}))
PY
apply(){ az rest --method patch --url "$URL" --body "@$TMP/$1.json" -o none; }
verify(){
  az rest --method get --url "$URL" --query properties -o json |
  python3 -c '
import json,sys
p=json.load(sys.stdin); q=json.load(open(sys.argv[1]))["properties"]
for k in ("ipSecurityRestrictionsDefaultAction","scmIpSecurityRestrictionsDefaultAction","scmIpSecurityRestrictionsUseMain"):assert p[k]==q[k],k
for k in ("ipSecurityRestrictions","scmIpSecurityRestrictions"):
    def allow(x):return sorted((r["name"],r["ipAddress"],r["priority"]) for r in x or [] if r["action"]=="Allow")
    assert allow(p.get(k))==allow(q[k]),k
    assert not any(r.get("headers") for r in p.get(k) or [] if r["action"]=="Allow")
' "$TMP/$1.json"
}
success=0
changed=0
cleanup(){
  if [ "$success" != 1 ] && [ "$changed" = 1 ]; then
    echo "Activation not verified; restoring previous startup" >&2
    if az webapp stop -g "$RG" -n "$APP" -o none &&
       az webapp config set -g "$RG" -n "$APP" --startup-file "$PREVIOUS" -o none &&
       [ "$(az webapp config show -g "$RG" -n "$APP" --query appCommandLine -o tsv)" = "$PREVIOUS" ] &&
       az webapp start -g "$RG" -n "$APP" -o none; then
      echo "Previous startup restored; HTTP availability still needs verification"
    else
      az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Disabled -o none || true
      echo "Rollback not confirmed; check Azure" >&2
    fi
  fi
  if [ "$success" != 1 ] && { ! apply original || ! verify original; }; then
    az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Disabled -o none || true
    echo "Network rollback could not be confirmed; check Azure." >&2
  fi
  rm -rf "$TMP"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
apply temporary
verify temporary
kudu(){
  local token
  token=$(az account get-access-token --query accessToken -o tsv)
  printf 'header = "Authorization: Bearer %s"\n' "$token" | curl --config - --fail --silent --show-error --max-time 90 "$@"
}
if [ "$PREVIOUS" = "$V1" ]; then
ready=0
for i in $(seq 1 24); do
  if curl -4 -fsS --max-time 15 "https://$HOST/api/v1/session" > "$TMP/session.json" &&
    python3 -c 'import json,sys;assert json.load(open(sys.argv[1]))["auth_mode"]=="lab_ip"' "$TMP/session.json"; then ready=1;break;fi
  sleep 5
done
test "$ready" = 1
inspect_jobs(){
  curl -4 -fsS --max-time 30 "https://$HOST/api/v1/jobs" > "$TMP/jobs.json" || return 2
  python3 - "$TMP/jobs.json" <<'PY'
import json,sys,time
from datetime import datetime,timezone
rows=json.load(open(sys.argv[1]))
assert isinstance(rows,list)
active=[r for r in rows if r["state"] in ("queued","running","verifying","cancel_requested")]
print("Jobs total:",len(rows),"Active:",len(active))
for r in active:
    updated=r.get("updated")
    age=round(max(0,time.time()-updated)/60,1) if isinstance(updated,(int,float)) else None
    print(json.dumps({"id":r.get("id"),"state":r["state"],"stage":r.get("stage"),
                      "attempt":r.get("attempt"),"progress":r.get("progress"),
                      "minutes_since_update":age},ensure_ascii=False))
sys.exit(10 if active else 0)
PY
}
idle=0
for i in $(seq 1 12); do
  echo "===== JOB CHECK $i ====="
  rc=0
  inspect_jobs || rc=$?
  if [ "$rc" = 0 ]; then idle=1; break; fi
  if [ "$rc" != 10 ]; then echo "Cannot reliably inspect queue; no restart" >&2; exit 1; fi
  sleep 10
done
if [ "$idle" != 1 ]; then
  echo "Queue still active; activation safely deferred. No jobs were cancelled." >&2
  exit 10
fi
echo "PASS queue idle"
fi
cp "$HERE/qaf_video/studio_api/lab.py" "$TMP/cinema-cinematic-v2-lab.py"
cp "$HERE/qaf_video/studio_api/cinematic_assembly.py" "$TMP/cinema-cinematic-v2-assembly.py"
cp "$HERE/qaf_video/studio_api/web/app.js" "$TMP/cinema-cinematic-v2-app.js"
cp "$HERE/qaf_video/studio_api/web/index.html" "$TMP/cinema-cinematic-v2-index.html"
cp "$HERE/deploy/cinema_lab/recover_oryx_cinematic_bootstrap.sh" "$TMP/cinema-cinematic-bootstrap.sh"
bash -n "$TMP/cinema-cinematic-bootstrap.sh"
(cd "$TMP" && sha256sum cinema-cinematic-v2-lab.py cinema-cinematic-v2-assembly.py cinema-cinematic-v2-app.js cinema-cinematic-v2-index.html > cinema-cinematic-v2.sha256)
for f in cinema-cinematic-v2-lab.py cinema-cinematic-v2-assembly.py cinema-cinematic-v2-app.js cinema-cinematic-v2-index.html cinema-cinematic-v2.sha256 cinema-cinematic-bootstrap.sh; do
  kudu "$SCM/api/vfs/site/$f" > "$TMP/$f.remote"
  cmp "$TMP/$f" "$TMP/$f.remote"
  echo "PASS remote $f"
done
echo "PASS existing overlay matches local release; no upload"
if [ "$PREVIOUS" = "$V1" ]; then
  echo "===== FINAL QUEUE CHECK ====="
  inspect_jobs || { echo "Queue no longer idle or unavailable; no restart" >&2; exit 1; }
  echo "===== CONTROLLED STOP / CONFIGURE / START ====="
  changed=1
  az webapp stop -g "$RG" -n "$APP" -o none
  stopped=0
  for i in $(seq 1 20); do
    if [ "$(az webapp show -g "$RG" -n "$APP" --query state -o tsv)" = Stopped ]; then stopped=1; break; fi
    sleep 5
  done
  test "$stopped" = 1
  az webapp config set -g "$RG" -n "$APP" --startup-file "$V2" -o none
  test "$(az webapp config show -g "$RG" -n "$APP" --query appCommandLine -o tsv)" = "$V2"
  echo "PASS V2 startup saved"
  az webapp start -g "$RG" -n "$APP" -o none
else
  echo "V2 startup already configured; no restart requested"
fi
echo "===== VERIFY EXACT SERVED HTML AND JS ====="
ok=0
for i in $(seq 1 60); do
  nonce=$(date +%s)
  code=$(curl -4 -sS --max-time 15 -H 'Cache-Control: no-cache' -H 'Accept-Encoding: identity' -D "$DIAG/last-http.headers" -o "$DIAG/last-index.html" -w "%{http_code}" "https://$HOST/?release_probe=$nonce" || true)
  if [ "$code" = 200 ]; then
    hash=$(sha256sum "$DIAG/last-index.html" | cut -d' ' -f1)
    echo "Attempt $i: HTTP 200 HTML SHA256 $hash"
    if cmp -s "$TMP/cinema-cinematic-v2-index.html" "$DIAG/last-index.html" &&
       curl -4 -fsS --max-time 20 -H 'Cache-Control: no-cache' -H 'Accept-Encoding: identity' "https://$HOST/app.js?release_probe=$nonce" > "$DIAG/last-app.js" &&
       cmp -s "$TMP/cinema-cinematic-v2-app.js" "$DIAG/last-app.js"; then
      ok=1;break
    fi
  else
    echo "Attempt $i: HTTP $code"
  fi
  sleep 10
done
if [ "$ok" != 1 ]; then
  kudu "$SCM/api/vfs/LogFiles/cinema-bootstrap.log" > "$DIAG/bootstrap.log" || true
  az webapp troubleshoot status -g "$RG" -n "$APP" > "$DIAG/container.json" || true
  echo "V2 HTTP verification failed; private diagnostics: $DIAG" >&2
  if [ -s "$DIAG/last-index.html" ]; then
    python3 - "$DIAG/last-index.html" <<'PY'
import sys,re
from pathlib import Path
s=Path(sys.argv[1]).read_text(errors="replace")
print("HTML markers:", {"cinematic":'value="cinematic"' in s,"limit_20000":'maxlength="20000"' in s,"limit_300":'maxlength="300"' in s})
PY
  fi
  exit 1
fi
curl -4 -fsS --max-time 60 "https://$HOST/api/v1/session" | python3 -c 'import json,sys;assert json.load(sys.stdin)["auth_mode"]=="lab_ip"'
curl -4 -fsS --max-time 60 "https://$HOST/api/v1/models" | python3 -c 'import json,sys;d=json.load(sys.stdin);assert d["registered_in_runtime"] is True and d["bundle"]["artifacts_verified"]==14'
curl -4 -fsS --max-time 60 "https://$HOST/manifest.webmanifest" | python3 -c 'import json,sys;assert json.load(sys.stdin)["display"]=="standalone"'
test "$(az webapp config show -g "$RG" -n "$APP" --query appCommandLine -o tsv)" = "$V2"
echo "PASS cinematic UI, passwordless session, PWA manifest, reference upload UI, 14 original artifacts"
apply original
verify original
success=1
printf '%s\n' verified > "$DIAG/result.txt"
sha256sum "$DIAG/last-index.html" "$DIAG/last-app.js"
echo "Updated: https://$HOST"
echo "PASS: original operator-only network rules restored; actual browser upload/render acceptance remains pending."
