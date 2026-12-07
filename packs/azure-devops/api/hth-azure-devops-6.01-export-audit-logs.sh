#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: azure-devops-6.1
#   guide: https://howtoharden.com/guides/azure-devops/#61-enable-audit-logging
#   profile: L1
#   mode: read-only
#   requires: AZDO_ORG, START_TIME, END_TIME, AZDO_ENTRA_TOKEN (read auditing), curl, jq, sibling common.sh
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
ado_init

# HTH Guide Excerpt: begin cli-export-audit-logs
# https://learn.microsoft.com/en-us/rest/api/azure/devops/audit/audit-log/query
# Write minimized JSONL. Publish a completed window only after successful exit.
url="https://auditservice.dev.azure.com/$AZDO_ORG/_apis/audit/auditlog"
: "${START_TIME:?UTC start time required}" "${END_TIME:?UTC end time required}"
cursor=''
for ((page=1; page<=1000; page++)); do
  args=(--data 'api-version=7.1-preview.1' --data-urlencode "startTime=$START_TIME" --data-urlencode "endTime=$END_TIME")
  [[ -z $cursor ]] || args+=(--data-urlencode "continuationToken=$cursor")
  response=$(ado_get "$url" "${args[@]}") || exit 2
  jq -e '(.decoratedAuditLogEntries | type == "array") and (.hasMore | type == "boolean") and
    all(.decoratedAuditLogEntries[]; (.timestamp | type == "string") and (.actionId | type == "string"))' <<< "$response" >/dev/null || exit 2
  jq -c '.decoratedAuditLogEntries[] | {timestamp, actionId}' <<< "$response"
  if jq -e '.hasMore == false' <<< "$response" >/dev/null; then exit 0; fi
  next=$(jq -er '.continuationToken | strings | select(length > 0)' <<< "$response") || exit 2
  [[ $next != "$cursor" ]] || exit 2
  cursor=$next
done
echo 'Incomplete audit export: page limit reached' >&2; exit 2
# HTH Guide Excerpt: end cli-export-audit-logs
