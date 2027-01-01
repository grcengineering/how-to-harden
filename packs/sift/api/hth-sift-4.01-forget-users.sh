#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: sift-4.1
#   guide: https://howtoharden.com/guides/sift/#41-delete-user-data-already-sent
#   profile: L1
#   mode: mutating (preview default; explicit HTH_APPLY=1 and matching HTH_CONFIRM_ACCOUNT)
#   requires: bash, curl, jq; a key with the Privacy Rights permission
# =============================================================================
# HTH Sift Control 4.1: Delete User Data Already Sent
# Profile Level: L1 (Crawl)
# Frameworks: NIST SI-12(3), SI-18(4)
# Create Requests and Get Multiple Request Statuses (read 2027-01-01):
#   https://developers.sift.com/docs/curl/privacy-rights-api/overview
# FORGET covers the WHOLE user. Sift documents no way to delete only a page
# title or only a location. It also resets what Sift knows about that user's
# risk. Sift offers this API to a limited list of customers and reviews each
# request, so acceptance is not the same as deletion finished.
# Usage: ./hth-sift-4.01-forget-users.sh users.txt           (preview, sends nothing)
#        HTH_APPLY=1 HTH_CONFIRM_ACCOUNT=$SIFT_ACCOUNT_ID ./hth-sift-4.01-forget-users.sh users.txt > requests.ndjson
#        ./hth-sift-4.01-forget-users.sh --status requests.ndjson > statuses.json
# =============================================================================
set -euo pipefail

# HTH Guide Excerpt: begin forget-users
: "${SIFT_ACCOUNT_ID:?}" "${SIFT_API_KEY:?}"
API="${SIFT_API_BASE:-https://api.sift.com}/v3/accounts/${SIFT_ACCOUNT_ID}/privacyrights/requests"

call() { # call <url> <json file>; the key goes on a file descriptor, not the command line
  curl -fsS --max-time 30 -K <(printf 'user = "%s:"\n' "$SIFT_API_KEY") \
    -H 'Content-Type: application/json' -X POST --data-binary "@$2" "$1"
}
body=$(mktemp); trap 'rm -f "$body"' EXIT

if [ "${1:-}" = "--status" ]; then
  # Up to 5000 IDs per call. IDs Sift does not know are left out of its answer.
  jq -s '{requests: [.[].request_id | select(. != null)][:5000]}' "${2:?requests file}" > "$body"
  call "$API/statuses" "$body" | jq --arg at "$(date -u +%FT%TZ)" '{captured_at: $at, response: .}'
  exit 0
fi

USERS="${1:?file with one Sift user ID per line}"
jq -Rn '[inputs | select(length > 0)] | unique' "$USERS" > "$body"
total=$(jq length "$body"); cp "$body" "$body.all"; trap 'rm -f "$body" "$body.all"' EXIT
if [ "${HTH_APPLY:-0}" != 1 ] || [ "${HTH_CONFIRM_ACCOUNT:-}" != "$SIFT_ACCOUNT_ID" ]; then
  echo "Preview: would ask Sift to delete all data for ${total} users. Nothing was sent." >&2
  exit 0
fi
for ((start = 0; start < total; start += 100)); do
  jq --argjson s "$start" '{users: [.[$s:$s+100][] | {user_id: ., request_type: "FORGET"}]}' "$body.all" > "$body"
  # One line per user. A line with request_status FAILED was not created: send it again.
  call "$API" "$body" | jq -c '.requests[]'
  sleep 19  # limit is 50 calls in 15 minutes
done
# HTH Guide Excerpt: end forget-users
