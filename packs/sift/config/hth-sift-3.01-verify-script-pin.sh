#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: sift-3.1
#   guide: https://howtoharden.com/guides/sift/#31-pin-the-sift-script-version
#   profile: L2
#   mode: read-only
#   requires: bash, curl, openssl
# =============================================================================
# HTH Sift Control 3.1: Pin the Sift Script Version
# Profile Level: L2 (Walk)
# Frameworks: NIST SI-7, SR-3, SC-18
# Version-specific URLs and published hashes (read 2027-01-01):
#   https://developers.sift.com/docs (JavaScript Snippet, "SRI Integration")
# Downloads one pinned version and compares it with the hash in your page code.
# Nothing is executed. Sift keeps a version only for a limited time, so a
# missing file is the signal to review and move to the next one.
# Usage: ./hth-sift-3.01-verify-script-pin.sh [script-url] [sha256-base64]
# Exit: 0 match; 1 different content; 2 could not download.
# =============================================================================
set -euo pipefail

# HTH Guide Excerpt: begin verify-script-pin
URL="${1:-https://cdn.sift.com/js/s-122.js}"
PINNED="${2:-sha256-bClyCuF8tVAo5Tt+KAWu1vAtLUDo5XNbn88wfff5jZo=}"

copy=$(mktemp); trap 'rm -f "$copy"' EXIT
if ! curl -fsS --max-time 30 -o "$copy" "$URL"; then
  echo "UNKNOWN: could not download $URL (retired version, or no network)"; exit 2
fi
actual="sha256-$(openssl dgst -sha256 -binary "$copy" | openssl base64 -A)"
if [ "$actual" = "$PINNED" ]; then
  echo "OK: $URL matches the pinned hash"
else
  echo "FAIL: $URL is $actual, pinned $PINNED"; exit 1
fi
# HTH Guide Excerpt: end verify-script-pin
