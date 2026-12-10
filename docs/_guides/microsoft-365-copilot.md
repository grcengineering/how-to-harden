---
layout: guide
title: "Microsoft 365 Copilot Hardening Guide"
vendor: "Microsoft 365 Copilot"
slug: "microsoft-365-copilot"
tier: "1"
category: "AI/ML Platform"
description: "Microsoft 365 Copilot and Copilot Chat use tenant data and tools under product-specific policies."
version: "0.2.0"
maturity: ["ai-drafted"]
last_updated: "2026-12-07"
platform: "Microsoft"
platform_slug: "microsoft-365"
product: "Microsoft 365 Copilot"
---

## Overview

Microsoft 365 Copilot and Copilot Chat use tenant data and tools under product-specific policies. Apply shared identity, consent, and storage protections from the [Microsoft 365 platform guide](/guides/microsoft-365/) first; use the [Copilot Studio guide](/guides/copilot-studio/) for building and publishing Studio agents.

### Intended Audience

Tenant administrators, security engineers, and control owners.

### How to Use This Guide

- **L1 (Crawl):** Establish the essential controls before production rollout.
- **L2 (Walk):** Stage the additional restrictions with a representative pilot and a recovery path.
- **L3 (Run):** Validate applicability, evidence retention, and approval requirements for regulated use.

### Scope

This guide addresses customer-controlled settings, not the vendor's internal service security. Feature availability depends on the contract and tenant. Settings were checked against documentation; no live tenant was tested or modified.

## Table of Contents

