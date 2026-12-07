#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: azure-devops-1.3
#   guide: https://howtoharden.com/guides/azure-devops/#13-configure-personal-access-token-policies
#   profile: L1
#   mode: read-only
#   requires: AZDO_ORG, AZDO_ENTRA_TOKEN (delegated user, vso.pats), curl, jq, sibling common.sh
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
ado_init

# HTH Guide Excerpt: begin cli-audit-pats
# Only the delegated user's active PATs in this organization. Requires vso.pats.
# https://learn.microsoft.com/en-us/azure/devops/integrate/get-started/authentication/pats
# https://learn.microsoft.com/en-us/rest/api/azure/devops/tokens/pats/list
url="https://vssps.dev.azure.com/$AZDO_ORG/_apis/tokens/pats"
cursor=''
for ((page=1; page<=1000; page++)); do
  args=(--data 'api-version=7.1-preview.1' --data 'displayFilterOption=active')
  [[ -z $cursor ]] || args+=(--data-urlencode "continuationToken=$cursor")
  response=$(ado_get "$url" "${args[@]}") || exit 2
  jq -e '(.patTokens | type == "array") and
    all(.patTokens[]; (.scope | type == "string") and (.validTo | type == "string")) and
    (.continuationToken == null or (.continuationToken | type == "string"))' <<< "$response" >/dev/null || exit 2
  jq -c '.patTokens[] | {scope, validTo}' <<< "$response"
  next=$(jq -r '.continuationToken // ""' <<< "$response")
  [[ -n $next ]] || exit 0
  [[ $next != "$cursor" ]] || exit 2
  cursor=$next
done
echo 'Incomplete PAT inventory: page limit reached' >&2; exit 2
# HTH Guide Excerpt: end cli-audit-pats
