---
layout: guide
title: "ChatGPT Dots Hardening Guide"
vendor: "ChatGPT Dots"
slug: "chatgpt-dots"
platform: "OpenAI"
platform_slug: "openai"
product: "ChatGPT Dots"
tier: "1"
category: "AI/ML Platform"
description: "Security hardening for ChatGPT dots, OpenAI's always-on personal agents (launched 2026-09-29, GA 2026-11-04): dots enablement and RBAC, owner-account protection, connected apps, Slack and Use dot's email boundaries, shared cloud-computer and browser rules, local computer access, custom rules and Agent Security/Auto-review policy, memory, EKM and residency limits, CODEX_LOG and AGENT_TRACES coverage, and the revoke, pause and reset sequence."
version: "0.5.0"
maturity: ["ai-drafted"]
last_updated: "2026-12-24"
---

## Overview

This product guide covers personal dots within the [OpenAI platform common controls](/guides/chatgpt-enterprise/). Dots retain a cloud computer/context, use the owner’s authorized connections, and can delegate Work/Codex tasks. Use the [Work/Codex guide](/guides/chatgpt-work-codex/) for those executors. Workspace Agents, @ChatGPT in Slack/Teams and a personal dot’s messaging identity are distinct integrations.

**Intended audience:** workspace owners, security/device administrators and dot owners. **Profiles:** L1 (Crawl), L2 (Walk) and L3 (Run). **Scope:** current documented permissions, source identities, runtime policy, audit, data and individual lifecycle controls. Enterprise admin capabilities depend on workspace availability/eligibility; personal and Business owners must use the controls actually offered. No admin entitlement is inferred from a plan name. Personal dots reached general availability (GA) on November 4, 2026 ([dots security](https://learn.chatgpt.com/docs/enterprise/dots-security), §Confirm eligibility and data requirements). The [dots admin guide](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) (§Enterprise preview and billing) states that starting November 18, 2026, members in eligible Enterprise, Edu and Healthcare workspaces have access by default unless the workspace opts out — even though `dots-security` (§Manage who can use and direct a dot) still retains older "during the admin preview, off by default" wording. Verify the effective default in your workspace.

**Three-layer security architecture (built on the Codex execution harness):** OpenAI's [How dots work securely (PDF, Dec 2026)](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 02–04, 10–13) describes three layers governing a personal dot:

1. **Model safeguards:** built-in GPT-6 family training to follow the owner's instructions, resist prompt injection hidden in emails/files/web pages, ask for clarification when scope is unclear, and respect Auto-review denials (PDF pp. 02, 05–06).
2. **Authority and access (application layer):** deterministic controls set by admins and source services — workspace RBAC, connected-app and action limits, sensitivity labels on supported apps (e.g., Microsoft Purview), and source-account permissions — enforced outside the model (PDF pp. 02, 07–09).
3. **Controlled execution (harness oversight):** each dot's cloud computer runs in its own sandboxed virtual machine (VM); the deterministic execution harness runs outside the VM to enforce organization rules and keep proactive research read-only in code; a separate **Auto-review** agent evaluates proposed write calls (including from internal sub-agents) against owner directions, Custom Rules and safety requirements; and continuous safety monitoring can pause or stop suspicious work (PDF pp. 02–04, 10–13; `dots-security` §Security overview, §How dots protect workspace data). Auto-review coverage across browser, desktop and delegated actions remains under review (`dots-security` §Where a dot works and which controls apply; PDF p. 04).

The main dot does not inherit Enterprise model defaults. Work/Codex delegates follow their applicable model and execution policy. Data storage residency covers Australia, Canada, Europe (EEA and Switzerland), India, Japan, Singapore, South Korea, the United Arab Emirates (UAE), the UK and the US; inference residency covers the US and Europe, not UAE. EKM and HIPAA are supported only under the documented eligibility and agreements, and EKM workspaces cannot enable **Use dot's email** during the preview. Strict zero retention is not supported and dots are unavailable in FedRAMP workspaces (`dots-security` §Confirm eligibility and data requirements).

This is AI-drafted from current public sources, reconciled against Pluto Security guidance on 2026-11-12 and against OpenAI's December 2026 [dots security guide](https://learn.chatgpt.com/docs/enterprise/dots-security) and [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) on 2026-12-20, with no live tenant validation or maturity promotion. Existing control headings/anchors are preserved; 5.1 and known-gap headings explicitly mark superseded October claims. The [source-first inventory](https://github.com/grcengineering/how-to-harden/blob/main/docs/research/openai-source-coverage.md) records the unresolved current Admin/policy API schema.

### Automation Surfaces at a Glance

| Surface | Current verified scope and disposition |
|---------|----------------------------------------|
| Terraform | OpenAI API provider manages API Platform objects; it is not evidence of ChatGPT dots policy. Current Global policy Terraform support is documented, but its public contract was not verified here. |
| API | Current first-party Compliance list/download script supports `CODEX_LOG` and `AGENT_TRACES` (`event_type=AGENT_TRACES`, requires Agent traces > Read or Compliance logging platform > Read); daily Analytics usage endpoint and scope. Individual admin lifecycle and policy features are documented, but their current public write schemas remain unverified. |
| CLI | No current dots-specific admin contract verified. API Platform CLI is separate and covered in its guide. |
| SDK | No current dots administration SDK contract verified in the fetched indexes. API SDK types do not prove ChatGPT policy coverage. |
| Config | Native Global requirements for supported orchestration (including `allowed_approval_policies`, `allowed_approvals_reviewers`, `allowed_web_search_modes`), conditional MCP hooks, and a US Codex residency requirement; Agent Security cloud-browser website allow/block and upload/download rules; each runtime has separate applicability. |
| SIEM | ChatGPT Compliance JSONL (`CODEX_LOG` with `client_id = DOTS` and agent metadata, `AGENT_TRACES` cloud-computer spans, and Admin audit logs for pause/resume/delete/manage/saved-tier changes); Auto-review approval decisions remain on the roadmap. Receiving-service records establish external outcomes. |

### Intended Audience

Workspace owners, security/device administrators, source-service owners and members who own a personal dot.

### How to Use This Guide

Apply L1 (Crawl) for an approved pilot, L2 (Walk) for sensitive integrations and L3 (Run) for residency/retention requirements. Verify the runtime and effective role grants before enabling access.

### Scope

Documented personal-dot access, cloud/local capabilities, integrations, approvals, audit, context and individual lifecycle. Workspace identity and independently delegated Work/Codex execution link to their dedicated guides.

## Table of Contents

1. [Access & Enablement](#1-access--enablement)
2. [Connected Apps & Channels](#2-connected-apps--channels)
3. [Cloud Computer, Browser & Local Access](#3-cloud-computer-browser--local-access)
4. [Autonomy & Approvals](#4-autonomy--approvals)
5. [Data, Memory & Residency](#5-data-memory--residency)
6. [Monitoring & Audit](#6-monitoring--audit)
7. [Lifecycle & Kill Switch](#7-lifecycle--kill-switch)
8. [Known Gaps and Member Guidance](#8-known-gaps-and-member-guidance)
9. [Compliance Quick Reference](#9-compliance-quick-reference)

---

## 1. Access & Enablement

### 1.1 Keep Use dots (Beta) off by default and grant it only through a pilot custom role

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-2, IA-2 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Keep Use dots off in the workspace default and grant it through an approved custom role. The historical heading retains its Beta wording for existing links; the current administration page labels the permission **Use dots**.

**Default-enablement change (doc conflict):** Personal dots reached GA on November 4, 2026 ([dots security](https://learn.chatgpt.com/docs/enterprise/dots-security), §Confirm eligibility and data requirements). The [dots admin guide](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) (§Enterprise preview and billing) states that starting November 18, 2026, members in eligible Enterprise, Edu and Healthcare workspaces have access by default unless the workspace opts out — contradicting `dots-security` (§Manage who can use and direct a dot), which still says access is off by default during the admin preview. Treat **Use dots** as potentially enabled and explicitly verify it is off in the workspace default for pilot-only rollouts ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), p. 21).

#### Rationale

**Why This Matters:**

- Effective grants are additive across defaults and assigned roles.
- Removing one group cannot revoke access granted by another role.

**Attack Prevented:** Unapproved autonomous-agent access and incomplete revocation.

#### ClickOps Implementation

1. Open **Admin Console > Permissions > Workspace default > Workspace capabilities** and turn **Use dots** off unless every member is approved.
2. Create a targeted custom role, grant Use dots, and assign the intended managed group. Review every direct and group role for the test member.
3. Review the independent grants: messaging (Slack), **Use dot's email** (see 2.4), **Allow local computer access**, **Use custom rules for dots**, and **Use Wallet** (see 4.5). Enabling dots may prompt you to turn on shared cloud computer capabilities; approve each separately.

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="1.1" %}

#### Validation & Testing

Compare an approved member with an unapproved member and inspect all effective grants. Record current entitlement and UI labels; this run did not access a tenant.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) (§Enterprise preview and billing, §1. Configure role-based access) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Confirm eligibility and data requirements, §Manage who can use and direct a dot) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (p. 21)

---

### 1.2 Require SSO or personal MFA on every account that owns a dot

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-2, IA-2 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Protect the owner identity and every connected account. Only the owner can direct a personal dot across ChatGPT, Slack and **Email your dot**: another person's Slack mention does not authorize work, and for emailed tasks the service enforces in code that the sender matches the owner's ChatGPT email address and passes email authentication checks before passing the message to the model (`dots-security` §Email your dot; [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), p. 07). Source-service and browser sessions carry their own privileges.

#### Rationale

**Why This Matters:**

- A compromised owner can authorize ongoing work.
- A separate website session can permit changes beyond a read-only app connection.

**Attack Prevented:** Account takeover and actions through overprivileged signed-in sessions.

#### ClickOps Implementation

1. Apply the common guide’s workspace SSO, MFA and SCIM controls for eligible managed accounts; personal-plan owners must configure their own account protection.
2. Require approved identity/MFA in connected services and review existing cloud-browser sessions. Do not relax a device/VPN condition to make the cloud browser sign in.
3. Record the owner and dot identity from **Admin Console > Dots** and the identities used in Slack, plugins and websites.

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Validation & Testing

In an authorized test, verify owner-only instructions and inspect the connected service’s actor and outcome. Identity in a log is evidence of attribution, not proof of a complete action history.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Manage who can use and direct a dot, §Email your dot) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/identity-and-access) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 04, 07)

---

## 2. Connected Apps & Channels

### 2.1 Restrict the app connections and actions dots inherit to read-only by default

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Limit workspace apps/actions and source-account permissions before enabling dots. A personal dot inherits its owner's existing ChatGPT connections; connected-account authorization, workspace policy, sensitivity-label rules (on supported apps) and per-action approval all constrain app calls. During **proactive background research**, the execution harness exposes only read-only plugin actions and blocks write actions in code (`dots-security` §Understand proactive research; [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), p. 13).

#### Rationale

**Why This Matters:**

- A connection may already be available without a new consent flow.
- Changing an app's allowed actions in **Plugin controls** applies to everyone in the workspace who has access to that app, including ChatGPT and Codex; per-role plugin action controls are documented as coming soon (PDF pp. 09, 22).
- Read-only app settings do not block a signed-in browser or native computer from writing.

**Attack Prevented:** Excessive data access and an unintended external send.

#### ClickOps Implementation

1. In **Admin Console > Plugin controls**, use roles to select which apps each group can access and enable only approved actions. Set **New tools** (or **New actions**, where supported) to deny future additions; this does not disable actions already enabled. Note that allowed actions apply workspace-wide to everyone with access to that app across dots, ChatGPT and Codex until per-role plugin action controls ship (PDF pp. 09, 22).
2. Check the member's actual source-account access and each action's approval setting. Where supported, configure **sensitivity labels** (for example, excluding files labeled "Highly Confidential" in Microsoft Purview for the SharePoint app, even when users can access them directly in SharePoint; PDF p. 07). Remember that a label alone does not block access — verify the enforcing policy (PDF p. 22).
3. Test the same sensitive operation — plus one allowed item and one restricted/labeled item — through plugins, the cloud browser, cloud computer and any delegated task. Revoke unnecessary source authorization.

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="2.1" %}

#### Validation & Testing

Use a disposable document and recipient. Confirm a permitted read, a denied/unapproved write, and (where configured) denial of a restricted sensitivity-labeled item, then verify the receiving service rather than relying only on a proposed tool call.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) (§2. Configure app access) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Understand proactive research, §Control connected apps and credentials) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/apps-and-connectors) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 07, 09, 13, 22)

---

### 2.2 Restrict Add dots to Slack and Microsoft Teams to a narrow role and keep Slack-side app approval on

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Treat a dot's messaging identity and its owner's Slack plugin connection as separate paths. The messaging permission does not install the ChatGPT Slack app or connect a member's dot. Current [dots security](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Review messaging and audience boundaries > Slack) and [dots admin](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) (§3. Configure communication channels) docs cover **Slack** participation (and separate **Use dot's email**, see control 2.4) and no longer list Microsoft Teams for dots; the historical heading is retained for existing anchors, so verify actual channel availability in your tenant.

#### Rationale

**Why This Matters:**

- Disabling a Slack identity leaves an authorized Slack plugin usable.
- Messages posted by the dot can expose information to everyone in the target conversation, and OpenAI recommends using dots only in internal Slack channels — excluding **Slack Connect** channels shared with customers or partners (`dots-security` §Slack).
- ChatGPT and enabled messaging channels reach the same dot; although their conversations are separate, saved notes and context can inform work across channels (`dots-security` §Slack).

**Attack Prevented:** Unapproved messaging integration, external-channel disclosure and incomplete channel offboarding.

#### ClickOps Implementation

1. Limit **Add dots to Slack and Microsoft Teams** (or the current Slack-participation permission) in **Admin Console > Permissions** to an approved custom role. Confirm current channel availability in the workspace.
2. Have the Slack owner/app manager enforce app approval and approve the ChatGPT app only for the intended workspace. Restrict dot use to internal channels where every participant is inside your organization; exclude **Slack Connect** channels. The member completes dot setup from its profile.
3. Review the dot's Slack connection status in **Admin Console > Dots** and inspect the separate member Slack plugin/account. On removal, revoke both paths and any browser session.

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="2.2" %}

