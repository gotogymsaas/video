#!/usr/bin/env bash
# Operator-run recovery of existing compiled archive; no redeploy.
set -euo pipefail
RG=rg-gotogym-video
APP=gotogym-cinema-studio
HOST="$APP.azurewebsites.net"
SCM="https://$APP.scm.azurewebsites.net"
ZIP="${1:?original verified ZIP}"
BROWSER_IP="${2:?operator browser IPv4}"
SCM_IP="${3:?Cloud Shell IPv4}"
PWFILE="$HOME/.cinema-lab-password"
HERE=$(cd "$(dirname "$0")" && pwd)
test -s "$PWFILE"
test -s "$ZIP"
printf '%s  %s\n' 2d708ce7ce3f829e447f75be891aa2c8cf84ae0f86785f5b237ebdb1e9be025e "$ZIP" | sha256sum -c
python3 -c 'import ipaddress,sys; assert all(ipaddress.ip_address(a).version==4 and ipaddress.ip_address(a).is_global for a in sys.argv[1:])' "$BROWSER_IP" "$SCM_IP"
test "$(az webapp show -g "$RG" -n "$APP" --query publicNetworkAccess -o tsv)" = Disabled
test "$(az webapp show -g "$RG" -n "$APP" --query httpsOnly -o tsv)" = true
test "$(az webapp config show -g "$RG" -n "$APP" --query linuxFxVersion -o tsv)" = 'PYTHON|3.11'
test "$(az webapp config appsettings list -g "$RG" -n "$APP" --query "[?name=='CINEMA_AUTH_MODE'].value | [0]" -o tsv)" = lab_basic
ID=$(az webapp show -g "$RG" -n "$APP" --query id -o tsv)
az rest --method get --url "https://management.azure.com$ID/deployments?api-version=2024-11-01" -o json | python3 -c '
import json,sys
rows=[r["properties"] for r in json.load(sys.stdin)["value"]]
assert any(str(r.get("status"))=="4" and r.get("active") for r in rows)
assert not any(str(r.get("status")) in ("0","1","2") for r in rows)
print("Existing active installation; no pending deployment")
'
az webapp config access-restriction set -g "$RG" -n "$APP" --default-action Deny --scm-default-action Deny --use-same-restrictions-for-scm-site false -o none
az webapp config access-restriction show -g "$RG" -n "$APP" -o json | python3 -c '
import json,sys
d=json.load(sys.stdin)
assert d["ipSecurityRestrictionsDefaultAction"]=="Deny" and d["scmIpSecurityRestrictionsDefaultAction"]=="Deny"
assert not any(r.get("action","").lower()=="allow" for k in ("ipSecurityRestrictions","scmIpSecurityRestrictions") for r in d.get(k) or [])
'
STAMP=$(date +%s)
DIAG="$HOME/cinema-recovery-$STAMP"
mkdir -m 700 "$DIAG"
SR="cinema-recovery-scm-$STAMP"
PR="cinema-recovery-probe-$STAMP"
BR="cinema-recovery-browser-$STAMP"
success=0
cleanup(){
  if [ "$success" != 1 ]; then
    az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Disabled -o none || true
    az webapp config access-restriction remove -g "$RG" -n "$APP" --rule-name "$BR" -o none 2>/dev/null || true
  fi
  az webapp config access-restriction remove -g "$RG" -n "$APP" --rule-name "$SR" --scm-site true -o none 2>/dev/null || true
  az webapp config access-restriction remove -g "$RG" -n "$APP" --rule-name "$PR" -o none 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
az webapp config access-restriction add -g "$RG" -n "$APP" --rule-name "$SR" --action Allow --priority 100 --ip-address "$SCM_IP/32" --scm-site true -o none
az webapp config access-restriction add -g "$RG" -n "$APP" --rule-name "$PR" --action Allow --priority 100 --ip-address "$SCM_IP/32" -o none
az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Enabled -o none
kudu(){
  local token
  token=$(az account get-access-token --query accessToken -o tsv)
  printf 'header = "Authorization: Bearer %s"\n' "$token" | curl --config - --fail --silent --show-error --max-time 90 "$@"
}
ready=0
for i in $(seq 1 12); do
  if kudu "$SCM/api/vfs/site/wwwroot/" > "$DIAG/wwwroot.json"; then ready=1; break; fi
  sleep 10
done
test "$ready" = 1
python3 - "$DIAG/wwwroot.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
assert any(r.get("name")=="output.tar.zst" and r.get("size",0)>0 for r in d), "Existing compressed build not present"
PY
# Derive the integrity ledger from the exact known-good local package,
# not from unverified archive names or the current source branch.
python3 - "$ZIP" "$DIAG/release.sha256" <<'PY'
import hashlib,sys,zipfile
names=("startup.sh","bin/ffmpeg","bin/ffprobe","qaf_video/core.py",
"qaf_video/studio_api/lab.py","qaf_video/studio_api/research_bundle.py",
"qaf_video/studio_api/research_film.py","qaf_video/studio_api/web/index.html",
"qaf_video/studio_api/web/app.js","qaf_video/studio_api/web/manifest.webmanifest",
"research_bundle/source.json","research_bundle/development_manifest.json","research_bundle/motion.bvh")
with zipfile.ZipFile(sys.argv[1]) as z,open(sys.argv[2],"w") as f:
    for name in names:
        h=hashlib.sha256()
        with z.open(name) as src:
            for chunk in iter(lambda:src.read(1048576),b""):h.update(chunk)
        f.write(f"{h.hexdigest()}  {name}\n")
PY
bash -n "$HERE/recover_oryx_bootstrap.sh"
for spec in "recover_oryx_bootstrap.sh:cinema-bootstrap-v1.sh" "release.sha256:cinema-release-v1.sha256"; do
  src="${spec%%:*}"; dest="${spec#*:}"
  if [ "$src" = release.sha256 ]; then src="$DIAG/$src"; else src="$HERE/$src"; fi
  kudu --request PUT --header 'If-Match: *' --header 'Content-Type: application/octet-stream' --data-binary "@$src" "$SCM/api/vfs/site/$dest" >/dev/null
  kudu "$SCM/api/vfs/site/$dest" > "$DIAG/$dest"
  cmp "$src" "$DIAG/$dest"
done
echo "Recovery bootstrap uploaded and verified (not a ZIP deployment)"
az webapp config set -g "$RG" -n "$APP" --startup-file "bash /home/site/cinema-bootstrap-v1.sh" -o none
echo "===== CHECK STARTUP ====="
code=000
for i in $(seq 1 24); do
  code=$(curl -sS --max-time 12 -o /dev/null -w '%{http_code}' "https://$HOST/api/v1/session" || true)
  echo "HTTP $code"
  [ "$code" = 401 ] && break
  sleep 5
done
if [ "$code" != 401 ]; then
  kudu "$SCM/api/vfs/LogFiles/cinema-bootstrap.log" > "$DIAG/bootstrap.log" || true
  echo "Startup not verified. Diagnostics: $DIAG"
  if [ -s "$DIAG/bootstrap.log" ]; then tail -n 50 "$DIAG/bootstrap.log"; fi
  exit 1
fi
authcurl(){ printf 'user = "cinema:%s"\n' "$(cat "$PWFILE")" | curl --config - --fail --silent --show-error --max-time 60 "https://$HOST$1"; }
authcurl /api/v1/session | python3 -c 'import json,sys;d=json.load(sys.stdin);assert d["auth_mode"]=="lab_basic";print("PASS private auth")'
authcurl / | python3 -c 'import sys;assert "production-mode" in sys.stdin.read();print("PASS Cinema PWA")'
authcurl /manifest.webmanifest | python3 -c 'import json,sys;assert json.load(sys.stdin)["display"]=="standalone";print("PASS PWA manifest")'
authcurl /api/v1/models | python3 -c 'import json,sys;d=json.load(sys.stdin);assert d["registered_in_runtime"] is True and d["bundle"]["artifacts_verified"]==14;print("PASS 14 artifacts")'
az webapp config access-restriction add -g "$RG" -n "$APP" --rule-name "$BR" --action Allow --priority 110 --ip-address "$BROWSER_IP/32" -o none
success=1
echo "CINEMA LAB RECOVERED: https://$HOST"
echo "Browser-only IP rule; SCM and probe rules removed on exit."
