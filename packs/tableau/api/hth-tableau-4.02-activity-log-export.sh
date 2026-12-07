#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: tableau-4.2
#   guide: https://howtoharden.com/guides/tableau/#42-collect-the-activity-log
#   profile: L2
#   mode: read-only
#   requires: TCM_PAT_SECRET (Cloud Administrator), START_TIME, END_TIME, new OUT_DIR, Bash, curl, jq, python3
# A Cloud Administrator retrieves tenant event files into a NEW local archive.
# https://help.tableau.com/current/api/cloud-manager/en-us/docs/platform_data.html
# https://help.tableau.com/current/api/cloud-manager/en-us/docs/authentication.html
set -euo pipefail
umask 077
: "${TCM_PAT_SECRET:?inject the TCM PAT}" "${START_TIME:?UTC start}" "${END_TIME:?UTC end}"
out=${OUT_DIR:-activity-log}
[[ -n $out && ! -e $out && ! -L $out ]] || { echo 'Choose a new output directory' >&2; exit 2; }
# Reject invalid or over-seven-day windows before opening a session.
python3 - "$START_TIME" "$END_TIME" <<'PY'
import sys
from datetime import datetime, timedelta, timezone
def utc(value):
    result = datetime.fromisoformat(value.rstrip("Z"))
    if result.utcoffset() not in (None, timedelta(0)):
        raise ValueError("expected UTC")
    return result.replace(tzinfo=timezone.utc)
if not timedelta(0) < utc(sys.argv[2]) - utc(sys.argv[1]) <= timedelta(days=7):
    sys.exit("expected a positive UTC window of at most seven days")
PY
http=(curl -q --silent --fail --proto '=https' --max-time 120)
base=https://cloudmanager.tableau.com/api/v1
# HTH Guide Excerpt: begin api-tcm-signin
login=$(jq -nc '{token:env.TCM_PAT_SECRET}' |
  "${http[@]}" -H 'Content-Type: application/json' --data-binary @- "$base/pat/login")
session=$(jq -er '.sessionToken | strings | select(length > 0)' <<< "$login")
tenant=$(jq -er '.tenantId | strings' <<< "$login")
[[ $session != *[[:cntrl:]]* && $tenant =~ ^[a-fA-F0-9-]{36}$ ]] || exit 2
unset login TCM_PAT_SECRET
endpoint="$base/tenants/$tenant/activitylog"
# HTH Guide Excerpt: end api-tcm-signin

# HTH Guide Excerpt: begin api-download-activity-log
# Keep URLs private and send the session header only to the TCM origin.
tcm() {
  "${http[@]}" --header @/dev/fd/3 "$@" "$endpoint" 3<<<"x-tableau-session-token: $session"
}
listing=$(tcm --get --data-urlencode "startTime=$START_TIME" --data-urlencode "endTime=$END_TIME")
jq -e '(.files | type == "array") and all(.files[];
  (.path | type == "string" and length > 0) and (.size | type == "number" and . >= 0 and floor == .))
  and ([.files[].path] | length == (unique | length))' <<< "$listing" >/dev/null || exit 2
count=$(jq '.files | length' <<< "$listing")
mkdir -m 700 -- "$out"
# A directory is complete only when manifest.json exists. Preserve partial
# files for the operator. A retry requires a fresh directory.
if (( count > 0 )); then
  links=$(jq -c '{files:[.files[].path]}' <<< "$listing" |
    tcm -H 'Content-Type: application/json' --data-binary @-)
  jq -en --slurpfile listed /dev/fd/3 --slurpfile links /dev/fd/4 '
    ($listed[0].files | map(.path) | sort) == ($links[0].files | map(.path) | sort)' \
    3<<<"$listing" 4<<<"$links" >/dev/null || exit 2
  for ((i=0; i<count; i++)); do
    row=$(jq -c --argjson i "$i" '.files[$i]' <<< "$listing")
    url=$(jq -er --slurpfile row /dev/fd/3 '.files[] | select(.path == $row[0].path) | .url | strings' \
      3<<<"$row" <<< "$links")
    # Presigned URLs are bearer credentials. Pass via stdin with no headers,
    # ambient curl configuration, redirects, shell evaluation, or URL globbing.
    # The commercial TCM reference returns presigned S3 URLs. An unfamiliar
    # destination requires independent review before any download.
    [[ $url =~ ^https://[A-Za-z0-9.-]+\.amazonaws\.com/ && $url != *[[:space:][:cntrl:]]* && $url != *\"* && $url != *\\* ]] || exit 2
    printf 'url = "%s"\n' "$url" | "${http[@]}" --globoff --config - -o "$out/$i.data"
    [[ $(wc -c < "$out/$i.data") -eq $(jq '.size' <<< "$row") ]] || exit 2
  done
fi
jq '{files:[.files | to_entries[] | {localFile: ((.key | tostring) + ".data"), path:.value.path, size:.value.size}]}' \
  <<< "$listing" > "$out/.manifest.tmp"
mv "$out/.manifest.tmp" "$out/manifest.json"
echo "Collected $count tenant event file(s)."
# HTH Guide Excerpt: end api-download-activity-log