#### Validation & Testing

Test owner instructions and a harmless message to an approved internal audience; inspect Slack actor/channel records. Other people's mentions do not grant control of the personal dot.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) (§3. Configure communication channels) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Review messaging and audience boundaries > Slack) · [Supporting reference](https://learn.chatgpt.com/docs/dots/channels) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (p. 23)

---

### 2.3 Review the authority of delegated Codex Cloud environments

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 6.8 |

#### Description

Treat delegation as a new execution boundary. A dot's permitted request must not silently acquire a shared environment's broad credentials, repositories or private-network identity.

#### Rationale

**Why This Matters:**

- Local sandbox restrictions do not automatically govern hosted execution.
- Environment-owned credentials and VPN/cloud identities can be shared even though personal connections remain tied to the person running the task.

**Attack Prevented:** Privilege expansion through an overprivileged delegated environment.

#### ClickOps Implementation

1. Separate **Use Codex in the cloud** from **Manage workspace environments** using the workspace permission controls. Give shared-environment editing to a smaller reviewed group.
2. In the environment configuration, keep **Privacy > Who can use > Only me** unless sharing is approved. Review prepared files, repository scope, environment-owned secrets, OIDC identities and VPN access before publishing a shared setup.
3. Turn off **Enable all public internet access** and add only required **Additional allowed domains** and package-manager destinations. Review VPN permissions independently: restricting public internet access does not disable VPN routes.
4. Save and publish/republish reviewed changes, replace running environments where required, and start a new test task. Limit source-service roles separately; an allowed domain is not an authorization policy.

