#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: amazon-ecr-2.1
#   guide: https://howtoharden.com/guides/amazon-ecr/
#   profile: L1
#   mode: read-only
#   requires: AWS CLI v2, jq, named AWS profile with approved read permissions
# Source: https://docs.aws.amazon.com/cli/latest/reference/ecr/batch-get-repository-scanning-configuration.html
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
registry=$(run ecr get-registry-scanning-configuration) || unknown 'Registry settings unreadable'
mode=$(jq -er --arg account "$HTH_AWS_ACCOUNT_ID" '
  select(.registryId==$account) | .scanningConfiguration.scanType | select(IN("BASIC","ENHANCED"))
' <<<"$registry") || unknown 'Missing or mismatched registry scanning mode'
# BatchGet is a named-repository read, not a reconstruction of wildcard semantics.
data=$(run ecr batch-get-repository-scanning-configuration --repository-names "$HTH_ECR_REPOSITORY") ||
  unknown 'Repository scanning configuration unreadable'
result=$(jq -ecr --arg arn "arn:aws:ecr:$HTH_AWS_REGION:$HTH_AWS_ACCOUNT_ID:repository/$HTH_ECR_REPOSITORY" --arg n "$HTH_ECR_REPOSITORY" --arg mode "$mode" '
  select(((.failures // [])|type=="array" and length==0) and
         (.scanningConfigurations|type=="array" and length==1)) |
  .scanningConfigurations[0] |
  select(.repositoryArn==$arn and .repositoryName==$n and
         (.scanFrequency | IN("CONTINUOUS_SCAN","SCAN_ON_PUSH","MANUAL")) and
         (.scanOnPush | type=="boolean")) |
  {repositoryName, registryMode:$mode, scanFrequency, scanOnPush, findingsReviewed:false}
' <<<"$data") || unknown 'Missing, malformed, or mismatched effective repository configuration'
printf '%s\n' "$result"
jq -e '(.scanFrequency=="CONTINUOUS_SCAN" and .registryMode=="ENHANCED") or
       (.scanFrequency=="SCAN_ON_PUSH" and .scanOnPush)' <<<"$result" >/dev/null || exit 1
# HTH Guide Excerpt: end verify
