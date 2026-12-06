#!/usr/bin/env bash
# HTH GitHub Control 3.07: Require Signed Commits
# Profile: L3 | NIST: AU-10, SC-13
# https://howtoharden.com/guides/github/#24-enforce-commit-signing
source "$(dirname "$0")/common.sh"

banner "3.07: Require Signed Commits (Audit Only)"
should_apply 3 || { increment_skipped; summary; exit 0; }

REPO="${GITHUB_REPO:-how-to-harden}"
if [[ ! "$GITHUB_ORG" =~ ^[A-Za-z0-9-]+$ || ! "$REPO" =~ ^[A-Za-z0-9._-]+$ || "$REPO" == "." || "$REPO" == ".." ]]; then
  warn "3.07 UNKNOWN: invalid repository scope"
  increment_failed
  summary
  exit 1
fi
repo_path="/repos/${GITHUB_ORG}/${REPO}"

# HTH Guide Excerpt: begin api-audit-signed-commits
# Branch policy determines the verdict;
# verifying a sample of commits does not establish enforcement.
branch_policy() {
  local repo_json branch branch_ref branch_json classic_json classic_state
  local page data size page_has_rule has_rule=false rules_complete=false
  repo_json=$(gh_get "$repo_path") || return 2
  branch=$(jq -ers 'if length == 1 and (.[0].default_branch | type == "string" and length > 0 and (test("[[:cntrl:]]") | not)) then .[0].default_branch else error("invalid default branch") end' <<<"$repo_json") || return 2
  branch_ref=$(jq -nr --arg ref "$branch" '$ref | @uri') || return 2
  branch_json=$(gh_get "$repo_path/branches/$branch_ref") || return 2
  jq -es --arg branch "$branch" 'length == 1 and (.[0].name == $branch) and (.[0].protected | type == "boolean")' <<<"$branch_json" >/dev/null || return 2
  classic_state=unknown
  if classic_json=$(gh_get "$repo_path/branches/$branch_ref/protection/required_signatures"); then
    classic_state=$(jq -ers 'if length == 1 and (.[0].enabled | type == "boolean") then .[0].enabled | tostring else error("invalid classic signature policy") end' <<<"$classic_json") || classic_state=unknown
  fi
  for ((page=1; page<=10; page++)); do
    data=$(gh_get "$repo_path/rules/branches/$branch_ref?per_page=100&page=$page") || break
    size=$(jq -ers 'if length == 1 and (.[0] | type == "array" and length <= 100 and all(.[]; type == "object" and (.type | type == "string" and length > 0))) then .[0] | length else error("invalid branch rule list") end' <<<"$data") || break
    page_has_rule=$(jq -r 'any(.[]; .type == "required_signatures")' <<<"$data") || break
    if [[ "$page_has_rule" == true ]]; then has_rule=true; fi
    if (( size < 100 )); then rules_complete=true; break; fi
  done
  if [[ "$classic_state" == true ]]; then
    info "3.07 Evidence: classic signature policy is explicitly enabled"
    return 0
  fi
  if [[ "$rules_complete" == true && "$has_rule" == true ]]; then
    info "3.07 Evidence: active applicable rules include required signatures"
    return 0
  fi
  if [[ "$rules_complete" == true && "$has_rule" == false && "$classic_state" == false ]]; then
    return 1
  fi
  return 2
}
policy_result=0
branch_policy 2>/dev/null || policy_result=$?
case "$policy_result" in
  0) pass "3.07 A signature requirement applies to the default branch; bypass scope was not evaluated"
     increment_applied ;;
  1) fail "3.07 No signature requirement applies to the default branch"
     increment_failed ;;
  *) warn "3.07 UNKNOWN: default branch, classic policy or active rules could not be verified"
     increment_failed ;;
esac
# HTH Guide Excerpt: end api-audit-signed-commits

summary
exit "$policy_result"
