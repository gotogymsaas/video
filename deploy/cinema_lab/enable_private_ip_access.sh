#!/usr/bin/env bash
# Temporary single-operator IP-only lab. No new resources, no rebuild.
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
test "$(az webapp config show -g "$RG" -n "$APP" --query appCommandLine -o tsv)" = 'bash /home/site/cinema-bootstrap-v1.sh'
test "$(az webapp config appsettings list -g "$RG" -n "$APP" --query "[?name=='CINEMA_AUTH_MODE'].value | [0]" -o tsv)" = lab_basic
# Private endpoints bypass App Service access restrictions: refuse them.
az rest --method get --url "$ARM/privateEndpointConnections?api-version=2024-11-01" -o json |
python3 -c 'import json,sys; assert json.load(sys.stdin)["value"]==[], "Private endpoints present; IP-only mode not safe"'
az rest --method get --url "$ARM/deployments?api-version=2024-11-01" -o json |
python3 -c 'import json,sys; assert not any(str(r["properties"].get("status")) in ("0","1","2") for r in json.load(sys.stdin)["value"]), "Deployment pending"'
az rest --method get --url "$URL" --query properties -o json > "$TMP/before.json"
BROWSER_IP=$(python3 - "$TMP/before.json" <<'PY'
import json,sys,ipaddress
p=json.load(open(sys.argv[1]))
assert p["ipSecurityRestrictionsDefaultAction"]=="Deny"
assert p["scmIpSecurityRestrictionsDefaultAction"]=="Deny"
assert p["scmIpSecurityRestrictionsUseMain"] is False
a=[r for r in p["ipSecurityRestrictions"] if r["action"]=="Allow"]
assert len(a)==1 and a[0]["name"]=="cinema-operator" and not a[0].get("headers")
assert not any(r["action"]=="Allow" for r in p.get("scmIpSecurityRestrictions") or [])
ip=ipaddress.ip_network(a[0]["ipAddress"],strict=True)
assert ip.version==4 and ip.prefixlen==32 and ip.network_address.is_global
print(ip.network_address)
PY
)
SCM_IP=""
for u in https://api.ipify.org https://checkip.amazonaws.com https://ipv4.icanhazip.com; do
  SCM_IP=$(curl -4 -fsS --max-time 10 "$u" || true)
  if python3 -c 'import ipaddress,sys; a=ipaddress.ip_address(sys.argv[1]); assert a.version==4 and a.is_global' "$SCM_IP" 2>/dev/null; then break; fi
  SCM_IP=""
done
test -n "$SCM_IP"
python3 - "$TMP" "$BROWSER_IP" "$SCM_IP" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]); b,s=sys.argv[2:]
def rule(name,ip,priority):return dict(name=name,ipAddress=ip+"/32",action="Allow",priority=priority)
for temp in (False,True):
    main=[rule("cinema-operator",b,100)]
    if temp and s!=b:main.append(rule("cinema-probe",s,110))
    d={"properties":{"ipSecurityRestrictionsDefaultAction":"Deny","scmIpSecurityRestrictionsDefaultAction":"Deny","scmIpSecurityRestrictionsUseMain":False,"ipSecurityRestrictions":main,"scmIpSecurityRestrictions":[rule("cinema-scm",s,100)] if temp else []}}
    (p/("temporary.json" if temp else "final.json")).write_text(json.dumps(d))
