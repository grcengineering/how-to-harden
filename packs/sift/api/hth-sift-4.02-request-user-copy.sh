#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: sift-4.2
#   guide: https://howtoharden.com/guides/sift/#42-check-what-sift-holds-about-a-test-user
#   profile: L2
#   mode: mutating
#   requires: bash, curl, jq; a key with the Privacy Rights permission
# =============================================================================
# HTH Sift Control 4.2: Check What Sift Holds About a Test User
# Profile Level: L2 (Walk)
# Frameworks: NIST CA-7, SI-12
# Create Requests, Get a Request Status, Download Access Data (read 2027-01-01):
#   https://developers.sift.com/docs/curl/privacy-rights-api/overview
# ACCESS creates a request in your account and changes no user data. Use a test
# user you planted text for. The ZIP holds personal data: store and delete it
# as such. Sift does not document what is inside it, or how complete it is.
# Usage: ... request hth-test-user-1 | ... status REQUEST_ID | ... download REQUEST_ID copy.zip
# =============================================================================
set -euo pipefail

# HTH Guide Excerpt: begin request-user-copy
: "${SIFT_ACCOUNT_ID:?}" "${SIFT_API_KEY:?}"
BASE="${SIFT_API_BASE:-https://api.sift.com}"
# HTTPS only, so the key never crosses the network in clear text. Plain http is
# accepted for 127.0.0.1 and localhost, for local tests.
[[ "$BASE" =~ ^https://[A-Za-z0-9.-]+(:[0-9]+)?$ || "$BASE" =~ ^http://(127\.0\.0\.1|localhost)(:[0-9]+)?$ ]] ||
  { echo "SIFT_API_BASE must be https://host" >&2; exit 2; }
API="${BASE}/v3/accounts/${SIFT_ACCOUNT_ID}/privacyrights/requests"
sift() { curl -fsS --max-time 60 -K <(printf 'user = "%s:"\n' "$SIFT_API_KEY") "$@"; }
need_id() { [[ "${1:-}" =~ ^[A-Za-z0-9-]+$ ]] || { echo "not a request ID" >&2; exit 2; }; }

case "${1:-}" in
  request)
    jq -n --arg u "${2:?user ID}" '{users: [{user_id: $u, request_type: "ACCESS"}]}' |
      sift -H 'Content-Type: application/json' -X POST --data-binary @- "$API" ;;
  status)   need_id "${2:-}"; sift "$API/$2/status" ;;
  download) need_id "${2:-}"; umask 077; sift -o "${3:?output .zip}" "$API/$2/accessdata" ;;
  *) echo "use: request USER_ID | status REQUEST_ID | download REQUEST_ID FILE.zip" >&2; exit 2 ;;
esac
# HTH Guide Excerpt: end request-user-copy
