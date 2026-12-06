#!/usr/bin/env bash
# Run only after configuring single-tenant Microsoft Entra authentication in Portal.
set -euo pipefail
RG=rg-gotogym-video
APP=gotogym-cinema-studio
PLAN=plan-gotogym-video
HOST=gotogym-cinema-studio.azurewebsites.net
ZIP="${1:?path to verified zip}"
IP="${2:?Cloud Shell public IPv4 for temporary SCM restriction}"
test -s "$ZIP"
python -c 'import ipaddress,sys; assert ipaddress.ip_address(sys.argv[1]).version==4' "$IP"
TENANT=$(az account show --query tenantId -o tsv)
OID=$(az ad signed-in-user show --query id -o tsv)
test -n "$TENANT" && test -n "$OID"
ID=$(az webapp show -g "$RG" -n "$APP" --query id -o tsv)
test "$(az webapp show -g "$RG" -n "$APP" --query publicNetworkAccess -o tsv)" = Disabled
test "$(az appservice plan show -g "$RG" -n "$PLAN" --query sku.capacity -o tsv)" = 1
test "$(az appservice plan show -g "$RG" -n "$PLAN" --query sku.name -o tsv)" = B1
AUTH=$(az rest --method get --url "https://management.azure.com$ID/config/authsettingsV2/list?api-version=2023-12-01" --query 'properties.{enabled:platform.enabled,required:globalValidation.requireAuthentication,aad:identityProviders.azureActiveDirectory.enabled,issuer:identityProviders.azureActiveDirectory.registration.openIdIssuer}' -o json)
python -c 'import json,sys; a=json.loads(sys.argv[1]); assert a["enabled"] is True and a["required"] is True and a["aad"] is True and sys.argv[2].lower() in a["issuer"].lower(), "Configure single-tenant Entra auth before deployment"' "$AUTH" "$TENANT"
SECRET=$(python -c 'import secrets;print(secrets.token_hex(32))')
# BFF allowlist starts with the currently signed-in human account only.
az webapp config appsettings set -g "$RG" -n "$APP" --settings \
  SCM_DO_BUILD_DURING_DEPLOYMENT=true CINEMA_DATA_DIR=/home/cinema-lab-data \
  CINEMA_TENANT_ID="$TENANT" CINEMA_ALLOWED_OIDS="$OID" CINEMA_CSRF_SECRET="$SECRET" \
  CINEMA_ORIGIN="https://$HOST" WEBSITE_AUTH_AAD_REQUIRE_CLIENT_SERVICE_PRINCIPAL=true -o none
unset SECRET
az webapp config set -g "$RG" -n "$APP" --startup-file "bash startup.sh" --always-on true -o none
# New app only: keep main site denied during deploy; allow only this SCM IPv4.
az webapp config access-restriction set -g "$RG" -n "$APP" --default-action Deny --scm-default-action Deny --use-same-restrictions-for-scm-site false -o none
RULE="cinema-deploy-$(date +%s)"
az webapp config access-restriction add -g "$RG" -n "$APP" --rule-name "$RULE" --action Allow --priority 100 --ip-address "$IP/32" --scm-site true -o none
success=0
cleanup(){
  az webapp config access-restriction remove -g "$RG" -n "$APP" --rule-name "$RULE" --scm-site true -o none || true
  if [ "$success" != 1 ]; then az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Disabled -o none || true; fi
}
trap cleanup EXIT
az webapp update -g "$RG" -n "$APP" --set publicNetworkAccess=Enabled -o none
az webapp deploy -g "$RG" -n "$APP" --src-path "$ZIP" --type zip --restart true --timeout 1200000 -o none
# Main site internet-reachable, but Entra authentication and BFF allowlist required.
az webapp config access-restriction set -g "$RG" -n "$APP" --default-action Allow --scm-default-action Deny -o none
for route in / /api/v1/projects /api/v1/models; do
  code=$(curl -sS --max-time 25 -o /dev/null -w '%{http_code}' "https://$HOST$route")
  case "$code" in 302|401|403) ;; *) echo "Unexpected anonymous response $code for $route"; exit 1;; esac
done
success=1
echo "DEPLOYED: https://$HOST"
echo "Anonymous rejection checked. Sign in and complete the authenticated render acceptance."