PY
apply(){ az rest --method patch --url "$URL" --body "@$TMP/$1.json" -o none; }
verify(){
  az rest --method get --url "$URL" --query properties -o json |
  python3 -c '
import json,sys
p=json.load(sys.stdin); q=json.load(open(sys.argv[1]))["properties"]
for k in ("ipSecurityRestrictionsDefaultAction","scmIpSecurityRestrictionsDefaultAction","scmIpSecurityRestrictionsUseMain"):assert p[k]==q[k],k
for k in ("ipSecurityRestrictions","scmIpSecurityRestrictions"):
    def allows(x):return sorted((r["name"],r["ipAddress"],r["priority"]) for r in x or [] if r["action"]=="Allow")
    assert allows(p.get(k))==allows(q[k]),k
    assert not any(r.get("headers") for r in p.get(k) or [] if r["action"]=="Allow")
' "$TMP/$1.json"
}
success=0
cleanup(){
  if [ "$success" != 1 ]; then
    az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Disabled -o none || true
    apply final || true
    echo "Recovery not verified; network disabled if rollback succeeded."
  fi
  rm -rf "$TMP"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
apply temporary
verify temporary
az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Enabled -o none
kudu(){
  local token
  token=$(az account get-access-token --query accessToken -o tsv)
  printf 'header = "Authorization: Bearer %s"\n' "$token" | curl --config - --fail --silent --show-error --max-time 90 "$@"
}
ready=0
for i in $(seq 1 12); do
  if kudu "$SCM/api/vfs/site/wwwroot/" > "$TMP/root.json"; then ready=1; break; fi
  sleep 10
done
test "$ready" = 1
cp "$HERE/qaf_video/studio_api/lab.py" "$TMP/cinema-ip-v1-lab.py"
cp "$HERE/qaf_video/studio_api/web/app.js" "$TMP/cinema-ip-v1-app.js"
cp "$HERE/deploy/cinema_lab/recover_oryx_ip_bootstrap.sh" "$TMP/cinema-ip-bootstrap.sh"
bash -n "$TMP/cinema-ip-bootstrap.sh"
(cd "$TMP" && sha256sum cinema-ip-v1-lab.py cinema-ip-v1-app.js > cinema-ip-v1.sha256)
for f in cinema-ip-v1-lab.py cinema-ip-v1-app.js cinema-ip-v1.sha256 cinema-ip-bootstrap.sh; do
  kudu --request PUT --header 'If-Match: *' --header 'Content-Type: application/octet-stream' --data-binary "@$TMP/$f" "$SCM/api/vfs/site/$f" >/dev/null
  kudu "$SCM/api/vfs/site/$f" > "$TMP/$f.remote"
  cmp "$TMP/$f" "$TMP/$f.remote"
done
echo "PASS: small overlay uploaded and verified"
# Existing application and worker can restart; no deployment in progress.
az webapp config set -g "$RG" -n "$APP" --startup-file "bash /home/site/cinema-ip-bootstrap.sh" -o none
verify temporary
az webapp config appsettings set -g "$RG" -n "$APP" --settings CINEMA_AUTH_MODE=lab_ip CINEMA_IP_GATE_CONFIRMED=1 -o none
echo "===== CHECK PASSWORDLESS SERVICE ====="
ok=0
for i in $(seq 1 24); do
  if curl -fsS --max-time 15 "https://$HOST/api/v1/session" > "$TMP/session.json" &&
      python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["auth_mode"]=="lab_ip"' "$TMP/session.json"; then
    ok=1; break
  fi
  sleep 5
done
if [ "$ok" != 1 ]; then
  kudu "$SCM/api/vfs/LogFiles/cinema-bootstrap.log" > "$HOME/cinema-ip-bootstrap-diagnostic.log" || true
  echo "Startup failed; diagnostic stored locally."
  exit 1
fi
curl -fsS --max-time 60 "https://$HOST/" | python3 -c 'import sys;assert "production-mode" in sys.stdin.read()'
curl -fsS --max-time 60 "https://$HOST/api/v1/models" | python3 -c 'import json,sys;d=json.load(sys.stdin);assert d["registered_in_runtime"] is True and d["bundle"]["artifacts_verified"]==14'
curl -fsS --max-time 60 "https://$HOST/manifest.webmanifest" | python3 -c 'import json,sys;assert json.load(sys.stdin)["display"]=="standalone"'
echo "PASS: no credentials, PWA and 14 artifacts"
apply final
verify final
test "$(az webapp show -g "$RG" -n "$APP" --query publicNetworkAccess -o tsv)" = Enabled
success=1
echo "PASS: browser IP only; SCM and temporary probe blocked"
echo "https://$HOST"
