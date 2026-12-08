---
title: "Prowler Open Source coverage baseline"
permalink: /research/prowler-source-coverage/
---

# Prowler Open Source coverage baseline

Source: [Prowler 5.53.0](https://github.com/prowler-cloud/prowler/releases/tag/5.53.0), commit [4e3e5b3](https://github.com/prowler-cloud/prowler/tree/4e3e5b3ae31df7f6cd6d7e0c7eba0ae09c1d0b21), compared against HTH main at `1ba9d904bee4f77f35d707bd5f9c8ba91ca4b0b5`. This is a coverage ledger, not a claim of feature or control parity. The [check inventory](https://github.com/grcengineering/how-to-harden/blob/main/docs/research/prowler-5.53.0-checks.tsv) contains all 1,684 distinct built-in provider/check pairs with metadata in this release (1,673 bare check IDs; some are reused across providers). Git object reads derive it without importing or executing upstream code.

## Provider routing

Existing guides are starting points, not matches. For each check, compare the actual predicate and scope to the HTH control and packs. If existing content is equivalent, map it without duplicating the control. The largest providers should be handled by service or management plane, not by adding hundreds of controls to a platform hub.

| Built-in provider | Native metadata checks | Initial HTH route |
|-------------------|------------------------|-------------------|
| Alibaba Cloud | 65 | New cloud provider guide, with service breakouts as warranted |
| AWS | 684 | [AWS hub](/guides/aws/); [ECR](/guides/amazon-ecr/) mapped here; other services need check-level review |
| Azure | 207 | [Azure](/guides/microsoft-azure/); separate Azure resource and Entra identity controls |
| Cloudflare | 43 | [Cloudflare](/guides/cloudflare/); separate account and zone settings |
| E2E Networks | 27 | New cloud provider guide |
| GCP | 118 | [Google Cloud](/guides/google-cloud/); map organization, project and service controls separately |
| GitHub | 28 | [GitHub](/guides/github/); keep enterprise, organization and repository scopes distinct |
| Google Workspace | 65 | [Google Workspace](/guides/google-workspace/) hub and existing product guides |
| Huawei Cloud | 27 | New cloud provider guide |
| IaC | External engine | Trivy-backed artifact assessment; reconcile with HTH IaC guidance, not live cloud settings |
| Image | External engine | Trivy-backed artifact assessment; reconcile with registry and build guidance |
| Kubernetes | 92 | New platform guide; compare managed and self-managed responsibilities |
| Linode | 10 | New Akamai Cloud guide |
| LLM | External engine | Promptfoo red-team integration; document defensive governance boundaries only, no offensive workflow or payload packs |
| Microsoft 365 | 149 | [Microsoft 365](/guides/microsoft-365/), Entra and current product guides |
| MongoDB Atlas | 10 | [MongoDB Atlas](/guides/mongodb-atlas/) |
| NHN Cloud | 6 | New cloud provider guide |
| Okta | 29 | [Okta](/guides/okta/) |
| OpenStack | 34 | New platform guide; separate operator and tenant controls |
| Oracle Cloud Infrastructure | 52 | New OCI guide; Oracle Fusion SaaS guides are not substitutes |
| Scaleway | 1 | Start with a narrow scoped control; do not invent a complete platform guide |
| STACKIT | 9 | New cloud provider guide |
| Vercel | 28 | [Vercel](/guides/vercel/) |

IaC, Image and LLM behavior is not represented by zero native metadata rows. See Prowler's pinned [IaC](https://github.com/prowler-cloud/prowler/blob/4e3e5b3ae31df7f6cd6d7e0c7eba0ae09c1d0b21/docs/user-guide/providers/iac/getting-started-iac.mdx), [Image](https://github.com/prowler-cloud/prowler/blob/4e3e5b3ae31df7f6cd6d7e0c7eba0ae09c1d0b21/docs/user-guide/providers/image/getting-started-image.mdx) and [LLM](https://github.com/prowler-cloud/prowler/blob/4e3e5b3ae31df7f6cd6d7e0c7eba0ae09c1d0b21/docs/user-guide/providers/llm/getting-started-llm.mdx) documentation. Engine versions, rules, scanner capabilities and input formats need separate baselines. The 114 JSON files in the [compliance catalog](https://github.com/prowler-cloud/prowler/tree/4e3e5b3ae31df7f6cd6d7e0c7eba0ae09c1d0b21/prowler/compliance) are separate framework artifacts, not 114 additional checks or claims of HTH compliance coverage. Proprietary features and third-party provider entry points are outside this pinned built-in census.

## Mapped first batch: AWS ECR

The inventory marks seven IDs `documented-offline` and one `documented-manual`; all other IDs are `unreviewed`. These statuses are not live-validation marks, and the guide explicitly calls out stricter conditions and manual checks. The read packs collect bounded evidence; they do not grant permissions, replace policies, scan images, expire images, or evaluate a tenant.

| Upstream behavior | HTH verification distinction |
|-------------------|-----------------------------|
| Immutability check fails exact `MUTABLE` | Require exact `IMMUTABLE` and zero exclusions for release tags |
| Public repository-policy heuristic | Inspect required principals/actions and identity controls independently; policy presence is not effective authorization |
| Registry enhanced or automated mode, plus repository scan-on-push | Test the regional mode and each named repository's effective frequency; no inference from mode alone |
| Findings for latest image | Select the actual release digest, report unavailable evidence as unknown and apply the release policy separately |
| Plaintext image secrets | Document prevention and mandatory authorized offline evidence without extracting or printing secrets |
| Lifecycle policy presence | Require a policy preview and preserve approved rollback and retention artifacts |

### ECR interface and source census

| Surface | Verified handles or evidence limits |
|---------|-------------------------------------|
| Terraform | [aws resource](https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/r/ecr_repository.html.markdown) and [repository data source](https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/d/ecr_repository.html.markdown); [regional scanning resource](https://registry.terraform.io/providers/hashicorp/aws/6.22.0/docs/resources/ecr_registry_scanning_configuration) and [AWSCC scanning data source](https://registry.terraform.io/providers/hashicorp/awscc/latest/docs/data-sources/ecr_registry_scanning_configuration). Ship new release-repository Terraform only; verify existing settings directly with CLI and SDK. |
| API | [Signed control-plane actions](https://docs.aws.amazon.com/AmazonECR/latest/APIReference/API_Operations.html), not public registry OCI endpoints or GraphQL. Use CLI/SDK signing instead of a parallel hand-rolled HTTP signer. |
| CLI | [AWS CLI v2 ECR](https://docs.aws.amazon.com/cli/latest/reference/ecr/). Ship one scoped read pack per automated control. Regional scanning and policy writes exist but need review of existing settings and are excluded from generic automation. |
| SDK | [Boto3 ECR](https://docs.aws.amazon.com/boto3/latest/reference/services/ecr.html). Ship independent repository immutability verification; CLI covers the other evidenced read actions in this batch. |
| Config | [Lifecycle policies](https://docs.aws.amazon.com/AmazonECR/latest/userguide/lifecycle_policy_examples.html) and [repository policy](https://docs.aws.amazon.com/AmazonECR/latest/userguide/repository-policies.html) are supported but only meaningful with the site's retention and principal inputs. No reusable write policy is implied. |
| SIEM | [CloudTrail logs ECR API activity](https://docs.aws.amazon.com/AmazonECR/latest/userguide/logging-using-cloudtrail.html). The AWS hub covers organization delivery; no ECR SIEM rule is claimed by this batch. |

Tier 1: the linked Amazon configuration/API references and AWS's [image security practices](https://docs.aws.amazon.com/eks/latest/best-practices/image-security.html). Tier 2: account-wide AWS baselines are not dedicated ECR proof; this batch maps applicable NIST control families and references AWS Security Hub's own [ECR controls](https://docs.aws.amazon.com/securityhub/latest/userguide/ecr-controls.html), without claiming product-specific CIS, STIG or SCuBA equivalence. The AWS [tag exclusions announcement](https://aws.amazon.com/about-aws/whats-new/2025/07/amazon-ecr-exceptions-tag-immutability/) is material to the predicate. No unverified incident or specific exploit recipe is used.

## Separate AWS preview coverage

[AWS IAM Credential Broker](/guides/aws-iam-credential-broker/) is tracked independently. The pinned Prowler AWS source has no built-in Credential Broker check. Do not count this guide toward Prowler parity.

## Completion rules

1. Verify each upstream check predicate and any external scanner scope. Track product, role or subscription gating, default behavior and control dependencies.
2. Compare actual HTH guide and pack behavior. Record exact mapped control, partial coverage reason, or verified gap. Don't turn a shared service name or framework label into parity.
3. Verify current first-party admin and automation documents and applicable benchmarks before authoring. Keep source and read/write surface records, preserve existing control anchors, and distinguish verification from remediation.
4. Verify rendering and exercise packs offline with positive, negative and unknown fixtures. Mark live validation only after approved tenant evidence exists.
