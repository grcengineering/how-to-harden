#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: sift-1.1
#   guide: https://howtoharden.com/guides/sift/#11-load-sift-only-on-pages-you-name
#   profile: L1
#   mode: read-only
#   requires: bash, curl
# =============================================================================
# HTH Sift Control 1.1: Load Sift Only on Pages You Name (policy audit)
# Profile Level: L1 (Crawl)
# Frameworks: NIST CM-7, SC-7, SI-7
# Reads YOUR pages' Content-Security-Policy headers. Named pages must allow the
# two Sift hosts and every other page must not, so a stray tag cannot load there.
# Hosts read from Sift's snippet and script version 122 on 2027-01-01. Sift's
# docs list no CSP hosts, so re-check them whenever you change the version:
#   https://developers.sift.com/docs/curl/javascript-api/overview
# Every Content-Security-Policy header counts: a page admits Sift only if every
# policy admits it. A redirect is reported as UNKNOWN: audit the final address.
# Usage: ./hth-sift-1.01-csp-by-page.sh https://www.example.com "/signup /login" "/ /chat /settings"
# Exit: 0 every page matches; 1 a page does not; 2 a page could not be read.
# =============================================================================
set -euo pipefail

# HTH Guide Excerpt: begin audit-csp-by-page
SITE="${1:?site origin}"; NAMED="${2:?paths that may load Sift}"; OTHERS="${3:?paths that must not}"
SCRIPT_HOST="cdn.sift.com"; BEACON_HOST="hexagon-analytics.com"
result=0

# Sources of the first directive present, in the order browsers use them.
sources() { # sources <policy> <directive> [fallback ...]
  local policy="$1" directive found; shift
  for directive in "$@"; do
    found=$(tr ';' '\n' <<<"$policy" | awk -v d="$directive" 'tolower($1)==d {$1=""; print "x" $0; exit}')
    # A directive with no sources allows nothing, like 'none'.
    [ -z "$found" ] || { found="${found#x}"; echo "${found:-"'none'"}"; return; }
  done
}

# Does a source list admit https://host? Exact host, a wildcard parent, a broad
# source, or (for scripts) 'strict-dynamic', which lets any trusted script add Sift.
# Hosts are compared in lower case without trailing dots; http:// and port 443 (or *) admit https as in CSP3.
# A list with no such source, or 'none', admits nothing. No list at all admits everything.
admits() { # admits <sources> <host> [script]
  local list="$1" host="$2" kind="${3:-}" source
  [ -n "${list// /}" ] || return 0
  for source in $list; do
    source=$(tr '[:upper:]' '[:lower:]' <<<"$source")
    [ "$kind" = script ] && [ "$source" = "'strict-dynamic'" ] && return 0
    source="${source#https://}"; source="${source#http://}"; source="${source%%/*}"
    # Sift is reached over https on port 443: a source port admits it only as * or as the
    # number 443 (leading zeros allowed, as in CSP3). Any other port does not admit it.
    if [[ "$source" =~ :([0-9]+)$ ]]; then
      # Compared as text, so a huge number cannot wrap round to 443 in shell arithmetic.
      [[ "${BASH_REMATCH[1]}" =~ ^0*443$ ]] || continue
      source="${source%:*}"
    fi
    source="${source%:\*}"
    # A trailing dot names the same host: "cdn.sift.com." admits cdn.sift.com.
    while [[ "$source" == *. ]]; do source="${source%.}"; done
    case "$source" in
      '*'|https:|http:|"$host") return 0 ;;
      '*.'*) [[ "$host" == *".${source#\*.}" ]] && return 0 ;;
    esac
  done
  return 1
}

check() {
  local path="$1" want="$2" headers status policies policy script=yes beacon=yes
  if ! headers=$(curl -fsS --max-time 20 -D - -o /dev/null "${SITE%/}${path}"); then
    echo "UNKNOWN ${path}: could not read the page"; result=2; return
  fi
  headers=$(tr -d '\r' <<<"$headers")
  status=$(awk 'NR==1 {print $2}' <<<"$headers")
  if [[ ! "$status" =~ ^2[0-9][0-9]$ ]]; then
    echo "UNKNOWN ${path}: answered ${status:-nothing}, not the page itself"; result=2; return
  fi
  # One line per policy: every header, and every comma-separated policy in one header.
  policies=$(awk 'tolower($0) ~ /^content-security-policy:/ {sub(/^[^:]*:/, ""); print}' <<<"$headers" | tr ',' '\n')
  set -f
  while IFS= read -r policy; do
    [ -n "${policy// /}" ] || continue
    admits "$(sources "$policy" script-src-elem script-src default-src)" "$SCRIPT_HOST" script || script=no
    admits "$(sources "$policy" img-src default-src)" "$BEACON_HOST" || beacon=no
  done <<<"$policies"
  set +f
  if [ "$script" = "$want" ] && [ "$beacon" = "$want" ]; then
    echo "OK ${path}: Sift script ${script}, beacon ${beacon}"
  else
    echo "FAIL ${path}: Sift script ${script}, beacon ${beacon}, expected ${want} for both"
    [ "$result" = 2 ] || result=1
  fi
}

for path in $NAMED; do check "$path" yes; done
for path in $OTHERS; do check "$path" no; done
exit "$result"
# HTH Guide Excerpt: end audit-csp-by-page
