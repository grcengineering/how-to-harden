#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: sift-1.4
#   guide: https://howtoharden.com/guides/sift/#14-turn-off-mobile-location-and-name-your-screens
#   profile: L1
#   mode: read-only
#   requires: bash, grep, tr
# =============================================================================
# HTH Sift Control 1.4: Turn Off Mobile Location (source check for CI)
# Profile Level: L1 (Crawl)
# Frameworks: NIST CM-6, SA-11
# Flag names from SDK source (read 2027-01-01):
#   iOS           disallowCollectingLocationData    github.com/SiftScience/sift-ios
#   Android       withDisallowLocationCollection    github.com/SiftScience/sift-android
#   React Native  setSiftConfig third argument      github.com/SiftScience/sift-react-native
# This reads your source text. It cannot prove the line runs at every launch.
# Usage: ./hth-sift-1.04-check-location-off.sh path/to/app/source
# Exit: 0 every file that starts Sift also turns location off; 1 one does not;
#       2 no Sift setup was found, or the folder could not be read.
# =============================================================================
set -euo pipefail

# HTH Guide Excerpt: begin check-location-off
SOURCE="${1:?path to app source}"
[ -d "$SOURCE" ] || { echo "UNKNOWN: $SOURCE is not a folder"; exit 2; }
found=0; result=0

check() { # check <file> <platform> <pattern that turns location off>
  found=1
  # Join lines so a call that spans several lines still matches, and drop // comments.
  if sed 's#//.*$##' "$1" | tr '\n' ' ' | grep -Eq "$3"; then
    echo "OK $2: $1"
  else
    echo "FAIL $2: $1 starts Sift without turning location off"; result=1
  fi
}

while IFS= read -r -d '' file; do
  case "$file" in
    *.m|*.mm|*.swift)
      if grep -Eq 'beaconKey[[:space:]]*=|setBeaconKey:' "$file"; then
        check "$file" iOS 'disallowCollectingLocationData[[:space:]]*=[[:space:]]*(YES|true)|setDisallowCollectingLocationData:[[:space:]]*YES'
      fi ;;
    *.java|*.kt)
      if grep -Eq 'Sift\.Config\.Builder' "$file"; then
        check "$file" Android 'withDisallowLocationCollection\([[:space:]]*true'
      fi ;;
    *.js|*.jsx|*.ts|*.tsx)
      if grep -Eq 'setSiftConfig[[:space:]]*\(' "$file"; then
        # Third argument: the literal true, or a constant defined as true in this file.
        check "$file" "React Native" 'setSiftConfig[[:space:]]*\([^,]+,[^,]+,[[:space:]]*true|DISALLOW_LOCATION[[:space:]]*=[[:space:]]*true.*setSiftConfig[[:space:]]*\([^,]+,[^,]+,[[:space:]]*DISALLOW_LOCATION'
      fi ;;
  esac
done < <(find "$SOURCE" \( -name node_modules -o -name Pods -o -name build -o -name .git \) -prune -o -type f -print0)

[ "$found" = 1 ] || { echo "UNKNOWN: no Sift setup found in $SOURCE"; exit 2; }
exit "$result"
# HTH Guide Excerpt: end check-location-off