**Automation:** Unverified — the fetched public environment guide documents configuration and permission controls, but this pass did not verify a current public administration write schema. No API Platform key/role endpoint is substituted for ChatGPT environment administration (checked 2026-11-12).

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="2.3" %}

#### Validation & Testing

Run permitted and denied operations in a disposable task. Verify effective public and VPN reach, repository access, and the identity used at the receiving service. Confirm an ordinary task user cannot modify shared environment configuration. Do not include real secrets in the evidence.

#### Compliance Mappings

| Framework | Mapping |
|-----------|---------|
| NIST 800-53 | AC-6 least privilege; CM-6 configuration settings |

**Sources:** [Cloud environments](https://learn.chatgpt.com/docs/environments/cloud-environments) · [Dots execution boundaries](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Controls by work environment) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (p. 04)

---

### 2.4 Govern Use dot's email and its external-reply boundary

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, SC-7 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Control **Use dot's email** independently of Gmail and Outlook plugins. In eligible workspaces, members can email tasks, forward threads/attachments or Cc their dot's own email address without connecting Gmail or Outlook and without granting inbox access. Workspaces using Enterprise Key Management (EKM) cannot enable **Use dot's email** during the preview (this restriction does not apply to connected Gmail or Outlook accounts).

#### Rationale

**Why This Matters:**

- Turning off Gmail or Outlook plugins does **not** disable a dot's own email address (`dots-security` §Email your dot).
- Although code enforces that only the owner (matching the owner's ChatGPT email address and passing email authentication checks) can start a task, the dot can reply to **To/Cc** recipients the owner included — **even if they are outside the workspace** (`dots-security` §Email your dot).
- Replies to anyone besides the owner pass Auto-review, which may send without another prompt if the message passes review and recipients match those the owner included.

**Attack Prevented:** Unapproved external email replies, bypassed email-plugin restrictions and unsupported EKM workflows.

#### ClickOps Implementation

1. In **Admin Console**, disable **Use dot's email** unless the workspace has approved this channel and is not using EKM (EKM workspaces cannot enable it during the preview).
2. Remind owners that forwarding a thread to the dot alone keeps replies limited to the owner (addresses inside forwarded text do not count as recipients), whereas adding someone to **To** or **Cc** lets the dot reply to them and exposes earlier thread context and attachments.
3. Confirm the dot's email behavior: it can email its owner first (for example, task updates) but cannot initiate a new email to anyone else from its own address, and replies from non-owners cannot direct the dot or expand the recipient list.
4. When disabling email for dots, turn off **Use dot's email** directly in addition to reviewing Gmail/Outlook plugin settings and cloud-browser webmail sessions.

**Automation:** Unverified — [dots security](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Email your dot) documents the Admin Console control for **Use dot's email**, but no public ChatGPT Admin write schema for this toggle was verified in this pass (checked 2026-12-20).

#### Validation & Testing

With a test mailbox, verify that (a) a non-owner or unauthenticated sender cannot trigger a task, (b) forwarding a thread to the dot alone replies only to the owner, (c) adding an approved test recipient in Cc triggers Auto-review, and (d) turning off Gmail/Outlook plugins leaves the dot's own address enabled until **Use dot's email** is disabled. Check Compliance API email tool calls (reads, sends, deletions) and corroborate actual delivery in the mail service; a send record alone does not confirm delivery.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Confirm eligibility and data requirements, §Review messaging and audience boundaries > Email your dot)

---

## 3. Cloud Computer, Browser & Local Access

### 3.1 Re-baseline Cloud browser use and Cloud computer use before enabling dots

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Review shared cloud-browser and desktop capabilities for dots, Work Cloud and team automations. Each dot's cloud computer runs in its own **sandboxed virtual machine (VM)** ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), pp. 03, 09). Cloud browser, network and computer-use controls can apply to dots even when Work permissions are disabled (`dots-security` §Dot's cloud computer). A restriction on local Codex does not establish the same restriction on a dot's cloud computer.

#### Rationale

**Why This Matters:**

- A browser session can carry broad source-service rights, and **Agent Security website allow/block and upload/download lists do not apply during manual takeover (`Take over`)** while a person controls the browser (`dots-security` §Dot's cloud computer; PDF p. 09).
- Website lists do not apply to network requests made by code or shell commands (`dots-security` §Dot's cloud computer).
- Shared capability changes affect more than one product.

**Attack Prevented:** Unintended cloud-browser, file-transfer or desktop access.

#### ClickOps Implementation

1. Open **Admin Console > Permissions > Workspace default > Workspace capabilities > Let agents use cloud computers**.
2. Keep **Use a browser** and **Allow computer use** off for populations that do not need them; inspect every custom-role grant.
3. If browsing is approved, configure **website allow and block lists** and **per-site file upload/download rules** in **Agent Security** (`dots-security` §Security overview, §Controls by work environment, §Dot's cloud computer; PDF pp. 03, 09, 23). These rules apply when the dot controls the cloud browser, not during manual **Take over** (an admin control to disable manual takeover and enterprise Chrome policies are documented as coming soon; PDF p. 09).
4. Inventory cloud-browser sign-ins and desktop app permissions separately. Sign out of unused source accounts: an active browser session is independent of password-manager storage, so turning off **Use password manager** does not terminate it.

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="3.1" %}

#### Validation & Testing

Verify both denied and allowed populations in each enabled environment. Test an allowed site, a blocked site, and upload/download restrictions while the dot drives the browser, and confirm manual takeover behavior separately.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Security overview, §Controls by work environment, §Review browser, network, and device access) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 03, 09, 23)

---

### 3.2 Turn off Cloud network access for dots

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Disable cloud command/shell internet access when it is unnecessary.

**Changed behavior (supersedes prior note):** Per [dots security](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Review browser, network, and device access > Dot's cloud computer), **turning off Allow network access also blocks the cloud browser from reaching public sites, even sites on the Agent Security allow list.** Web search and connected apps remain separate routes that must be reviewed independently.

#### Rationale

**Why This Matters:**

- Agents have several independent network paths (code/shell, cloud browser, web search, plugins, delegated Work/Codex environments).
- Website allow/block lists do not govern code or shell requests; OpenAI-managed proxy domain restrictions for cloud computers and cloud-computer VPN/EDR integration are documented as coming soon ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), pp. 03, 09).
- A local proxy allowlist cannot constrain every cloud action.

**Attack Prevented:** Exfiltration through unrestricted cloud command execution and unapproved outbound routes.

#### ClickOps Implementation

1. In **Let agents use cloud computers**, turn **Allow network access** off in the workspace default and remove excess custom-role grants. Expect this to block both code/shell internet access and cloud-browser access to public sites (even allowlisted ones).
2. Review **Use a browser**, plugins, web search and delegated Work/Codex environments independently.
3. Where networking is necessary, approve the runtime-specific destinations and verify them in the actual environment. Do not import local TOML as a universal cloud allowlist.

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="3.2" %}

#### Validation & Testing

Use harmless approved and denied destinations through each active route, and verify that turning off **Allow network access** blocks both code/shell requests and public cloud-browser navigation (even to allowlisted sites). Check destination logs as well as available Compliance/`AGENT_TRACES` records.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Review browser, network, and device access > Dot's cloud computer) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 03, 09)

---

### 3.3 Keep Use password manager off for dots populations

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Keep Use password manager off unless there is an approved need. Private sign-in protects password entry from the model, but the resulting browser session can act with the signed-in account’s privileges.

#### Rationale

**Why This Matters:**

- The cloud browser stores its own cookies.
- Code can read tokens or cookies exposed to that code; private entry is not universal credential isolation.

**Attack Prevented:** Use of saved privileged accounts and persistent browser access.

#### ClickOps Implementation

