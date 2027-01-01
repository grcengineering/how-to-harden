#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: sift-3.2
#   guide: https://howtoharden.com/guides/sift/#32-verify-decision-webhook-signatures
#   profile: L1
#   mode: mutating
#   requires: bash, curl, openssl; a STAGING copy of your webhook receiver
# =============================================================================
# HTH Sift Control 3.2: Verify Decision Webhook Signatures (rejection test)
# Profile Level: L1 (Crawl)
# Frameworks: NIST CA-8, SI-10
# Sends two deliveries that a correct receiver must refuse, to your own staging
# endpoint only. It needs no real key and never contacts Sift. Header name from:
#   https://developers.sift.com/docs (Decision Webhooks, "Authentication")
# Output is the capture that the 3.2 monitoring check reads.
# Usage: ./hth-sift-3.02-probe-webhook.sh https://staging.example.com/sift/webhook > probes.json
# =============================================================================
set -euo pipefail

# HTH Guide Excerpt: begin probe-webhook-rejection
ENDPOINT="${1:?staging webhook URL}"
BODY='{"hth_probe":true}'
FORGED="sha256=$(printf '%s' "$BODY" | openssl dgst -sha256 -hmac "not-your-key" | awk '{print $NF}')"
send() { # send <name> [signature]; prints one JSON object. curl reports 000 if nothing answered.
  local headers=(-H 'Content-Type: application/json') status
  [ -z "${2:-}" ] || headers+=(-H "X-Sift-Science-Signature: $2")
  status=$(curl -sS --max-time 15 -o /dev/null -w '%{http_code}' -X POST "${headers[@]}" --data "$BODY" "$ENDPOINT" || true)
  printf '{"probe":"%s","http_status":%d}' "$1" "$((10#${status:-0}))"
}

printf '{"captured_at":"%s","probes":[%s,%s]}\n' "$(date -u +%FT%TZ)" \
  "$(send unsigned)" "$(send wrong-key "$FORGED")"
# HTH Guide Excerpt: end probe-webhook-rejection
