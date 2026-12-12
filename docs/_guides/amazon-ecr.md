---
layout: guide
title: "Amazon Elastic Container Registry Hardening Guide"
vendor: "Amazon Web Services (AWS)"
slug: "amazon-ecr"
platform: "Amazon Web Services (AWS)"
platform_slug: "aws"
product: "Amazon Elastic Container Registry"
tier: "3"
category: "DevOps"
description: "Protect private ECR release repositories and verify image scanning, policy, immutability, and retention controls."
version: "0.1.0"
maturity: ["ai-drafted"]
last_updated: "2026-12-04"
---

## Overview

Use this guide with the [AWS common controls](/guides/aws/) for organization boundaries and CloudTrail. Protect ECR release repositories without treating scanner findings or repository settings as proof that a deployment is safe.

### Intended Audience

Cloud administrators, release engineers and reviewers responsible for AWS container registries.

### How to Use This Guide

- **L1 (Crawl):** Scope access, make release tags immutable, and verify image scanning coverage.
- **L2 (Walk):** Review findings by digest and protect rollback and retention with lifecycle previews.

### Scope

ECR private release repositories in the commercial AWS partition, per account and Region. Public repositories, workload admission, and build system settings are separate management planes. The [Prowler coverage baseline](/research/prowler-source-coverage/) maps the eight upstream ECR checks to these controls; several HTH requirements are deliberately stricter. These packs were checked offline, not exercised against an AWS account.

## Table of Contents

