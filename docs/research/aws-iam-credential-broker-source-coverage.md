---
title: "AWS IAM Credential Broker preview source coverage"
permalink: /research/aws-iam-credential-broker-source-coverage/
---

# AWS IAM Credential Broker preview source coverage

AWS announced [public preview on November 29, 2026](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-iam-credential-broker-preview/). Treat availability, the CLI service namespace and API shapes as preview-specific. The pinned Prowler 5.53.0 AWS source did not contain a Credential Broker check; this is a separate HTH guide, not a mapped Prowler result.

## Interface census

| Surface | What is documented and how HTH uses it |
|---------|-----------------------------------------|
| Terraform | HashiCorp AWS IAM inline role policy is a separate, established interface. The pack scopes M2M runtime permission to one exact provider and one exact backing secret. No Terraform provider or provider data source specific to the preview was verified; do not infer lack of support from that. |
| Control API | [Control plane](https://docs.aws.amazon.com/credentialbroker-control/latest/APIReference/): signed pool, provider and tag management. [Provider read](https://docs.aws.amazon.com/credentialbroker-control/latest/APIReference/API_GetCredentialProvider.html) returns metadata and references, not credential values. Use Boto3 signing rather than hand-rolled HTTP or a guessed GraphQL interface. Only fixed fields leave the read pack. |
| Data API | [Data plane](https://docs.aws.amazon.com/credentialbroker/latest/APIReference/): credential retrieval and interactive session operations are not posture-audit interfaces. No data-plane pack or credential-output example is included. |
| First-party CLI | [AWS CLI reference for the pool read](https://docs.aws.amazon.com/cli/latest/reference/credentialbroker-control/get-credential-provider-pool.html) places the management command under `credentialbroker-control`. The tutorial uses an alternate spelling and shorter flags; the pack uses the documented control client and exact identifier parameter. Verify CLI/model support before use. |
| SDK | [Boto3 CredentialBrokerControl](https://docs.aws.amazon.com/boto3/latest/reference/services/credentialbroker-control.html) is distinct from [Boto3 CredentialBroker](https://docs.aws.amazon.com/boto3/latest/reference/services/credentialbroker.html). Pack reads only the named provider and STS caller identity. |
| Native config | IAM policy, KMS configuration and external IdP settings are distinct. The [authorization-code documentation](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-3lo.html) references CloudFormation; no direct template pack ships without verified resource schema and a credential-safe workflow. |
| Audit/SIEM | The [AWS setup walkthrough](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-setup.html) suggests Event history for token requests, but [Event history is management-only](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events-console.html), and [CloudTrail documents provider data events](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/logging-data-events-with-cloudtrail.html). The CLI reads named trail selectors only and cannot prove delivery, operation category, effective selection, or retention. Inspect actual delivered events. |

## Evidence that changes operator behavior

- [Access control](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-permissions.html) distinguishes retrieval roles, administrator permissions and flow-specific dependencies. [Secrets and KMS](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-security.html) describes forward access, separate key contexts, and lifecycle differences for referenced secrets.
- To attest a provider's effective envelope-encryption configuration, use the exact [pool read](https://docs.aws.amazon.com/credentialbroker-control/latest/APIReference/API_GetCredentialProviderPool.html) and [provider read](https://docs.aws.amazon.com/credentialbroker-control/latest/APIReference/API_GetCredentialProvider.html) and verify both identifiers and lifecycle states. Distinguish observed provider override, observed inherited customer-managed pool key and the documented AWS-owned default. Don't turn a failed, incomplete or out-of-scope read into an assertion about the default. The CLI in this batch only attests which pool configuration was reported. AWS documents that both ARN keys are present in the encryption context; pool and provider grant constraints select different ARN keys and use the required `aws-crypto:ec:` condition-key prefix. KMS grant evaluation, key state, and live lifecycle behavior remain separate verification steps.
- [Session binding](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-session-binding.html) establishes application responsibilities for authorization code grants. It is separate from the provider's callback URL configuration and the authorization server's own policy.
- Refer to applicable NIST access, authenticator, key and logging controls as general design alignment, not a service-specific benchmark or certification. This preview has no verified dedicated CIS, DISA STIG or SCuBA reference in this pass.
- No live tenant or test issuer was declared. Scope checks, policy syntax and response handling are offline evidence. An AWS preview status or a named provider in READY state does not demonstrate an operational or authorized integration.

## Related AWS previews are separate

[Agent and workload identity](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-iam-agent-workload-identity/) is a separate IAM preview for service-attested EKS and AgentCore workload context in AWS role sessions. CloudTrail can show `userIdentity.onBehalfOf` or require [session correlation](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-logging-monitoring.html). Neither a credential-pool record nor an external-token retrieval event proves that AWS attestation. For third-party credentials on Amazon Bedrock AgentCore, follow the [AgentCore Identity distinction in the Credential Broker overview](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker.html), not an assumed interchangeability.