1. Review **Use password manager** under workspace capabilities and every assigned role.
2. For an approved sign-in, verify the actual site and use the private form or **Open computer > Take over** to complete SSO/MFA. A new sign-in with a saved password requires confirmation; preserve corporate device/network requirements. Plugin credentials and values used only in browser sessions do not appear in logs (`dots-security` §Website credentials).
3. Inventory saved sessions. Note that with **EKM** enabled in an eligible workspace, customer keys protect saved cloud computer snapshots and browser cookies at rest ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), p. 04). End access by revoking source-service sessions where supported and clearing the site's cloud-browser cookies in **Settings > Cloud browser > Browser data** (`dots-security` §Website credentials, §How sign-in works in the cloud browser).

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="3.3" %}

#### Validation & Testing

Confirm disabling password-manager use and revoking an established browser session are separate actions. Test with a low-privilege account; never place production credentials in a test fixture.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Control connected apps and credentials > Website credentials, §How sign-in works in the cloud browser) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (p. 04)

---

### 3.4 Keep Allow local computer access off for dots

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Leave Allow local computer access off until the device and local execution policy have been reviewed. Admin opt-in and a member’s connection are both required; taking a computer offline leaves its connection configured.

#### Rationale

**Why This Matters:**

- A dot can delegate work from another messaging device.
- Device files, app permissions and retained local records form a separate boundary.

**Attack Prevented:** Remote use of an unapproved employee computer.

#### ClickOps Implementation

1. Keep **Allow local computer access** off in **Admin Console > Permissions > Use dots** for unapproved populations (`dots-security` §Controls by work environment).
2. For approved users, the member enables the device from the dot's profile under **Computers > Your computer > Allow access** and confirms, keeping the computer online with ChatGPT open. A member sending a request from another device through a messaging channel can trigger a new thread with their connected computer attached if it is available (`dots-security` §Connected employee computer).
3. Apply the [Work/Codex local controls](/guides/chatgpt-work-codex/), including requirements, filesystem/sandbox/egress and OS permissions (**camera, microphone and screen** access granted to the ChatGPT app; `dots-security` §Connected employee computer). A read-only sandbox still permits reads; use explicit denied-read requirements for credential paths. Review browser and native-app deny policies independently. Higher-priority MDM requirements take precedence on supported managed Macs.
4. Merge the read-only local baseline below into the applicable execution requirements, not into an unrelated cloud-computer setting. Native Windows shell subprocess reads do not enforce this denied-read sandbox rule; validate each deployed OS.
5. Review each connected computer and delegated thread. Disconnect through the supported member/device setup when offboarding, and remove independent credentials/sessions.
6. Use the [managed client update procedure](/guides/chatgpt-work-codex/#43-keep-desktop-and-companion-clients-on-a-managed-update-schedule) and restrict who can change the client launch environment. A local denied-read policy is not a guarantee that the client itself pins authenticated traffic to a trusted backend. Track vendor remediation for client-origin issues separately; do not invent an endpoint-override policy key.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="3.4" %}

The emitter does not deploy policy or change the workspace local-access grant. Verify the effective local runtime; it does not constrain the dot’s cloud computer.

#### Validation & Testing

Verify denial without both opt-ins. Inspect the runtime selected in Activity View and test the local executor’s effective policy rather than inferring it from the dot’s cloud settings.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Controls by work environment, §Connected employee computer) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/cloud-local-access)

---

## 4. Autonomy & Approvals

### 4.1 Keep Use custom rules for dots off outside a narrow role

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Disable Use custom rules for dots outside an approved population. When disabled, members cannot add/edit rules and saved rules do not apply. This does not force every tool call to request a fresh approval.

#### Rationale

**Why This Matters:**

- Rules can authorize recurring actions within the owner’s scope.
- Required safety checks and source-system permissions remain independent.

**Attack Prevented:** Unreviewed persistent instructions and mistaken approval guarantees.

#### ClickOps Implementation

1. In **Admin Console > Permissions**, turn **Use custom rules for dots** off in the workspace default and review all role grants.
2. In participating workspaces where **Custom admin instructions (in beta)** are available, use **Admin Console > dots > Settings > Add Instructions** to set workspace-wide or custom-role-targeted guidance ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), pp. 08, 11, 24). Admin instructions are designed to take precedence over conflicting owner custom instructions (and apply in Auto-review once launched), **but they are behavioral guidance — not an access control or enforced approval rule.**
3. If member custom rules are enabled for a role, review intended send/recipient/schedule boundaries with those members.
4. Test the effect on saved rules, and separately configure plugin action approvals and mandatory enterprise requirements.

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="4.1" %}

#### Validation & Testing

Verify a saved custom rule stops applying after effective permission removal. Check a consequential action's actual review behavior; "rules off" does not mean "every action always asks", and custom admin instructions do not replace connector permissions or enforced approval rules.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Set rules for approvals and unattended work) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 08, 11, 24)

---

### 4.2 Enforce orchestrator approval and web-search limits in the Agent Security Global baseline

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Use supported Agent Security Global requirements for the orchestrator when managed policy is enabled. Auto-review operates on a two-agent principle outside the dot's sandbox: the execution harness routes tool calls classified as writes (including from internal sub-agents) to a separate reviewer agent that evaluates the proposed action against owner directions, Custom Rules and safety requirements ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), pp. 02, 10–12, 19; `dots-security` §Set rules for approvals and unattended work). Neither Auto-review nor owner approval can override an enforced connector or safety block, and even when Auto-review clears a write, the harness still enforces org permissions.

**Documentation scope note:** [Agent Security](https://learn.chatgpt.com/docs/enterprise/agent-security) describes Global policy applying to the shared cloud orchestrator when managed policy is enabled, while [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 03, 24) marks Global Agent Security approval and web-search policies for dots in the cloud as coming soon ("local computer, Cloud soon"). Custom Auto-review policies for dots in the cloud and **inference hooks** (connecting an external security provider before prompts reach the model) are also documented as coming soon (PDF p. 11). Coverage across browser, desktop and delegated actions remains under review.

#### Rationale

**Why This Matters:**

- Requirements and user defaults have different enforcement semantics.
- An `on-request` approval policy alone does not guarantee a human reviewer — set `allowed_approvals_reviewers` explicitly (`["auto_review"]` or `["user"]`, per [managed configuration](https://learn.chatgpt.com/docs/enterprise/managed-configuration) §Configure Auto-review policy).
- A local executor's policy cannot prove a cloud orchestrator restriction.

**Attack Prevented:** Overbroad autonomous approvals and misapplied runtime policy.

#### ClickOps Implementation

1. Open **Admin Console > Agent Security** (formerly Managed configuration), select the appropriate Global policy and targets, and use **Requirements** or **Edit as TOML** (`requirements.toml`). Confirm managed configuration is enabled for the population.
2. Merge the pack's supported approval, reviewer and web-search limits with existing requirements. For dots pilots, OpenAI recommends keeping `on-request` and `auto_review` in the allowed sets (PDF p. 24); replace `"auto_review"` with `"user"` in `allowed_approvals_reviewers` if your policy requires manual human review (`managed-configuration` §Configure Auto-review policy). Browser actions have separate Auto-review controls. Review approval-policy behavior and supported versions.
3. Inspect local and Codex Cloud policies independently. Command prefix requirements can use **prompt** or **forbidden** in supported current clients; neither is a blanket policy for browser clicks or app/MCP actions. Do not copy an older claim that only forbidden is enforced. Preserve source-account permissions and review the main dot's separate model-control boundary.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="4.2" %}

#### Validation & Testing

Compare effective policy and an approved/denied workflow in the actual runtime. Emitting valid TOML is an offline check; it does not verify that Global settings bind a cloud-only dot.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/agent-security) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/managed-configuration) (§Configure Auto-review policy) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Set rules for approvals and unattended work) · [Auto-review](https://learn.chatgpt.com/docs/sandboxing/auto-review) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 02–03, 10–12, 19, 24)

---

### 4.3 Treat managed MCP hooks for dots as fail-open telemetry, not enforcement

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Use supported managed MCP hooks as conditional review and telemetry, with an explicit outage plan. PreToolUse errors/timeouts fail open. Command, local and plugin handlers do not run in the cloud orchestrator.

#### Rationale

**Why This Matters:**

- A configured hook can be skipped or unavailable.
- Hook visibility is not a complete record of all dot activity.

**Attack Prevented:** Overreliance on a fail-open decision service.

#### ClickOps Implementation

1. Configure only approved **mcp_tool** handlers in the Global requirements editor. Register the actual approved MCP server/tool and review its authentication/data processing.
2. Keep the vendor-documented input placeholders intact. Select a short justified timeout and test a real denial separately from a service failure.
3. Document fail-open behavior, supported event types and cloud limitations. Use source-service authorization for restrictions that must survive hook outages.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="4.3" %}

