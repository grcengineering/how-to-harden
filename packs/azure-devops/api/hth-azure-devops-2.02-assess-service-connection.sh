#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: azure-devops-2.2
#   guide: https://howtoharden.com/guides/azure-devops/#22-audit-and-rotate-legacy-service-connections
#   profile: L1
#   mode: read-only
#   requires: AZDO_ORG, AZDO_PROJECT_ID, AZDO_ENDPOINT_ID, AZDO_ENTRA_TOKEN (read selected endpoint), curl, jq, sibling common.sh
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
ado_init

# HTH Guide Excerpt: begin api-assess-service-connection
# https://learn.microsoft.com/en-us/rest/api/azure/devops/serviceendpoint/endpoints/get
# Approval and rotation occur separately in the service connection's native workflow.
uuid='^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
[[ ${AZDO_PROJECT_ID:-} =~ $uuid && ${AZDO_ENDPOINT_ID:-} =~ $uuid ]] || {
  echo 'Supply the approved project and service endpoint UUIDs' >&2; exit 2;
}
url="https://dev.azure.com/$AZDO_ORG/$AZDO_PROJECT_ID/_apis/serviceendpoint/endpoints/$AZDO_ENDPOINT_ID"
ado_get "$url" --data 'api-version=7.1' |
  jq -ce --arg id "$AZDO_ENDPOINT_ID" '
    if ((.id | ascii_downcase) == ($id | ascii_downcase)) and (.type | type == "string") and
       (.authorization.scheme | type == "string")
    then {type, scheme: .authorization.scheme}
    else error("missing or out-of-scope service connection") end'
# HTH Guide Excerpt: end api-assess-service-connection
