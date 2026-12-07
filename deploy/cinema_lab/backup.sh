#!/usr/bin/env bash
# Explicit operator-run backup to existing private container. No new resources.
set -euo pipefail
ACCOUNT=stgotogymvideo001
CONTAINER=artifacts
ACCESS=$(az storage container show --account-name "$ACCOUNT" --name "$CONTAINER" --auth-mode login --query properties.publicAccess -o tsv)
case "$ACCESS" in ""|None|null) ;; *) echo "Container is not private"; exit 1;; esac
PREFIX="cinema-lab/research-backups/$(date -u +%Y%m%d-%H%M%S)"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
shopt -s nullglob
archives=("$HOME"/cinema-*.tar.gz)
test "${#archives[@]}" -gt 0
for f in "${archives[@]}"; do
  name=$(basename "$f")
  sum=$(sha256sum "$f"|cut -d' ' -f1)
  az storage blob upload --account-name "$ACCOUNT" --container-name "$CONTAINER" --name "$PREFIX/$name" --file "$f" --auth-mode login --overwrite false --metadata sha256="$sum" -o none
  az storage blob download --account-name "$ACCOUNT" --container-name "$CONTAINER" --name "$PREFIX/$name" --file "$TMP/$name" --auth-mode login -o none
  test "$(sha256sum "$TMP/$name"|cut -d' ' -f1)" = "$sum"
  printf '%s  %s\n' "$sum" "$name" >> "$TMP/SHA256SUMS"
  rm "$TMP/$name"
done
az storage blob upload --account-name "$ACCOUNT" --container-name "$CONTAINER" --name "$PREFIX/SHA256SUMS" --file "$TMP/SHA256SUMS" --auth-mode login --overwrite false -o none
cat "$TMP/SHA256SUMS"
echo "Verified private archive backup prefix: $PREFIX"
