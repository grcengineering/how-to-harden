#!/usr/bin/env bash
# HTH GitHub 1.06: Verify the organization deletion and transfer restriction
# Profile: L3 (Run) | NIST AC-6, MP-6
# https://cli.github.com/manual/gh_api

# HTH Guide Excerpt: begin cli-verify-repo-deletion
set -euo pipefail
: "${GITHUB_ORG:?Set GITHUB_ORG to the organization login}"
if [[ ! "${GITHUB_ORG}" =~ ^[A-Za-z0-9][A-Za-z0-9-]{0,38}$ ]]; then
  printf '%s\n' 'UNKNOWN: Invalid organization login.' >&2
  exit 2
fi
if ! result=$(
  GH_PROMPT_DISABLED=1 gh api --hostname github.com --method GET \
    -H 'Accept: application/vnd.github+json' -H 'X-GitHub-Api-Version: 2022-11-28' \
    "orgs/${GITHUB_ORG}" |
    jq -rs 'if length == 1 and (.[0] | type == "object") then
      .[0].members_can_delete_repositories |
      if . == false then "restricted" elif . == true then "allowed" else "unknown" end
    else "unknown" end'
); then
  printf '%s\n' 'UNKNOWN: Could not read or parse organization settings.' >&2
  exit 2
fi
case "${result}" in
  restricted) printf '%s\n' 'PASS: Organization blanket deletion/transfer restriction confirmed.' ;;
  allowed) printf '%s\n' 'FAIL: Organization blanket policy permits members to delete or transfer repositories.' >&2; exit 1 ;;
  *) printf '%s\n' 'UNKNOWN: No authoritative deletion/transfer boolean in the response.' >&2; exit 2 ;;
esac
# HTH Guide Excerpt: end cli-verify-repo-deletion
