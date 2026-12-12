#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: amazon-ecr-1.2
#   guide: https://howtoharden.com/guides/amazon-ecr/
#   profile: L1
#   mode: read-only
#   requires: AWS CLI v2, jq, named AWS profile with approved read permissions
# Source: https://docs.aws.amazon.com/cli/latest/reference/ecr/get-repository-policy.html
# HTH Guide Excerpt: begin verify
set +x
set -euo pipefail
unknown() { printf 'UNKNOWN: %s\n' "$*" >&2; exit 2; }
[[ "${HTH_AWS_PROFILE:-}" =~ ^[A-Za-z0-9_.-]+$ && "${HTH_AWS_PROFILE:0:1}" != "-" ]] || unknown 'Set an approved named AWS profile'
[[ "${HTH_AWS_REGION:-}" =~ ^[a-z]{2}(-[a-z]+)+-[1-9][0-9]*$ ]] || unknown 'Set the commercial AWS Region'
[[ "${HTH_AWS_ACCOUNT_ID:-}" =~ ^[0-9]{12}$ ]] || unknown 'Set the expected AWS account ID'
[[ "${HTH_ECR_REPOSITORY:-}" =~ ^[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*(/[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*)*$ && "${#HTH_ECR_REPOSITORY}" -ge 2 && "${#HTH_ECR_REPOSITORY}" -le 256 ]] || unknown 'Set the approved repository name'
command -v aws >/dev/null || unknown 'AWS CLI v2 is required'
command -v jq >/dev/null || unknown 'jq is required'
export AWS_IGNORE_CONFIGURED_ENDPOINT_URLS=true
run() { aws --profile "$HTH_AWS_PROFILE" --region "$HTH_AWS_REGION" --no-cli-pager --output json "$@"; }
identity=$(run sts get-caller-identity) || unknown 'Cannot verify caller identity'
jq -e --arg a "$HTH_AWS_ACCOUNT_ID" '.Account==$a and (.Arn|startswith("arn:aws:"))' <<<"$identity" >/dev/null ||
  unknown 'Unexpected AWS account or partition'
repo=(--registry-id "$HTH_AWS_ACCOUNT_ID" --repository-name "$HTH_ECR_REPOSITORY")
data=$(run ecr get-repository-policy "${repo[@]}") || unknown 'Policy missing or unreadable; verify in console'
jq -ecr --arg a "$HTH_AWS_ACCOUNT_ID" --arg n "$HTH_ECR_REPOSITORY" '
  select(.registryId==$a and .repositoryName==$n) |
  (.policyText|fromjson) |
  select(type=="object" and (.Statement | type=="array" or type=="object")) |
  {policyPresent:true,statementCount:(.Statement|if type=="array" then length else 1 end),
   effectiveAuthorizationEvaluated:false}
' <<<"$data" || unknown 'Missing, malformed, or mismatched policy evidence'
# HTH Guide Excerpt: end verify
