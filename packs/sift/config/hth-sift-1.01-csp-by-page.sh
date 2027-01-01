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
# Usage: ./hth-sift-1.01-csp-by-page.sh https://www.example.com "/signup /login" "/ /chat /settings"
# Exit: 0 every page matches; 1 a page does not; 2 a page could not be read.
# =============================================================================
set -euo pipefail

# HTH Guide Excerpt: begin audit-csp-by-page
SITE="${1:?site origin}"; NAMED="${2:?paths that may load Sift}"; OTHERS="${3:?paths that must not}"
SCRIPT_HOST="cdn.sift.com"; BEACON_HOST="hexagon-analytics.com"
result=0

# Sources of one directive, falling back to default-src as browsers do.
sources() {
  local policy="$1" directive="$2" found
  found=$(tr ';' '\n' <<<"$policy" | awk -v d="$directive" 'tolower($1)==d {$1=""; print; exit}')
  [ -n "$found" ] || found=$(tr ';' '\n' <<<"$policy" | awk 'tolower($1)=="default-src" {$1=""; print; exit}')
  echo "$found"
}

# Does a source list admit https://host? Exact host, wildcard parent, or a broad source.
# A list with no such source, or "none", admits nothing. No list at all admits everything.
admits() {
  local list="$1" host="$2" source
  [ -n "${list// /}" ] || return 0
  for source in $list; do
    source="${source#https://}"; source="${source%%/*}"
    case "$source" in
      '*'|https:|"$host"|"*.${host#*.}") return 0 ;;
    esac
  done
  return 1
}

check() {
  local path="$1" want="$2" headers policy script=no beacon=no
  if ! headers=$(curl -fsS --max-time 20 -D - -o /dev/null "${SITE%/}${path}"); then
    echo "UNKNOWN ${path}: could not read the page"; result=2; return
  fi
  policy=$(tr -d '\r' <<<"$headers" | awk 'tolower($0) ~ /^content-security-policy:/ {sub(/^[^:]*:/, ""); print; exit}')
  set -f
  admits "$(sources "$policy" script-src)" "$SCRIPT_HOST" && script=yes
  admits "$(sources "$policy" img-src)" "$BEACON_HOST" && beacon=yes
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
