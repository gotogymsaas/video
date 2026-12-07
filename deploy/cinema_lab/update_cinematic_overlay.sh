#!/usr/bin/env bash
# Private pilot update: no resource creation, no full ZIP, no auth-mode change.
set -euo pipefail
umask 077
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
test "$PREVIOUS" = 'bash /home/site/cinema-ip-bootstrap.sh'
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
    az webapp config set -g "$RG" -n "$APP" --startup-file "$PREVIOUS" -o none ||
      az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Disabled -o none || true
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
ready=0
for i in $(seq 1 24); do
  if curl -fsS --max-time 15 "https://$HOST/api/v1/session" > "$TMP/session.json" &&
    python3 -c 'import json,sys;assert json.load(open(sys.argv[1]))["auth_mode"]=="lab_ip"' "$TMP/session.json"; then ready=1;break;fi
  sleep 5
done
test "$ready" = 1
curl -fsS --max-time 60 "https://$HOST/api/v1/jobs" | python3 -c 'import json,sys;assert not any(x["state"] in ("queued","running","verifying","cancel_requested") for x in json.load(sys.stdin)), "Active render: do not restart"'
cp "$HERE/qaf_video/studio_api/lab.py" "$TMP/cinema-cinematic-v2-lab.py"
cp "$HERE/qaf_video/studio_api/cinematic_assembly.py" "$TMP/cinema-cinematic-v2-assembly.py"
cp "$HERE/qaf_video/studio_api/web/app.js" "$TMP/cinema-cinematic-v2-app.js"
cp "$HERE/qaf_video/studio_api/web/index.html" "$TMP/cinema-cinematic-v2-index.html"
cp "$HERE/deploy/cinema_lab/recover_oryx_cinematic_bootstrap.sh" "$TMP/cinema-cinematic-bootstrap.sh"
bash -n "$TMP/cinema-cinematic-bootstrap.sh"
(cd "$TMP" && sha256sum cinema-cinematic-v2-lab.py cinema-cinematic-v2-assembly.py cinema-cinematic-v2-app.js cinema-cinematic-v2-index.html > cinema-cinematic-v2.sha256)
for f in cinema-cinematic-v2-lab.py cinema-cinematic-v2-assembly.py cinema-cinematic-v2-app.js cinema-cinematic-v2-index.html cinema-cinematic-v2.sha256 cinema-cinematic-bootstrap.sh; do
  kudu --request PUT --header 'If-Match: *' --header 'Content-Type: application/octet-stream' --data-binary "@$TMP/$f" "$SCM/api/vfs/site/$f" >/dev/null
  kudu "$SCM/api/vfs/site/$f" > "$TMP/$f.remote"
  cmp "$TMP/$f" "$TMP/$f.remote"
done
echo "PASS verified small overlay"
# One startup configuration change. Existing release remains intact.
changed=1
az webapp config set -g "$RG" -n "$APP" --startup-file "bash /home/site/cinema-cinematic-bootstrap.sh" -o none
ok=0
for i in $(seq 1 30); do
  if curl -fsS --max-time 15 "https://$HOST/" > "$TMP/index" &&
    grep -q 'maxlength="20000"' "$TMP/index" &&
    grep -q 'value="cinematic"' "$TMP/index"; then ok=1;break;fi
  sleep 5
done
if [ "$ok" != 1 ]; then
  kudu "$SCM/api/vfs/LogFiles/cinema-bootstrap.log" > "$HOME/cinema-cinematic-startup.log" || true
  exit 1
fi
curl -fsS --max-time 60 "https://$HOST/api/v1/session" | python3 -c 'import json,sys;assert json.load(sys.stdin)["auth_mode"]=="lab_ip"'
curl -fsS --max-time 60 "https://$HOST/api/v1/models" | python3 -c 'import json,sys;d=json.load(sys.stdin);assert d["registered_in_runtime"] is True and d["bundle"]["artifacts_verified"]==14'
echo "PASS cinematic UI, passwordless session, 14 original artifacts"
apply original
verify original
success=1
echo "Updated: https://$HOST"
echo "PASS: original operator-only network rules restored; actual browser upload/render acceptance remains pending."
