#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: wiz-3.2
#   guide: https://howtoharden.com/guides/wiz/#32-api-access-monitoring
#   profile: L2
#   mode: read-only
#   requires: commercial WIZ_API_URL, WIZ_TOKEN (read audit entries), curl, jq
# Wiz §3.2. Audit metadata sample from the commercial regional API, using the
# read-only selection documented by the Cribl Wiz audit collector.
# https://www.wiz.io/integrations
# https://github.com/criblio/collector-templates/blob/main/collectors/rest/wiz/collector-wiz-auditlogentries.json
set -euo pipefail

# HTH Guide Excerpt: begin api-audit-query
# Supply the endpoint from the tenant's API settings and an already-issued,
# audit-readable token. No actor, request details, IP or token is printed.
[[ ${WIZ_API_URL:-} =~ ^https://api\.[a-z0-9-]+\.app\.wiz\.io/graphql$ &&
   ${WIZ_TOKEN:-} =~ ^[A-Za-z0-9._~-]+$ ]] || {
  echo 'Requires an approved commercial Wiz regional endpoint and audit-read token' >&2; exit 2;
}
query='query SampleAudit { auditLogEntries(first: 100) { nodes { action status timestamp } pageInfo { hasNextPage } } }'
jq -nc --arg q "$query" '{query:$q}' |
  curl -q --proto '=https' --max-time 60 --silent --show-error --fail --header @/dev/fd/3 \
    -H 'Content-Type: application/json' --data-binary @- "$WIZ_API_URL" 3<<<"Authorization: Bearer $WIZ_TOKEN" |
  jq -ce 'if (.errors // [] | length) > 0 then error("audit query failed")
    else .data.auditLogEntries |
      if (.nodes | type == "array") and (.pageInfo.hasNextPage | type == "boolean") and
         all(.nodes[]; (.action | type == "string") and (.timestamp | type == "string") and (.status | type == "string"))
      then {sampled: (.nodes | length), more: .pageInfo.hasNextPage, byStatus: (.nodes | group_by(.status) | map({status:.[0].status, count:length}))}
      else error("invalid audit page") end end'
# HTH Guide Excerpt: end api-audit-query