1. [Grounding and tool boundaries](#1-grounding-and-tool-boundaries)
2. [Content policy and audit](#2-content-policy-and-audit)
3. [Compliance Quick Reference](#3-compliance-quick-reference)

## 1. Grounding and tool boundaries

### 1.1 Decide whether Copilot may search the public web

**Profile Level:** L1 (Crawl)

| Framework | Relevant controls |
|---|---|
| NIST SP 800-53 Rev. 5 | AC-4, SC-7 |

#### Description

Use the Microsoft 365 Cloud Policy setting **Allow web search in Copilot** to control public web grounding. Set it explicitly for sensitive populations rather than relying on its unset fallback behavior.

#### Rationale

**Why This Matters:**

- Copilot may derive terms from prompts for external search. A grounding boundary limits that class of outbound data processing.

**Attack Prevented:** Prompt terms sent to public web search, unapproved external grounding of sensitive questions

#### Prerequisites

Cloud Policy management rights, scoped pilot group, and approved business requirements for web-grounded answers.

#### ClickOps Implementation

1. In the Microsoft 365 admin center go to **Copilot > Settings** and follow the web search shortcut to the Microsoft 365 Apps admin center Cloud Policy service.
2. Locate **Allow web search in Copilot** and assign **Disabled** for users that must not use public web grounding.
3. Check overlapping assigned policies and applicable subscription and client behavior.

**Automation:** Use Cloud Policy. No first-party CLI or API for writing this specific setting was verified.

#### Code Implementation

{% include pack-code.html vendor="microsoft-365-copilot" section="1.1" %}

#### Validation & Testing

After policy propagation, use a fresh authorized test session and a benign question whose answer requires new public web content. Confirm the web-grounding behavior matches the scoped policy and pilot population.

#### Monitoring & Maintenance

Recheck after licensing or policy group changes. Audit evidence may supplement, not replace, testing an expected policy result.

#### Operational Impact & Rollback

Disabling web grounding can reduce response completeness. Restore the documented prior setting for an approved group only if the business exception is accepted.

**Sources:** [Web search policy and behavior](https://learn.microsoft.com/en-us/copilot/plan/manage-public-web-access). [Copilot admin settings](https://learn.microsoft.com/en-us/copilot/implement/configure-copilot-admin-center).

### 1.2 Restrict advanced agent and plugin package uploads

**Profile Level:** L2 (Walk)

| Framework | Relevant controls |
|---|---|
| NIST SP 800-53 Rev. 5 | AC-6, CM-3, CM-7 |

#### Description

Restrict uploading of advanced agent and plugin packages to the minimum approved builders. Manage use and deployment of existing agents or plugins separately from who can upload them.

#### Rationale

**Why This Matters:**

- Without independent package and deployment gates, an unauthorized package can add tools or change data connections.

**Attack Prevented:** Unreviewed agent or plugin packages, malicious agent tools, data exfiltration through agent actions

#### Prerequisites

Named pilot authors, application owners, and the role required to edit Copilot settings.

#### ClickOps Implementation

1. Open **Copilot > Settings > Advanced package uploads** in the Microsoft 365 admin center and choose the narrowest approved population.
2. Review applicable published agents and deployments under **Settings > Integrated apps** and remove unapproved assignments after reviewing dependencies.
3. Evaluate agent permissions and connector access before approving deployment.

**Automation:** Direct automation of this setting was not verified; do not substitute Copilot Studio publishing controls.

#### Code Implementation

{% include pack-code.html vendor="microsoft-365-copilot" section="1.2" %}

#### Validation & Testing

Check that an authorized test builder can reach the upload workflow while an out-of-scope test user cannot. Independently verify deployed-agent access with a pilot user.

#### Monitoring & Maintenance

Review uploader assignments and agent inventory on publisher, connector or permission changes.

#### Operational Impact & Rollback

A restrictive deployment adjustment can break an approved workflow. Restore only the specific approved role or assignment rather than reverting to tenant-wide author access.

**Sources:** [Copilot admin settings](https://learn.microsoft.com/en-us/copilot/implement/configure-copilot-admin-center).

### 1.3 Restrict work-account Copilot Chat access to approved users

**Profile Level:** L1 (Crawl)

| Framework | Relevant controls |
|---|---|
| NIST SP 800-53 Rev. 5 | AC-3, AC-6 |

#### Description

Use Copilot app availability and assignment controls to define who can use work-account Copilot Chat. Pinning changes discovery, not access. The public web grounding policy in 1.1 is a separate control.

#### Rationale

**Why This Matters:**

- Removing an app shortcut does not enforce an approved-user boundary. An administrator can otherwise mistake an absent icon for a block while a work account still has direct web access.

**Attack Prevented:** Work-account Copilot Chat use by people outside the approved audience, an absent shortcut mistaken for an access block

#### Prerequisites

An approved audience and rollout scope, access to manage Integrated Apps, and authorization to review Teams app settings. Use dedicated work-account test personas representing approved and out-of-scope users, with their expected license and group assignments recorded.

#### ClickOps Implementation

1. In the Microsoft 365 admin center, open **Settings > Integrated apps** and manage the **Copilot** app itself. For a limited rollout, assign availability to approved users or groups; do not deploy it to the remainder. Review self-install availability as well as direct deployments.
2. If policy requires a tenant-wide shutdown, block the Copilot app through Integrated Apps. This also affects users with paid Copilot licenses; confirm the impact before applying it.
3. Review the Copilot app's access in **Teams admin center > Teams apps > Manage apps**, including whether the tenant has migrated to unified app management. Where settings are still separate, enforce the approved audience in Teams as well. Teams app pinning is not a substitute.
4. If managed Edge is in scope, review its applicable Copilot sidebar policy separately. Do not infer that changing the Edge icon enforces access to the web service.

**Automation:** A documented CLI, REST/GraphQL, SDK, Terraform, native configuration, or SIEM interface that reads or enforces this combined effective Copilot Chat availability decision was not verified. Group membership and installed-app inventory alone are not effective access evidence.

#### Code Implementation

No Code Pack for effective access is provided until an appropriate evidence interface is documented and validated.

#### Validation & Testing

After policy propagation, use fresh approved and out-of-scope work-account sessions to verify expected access on the direct Copilot web experience and each in-scope client (Copilot app, Outlook, Teams and managed Edge where applicable). Use only benign input if needed to confirm the approved path. Record allowed, denied or not tested per surface. A missing shortcut, a generic connection failure, or results from a personal account are not proof of work-account denial.

#### Monitoring & Maintenance

Recheck app availability, group and license changes, and previously observed approved/denied outcomes after policy or client changes and at least monthly. Retain only scoped assignment and outcome metadata, not prompts or responses.

#### Operational Impact & Rollback

A tenant-wide block can interrupt licensed users in addition to the intended audience. Keep a record of the previous app and Teams assignments; restore only the approved settings for each affected surface if rolling back.

**Sources:** [Manage Copilot Chat access](https://learn.microsoft.com/en-us/copilot/manage-copilot-chat). [Copilot Chat pinning](https://learn.microsoft.com/en-us/copilot/microsoft-365/pin-copilot). [Teams app access management](https://learn.microsoft.com/en-us/microsoftteams/app-centric-management).

## 2. Content policy and audit

### 2.1 Prevent processing of approved sensitive content classes

**Profile Level:** L2 (Walk)

| Framework | Relevant controls |
|---|---|
| NIST SP 800-53 Rev. 5 | AC-4, AC-6 |

#### Description

Use a Purview DLP policy at the documented Microsoft Copilot, Copilot Chat and Copilot Cowork policy location. Select the sensitivity labels and workload conditions appropriate to your data policy.

#### Rationale

**Why This Matters:**

- Existing permission to read a file is not automatically permission to use it to generate summaries or AI responses.

**Attack Prevented:** Copilot summarizing labeled confidential content, sensitive data surfacing in AI responses

#### Prerequisites

Appropriate Purview subscription, administrator permissions and published sensitivity labels with fully synthetic test fixtures.

#### ClickOps Implementation

1. In Purview Data Loss Prevention policy setup, select the **Microsoft Copilot, Copilot Chat, and Copilot Cowork** location where available.
2. For the rule, choose **Content contains > Sensitivity labels** and the approved labels, and use the documented **Prevent Copilot from processing content** action.
3. Validate with a targeted population before widening enforcement. Track supporting client, indexed file and label limitations.

**Automation:** Exact direct API for this Copilot-specific DLP action was not verified.

#### Code Implementation

{% include pack-code.html vendor="microsoft-365-copilot" section="2.1" %}

#### Validation & Testing

Use a matched pair of labeled and unlabeled synthetic files with the same access permissions. Check the covered experience handles the labeled case as expected; this does not prove uploaded content or every Copilot surface is covered.

#### Monitoring & Maintenance

Review data classification changes, licensing, and coverage for direct uploads, source workloads and Copilot clients.

#### Operational Impact & Rollback

Incorrect targeting can block legitimate work. Narrow policy scope or restore the previous rule during a documented change window.

**Sources:** [Purview Copilot DLP conditions and coverage](https://learn.microsoft.com/en-us/purview/dlp-microsoft365-copilot-location-learn-about).

### 2.2 Verify Copilot audit activity without exporting content

**Profile Level:** L1 (Crawl)

| Framework | Relevant controls |
|---|---|
| NIST SP 800-53 Rev. 5 | AU-2, AU-6, AU-9 |

#### Description

Query the unified audit log for the test account and time window, then compare records to the pilot’s expected activity. Limit output to counts or non-content metadata.

#### Rationale

**Why This Matters:**

- Without tested logs, a missing signal can be misread as an absence of usage. Prompt and response evidence may be sensitive and access must be controlled.

**Attack Prevented:** Undetected Copilot access to files and mail, audit log gaps that hide AI-assisted collection

#### Prerequisites

Purview audit access, Exchange Online PowerShell for the pack, test user and a known benign event in UTC.

#### ClickOps Implementation

1. Open **Microsoft Purview > Audit**. Search for the pilot account and relevant interval with **Copilot activities > Interacted with Copilot**.
2. Compare evidence to the intended application and event, allowing for ingestion delay.
3. Minimize written evidence; do not export prompt, response or accessed-file details by default.

#### Code Implementation

{% include pack-code.html vendor="microsoft-365-copilot" section="2.2" %}

#### Validation & Testing

Confirm a known test interaction is present in the intended application. A 0-row sample or limited search is not proof of no interactions or trustworthy tenant-wide logs.

#### Monitoring & Maintenance

Check audit access, retention and expected-event coverage by Copilot surface.

#### Operational Impact & Rollback

Read only. Stop or correct a mis-scoped search and preserve audit logging.

**Sources:** [Copilot audit schema and search](https://learn.microsoft.com/en-us/office/office-365-management-api/copilot-schema). [PowerShell audit query](https://learn.microsoft.com/en-us/powershell/module/exchangepowershell/search-unifiedauditlog).

## 3. Compliance Quick Reference

These are thematic NIST mappings, not a benchmark, certification, or evidence of implementation.

| Control | NIST SP 800-53 Rev. 5 |
|---|---|
| 1.1 Decide whether Copilot may search the public web | AC-4, SC-7 |
| 1.2 Restrict advanced agent and plugin package uploads | AC-6, CM-3, CM-7 |
| 1.3 Restrict work-account Copilot Chat access to approved users | AC-3, AC-6 |
| 2.1 Prevent processing of approved sensitive content classes | AC-4, AC-6 |
| 2.2 Verify Copilot audit activity without exporting content | AU-2, AU-6, AU-9 |

## Appendix A: Automation and applicability

Exchange Online PowerShell is a documented read surface for audit evidence. Cloud Policy and Purview management are separate console paths; exact REST, GraphQL, Terraform, SDK, and environment-specific SIEM controls for those settings were not verified. SharePoint Restricted Content Discovery is covered in the Microsoft 365 hub; Restricted SharePoint Search is retiring and is not recommended for new enablement. Microsoft 365 identity, SharePoint permissions and Copilot Studio environment controls are not replaced here. CIS Microsoft 365 and CISA SCuBA foundational baselines are adjacent; no Copilot-specific prescription was verified.

## Changelog

| Date | Version | Maturity | Changes | Author |
|---|---|---|---|---|
| 2026-12-07 | 0.2.0 | ai-drafted | Document effective Copilot Chat access and distinguish it from pinning; add Attack Prevented to 1.3. | Codex |
| 2026-12-07 | 0.1.2 | ai-drafted | Add Attack Prevented rationale to 1.1, 1.2, 2.1 and 2.2 for the Threat & Control Model. | Claude Code |
| 2026-12-06 | 0.1.1 | ai-drafted | Link offline monitoring Code Packs for sections 1.1, 1.2, 2.1. | Codex |
| 2026-11-27 | 0.1.0 | ai-drafted | Initial tenant hardening controls and read-only verification | How to Harden Community |

## Contributing

Submit corrections and sanitized verification evidence through [GitHub](https://github.com/grcengineering/how-to-harden). Never attach tenant exports or secrets.
