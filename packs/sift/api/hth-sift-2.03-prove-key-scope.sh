#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: sift-2.3
#   guide: https://howtoharden.com/guides/sift/#23-scope-api-keys-and-separate-sandbox
#   profile: L1
#   mode: read-only
#   requires: bash, curl; SIFT_ACCOUNT_ID and one key per call in SIFT_API_KEY
# =============================================================================
# HTH Sift Control 2.3: Scope API Keys and Separate Sandbox (permission probe)
# Profile Level: L1 (Crawl)
# Frameworks: NIST AC-6, IA-5
# Asks for the status of a privacy request that does not exist. Documented
# answers (read 2027-01-01): 403 = this key lacks the Privacy Rights permission
# or the account lacks the API; 404 = the key was allowed to look.
#   https://developers.sift.com/docs/curl/privacy-rights-api/overview
# A 403 therefore proves the key cannot read or delete user records this way.
# It says nothing about the key's other permissions.
# Usage: SIFT_API_KEY=... ./hth-sift-2.03-prove-key-scope.sh events-service > probe.json
# =============================================================================
set -euo pipefail

# HTH Guide Excerpt: begin prove-key-scope
ALIAS="${1:?short name for the key, never the key itself}"
[[ "$ALIAS" =~ ^[A-Za-z0-9_-]+$ ]] || { echo "use letters, digits, - and _ in the name" >&2; exit 2; }
: "${SIFT_ACCOUNT_ID:?}" "${SIFT_API_KEY:?}"
BASE="${SIFT_API_BASE:-https://api.sift.com}"
# HTTPS only, so the key never crosses the network in clear text. Plain http is
# accepted for 127.0.0.1 and localhost, for local tests.
[[ "$BASE" =~ ^https://[A-Za-z0-9.-]+(:[0-9]+)?$ || "$BASE" =~ ^http://(127\.0\.0\.1|localhost)(:[0-9]+)?$ ]] ||
  { echo "SIFT_API_BASE must be https://host" >&2; exit 2; }
MISSING="00000000-0000-4000-8000-000000000000"

# The key goes to curl on stdin, so it never shows in the process list.
status=$(printf 'user = "%s:"\n' "$SIFT_API_KEY" | curl -sS --max-time 20 -K - -o /dev/null -w '%{http_code}' \
  "${BASE}/v3/accounts/${SIFT_ACCOUNT_ID}/privacyrights/requests/${MISSING}/status" || true)
printf '{"captured_at":"%s","probes":[{"key":"%s","http_status":%d}]}\n' \
  "$(date -u +%FT%TZ)" "$ALIAS" "$((10#${status:-0}))"
# HTH Guide Excerpt: end prove-key-scope