#### Validation & Testing

Test an allow, a deliberate deny and an unreachable service in a controlled tenant. Do not label a TOML parser or static handler inventory as enforcement verification.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/agent-security) · [Supporting reference](https://learn.chatgpt.com/docs/hooks) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security)

---

### 4.4 Set member custom rules to hand off purchases and ask before external sends

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, CM-6 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Where custom rules are approved, make owner authorization explicit: name the action, content, recipients, trigger and schedule. Permission to prepare a draft does not authorize sending it.

#### Rationale

**Why This Matters:**

- An authorized recurring task can send without a new prompt each time.
- A broader audience or changed task falls outside the original authorization.

**Attack Prevented:** Scope creep in unattended sends and purchases.

#### ClickOps Implementation

1. Review member instructions for purchases, external sends and sharing. Set clear confirmation boundaries in allowed custom rules.
2. Review every active task/trigger and intended audience in the dot's Activity View.
3. Use source-account permissions and app approval settings alongside owner instructions. Auto-review can block or request clarification; owner approval cannot override required safety checks.
4. For external email, account for all three owner-account routes in addition to **Use dot's email** (see control 2.4). Per [dots security](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Example: Sending the same external email through three routes), whether the product prompts at the **Send** button in cloud-browser webmail or an approved desktop mail app is **unverified**:

| Route | Technically blocked | Fresh approval | Standing authorization |
|-------|---------------------|----------------|------------------------|
| Email plugin | Send action disabled, or connected account lacks send permission. | New recipient requires a new decision; ask-before-write policy also prompts for original send. | Authorized send can proceed if action enabled, account can send, and checks pass. |
| Cloud browser in webmail | Cloud browser disabled, or mail service rejects delivery. | Confirming a saved login approves sign-in only; a prompt at the Send button is unverified. | Active session can be reused; verify whether webmail can send unattended. |
| Approved desktop mail app | Managed Computer Use policy denies the app, or mail service rejects delivery. | New recipient needs approval even if open; whether Computer Use prompts at Send is unverified. | Always allow lets the dot reopen the app; verify unattended delivery in the delegated task. |

If your organization prohibits external delivery, enforce it at the mail service for every sending account or disable every sending route (`dots-security` §Example: Sending the same external email through three routes).

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Validation & Testing

Try a harmless draft, a prohibited recipient, a new permitted recipient and an authorized recurring send with disposable recipients across each enabled route. Record which control acted, whether a person approved the send, and the receiving service's final state; model behavior is not a deterministic access-control rule. For executable work, compare the actual command, arguments, target, working directory and reviewed file content with what will run; review again after a material change. Do not equate a friendly summary or successful output with immutable approval binding. This is an operator verification procedure, not a documented native hash-binding guarantee.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Set rules for approvals and unattended work, §Example: Sending the same external email through three routes) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 08, 17–19)

---

### 4.5 Gate Wallet enrollment and separate payment approval from order completion

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-6, IA-2 |
| CIS Controls v8 | 6.1, 6.3 |

#### Description

Restrict payment delegation to approved use cases. Wallet launched November 13, 2026 for eligible US Pro personal dots, adults with eligible US-issued cards ([launch scope](https://openai.com/index/introducing-chatgpt-wallet/)). For **Enterprise** workspaces, **Use Wallet is off by default**: once available, admins control eligibility at **Admin Console > Permissions > Workspace capabilities > Use Wallet** ([dots admin guide](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide), §1. Configure role-based access, §Available admin controls). Even when an admin enables Wallet and a member gives their dot an ongoing instruction, the member must review and approve **each Wallet payment using biometrics** ([dots security](https://learn.chatgpt.com/docs/enterprise/dots-security), §Set rules for approvals and unattended work). The launch describes broader parameter-based preapproval as future functionality, not a configurable spending-limit control.

#### Rationale

**Why This Matters:**

- Payment delegation crosses the boundary from assistant output into external financial commitments.
- A generated payment credential is still sensitive; tokenization is not permission to log or share it. The secure-form provider collects card details; OpenAI receives a token and limited card metadata, not the original full number/security code. [Privacy notice](https://openai.com/policies/chatgpt-wallet-privacy-notice/).

**Attack Prevented:** Unauthorized payment delegation, credential exposure and duplicate checkout attempts.

#### ClickOps Implementation

1. **Enterprise workspaces:** Keep **Admin Console > Permissions > Workspace capabilities > Use Wallet** off unless payment delegation is approved for an eligible population (`dots-admin-guide` §1. Configure role-based access step 6).
2. Require organizational permission before enrolling a business card. Use only the secure card form, never conversation text for card numbers, security codes or bank verification codes. [Wallet terms](https://openai.com/policies/chatgpt-wallet-terms/).
3. On an eligible account, use **Settings > Wallet > Add Card** only when enrollment is authorized. Wallet is unavailable in Chat, Work and standalone Codex threads; rollout may not yet reach an eligible user.
4. Review merchant, items, total, selected card and recurring terms; approve **each** payment through the supported biometric flow. Enrollment and ongoing instructions do not bypass per-payment biometric approval.
5. Check the merchant's confirmation before retrying an unclear checkout. **Ready to check out is approval, not an order receipt.** A pending charge or interrupted conversation does not settle order status.
6. For deauthorization, ask the dot to remove the identified card, confirm the correct last four digits, then re-list cards. This blocks new Wallet payments, not existing merchant recurring charges; cancel those with the merchant. [Owner workflow](https://help.openai.com/en/articles/20001654-making-purchases-with-chatgpt-wallet).

**Documentation boundary:** The terms permit advance authorization and other verification methods, while the launch/help workflow and `dots-security` require individual biometric approval per Wallet payment. Follow the currently documented owner workflow; do not interpret broader legal wording as an available bypass. Material changes require updated approval under the [terms](https://openai.com/policies/chatgpt-wallet-terms/).

**Automation:** Unverified — `dots-admin-guide` documents the Enterprise **Use Wallet** permission toggle, but no public ChatGPT Admin write schema or Wallet audit interface was verified in this pass (checked 2026-12-20). Existing workspace exporters and requirements snippets do not configure Wallet. Do not fabricate a Code Pack from a checklist; see the [surface census](https://github.com/grcengineering/how-to-harden/blob/main/docs/research/chatgpt-wallet-source-coverage.md).

#### Validation & Testing

Use a tabletop review first: reject a mismatched merchant/amount, handle an ambiguous result without resubmission, and distinguish card removal from merchant cancellation. Do not enroll cards, incur charges or cancel plans just to validate this guide. Record only redacted evidence of approval, merchant outcome and cancellation as separate states. Live testing requires an eligible account and explicit transaction authorization; neither occurred in this review.

**Sources:** [Dots admin guide](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) (§1. Configure role-based access, §Available admin controls) · [Dots security](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Set rules for approvals and unattended work) · [Wallet owner workflow](https://help.openai.com/en/articles/20001654-making-purchases-with-chatgpt-wallet)

---

## 5. Data, Memory & Residency

### 5.1 Keep dots out of workspaces and populations that require residency, EKM, or zero retention

**Profile Level:** L3 (Run)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | SI-12, SC-12 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

The historical heading is retained for existing links; its former blanket residency/EKM exclusion is superseded. Current documentation supports specified storage regions (including **UAE**), **US/Europe** inference residency (not UAE), and eligible EKM/HIPAA workspaces. Strict zero data retention remains unsupported and FedRAMP workspaces remain unavailable (`dots-security` §Confirm eligibility and data requirements). OpenAI encrypts data at rest using **AES-256** and in transit using **TLS 1.2 or later** (`dots-security` §Review memory, retention, and deletion).

#### Rationale

**Why This Matters:**

- Storage, inference and third-party processing have different boundaries (for example, UAE supports storage residency but not inference residency).
- An eligible feature is not proof that a particular agreement/workflow covers every copy; EKM workspaces cannot enable **Use dot's email** during the preview.

**Attack Prevented:** Use outside contractual residency, key-management or retention requirements.

#### ClickOps Implementation

1. Confirm workspace eligibility and contract: **data storage residency** supports Australia, Canada, Europe (EEA/Switzerland), India, Japan, Singapore, South Korea, the **United Arab Emirates (UAE)**, UK and US. Dots created during beta in workspaces with data residency migrate to the designated region within 30 days of GA (November 4, 2026). **Dots inference residency** supports US and Europe, **not UAE** (`dots-security` §Confirm eligibility and data requirements).
2. For EKM/HIPAA, confirm actual supported content, key configuration and BAA. With EKM enabled in an eligible workspace, customer keys protect dot memory/notes, saved cloud computer snapshots and browser cookies at rest ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), pp. 04, 14). EKM workspaces **cannot enable Use dot's email** during the preview. Review cloud computers, plugins and delegated work separately.
3. The optional native residency pack sets `enforce_residency = "us"`. Per [Agent Security](https://learn.chatgpt.com/docs/enterprise/agent-security) (§How Agent Security applies to Work Cloud) and [managed configuration](https://learn.chatgpt.com/docs/enterprise/managed-configuration), enabling `enforce_residency` in any cloud policy **disables Allow local computer access for both Work and dots**; it does not configure workspace storage residency or, by itself, disable Work Cloud or dots.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="5.1" %}

#### Validation & Testing

Record actual workspace region/key/BAA eligibility and any workflow exclusions. Verify snapshot expiry configuration rather than assuming EKM implies immediate deletion.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Confirm eligibility and data requirements, §Data residency and EKM, §Review memory, retention, and deletion) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/agent-security) (§How Agent Security applies to Work Cloud) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/managed-configuration) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 04, 14)

---

### 5.2 Limit what flows into a dot's persistent memory

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | SI-12, SC-12 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Minimize source access before the dot reads it. A dot stores its own memory (including private notes from background research) separately from its cloud computer on the same underlying storage infrastructure as ChatGPT conversations, in the workspace's residency region and EKM-protected when enabled ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), p. 14). Turning off ChatGPT Memory stops sharing but does not erase context already received by the dot. Dot conversations can also contribute to separately stored ChatGPT Memory. Enterprise data is not used for model training by default, though human review may occur in limited safety-related circumstances even when model improvement is off (`dots-security` §Review memory, retention, and deletion).

#### Rationale

**Why This Matters:**

- Revoking a connection stops future requests but leaves earlier retained information, including background research thread history and Space-file cached copies inside dot chat (`dots-security` §Data retention by category).
- **Doc conflict on ChatGPT Memory deletion:** [dots security](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Review memory, retention, and deletion & table) states deleting a dot leaves separately saved ChatGPT memories in place, whereas [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (p. 14) states ChatGPT Memory automatically removes information learned solely from that dot's conversations during its next refresh with no additional action required. Apply the stricter manual verification procedure below.

**Attack Prevented:** Retention of sensitive data after access removal.

#### ClickOps Implementation

1. Limit proactive research and connected accounts to approved sources. Review ChatGPT Memory settings, saved memories and chat history independently.
2. To remove dot context (including private research notes and background research threads), use the supported dot deletion/reset path; individual source-derived notes cannot be removed while keeping the dot.
3. Manually inspect and delete separately stored ChatGPT memories (do not rely solely on automatic refresh until the doc conflict is resolved), chats, Space files/pages, local/external files and exports through their own owners. OpenAI may retain a log of a deleted saved ChatGPT memory for up to 30 days for safety and debugging (`dots-security` §Data retention by category). Preserve legal evidence/holds before deletion.

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Validation & Testing

Track a harmless marker through dot context, background research threads, ChatGPT Memory, Space-file caches and separately saved files. Dot context, private research notes, background research threads and dot-owned backups are deleted within 30 days of dot deletion; deleting a Space file (even from Trash) does not clear its dot-chat cache or Outputs listing (`dots-security` §Data retention by category). Source/app copies follow their own policies.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Review memory, retention, and deletion, §Data retention by category) · [Supporting reference](https://learn.chatgpt.com/docs/dots/tasks-and-memory) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (p. 14)

---

## 6. Monitoring & Audit

### 6.1 Ingest the Compliance Logs Platform records that cover dots, and prove coverage with a test task

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AU-2, AU-6, AU-12 |
| CIS Controls v8 | 8.2, 8.5 |

#### Description

Export the supported ChatGPT Compliance logs continuously and prove coverage with an identifiable task. Current dots-attributed `CODEX_LOG` records use `client_id = DOTS` with dot ID/name/type in the `agent` object where available. In Enterprise workspaces, **`AGENT_TRACES`** (`event_type=AGENT_TRACES`) builds on the Compliance API by linking steps observed on the agent's cloud computer in Dots, ChatGPT Work and Codex cloud — including intermediate model activity (filtered/reconstructed, private chain of thought excluded), linked tool executions, delegated work steps, and cloud-computer browser navigation, file uploads/downloads and selected outbound `network.request` proxy exchanges (URL paths, headers and bodies excluded) ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), pp. 15–16, 20; [Compliance API](https://learn.chatgpt.com/docs/enterprise/compliance-api), §Verify your first agent trace).

#### Rationale

**Why This Matters:**

- Compliance records expire 30 days from creation.
- `AGENT_TRACES` does not capture commands on a member's local computer, is not retroactive, and **Auto-review approval decisions remain on the roadmap / planned** (PDF pp. 16, 20; `compliance-api`).
- Tool-call suggestions and available results do not prove every external outcome.

**Attack Prevented:** Unattributed activity and loss of incident evidence.

#### ClickOps Implementation

1. In **Admin Console > Credentials > Admin keys**, grant **CODEX_LOG** access for dots activity records and **Agent traces > Read** (or **Compliance logging platform > Read** / legacy Compliance export read) for `AGENT_TRACES`. Only workspace owners can grant broad compliance/Conversation messages access where supported.
2. Run the read-only exporter with a private output directory and explicit start time. Default is `CODEX_LOG`; set `HTH_EVENT_TYPES="CODEX_LOG,AGENT_TRACES"` when your key holds Agent traces read permission.
3. Collect supported local OpenTelemetry separately where local execution is enabled, using the [Work/Codex telemetry control](/guides/chatgpt-work-codex/#33-collect-minimal-telemetry-and-verify-compliance-coverage). Keep prompt/response collection minimized. Neither a local collector nor `AGENT_TRACES` covers both planes (local collectors exclude cloud orchestration; `AGENT_TRACES` excludes local computer commands).
4. In `CODEX_LOG`, filter `client_id = DOTS` and trace the documented investigation chain (PDF pp. 15, 20): `PROMPT_SENT` (`event_details.prompt_text`), `APP_MCP_CALL` (`event_details.arguments`, matched by `call_id` to `APP_MCP_RESULT`), `TOOL_CALL_SUGGESTED` for cloud browser/computer attempts, and email tool calls (reads, sends, deletions; `dots-security` §Email your dot).
5. In `AGENT_TRACES` (check 10–15 minutes after a turn ends; files can be delayed, partial, redacted or empty), verify `principal.id`, actor (`agent_runtime.delegator` when actor is `AGENT`), and `payload.resourceSpans[].scopeSpans[].spans[]` using `traceId`, `spanId`, `parentSpanId` and `gen_ai.conversation.id` (`compliance-api` §Verify your first agent trace). Correlate with source-service outcomes.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="6.1" %}

#### Validation & Testing

Exercise a harmless identified dot/task, confirm `CODEX_LOG` and `AGENT_TRACES` metadata and record freshness (remembering the 10–15 minute trace delay and 30-day retention window), and document missing tool results, browser outputs or Auto-review decision detail. Offline pagination fixtures test the downloader, not tenant coverage.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Collect audit evidence and protect exports, §Email your dot) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/compliance-api) (§Verify your first agent trace) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (pp. 15–16, 20)

---

### 6.2 Alert on governance changes that widen what dots can reach

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AU-2, AU-6, AU-12 |
| CIS Controls v8 | 8.2, 8.5 |

#### Description

Monitor effective workspace roles, shared cloud capabilities, plugin actions, managed policy and individual-dot admin changes. ChatGPT administration and API Platform organization audit logs are separate control planes.

#### Rationale

**Why This Matters:**

- Several settings can widen a dot’s reach without changing Use dots.
- A similarly named API organization role event does not verify a ChatGPT workspace setting.

**Attack Prevented:** Undetected privilege expansion and misleading governance evidence.

#### ClickOps Implementation

1. Review **Admin Console > Dots** and **Admin audit logs** for pause, resume, delete, manage and saved-tier changes ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), p. 15; [dots admin guide](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide), §Review admin activity and compliance records).
2. Take approved configuration snapshots and inspect workspace default, direct/group roles, app actions and policy targets. Confirm the actual current record fields before creating detections.
3. Use **Analytics** and the daily workspace usage API for adoption; DOTS `client_id` and `enterprise.analytics.usage.read` identify the reporting surface. Usage is not a security-event feed.

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Code Implementation

{% include pack-code.html vendor="chatgpt-dots" section="6.2" %}

#### Validation & Testing

For an authorized harmless admin change, correlate the console state with the actual ChatGPT record and actor. The current public Admin API schema could not be loaded in this run; no new event-name/field Sigma claims are published.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/analytics-api) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/compliance-api)

