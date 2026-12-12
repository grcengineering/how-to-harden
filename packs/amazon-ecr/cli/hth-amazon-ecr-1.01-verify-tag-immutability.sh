#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: amazon-ecr-1.1
#   guide: https://howtoharden.com/guides/amazon-ecr/
#   profile: L1
#   mode: read-only
#   requires: AWS CLI v2, jq, named AWS profile with approved read permissions
# Source: https://docs.aws.amazon.com/cli/latest/reference/ecr/describe-repositories.html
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
repo=(--registry-id "$HTH_AWS_ACCOUNT_ID" --repository-names "$HTH_ECR_REPOSITORY")
data=$(run ecr describe-repositories "${repo[@]}") || unknown 'Repository lookup failed'
result=$(jq -cer --arg a "$HTH_AWS_ACCOUNT_ID" --arg n "$HTH_ECR_REPOSITORY" '
  .repositories | select(type=="array" and length==1) | .[0] |
  select(.registryId==$a and .repositoryName==$n and
         (.imageTagMutability | IN("MUTABLE","IMMUTABLE","IMMUTABLE_WITH_EXCLUSION","MUTABLE_WITH_EXCLUSION")) and
         ((.imageTagMutabilityExclusionFilters // []) | type=="array")) |
  {repositoryName, imageTagMutability, exclusionCount:((.imageTagMutabilityExclusionFilters // [])|length)}
' <<<"$data") || unknown 'Missing, malformed, or mismatched repository evidence'
printf '%s\n' "$result"
jq -e '.imageTagMutability=="IMMUTABLE" and .exclusionCount==0' <<<"$result" >/dev/null || exit 1
# HTH Guide Excerpt: end verify
