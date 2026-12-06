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
if [ ! -s "$PWFILE" ]; then python -c 'import secrets;print(secrets.token_urlsafe(32))' > "$PWFILE"; fi
chmod 600 "$PWFILE"
HASH=$(python -c 'import hashlib,sys;from pathlib import Path;print(hashlib.sha256(Path(sys.argv[1]).read_text().strip().encode()).hexdigest())' "$PWFILE")
SECRET=$(python -c 'import secrets;print(secrets.token_hex(32))')
az webapp config appsettings set -g "$RG" -n "$APP" --settings \
 SCM_DO_BUILD_DURING_DEPLOYMENT=true CINEMA_DATA_DIR=/home/cinema-lab-data \
 CINEMA_AUTH_MODE=lab_basic CINEMA_LAB_PASSWORD_SHA256="$HASH" CINEMA_CSRF_SECRET="$SECRET" \
 CINEMA_ORIGIN="https://$HOST" -o none
unset HASH SECRET
az webapp config set -g "$RG" -n "$APP" --startup-file "bash startup.sh" --always-on true -o none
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
az webapp config access-restriction add -g "$RG" -n "$APP" --rule-name "$SCM_RULE" --action Allow --priority 100 --ip-address "$SCM_IP/32" --scm-site true -o none
az webapp config access-restriction add -g "$RG" -n "$APP" --rule-name "$PROBE_RULE" --action Allow --priority 100 --ip-address "$SCM_IP/32" -o none
az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Enabled -o none
az webapp deploy -g "$RG" -n "$APP" --src-path "$ZIP" --type zip --restart true --timeout 1200000 -o none
for i in $(seq 1 20); do
  code=$(curl -sS --max-time 15 -o /dev/null -w '%{http_code}' "https://$HOST/api/v1/session" || true)
  [ "$code" = 401 ] && break
  sleep 5
done
test "$code" = 401
authcurl(){ printf 'user = "cinema:%s"\n' "$(cat "$PWFILE")" | curl --config - --fail --silent --show-error --max-time 60 "https://$HOST$1"; }
authcurl /api/v1/session | python -c 'import json,sys;d=json.load(sys.stdin);assert d["auth_mode"]=="lab_basic";print("Private application authentication OK")'
authcurl /api/v1/models | python -c 'import json,sys;d=json.load(sys.stdin);assert d["registered_in_runtime"] is True; print("Verified research bundle:",d["bundle"]["artifacts_verified"])'
az webapp config access-restriction add -g "$RG" -n "$APP" --rule-name "$BROWSER_RULE" --action Allow --priority 110 --ip-address "$BROWSER_IP/32" -o none
success=1
echo "DEPLOYED: https://$HOST (operator IP only)"
echo "Username: cinema"
echo "Password is stored in $PWFILE. Read locally; never paste it into chat."
echo "No Microsoft login required. Finish actual 60s research render in the browser."