---

## 7. Lifecycle & Kill Switch

### 7.1 Rehearse the dots kill sequence: stop the dot's work and revoke every grant

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-2, IR-4 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Pause the individual dot from Admin Console and remove every effective access grant during containment. Admin pause prevents member resume. Already-running delegated Work/Codex tasks and independent schedules require separate cancellation.

#### Rationale

**Why This Matters:**

- Stopping the orchestrator is not a universal stop for delegated execution.
- Restoring a grant can restore the prior active state and restart billing.

**Attack Prevented:** Continued autonomous activity during incident response or offboarding.

#### ClickOps Implementation

1. Open **Admin Console > Dots**, identify the owner/dot identity and pause it (owners can also stop the dot's computer, take over, pause, or ask the dot to stop in ChatGPT; [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), p. 16). Preserve relevant links and available records.
2. Cancel Work/Codex tasks and independent schedules separately. Revoke plugin authorization, browser sessions (**Settings > Cloud browser > Browser data** or source-service revocation), local connections, Slack bot identity and source credentials where needed.
3. Remove every **Use dots** grant through defaults/direct/group roles, including the IdP for SCIM-managed assignments. Confirm disabled inventory status. If the employee has left, remove workspace membership (which ends workspace access), but verify dot containment separately — running work can complete after dot revocation and the effect of member removal on active/delegated tasks requires confirmation (`dots-security` §Stop work, revoke access, and manage departures).
4. **Escalation boundary:** If activity continues or containment cannot be verified, open an OpenAI Support case through the chat bubble at `help.openai.com` from your own account with the workspace ID, employee email, dot/task IDs, actions taken, timestamps with time zone and last observed activity. **Support can guide admins/users through stopping a dot, but cannot directly take actions affecting dots in a customer workspace** (`dots-security` §Stop work, revoke access, and manage departures).

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Validation & Testing

Rehearse in a controlled tenant. Current documentation says running work may complete on permission revocation. Compliance state has a reported 30-minute p95; scheduled state is checked 30 minutes after the next run, not an immediate-stop guarantee.

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Stop work, revoke access, and manage departures) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (p. 16)

