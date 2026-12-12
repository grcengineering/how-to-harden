#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: amazon-ecr-2.2
#   guide: https://howtoharden.com/guides/amazon-ecr/
#   profile: L2
#   mode: read-only
#   requires: AWS CLI v2, jq, named AWS profile with approved read permissions
# Source: https://docs.aws.amazon.com/cli/latest/reference/ecr/describe-image-scan-findings.html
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
[[ "${HTH_ECR_DIGEST:-}" =~ ^sha256:[0-9a-f]{64}$ ]] || unknown 'Set HTH_ECR_DIGEST to an approved full digest'
data=$(run ecr describe-image-scan-findings "${repo[@]}" --image-id "imageDigest=$HTH_ECR_DIGEST" --no-paginate) ||
  unknown 'Scan evidence missing or unreadable'
# Counts are the service-provided summary, not the count of records on this page.
jq -ecr --arg a "$HTH_AWS_ACCOUNT_ID" --arg n "$HTH_ECR_REPOSITORY" --arg d "$HTH_ECR_DIGEST" '
  select(.registryId==$a and .repositoryName==$n and .imageId.imageDigest==$d and
         (.imageScanStatus.status | IN("COMPLETE","ACTIVE")) and
         (.imageScanFindings.findingSeverityCounts|type=="object") and
         all(.imageScanFindings.findingSeverityCounts[];type=="number" and .>=0 and .==floor)) |
  {imageDigest:.imageId.imageDigest, scanStatus:.imageScanStatus.status,
   counts:.imageScanFindings.findingSeverityCounts, releasePolicyEvaluated:false}
' <<<"$data" || unknown 'Missing digest evidence, invalid counts, or scan state not usable'
# HTH Guide Excerpt: end verify
