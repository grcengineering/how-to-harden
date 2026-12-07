---
layout: guide
title: "Microsoft Foundry Hardening Guide"
vendor: "Microsoft Foundry"
slug: "microsoft-foundry"
platform: "Microsoft"
platform_slug: "microsoft-365"
product: "Microsoft Foundry"
tier: "3"
category: "AI/ML Platform"
description: "Harden Microsoft Foundry account authentication, project identity and agent networking."
version: "0.1.2"
maturity: ["ai-drafted"]
last_updated: "2026-12-07"
---

This product is listed under the [Microsoft platform](/guides/microsoft-365/). It requires its own control-plane settings.

## Overview

Harden Microsoft Foundry account authentication, project identity and agent networking.

**Validation status:** Documented control paths and offline Code Pack behavior; no live tenant, credentials, or production changes. License and effective permissions may limit visibility.

### Intended Audience

Platform owners, identity administrators, and security reviewers.

### How to Use This Guide

- **L1 (Crawl):** Establish accountable identities and least privilege.
- **L2 (Walk):** Add narrower access boundaries and independent monitoring.

### Scope

Microsoft Foundry account/project resources using the ARM Cognitive Services AIServices account model. Classic hubs, Azure OpenAI-only account kinds, Microsoft Copilot Studio and other AI services are not assessed. Review region and agent feature availability before applying any change.

## Table of Contents

1. [Access and Administration](#1-access-and-administration)
2. [Sharing, Integrations and Audit](#2-sharing-integrations-and-audit)
3. [Compliance Quick Reference](#3-compliance-quick-reference)

## 1. Access and Administration

### 1.1 Disable local keys after migrating clients

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | IA-5, AC-6 |

#### Description

Use supported Entra authentication and verify that local keys are disabled for the intended Foundry account.

#### Rationale

**Why This Matters:**

- ARM settings can change before the data plane stops accepting previously valid keys. Other connected services can retain their own credentials.

**Attack Prevented:** Leaked API key reuse, unauthorized model use and cost abuse, access without an Entra identity

#### ClickOps Implementation

1. Confirm the available plan and applicable permissions in the [vendor documentation](https://learn.microsoft.com/en-us/azure/ai-services/disable-local-auth).
2. Reconcile every approved consumer and transition to Entra identities with the required data-plane roles. Confirm recovery before disabling local auth through approved Azure Policy, ARM or PowerShell workflow.

**Automation:** The read-only Azure CLI example verifies resource identity and reports the configured flags without using result inference as data-plane verification.

#### Code Implementation

{% include pack-code.html vendor="microsoft-foundry" section="1.1" %}

#### Validation & Testing

Check ARM configuration for the exact account. In a test environment verify approved Entra requests and a normal request with a previously approved test key after propagation; do not output the key.

#### Compliance Mappings

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | IA-5, AC-6 |

### 1.2 Scope project identities and connection permissions

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | AC-3, AC-6 |

#### Description

Review account, project, agent and connected-service roles separately and prefer appropriate managed identities.

#### Rationale

**Why This Matters:**

- A project agent can inherit access to Storage, Search or Cosmos DB through its project identity. Management permissions and data access are not interchangeable.

**Attack Prevented:** Over-privileged project identities, agent access to connected Storage, Search or Cosmos DB beyond need

#### ClickOps Implementation

1. Confirm the available plan and applicable permissions in the [vendor documentation](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/virtual-networks).
2. In the Foundry project and linked service consoles, review identities and connection grants. Remove unnecessary broad grants only after validation of the affected workflow; document where shared identities cannot be avoided.

**Automation:** No agent runs, token creation or role modification are included.

#### Code Implementation

{% include pack-code.html vendor="microsoft-foundry" section="1.2" %}

#### Validation & Testing

With benign test data, confirm only intended resources are available and review delegated or on-behalf-of flows separately from managed identities.

#### Compliance Mappings

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | AC-3, AC-6 |

## 2. Sharing, Integrations and Audit

### 2.1 Validate inbound and outbound isolation independently

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | SC-7, AC-4 |

#### Description

Use approved private access and narrow agent egress where supported.

#### Rationale

**Why This Matters:**

- An account-level public network flag is only an inbound control. Managed networking, private endpoints, dependency DNS and outbound isolation vary by agent setup and region.

**Attack Prevented:** Data exfiltration by agents to unapproved hosts, prompt-injected outbound calls

#### ClickOps Implementation

1. Confirm the available plan and applicable permissions in the [vendor documentation](https://learn.microsoft.com/en-us/azure/foundry/how-to/managed-virtual-network).
2. Map callers and dependencies; establish private endpoints and DNS first. Use the documented managed or bring-your-own network design for the agent. Plan unsupported features and configuration-at-creation constraints as separate deployment decisions.

**Automation:** Reading the account flags does not attest private DNS, egress, agent execution or downstream network policy.

#### Code Implementation

{% include pack-code.html vendor="microsoft-foundry" section="2.1" %}

#### Validation & Testing

From expected approved networks, verify endpoints and dependency access; from an approved test network outside the boundary, verify the expected denial without running sensitive workloads.

#### Compliance Mappings

| Framework | Control |
|-----------|---------|
| NIST SP 800-53 Rev. 5 | SC-7, AC-4 |

## 3. Compliance Quick Reference

These mappings support control design; they are not evidence of certification or operating effectiveness.

| Section | Control | NIST SP 800-53 Rev. 5 |
|---------|---------|-----------------------|
| 1.1 | Disable local keys after migrating clients | IA-5, AC-6 |
| 1.2 | Scope project identities and connection permissions | AC-3, AC-6 |
| 2.1 | Validate inbound and outbound isolation independently | SC-7, AC-4 |

## Changelog

- **0.1.2 (2026-12-07):** Add Attack Prevented rationale to 1.1, 1.2 and 2.1 for the Threat & Control Model.
- **0.1.1 (2026-12-06):** Link offline monitoring checks for 1.2, 2.1.

- **0.1.0 (2026-11-27):** Initial guide and documented automation examples.