---

### 7.2 Reset (delete) the dot at offboarding or after sensitive exposure

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| NIST 800-53 | AC-2, IR-4 |
| CIS Controls v8 | 4.1, 6.1 |

#### Description

Delete the dot when its retained context must be removed. Admin deletion is now documented and is distinct from reversible pause or access removal. Other product records and source-service effects survive independently.

#### Rationale

**Why This Matters:**

- Access removal preserves the dot’s data.
- Deleting the dot cannot undo a message, file change or separately retained copy.

**Attack Prevented:** Orphaned persistent context and incomplete offboarding.

#### ClickOps Implementation

1. Preserve required evidence and holds, pause the dot and handle ongoing delegated work first. Deletion is unrecoverable.
2. Use **Admin Console > Dots > dot details > Delete**, or the member's supported Reset flow. Verify removal from inventory after completion.
3. Delete separate ChatGPT conversations, Codex/Work threads, Space files and pages (pages purge on permanent deletion or after 30 days in Trash; pages trashed before the October 1 rollout require manual deletion), local/external files, user-level plugins and ChatGPT memories through their own controls. Revoke remaining source sessions.

**Automation:** The current console/source-service controls are documented. The current ChatGPT Admin/policy API schema was not verified in this run; no API Platform operation or historical event schema is substituted for it.

#### Validation & Testing

Verify dot context, private research notes, background research threads, cached outputs, cloud computer/browser state, snapshots and dot-owned backups follow the documented 30-day deletion window (`dots-security` §Data retention by category). For cloud computer snapshots: in eligible workspaces with data residency or EKM, snapshots are short-lived with automatic expiry; in other workspaces snapshots may remain for the lifetime of the dot with no customer-requested early purge, and are deleted within 30 days of dot deletion. Because `dots-security` says deleting a dot leaves separately saved ChatGPT memories in place while `how-dots-work-securely.pdf` (p. 14) says ChatGPT Memory removes dot-only information on its next refresh, manually verify ChatGPT Memory cleanup (and note deleted saved-memory logs may persist up to 30 days for safety/debugging).

