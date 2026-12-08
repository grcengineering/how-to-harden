#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: aws-iam-credential-broker-3.1
#   guide: https://howtoharden.com/guides/aws-iam-credential-broker/
#   profile: L2
#   mode: read-only
#   requires: Preview-capable AWS CLI v2, jq and scoped reviewer permissions
# Source: https://docs.aws.amazon.com/cli/latest/reference/credentialbroker-control/get-credential-provider-pool.html
# HTH Guide Excerpt: begin inspect-pool
set +x
set -euo pipefail
unknown() { printf 'UNKNOWN: %s\n' "$*" >&2; exit 2; }
[[ "${HTH_AWS_PROFILE:-}" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]*$ ]] || unknown 'Set an approved named AWS profile'
[[ "${HTH_BROKER_POOL_ARN:-}" =~ ^arn:aws:credentialbroker:([a-z0-9-]{1,64}):([0-9]{12}):credentialproviderpool/([a-z0-9]{1,64})$ ]] ||
  unknown 'Set the exact commercial pool ARN'
region=${BASH_REMATCH[1]} account=${BASH_REMATCH[2]} pool=${BASH_REMATCH[3]}
command -v aws >/dev/null || unknown 'AWS CLI v2 is required'
command -v jq >/dev/null || unknown 'jq is required'
export AWS_IGNORE_CONFIGURED_ENDPOINT_URLS=true
run() { aws --profile "$HTH_AWS_PROFILE" --region "$region" --no-cli-pager --output json "$@" 2>/dev/null; }
id=$(run sts get-caller-identity) || unknown 'Caller verification unavailable'
jq -e --arg a "$account" '.Account==$a and (.Arn|startswith("arn:aws:"))' <<<"$id" >/dev/null ||
  unknown 'Unexpected AWS account or partition'
data=$(run credentialbroker-control get-credential-provider-pool --credential-provider-pool-identifier "$HTH_BROKER_POOL_ARN") ||
  unknown 'Pool lookup unavailable; verify CLI model, Region and permissions'
jq -ecr --arg arn "$HTH_BROKER_POOL_ARN" --arg id "$pool" '
  select(.credentialProviderPoolArn==$arn and .credentialProviderPoolId==$id and .status=="READY") |
  select((.encryptionConfiguration==null) or (.encryptionConfiguration | type=="object" and length==1)) |
  {poolReady:true, encryptionFields:(.encryptionConfiguration // {} | keys),
   providerOverridesEvaluated:false, keyPolicyEvaluated:false}
' <<<"$data" || unknown 'Pool metadata unresolved or malformed'
# HTH Guide Excerpt: end inspect-pool
