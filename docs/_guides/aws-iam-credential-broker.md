---
layout: guide
title: "AWS IAM Credential Broker Hardening Guide"
vendor: "Amazon Web Services (AWS)"
slug: "aws-iam-credential-broker"
platform: "Amazon Web Services (AWS)"
platform_slug: "aws"
product: "AWS IAM Credential Broker"
tier: "3"
category: "Identity"
description: "Harden outbound agent credentials with scoped roles, approved OAuth flows, secret handling and audit evidence."
version: "0.1.0"
maturity: ["ai-drafted"]
last_updated: "2026-12-04"
---

## Overview

[AWS launched IAM Credential Broker in public preview](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-iam-credential-broker-preview/). Treat availability, interface and operating assumptions as preview-specific. It brokers credentials issued by external parties for workloads on AWS; it is not itself the OAuth issuer, AWS STS, or AgentCore Identity.

### Intended Audience

AWS IAM and workload owners, identity teams, and agents' security reviewers.

### How to Use This Guide

- **L1 (Crawl):** Separate roles, inventory providers, constrain credential access and preserve auditability.
- **L2 (Walk):** Review user delegation paths and govern cached-token encryption.

### Scope

Commercial AWS preview, with approved workloads and explicitly scoped verification. The [AWS common controls](/guides/aws/) cover organization-wide permissions and audit; [AWS IAM Identity Center](/guides/aws-iam-identity-center/) covers workforce administration. Amazon Bedrock AgentCore agents use [separate AgentCore Identity](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker.html). This guide is independent of the Prowler 5.53.0 check count. No live AWS, OAuth, or third-party systems were contacted.

## Table of Contents