**Sources:** [Primary reference](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) · [Supporting reference](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Data retention by category, §Stop work, revoke access, and manage departures) · [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (p. 14)

---

## 8. Known Gaps and Member Guidance

### 8.1 Documentation conflicts to resolve in a live tenant

Three internal conflicts remain across OpenAI's December 2026 documentation and should be confirmed in your tenant:

1. **Default enablement:** [dots admin guide](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) (§Enterprise preview and billing) states dots are available by default starting November 18, 2026 unless the workspace opted out, while [dots security](https://learn.chatgpt.com/docs/enterprise/dots-security) (§Manage who can use and direct a dot) still describes access as off by default during the admin preview. Verify **Use dots** directly (control 1.1).
2. **ChatGPT Memory on dot deletion:** `dots-security` (§Review memory, retention, and deletion & table) states deleting a dot leaves separately saved ChatGPT memories in place, whereas [How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf) (p. 14) states ChatGPT Memory automatically removes information learned solely from that dot's conversations during its next refresh. Verify manually (controls 5.2, 7.2).
3. **Global Agent Security scope for cloud dots:** `dots-security` and [Agent Security](https://learn.chatgpt.com/docs/enterprise/agent-security) describe Global policy applying to the shared cloud orchestrator when managed policy is enabled, while `how-dots-work-securely.pdf` (pp. 03, 24) marks Global Agent Security approval and web-search policies for dots in the cloud as coming soon ("local computer, Cloud soon"). Test in your tenant (control 4.2).

### 8.2 No admin kill switch, inventory or delete for an individual dot

**Superseded:** current Admin Console > Dots provides inventory, owner/status/identity, messaging status, pause/resume and delete. Admin pause prevents member resume. See 7.1–7.2; retain this historical heading only for existing links.

### 8.3 No write interface for any dots permission

**Current API contract unverified:** current Global policy API support is documented, so the former blanket absence claim is withdrawn. The public reference delivered a shell without a usable operation schema during this run. Console controls remain covered; no invented endpoint is provided.

### 8.4 Agent Security Global policy may not bind a cloud-only dot

Cloud-browser website allow/block and per-site file upload/download rules are now documented as available in Agent Security (they do not apply during manual **Take over** or to code/shell requests; `dots-security` §Dot's cloud computer). Turning off **Allow network access** also blocks the cloud browser from reaching public sites. Several roadmap items remain documented as coming soon ([How dots work securely PDF](https://cdn.openai.com/pdf/how-dots-work-securely.pdf), pp. 03, 09, 11): disabling manual takeover, enterprise Chrome policies, OpenAI-managed proxy domain restrictions for cloud computers, cloud-computer VPN and EDR integration, per-role plugin action controls, custom admin instructions (beta), cloud custom Auto-review policies, and inference hooks.

### 8.5 Audit attribution and plan coverage

Current records identify dots with `client_id = DOTS` and agent metadata where available. **`AGENT_TRACES`** (`event_type=AGENT_TRACES`) now adds linked steps, intermediate model activity (no private chain of thought), delegated steps and cloud-computer browser/upload/download/selected `network.request` traces (no URL paths/headers/bodies). Local computer commands remain outside `AGENT_TRACES`, and **Auto-review approval decisions remain on the roadmap / planned** (PDF pp. 16, 20; `compliance-api`). Pro/Business access does not establish Enterprise Compliance entitlement.

### 8.6 Business Premium and Pro: what the owner must do

Use the permissions available in the actual plan: account MFA, least-privilege source connections, app approvals, explicit recurring-task instructions, browser sign-out and owner pause/reset. Do not claim Enterprise role, EKM or Compliance features exist on a personal plan.

### 8.7 Member-level surfaces with no admin control

Members direct their own personal dots, configure allowed connections, and inspect Activity View. Workspace admins can now pause/delete the dot, but must handle independently stored data and delegated work separately.

### 8.8 Egress, retention, memory and offboarding unknowns

Source revocation stops new requests, not retained information. Dot context, private research notes, background research threads, cached outputs, cloud computer/browser state, snapshots and dot-owned backups have a 30-day deletion window after dot deletion. Eligible residency/EKM workspaces automatically expire snapshots (short-lived); otherwise snapshots persist for the dot's lifetime with no customer-requested early purge. Space pages (30 days in Trash; pre-October 1 trashed pages need manual deletion), files, cached copies, ChatGPT memories (see 8.1 doc conflict) and delegated threads follow separate policies; deletion of a Space file does not clear its dot-chat cache or Outputs listing. No separate cache-removal procedure is confirmed.

### 8.9 Spend, specialist dots and Agent 365

Admin pause stops billing; resuming/restoring access can return the prior active state and billing. This guide covers documented personal-dot controls. Specialist/Agent 365 announcements do not establish an additional current admin contract; verify scope before deployment.

### 8.10 Benchmarks, incidents and dropped sources

Framework mappings below are control-family references, not a product-specific benchmark or evidence of an applied configuration. Source-admission and third-party research findings are recorded in the family inventory; unverified retrievals are not absence findings.

### 8.11 What live validation must settle

Tenant verification must confirm effective grants, current API schema/permissions, runtime policy, plugin/browser approval paths, lifecycle propagation, metadata and external outcomes. No tenant was accessed in this refresh; offline exporter/config tests cannot establish those results.

## 9. Compliance Quick Reference

| Framework | Relevant families |
|-----------|-------------------|
| NIST 800-53 Rev 5 | AC-2/AC-6 identity and privilege; AU-2/AU-6/AU-12 records; CM-6 requirements; IR-4 containment; SI-12 retention |
| CIS Controls v8 | 4 secure configuration; 6 access control; 8 audit logs |
| SOC 2 | CC6 access; CC7 monitoring/response; C1 confidentiality |

## Appendix A: Edition and Plan Availability

Confirm current availability in the [admin guide](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide) and setup notices. Eligible Enterprise workspace controls do not imply personal/Business entitlement. Main-dot model policy, cloud-computer capabilities, local-access opt-in, **Use dot's email** (unavailable with EKM during preview), BAA, EKM and residency (storage includes UAE; inference supports US/Europe only) require separate review.

Wallet is separately scoped in control 4.5: personal US Pro rollout and Enterprise **Use Wallet** (off by default, per-payment biometric approval required) are distinct.

## Appendix B: References

- [How dots work securely (PDF, Dec 2026)](https://cdn.openai.com/pdf/how-dots-work-securely.pdf)
- [Dots administration](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide)
- [Dots security and retention](https://learn.chatgpt.com/docs/enterprise/dots-security)
- [Agent Security](https://learn.chatgpt.com/docs/enterprise/agent-security)
- [Managed configuration](https://learn.chatgpt.com/docs/enterprise/managed-configuration)
- [Auto-review](https://learn.chatgpt.com/docs/sandboxing/auto-review)
- [Compliance API](https://learn.chatgpt.com/docs/enterprise/compliance-api)

## Changelog

| Date | Version | Maturity | Changes | Author |
|------|---------|----------|---------|--------|
| 2026-12-24 | 0.5.0 | ai-drafted | Reconciled against Dec 2026 dots security docs and "How dots work securely" PDF: added 2.4 (Use dot's email), updated GA default enablement, Purview labels, cloud-browser site/upload/download rules, Allow network access browser impact, Enterprise Use Wallet, UAE storage residency, AGENT_TRACES export, Support containment limits, and documented internal OpenAI doc conflicts; redrew Threat & Control Model as an environment diagram. | AI-assisted |
| 2026-12-06 | 0.4.1 | ai-drafted | Link offline monitoring Code Packs for sections 1.1, 2.1, 2.2, 2.3, 3.1, 3.2, 3.3, 4.1, 6.2. | Codex |
| 2026-11-14 | 0.4.0 | ai-drafted | Added personal Wallet enrollment, approval/outcome separation and recurring-charge lifecycle; documented source conflict and unverified automation. No live validation or placeholder packs. | Codex |
| 2026-11-12 | 0.3.0 | ai-drafted | Reconciled Pluto guidance: added delegated-environment least privilege, local denied-read pack, future-action denial, retained browser-session cleanup and split telemetry/reviewer validation. No live tenant validation. | Codex |
| 2026-11-05 | 0.2.0 | ai-drafted | Corrected individual admin lifecycle, DOTS attribution, eligibility and retention; separated runtime/integration containment; replaced unverified historical API/Sigma assumptions with current exporter and native TOML. Original control headings retained; no live validation. | Codex |
| 2026-10-09 | 0.1.1 | ai-drafted | Moved under the new OpenAI multi-product platform as a product guide (`platform: "OpenAI"`, `product: "ChatGPT Dots"`); the Overview now points to the ChatGPT Enterprise guide as the OpenAI Common Controls hub. No control changed. | Claude Code (Opus 5.5) |
| 2026-10-09 | 0.1.0 | ai-drafted | Initial guide for ChatGPT dots (launched 2026-09-29): 18 controls in 7 sections (access and enablement, connected apps and channels, cloud computer and local access, autonomy and approvals, data and memory, monitoring, lifecycle), a Known Gaps and Member Guidance reference section recording eighteen OpenAI documentation conflicts and the controls OpenAI does not offer, and Code Pack includes for 11 controls (api, siem/sigma, config, cli). Written from OpenAI documentation with no live tenant validation, then corrected after an adversarial review whose facts were re-checked on 2026-10-09 (help.openai.com, chatgpt.com/public/admin/api-reference and www.beyondtrust.com return 403 to automated fetchers, so those pages were read in a real browser) | Claude Code (Opus 5.5) |