1. [Repository Controls](#1-repository-controls)
2. [Evidence and Image Security](#2-evidence-and-image-security)
3. [Retention](#3-retention)
4. [Compliance Quick Reference](#4-compliance-quick-reference)

## 1. Repository Controls

### 1.1 Require immutable release tags

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | CM-2 |

#### Description

Require exact IMMUTABLE mode on production release repositories. Deploy by digest and use a unique release tag per build.

#### Rationale

**Why This Matters:**

- Tags are human-readable identifiers, not independent provenance evidence.
- Pull-through cache refresh and rolling development tags can need mutability; isolate those repositories from release artifacts.

**Attack Prevented:** Replacing the artifact behind a previously reviewed release tag.

#### ClickOps Implementation

1. In Amazon ECR, select the approved **Region → Private registry → Repositories**.
2. Select the release repository, then **Actions → Edit → Repository**. Set **Image tag immutability** to **Immutable**, leave the exclusion list empty, and save only after confirming build pipelines use unique tags.

[Vendor configuration reference](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-tag-mutability.html).

#### Code Implementation

{% include pack-code.html vendor="amazon-ecr" section="1.1" %}

Use the Code Pack to read before changing anything. The Terraform file is for a new, state-owned release repository; do not import or duplicate an existing repository using the example. For an existing repository, change the field in its managed module or use the documented [signed mutation](https://docs.aws.amazon.com/AmazonECR/latest/APIReference/API_PutImageTagMutability.html) after reviewing tag consumers. Review the plan before apply. Supply an approved same-Region symmetric KMS key with appropriate grants ([encryption at rest](https://docs.aws.amazon.com/AmazonECR/latest/userguide/encryption-at-rest.html)); encryption is set at creation. The new repository enables basic scan-on-push as a baseline; verify effective coverage in the Regional registry under 2.1.

#### Validation & Testing

Read the named repository and require exact IMMUTABLE with no exclusions. Validate deployments by comparing the approved and deployed digests without trying to overwrite a production tag.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | CM-2 |

### 1.2 Keep private repository access scoped to approved principals

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | AC-3, AC-6 |

#### Description

Limit repository policies to the approved principals and exact pull or push actions. Review identity permissions and cross-account access independently.

#### Rationale

**Why This Matters:**

- Repository policy is only one part of authorization; no resource policy does not prove only the intended identities can read.
- Do not replace a policy wholesale or remove legitimate deployment, replication, or recovery access.

**Attack Prevented:** Unapproved access to private images or write access to release repositories.

#### ClickOps Implementation

1. Select **Private registry → Repositories → repository → Permissions → Edit**.
2. Review every allow and deny. Replace unbounded grants with specific approved principals and actions after validating the dependencies. Review the identity policies granting registry authentication and access separately.

[Vendor configuration reference](https://docs.aws.amazon.com/AmazonECR/latest/userguide/set-repository-policy.html).

#### Code Implementation

{% include pack-code.html vendor="amazon-ecr" section="1.2" %}

The pack reads evidence only. The vendor supports a write API, but there is no safe blanket replacement policy: author and review policy in the deployment system for this repository.

#### Validation & Testing

Compare the actual repository policy to the reviewed baseline and examine applicable IAM, SCP and cross-account conditions. A missing policy or denied read is not a pass.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | AC-3, AC-6 |

## 2. Evidence and Image Security

### 2.1 Enable scanning for all in-scope release repositories

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | RA-5 |

#### Description

Use registry scanning settings in every release Region. Prefer Inspector-backed enhanced continuous scanning for production; when using basic scanning, explicitly cover all release repositories on push and record the OS-only limitation.

#### Rationale

**Why This Matters:**

- A registry mode does not establish that a specific repository matches its filters.
- Continuous scanning re-evaluates eligible images; basic scan-on-push does not continuously refresh results.

**Attack Prevented:** Shipping an artifact without a vulnerability assessment because its repository is outside registry scanning filters.

#### ClickOps Implementation

1. Select **Private registry → Settings → Scanning configuration** in the release Region.
2. Choose **Enhanced scanning** with **Continuous scanning** for production release repositories, or **Basic scanning** with the intended scan-on-push scope where required. Review other repositories before updating the registry-wide configuration.

[Vendor configuration reference](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-scanning-enhanced-enabling.html).

#### Code Implementation

{% include pack-code.html vendor="amazon-ecr" section="2.1" %}

The Code Pack reads only. Registry writes replace shared settings, so review all existing rules, Inspector costs, and Regional behavior before applying a change with the registry's infrastructure owner.

#### Validation & Testing

For every release repository, verify its effective scan frequency and scan-on-push state, plus the registry mode. Filter coverage, Inspector eligibility and completed scan evidence are separate.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | RA-5 |

### 2.2 Review vulnerability findings for the deployed digest

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | RA-5, SI-2 |

#### Description

Review a completed scan for the exact digest to be promoted and compare its findings with a documented severity and exception policy. The most recently pushed image is not necessarily the deployed image.

#### Rationale

**Why This Matters:**

- Missing, unsupported, expired or failed scans are unknown, not zero vulnerabilities.
- Container indexes and each promoted architecture can require separate evidence. Keep original severity, scanner mode and timestamp with the result.

**Attack Prevented:** Approving a release using findings from the wrong image or treating unavailable results as clean.

#### ClickOps Implementation

1. Open **Private registry → Repositories → repository** and locate the image by digest.
2. Open the scan findings for that digest. For enhanced scanning also review Inspector findings and eligibility. Resolve or formally review findings against the release policy before promotion.

[Vendor configuration reference](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-scanning-enhanced.html).

#### Code Implementation

{% include pack-code.html vendor="amazon-ecr" section="2.2" %}

#### Validation & Testing

Record the digest and scan state, and triage the original severity counts. For continuing enhanced scans, also review Inspector freshness and coverage. Some ECR states do not represent a completed assessment.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | RA-5, SI-2 |

### 2.3 Keep secrets out of release artifacts

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | IA-5 |

#### Description

Keep plaintext secrets out of image layers, build history and default environment. Use ephemeral build secret mounts where needed and inject runtime credentials from a managed secret store.

#### Rationale

**Why This Matters:**

- Deleting a file in a later layer does not remove its earlier layer contents.
- ECR vulnerability scanning is not an assertion that an image contains no secrets.

**Attack Prevented:** Recovering credentials embedded in an image or build metadata.

#### ClickOps Implementation

1. Use the ECR image list to identify approved release digests; no ECR toggle establishes this property.
2. Review the build configuration and local image evidence in an authorized isolated build environment. For ECS workloads review secret references in the task definition, not their values.

[Vendor configuration reference](https://docs.aws.amazon.com/AmazonECR/latest/userguide/concept-and-components.html).

**Automation:** This is not an ECR write setting. AWS documents [ECS runtime secret injection](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/specifying-sensitive-data.html) and Docker documents [build secret mounts](https://docs.docker.com/build/building/secrets/). Use build-system and workload controls; no image-fetch or secret-extraction Code Pack is included.

#### Validation & Testing

Obtain authorized offline secret scanning evidence for the exact image and review its scanner coverage without exposing matched secret values. If a real value is confirmed, revoke or rotate it, then rebuild and review which copies are accessible.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | IA-5 |

## 3. Retention

### 3.1 Preview lifecycle changes before preserving or expiring images

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | CM-2 |

#### Description

Maintain reviewed lifecycle policies that exclude active releases, recovery digests and any retention or legal-hold requirements.

#### Rationale

**Why This Matters:**

- The presence of a policy says nothing about whether it will expire active or recovery images.
- Replication can change the impact of a deletion; assess the particular configuration and Region.

**Attack Prevented:** Unintended image deletion that breaks rollback or deployment recovery.

#### ClickOps Implementation

1. Select **Private registry → Repositories → repository → Actions → Lifecycle policies**.
2. Run a lifecycle policy preview using the documented console workflow. Compare all candidates with the deployed and recovery digest lists before approving any change.

[Vendor configuration reference](https://docs.aws.amazon.com/AmazonECR/latest/userguide/lp_creation.html).

#### Code Implementation

{% include pack-code.html vendor="amazon-ecr" section="3.1" %}

The pack reads evidence only. The vendor supports a write API, but there is no safe blanket replacement policy: author and review policy in the deployment system for this repository.

#### Validation & Testing

Read the existing policy and compare its intended effects with preview results. Absent policy and failed preview are not proof of retention. Do not apply blind expiry.

#### Compliance Mappings

| Framework | Alignment |
|-----------|-----------|
| NIST SP 800-53 Rev. 5 | CM-2 |

## 4. Compliance Quick Reference

AWS Security Hub publishes its own [ECR controls](https://docs.aws.amazon.com/securityhub/latest/userguide/ecr-controls.html). Security Hub results and Prowler results are evidence inputs, not equivalent criteria or certification. In particular, a Prowler immutability pass does not establish the strict HTH no-exceptions rule. The AWS Foundations benchmarks are account-level references, not evidence that this product has a dedicated benchmark or that a repository meets it.

## Appendix: References

- [AWS EKS guidance on image security](https://docs.aws.amazon.com/eks/latest/best-practices/image-security.html)
- [Lifecycle policy preview](https://docs.aws.amazon.com/AmazonECR/latest/userguide/lpp_creation.html)
- [Basic scanning configuration](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-scanning-basic-enabling.html)
- [ECR management audit events](https://docs.aws.amazon.com/AmazonECR/latest/userguide/logging-using-cloudtrail.html)
- [ECR Code Pack surface census and Prowler crosswalk](/research/prowler-source-coverage/)

## Changelog

| Date | Version | Maturity | Change | Author |
|------|---------|----------|--------|--------|
| 2026-12-04 | 0.1.0 | ai-drafted | Add ECR release controls and an eight-check Prowler crosswalk | How to Harden Community |

## Contributing

Report inaccurate settings or docs through the [issue tracker](https://github.com/grcengineering/how-to-harden/issues).
