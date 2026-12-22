#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: wingify-4.1
#   guide: https://howtoharden.com/guides/wingify/#41-constrain-smartcode-on-your-pages-with-csp
#   profile: L2
#   mode: read-only
#   requires: bash, curl
# =============================================================================
# HTH Wingify (VWO) Control 4.1: Constrain SmartCode on Your Pages with CSP
# Profile Level: L2 (Walk)
# Frameworks: NIST SI-7, SC-18, CM-7; SOC 2 CC6.8
# Source: https://howtoharden.com/guides/wingify/#41-constrain-smartcode-on-your-pages-with-csp
# Wingify names the CSP directives only inside the console (Websites and Apps >
# CSP page, login required), so this script does NOT invent a host list. It
# reads YOUR deployed page and reports facts: is a CSP header present, does it
# restrict script sources, which Wingify-related hosts are in it, and which
# script tags on the page point at Wingify. Host patterns come from Wingify's
# ad-blocker guidance (wingify.com / *.wingify.net after 2026-06-14,
# vwo.com / *.visualwebsiteoptimizer.com before):
#   https://help.wingify.com/hc/en-us/articles/58870730666009-Why-is-My-Website-Not-Loading-Correctly-in-the-Wingify-Visual-Editor
# Replace WINGIFY_HOST_REGEX if the console CSP page lists different hosts.
# Usage: ./hth-wingify-4.01-page-integration-audit.sh https://www.example.com/
# Exit: 0 CSP present with script-src or default-src; 1 finding (no CSP, or no
#       script restriction); 2 the check could not run (bad URL, curl failed).
# =============================================================================

set -euo pipefail

# HTH Guide Excerpt: begin audit-csp-and-smartcode
URL="${1:-}"
# Input validation: https only, no whitespace or shell metacharacters.
if ! printf '%s' "${URL}" | grep -Eq '^https://[A-Za-z0-9._~:/?#@!$&()*+,;=%-]+$'; then
  echo "usage: $0 <https-url>" >&2
  exit 2
fi
WINGIFY_HOST_REGEX="${WINGIFY_HOST_REGEX:-wingify\.(com|net)|visualwebsiteoptimizer\.com|vwo\.(com|me)}"

trap 'echo "ERROR: could not fetch the page; nothing was checked (exit 2)." >&2; exit 2' ERR
HDRS="$(curl -sS -L --proto '=https' --proto-redir '=https' --max-time 30 -o /dev/null -D - -- "${URL}")"
BODY="$(curl -sS -L --proto '=https' --proto-redir '=https' --max-time 30 -- "${URL}")"
trap - ERR

CSP="$(printf '%s\n' "${HDRS}" | tr -d '\r' | grep -i '^content-security-policy:' | tail -1 || true)"
status=0

if [ -z "${CSP}" ]; then
  echo "FINDING: no Content-Security-Policy header; SmartCode and every other script run unrestricted."
  status=1
elif ! printf '%s' "${CSP}" | grep -Eqi "(script-src|default-src)"; then
  echo "FINDING: CSP present but sets neither script-src nor default-src (frame-ancestors-only policies do not restrict scripts)."
  status=1
else
  echo "OK: CSP restricts scripts: $(printf '%s' "${CSP}" | cut -c1-200)"
  if printf '%s' "${CSP}" | grep -Eqi "${WINGIFY_HOST_REGEX}"; then
    echo "INFO: CSP names Wingify hosts: $(printf '%s' "${CSP}" | grep -Eoi "[a-z0-9.*-]*(${WINGIFY_HOST_REGEX})" | sort -u | tr '\n' ' ')"
  else
    echo "INFO: CSP names no Wingify host; SmartCode is blocked, or allowed by a nonce or 'strict-dynamic'."
  fi
fi

echo "--- script tags on the page that reference Wingify ---"
printf '%s' "${BODY}" | grep -Eio "<script[^>]*(${WINGIFY_HOST_REGEX})[^>]*>" || echo "(none found in the served HTML; SmartCode may be injected by a tag manager)"
exit "${status}"
# HTH Guide Excerpt: end audit-csp-and-smartcode