1. [Provider and Workload Boundaries](#1-provider-and-workload-boundaries)
2. [End-User Delegation](#2-end-user-delegation)
3. [Key Governance and Audit](#3-key-governance-and-audit)
4. [Compliance Quick Reference](#4-compliance-quick-reference)

## 1. Provider and Workload Boundaries

### 1.1 Inventory providers and choose a grant per workload

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | AC-6 |

#### Description

Keep machine-to-machine and per-user flows separate. Assign each approved provider an owner, workload, external issuer, Region and environment. Use API key brokering only when the destination cannot use short-lived credentials.

#### Rationale

**Why This Matters:**

- An application credential is not evidence of an end user's authorization.
- A brokered API key can still be a long-lived bearer credential; central storage does not change its lifetime.

**Attack Prevented:** Sharing broad third-party credentials across independent workloads or environments.

#### ClickOps Implementation

1. In **IAM → Credential Broker**, open the intended regional pool and provider. Review its type and lifecycle state.
2. For client credentials, verify the external authorization server, app registration and audience or scope independently. For user flows, document which system authenticates the user. Do not treat preview settings as a production approval.

[Vendor configuration reference](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-setup.html).

#### Code Implementation

{% include pack-code.html vendor="aws-iam-credential-broker" section="1.1" %}

#### Validation & Testing

Verify exact pool and provider, expected provider type and READY status. Separately record approved issuer, grant, audience and scope. Readiness is not proof of usable credentials or least privilege.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | AC-6 |

### 1.2 Separate control administration from runtime access

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | AC-5, AC-6 |

#### Description

Use separate administrator, read-only reviewer and workload roles. Grant a runtime role only the operation for its flow, against the specific provider ARN, plus only documented dependencies.

#### Rationale

**Why This Matters:**

- AWS exposes distinct management and retrieval APIs even though they use the same IAM service action prefix.
- A narrow example allow policy is not a deny. Other identity policies, session restrictions and boundaries still matter.

**Attack Prevented:** Using a runtime identity to reconfigure providers or request credentials from another provider.

#### ClickOps Implementation

1. Open **IAM → Roles → workload role → Permissions**. Review all attached and inline policies as well as the trust policy and boundary.
2. Replace broad broker permissions with the documented operation and exact ARN. Put external scopes or audiences on the issuer's app registration as appropriate. Do not attach a full-access managed policy to workloads.

[Vendor configuration reference](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-permissions.html).

#### Code Implementation

{% include pack-code.html vendor="aws-iam-credential-broker" section="1.2" %}

This Terraform example attaches a single M2M allow to an existing role; its conditional secret grant applies only to that backing ARN and the documented broker call path. It is not a complete role policy and does not configure the issuer or customer-managed KMS permissions. Validate the full policy set before applying.

#### Validation & Testing

Review effective access for the approved principal and resource, account boundaries and the workload trust policy. Use independently reviewed IAM evaluation evidence rather than fetching a token in a posture audit.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | AC-5, AC-6 |

### 1.3 Restrict and rotate the backing credential

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | IA-5 |

#### Description

Keep the client secret or static key in Secrets Manager. Distinguish a service-created secret from a referenced customer-owned one and give the runtime only the specific forward-access permissions it needs.

#### Rationale

**Why This Matters:**

- AWS documents that a referenced secret remains under the customer's rotation and lifecycle control.
- Otherwise-unrestricted Secrets Manager grants can negate a narrowly scoped broker role. A conditional allow does not cancel unrelated direct access.

**Attack Prevented:** Direct access to backing credentials or leaving obsolete client secrets active.

#### ClickOps Implementation

1. In **IAM → Credential Broker**, inspect the approved provider's backing secret reference without opening the secret value.
2. In **Secrets Manager → Secrets → approved secret**, verify the intended owner, replacement process and relevant policy. Configure runtime access using AWS's documented forward-access session condition and exact ARN; review rotation behavior with the issuer.

[Vendor configuration reference](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-security.html).

**Automation:** Secrets Manager and broker resource APIs exist. A generic mutation cannot safely rotate an external credential. Verify the forward-access design using the policy pattern in 1.2 and the AWS security reference above; don't read the secret value for proof.

#### Validation & Testing

Check identity and resource policies for unintended direct reads, and validate rotation and replacement in an approved non-production integration without printing secrets. Record responsibility for revocation at the issuer.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | IA-5 |

## 2. End-User Delegation

### 2.1 Bind user consent to the original authenticated session

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | AC-3, IA-2 |

#### Description

Use an exact allowlist of approved HTTPS session binding URLs. Require the originating application's authenticated user context and validate application state. Register the broker callback separately at the external authorization server.

#### Rationale

**Why This Matters:**

- The broker callback URI and the application's session binding URL have different purposes.
- Credential Broker derives the end-user identity from trusted propagation; it does not perform the application's user authentication.

**Attack Prevented:** Mis-binding a consent grant to the wrong user or returning a browser to an unintended destination.

#### ClickOps Implementation

1. Open **IAM → Credential Broker → approved provider** and compare its allowed session binding URLs with the approved application endpoints.
2. In the issuer's OAuth app, compare its registered redirect URI with the provider's documented callback. Review the application handler and trusted identity propagation configuration.

[Vendor configuration reference](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-session-binding.html).

**Automation:** Control-plane configuration is readable, but application login, trusted propagation and issuer consent are separate. The provider inventory pack covers only scope and readiness; no generic application handler, consent or credential-retrieval pack is included.

#### Validation & Testing

Review exact endpoint and state checks, run the approved happy-path test in a non-production environment, and confirm no tokens or callback parameters are written to browser or application logs. No token acquisition code is needed for posture evidence.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | AC-3, IA-2 |

### 2.2 Bound trust for on-behalf-of grants

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | AC-3, AC-6 |

#### Description

Use user-aware IAM sessions for user data. Choose the grant the issuer actually supports, bind it to the intended audience and project only the permissions that the user and issuer authorize.

#### Rationale

**Why This Matters:**

- Token exchange and JWT authorization grants are not interchangeable.
- Do not substitute an M2M service token for a missing user-consent or trusted-identity path.

**Attack Prevented:** Running an external action at application privilege when only user privilege was authorized.

#### ClickOps Implementation

1. In **IAM → Credential Broker**, review the approved provider's grant configuration. If the integration uses IAM Identity Center, review the associated application and access grants.
2. In the external issuer's app configuration, verify audience and accepted user claims against the application design. Keep the authorized resource set narrow.

[Vendor configuration reference](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-permissions.html).

**Automation:** Control-plane configuration is readable, but application login, trusted propagation and issuer consent are separate. The provider inventory pack covers only scope and readiness; no generic application handler, consent or credential-retrieval pack is included.

#### Validation & Testing

Confirm the workload's normal flow carries the right user context and returns only the expected application result with synthetic data. Independently verify consent revocation behavior and reject ambiguous identities.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | AC-3, AC-6 |

## 3. Key Governance and Audit

### 3.1 Protect cached tokens with a governed key where required

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | SC-12, SC-28 |

#### Description

Select provider-inherited encryption or a separate provider KMS key when a customer-managed key is required. Document who controls disabling, rotation and recovery without altering a live key during an audit.

#### Rationale

**Why This Matters:**

- The default AWS-owned key still encrypts cached tokens; it does not give your team direct control over the key policy or visibility into that key in KMS. A provider override takes precedence over the pool configuration. If both use customer-managed keys, they must be different keys.
- Cached tokens can become unreadable if key access is removed; backup procedures cannot assume old grants will still be usable.

**Attack Prevented:** Unauthorized use of a broadly granted key or outages caused by removing a live broker grant.

#### ClickOps Implementation

1. In **IAM → Credential Broker**, review the encryption choice at the pool and any provider override.
2. In **KMS → Customer managed keys → approved key**, review the Region, state, and key policy. For customer-managed keys, compare the grant-creation constraint with the approved pool ARN for a pool key, or the approved provider ARN for a provider override. Use the `aws-crypto:ec:` prefix in the KMS encryption-context condition name as documented by AWS; unprefixed conditions do not match.

[Vendor configuration reference](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-security.html).

#### Code Implementation

{% include pack-code.html vendor="aws-iam-credential-broker" section="3.1" %}

#### Validation & Testing

Compare the observed pool encryption choice and each approved provider's override with the approved designs. The supplied pack inspects pool configuration only; it cannot establish the effective encryption choice for a provider. Separately verify effective grants, key state and the recovery plan; even a confirmed configuration is not proof of these.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | SC-12, SC-28 |

### 3.2 Audit provider changes and credential requests without logging values

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | AU-2, AU-12 |

#### Description

Capture regional CloudTrail audit evidence for the provider lifecycle and token requests. Keep application and security evidence logs free of access tokens, API keys and consent callback parameters.

#### Rationale

**Why This Matters:**

- An audit event establishes an action and caller, not what SaaS read or write was later performed.
- Correlate appropriate application and SaaS audit logs for the downstream action; never copy the credential into correlation data.

**Attack Prevented:** Missing identity evidence for credential requests or leaking credentials into the audit channel.

#### ClickOps Implementation

1. In **CloudTrail → Trails → approved trail → Data events**, review or add an advanced selector for the Credential Broker provider resource type, `AWS::CredentialBroker::CredentialProvider`. Preserve existing selectors and use the trail home Region. For CloudTrail Lake, review equivalent data-event selection on the event data store.
2. Verify allowed resources and operation filters. Check the delivered trail logs or event data store for relevant credential requests. CloudTrail **Event history** and `lookup-events` cover management events only; do not rely on them as a retrieval audit.
3. Verify organization-wide delivery and retention with the [AWS common controls](/guides/aws/). Review downstream logs separately with the application owner.

[CloudTrail data-event configuration](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/logging-data-events-with-cloudtrail.html) and [Event history scope](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events-console.html).

#### Code Implementation

{% include pack-code.html vendor="aws-iam-credential-broker" section="3.2" %}

This read-only diagnostic recognizes explicit provider-type equality selectors on one trail. Other filter combinations can apply; inspect selector semantics and delivered records before concluding that a retrieval operation is covered.

#### Validation & Testing

Verify actual event names and categories for each approved retrieval flow in delivered sandbox records, then link them to the expected role and provider. No specific operation category was live-verified here. A selector or zero-result window is not proof of logging; never generate or expose a real token just to fill the window.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | AU-2, AU-12 |

## 4. Compliance Quick Reference

These are control design alignments, not a compliance certification. No service-specific CIS, DISA STIG or CISA SCuBA equivalent was established for this preview.

## Appendix: References

- [AWS control-plane API](https://docs.aws.amazon.com/credentialbroker-control/latest/APIReference/)
- [AWS data-plane API](https://docs.aws.amazon.com/credentialbroker/latest/APIReference/)
- [Preview source and interface census](/research/aws-iam-credential-broker-source-coverage/)

## Changelog

| Date | Version | Maturity | Change | Author |
|------|---------|----------|--------|--------|
| 2026-12-04 | 0.1.0 | ai-drafted | Add preview hardening guidance and scoped Code Packs | How to Harden Community |

## Contributing

Report preview interface or guidance changes through the [issue tracker](https://github.com/grcengineering/how-to-harden/issues).
