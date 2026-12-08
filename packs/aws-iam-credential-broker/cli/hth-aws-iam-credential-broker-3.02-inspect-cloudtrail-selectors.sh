#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: aws-iam-credential-broker-3.2
#   guide: https://howtoharden.com/guides/aws-iam-credential-broker/
#   profile: L1
#   mode: read-only
#   requires: AWS CLI v2, jq and approved CloudTrail read permissions
# Source: https://docs.aws.amazon.com/cli/latest/reference/cloudtrail/get-event-selectors.html
# HTH Guide Excerpt: begin cloudtrail-selector
set +x
set -euo pipefail
unknown() { printf 'UNKNOWN: %s\n' "$*" >&2; exit 2; }
[[ "${HTH_AWS_PROFILE:-}" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]*$ ]] || unknown 'Set an approved named AWS profile'
[[ "${HTH_AWS_REGION:-}" =~ ^[a-z]{2}(-[a-z]+)+-[1-9][0-9]*$ ]] || unknown 'Set the documented preview Region'
[[ "${HTH_AWS_ACCOUNT_ID:-}" =~ ^[0-9]{12}$ ]] || unknown 'Set the approved account ID'
[[ "${HTH_BROKER_TRAIL_NAME:-}" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{1,126}[A-Za-z0-9]$ ]] ||
  unknown 'Set the approved CloudTrail trail name'
trail="arn:aws:cloudtrail:$HTH_AWS_REGION:$HTH_AWS_ACCOUNT_ID:trail/$HTH_BROKER_TRAIL_NAME"
command -v aws >/dev/null || unknown 'AWS CLI v2 is required'
command -v jq >/dev/null || unknown 'jq is required'
export AWS_IGNORE_CONFIGURED_ENDPOINT_URLS=true
run() { aws --profile "$HTH_AWS_PROFILE" --region "$HTH_AWS_REGION" --no-cli-pager --output json "$@" 2>/dev/null; }
id=$(run sts get-caller-identity) || unknown 'Caller verification unavailable'
jq -e --arg a "$HTH_AWS_ACCOUNT_ID" '.Account==$a and (.Arn|startswith("arn:aws:"))' <<<"$id" >/dev/null ||
  unknown 'Unexpected AWS account or partition'
data=$(run cloudtrail get-event-selectors --trail-name "$trail") ||
  unknown 'CloudTrail event selector lookup unavailable'
jq -ecr --arg trail "$trail" '
  def includes($field; $value):
    any(.FieldSelectors[]; .Field==$field and ((.Equals // []) | index($value))!=null);
  select(.TrailARN==$trail and
         ((.AdvancedEventSelectors // []) | type=="array") and
         all((.AdvancedEventSelectors // [])[]; .FieldSelectors|type=="array")) |
  [
    (.AdvancedEventSelectors // [])[] |
    select(includes("eventCategory";"Data") and
           includes("resources.type";"AWS::CredentialBroker::CredentialProvider"))
  ] |
  {candidateSelectors:length,
   additionalFiltersPresent:any(.[]; (.FieldSelectors|length)>2 or
     any(.FieldSelectors[]; (keys - ["Field","Equals"])|length>0)),
   effectiveSelectionEvaluated:false, deliveredEventsVerified:false}
' <<<"$data" || unknown 'CloudTrail evidence malformed or trail scope mismatch'
# HTH Guide Excerpt: end cloudtrail-selector
