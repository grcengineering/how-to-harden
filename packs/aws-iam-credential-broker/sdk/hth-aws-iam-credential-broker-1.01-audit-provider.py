#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: aws-iam-credential-broker-1.1
#   guide: https://howtoharden.com/guides/aws-iam-credential-broker/
#   profile: L1
#   mode: read-only
#   requires: Python 3, Boto3 with credentialbroker-control model, scoped role
# Source: https://docs.aws.amazon.com/boto3/latest/reference/services/credentialbroker-control.html
# HTH Guide Excerpt: begin audit-provider
import argparse
import json
import re
import sys

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

ARN = re.compile(
    r"arn:aws:credentialbroker:(?P<region>[a-z0-9-]{1,64}):(?P<account>[0-9]{12}):"
    r"credentialproviderpool/(?P<pool>[a-z0-9]{1,64})/credentialprovider/(?P<provider>[a-z0-9]{1,64})"
)


def main():
    parser = argparse.ArgumentParser(description="Read a named Broker provider without retrieving credentials")
    parser.add_argument("--profile", required=True)
    parser.add_argument("--provider-arn", required=True)
    parser.add_argument("--expected-type", required=True, choices=("OAUTH", "API_KEY"))
    args = parser.parse_args()
    scope = ARN.fullmatch(args.provider_arn)
    if not scope or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", args.profile):
        parser.error("Use an approved profile and exact commercial provider ARN")
    pool_arn = args.provider_arn.rsplit("/credentialprovider/", 1)[0]
    try:
        session = boto3.Session(profile_name=args.profile, region_name=scope["region"])
        config = Config(ignore_configured_endpoint_urls=True)
        identity = session.client("sts", config=config).get_caller_identity()
        if identity.get("Account") != scope["account"] or not identity.get("Arn", "").startswith("arn:aws:"):
            raise ValueError
        client = session.client("credentialbroker-control", config=config)
        result = client.get_credential_provider(
            credentialProviderPoolIdentifier=pool_arn,
            credentialProviderIdentifier=args.provider_arn,
        )
        status = result["status"]
        provider_type = result["providerType"]
        if (result["credentialProviderArn"] != args.provider_arn or
                result["credentialProviderPoolId"] != scope["pool"] or
                result["credentialProviderId"] != scope["provider"] or
                status not in {"READY", "CREATING", "UPDATING", "DELETING", "FAILED"} or
                provider_type not in {"OAUTH", "API_KEY"}):
            raise ValueError
    except (BotoCoreError, ClientError, KeyError, ValueError, TypeError, AttributeError):
        print("UNKNOWN: Scoped credential provider metadata unavailable", file=sys.stderr)
        return 2
    print(json.dumps({"status": status, "providerType": provider_type,
                      "effectivePermissionsEvaluated": False}))
    if status in {"CREATING", "UPDATING", "DELETING"}:
        return 2
    return 0 if status == "READY" and provider_type == args.expected_type else 1


if __name__ == "__main__":
    sys.exit(main())
# HTH Guide Excerpt: end audit-provider
