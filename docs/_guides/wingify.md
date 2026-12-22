---
layout: guide
title: "Wingify (VWO) Hardening Guide"
vendor: "Wingify (VWO)"
slug: "wingify"
tier: "3"
category: "Marketing"
description: "Experimentation, personalization and behavior-analytics platform hardening for Wingify (VWO) including SAML SSO, least-privilege roles, SmartCode consent gating, session-recording privacy and CSP"
version: "0.1.0"
maturity: ["ai-drafted"]
last_updated: "2026-12-18"
---

## Overview

Wingify (sold as VWO, now being renamed Wingify in the product and help center) provides web experimentation, personalization, session recordings, heatmaps and feature experimentation. The defining security fact about the product is that its **SmartCode** JavaScript runs inside your own website's origin: whatever the vendor serves or your account users publish executes in every visitor's browser, and its recordings capture what those visitors see and type.

This guide hardens two surfaces together: the **console** (who can log in, publish and export) and the **page integration** (what SmartCode may do on your site, under what consent, and what it may capture).

### Intended Audience
- Security engineers and GRC teams reviewing a marketing experimentation tool
- Marketing operations and growth teams who own the account
- Web engineers wiring SmartCode into the site
- Privacy teams approving consent behavior

### How to Use This Guide
- **L1 (Crawl):** Essential controls for all organizations
- **L2 (Walk):** Enhanced controls for security-sensitive environments
- **L3 (Run):** Strictest controls for regulated industries

### Scope
This guide covers account authentication, roles, support access, SmartCode consent and registration, session-recording privacy, visitor-data deletion, Content Security Policy for the page integration, and the AI connector surface. It does not cover Wingify's own infrastructure, mobile SDKs, push-notification products or the Feature Experimentation server SDKs beyond noting where they differ.

**Naming note.** Wingify moved its product domains and cookie names on 2026-06-14 (wingify.com and wingify.net replaced vwo.com and visualwebsiteoptimizer.com; the consent cookie changed from `_vwo_consent` to `_wingify_consent`). Existing sites and older help articles may still use the VWO names, so allow-lists and consent-manager rules in this guide cover both.

---

## Table of Contents

1. [Authentication and Account Access](#1-authentication-and-account-access)
2. [Access Control and Change Governance](#2-access-control-and-change-governance)
3. [Consent and Data Capture](#3-consent-and-data-capture)
4. [Site Integration](#4-site-integration)
5. [AI and Automation Surfaces](#5-ai-and-automation-surfaces)
6. [Compliance Quick Reference](#6-compliance-quick-reference)

---

## 1. Authentication and Account Access

### 1.1 Configure and Enforce SAML Single Sign-On

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.3, 12.5 |
| NIST 800-53 | IA-2, IA-8 |

#### Description
Connect the account to your identity provider over SAML 2.0 so every console login passes through your IdP policy, and keep password login closed for everyone except a deliberately limited break-glass account.

#### Rationale
**Why This Matters:**
- The console can publish code that runs on your site and view recordings of your visitors, so a stolen console password is a site-wide script-injection and data-exposure event
- Once SSO is enabled, Wingify requires all users to sign in through it and disables passwords, so enforcement comes with activation rather than as a separate switch
- IdP deprovisioning ends console access for leavers immediately, which a local password does not
- SCIM or automated provisioning is not mentioned in the SSO article, so joiner and leaver handling needs a manual review step

**Attack Prevented:** Credential theft and stuffing against the console, orphaned accounts, publishing by a compromised user

#### Prerequisites
- Wingify **Enterprise** plan (the SSO article states it is available exclusively on Enterprise)
- Account **Owner** or **Admin** in the main workspace
- A SAML 2.0 identity provider (Google, Azure AD, OneLogin, Okta and Auth0 are named; any SAML 2.0 provider is stated to work)

#### ClickOps Implementation

**Step 1: Configure SSO**
1. Navigate to: **Profile** → **Settings** → **Accounts** → **Security** → **Single Sign-On** → **Configure & activate SSO**
2. Upload the IdP certificate (.pem, .csr, .cer or .cert) and enter the IdP's SSO entry point
3. Use the Wingify ACS entry URL and logout URL shown in the article when configuring the IdP application

**Step 2: Test, then activate**
1. Run **Test the SSO configuration**; the activate button stays disabled until the test passes
2. Choose which workspaces use SSO (the main workspace always does; sub-workspaces can be all or selected)
3. Click **Activate SSO**

**Step 3: Keep one controlled exemption**
1. When adding users, Owners and Admins can disable SSO for a specific user; keep exactly one SSO-exempt admin as break-glass, with a vaulted credential and a login alert (see 2.3)

**Time to Complete:** ~1 hour

**Automation:** Unverified: Wingify's developer API reference (developers.vwo.com) refused automated retrieval with HTTP 403 on 2026-12-18, so no write interface for SSO settings could be confirmed. The help-center article documents the console path only.

---

### 1.2 Enforce Multi-Factor Authentication

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.5 |
| NIST 800-53 | IA-2(1) |

#### Description
Require a second factor for every console user: at the identity provider when SSO is on, or with Wingify's account-level two-factor setting when it is not.

#### Rationale
**Why This Matters:**
- A leaked or phished password alone should not be enough to publish scripts to your site
- Wingify's help center describes account-wide 2FA that Owners and Admins can enable, but also states that 2FA cannot be enabled while SSO is on, so with SSO the IdP is the only place MFA can be enforced
- The break-glass account (1.1) is the one login that bypasses the IdP, so it needs its own protection

**Attack Prevented:** Phishing, password reuse, account takeover

#### ClickOps Implementation

**Step 1: With SSO enabled**
1. Enforce phishing-resistant MFA for the Wingify application in the identity provider
2. Do not rely on account 2FA; the 2FA article states it is unavailable with SSO

**Step 2: Without SSO**
1. Navigate to: **Settings** → **Accounts** → **Security** and enable two-factor authentication for the account (the article titled "Manage Two-Factor Authentication (2FA)" governs; it was not retrieved in full for this draft, so confirm the exact menu wording in your account)

**Automation:** Unverified: the 2FA article was listed but not retrieved and the API reference was inaccessible (HTTP 403, 2026-12-18). No automation surface is claimed.

---

### 1.3 Restrict Console Login by IP Address or Location

**Profile Level:** L3 (Run)

| Framework | Control |
|-----------|---------|
| CIS Controls | 13.5 |
| NIST 800-53 | AC-17, SC-7 |

#### Description
Allow console login only from corporate egress addresses or approved countries.

#### Rationale
**Why This Matters:**
- Limits where a stolen session or credential can be used from
- Wingify states that if only countries are listed, users must log in from them, and that when both are listed both must match
- Regular expressions are supported in the address field, so a loose pattern silently widens the allow-list

**Attack Prevented:** Use of stolen credentials from unexpected networks

#### Prerequisites
- Owner or Admin role
- A stable corporate egress range; distributed marketing teams on consumer networks will be locked out, which is why this is L3

#### ClickOps Implementation

**Step 1: Set the allow-lists**
1. Navigate to: **Settings** → **Accounts** → **Security**
2. Under **Allow login if IP address matches the following** enter your egress ranges
3. Optionally set **Allow login if location matches the following**
4. Test from an allowed and a disallowed network before closing your session

**Automation:** Unverified: no API for account security settings could be confirmed (developers.vwo.com returned HTTP 403, 2026-12-18).

---

### 1.4 Set Password and Session Policy for Non-SSO Users

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 5.2, 4.3 |
| NIST 800-53 | IA-5, AC-12 |

#### Description
For the break-glass account and any user exempted from SSO, turn on the documented password-expiry, reuse and idle-timeout options.

#### Rationale
**Why This Matters:**
- The exempt accounts are the weakest login path, so their policy matters more than the SSO population's
- The security page documents a 90-day password expiry, limits on reuse of recent passwords, and an option to log users out after 15 minutes of inactivity

**Attack Prevented:** Long-lived stolen passwords, unattended sessions

#### ClickOps Implementation

**Step 1: Enable the options**
1. Navigate to: **Settings** → **Accounts** → **Security**
2. Enable **Expire users' passwords in 90 days**
3. Enable the option to log users out after 15 minutes of inactivity
4. Set the limits on reuse of recent passwords

**Automation:** Unverified: no write interface could be confirmed (developers.vwo.com returned HTTP 403, 2026-12-18).

---

## 2. Access Control and Change Governance

### 2.1 Apply Least-Privilege Roles

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 5.4, 6.8 |
| NIST 800-53 | AC-2, AC-6 |

#### Description
Assign the lowest of Wingify's five roles that covers each person's work, and keep Owner and Admin to a very small set.

#### Rationale
**Why This Matters:**
- Wingify's role table separates who can create and edit campaigns (Owner, Admin, Publish, Design) from who can launch, pause, modify running campaigns and bulk-change status (Owner, Admin, Publish only), which gives you a real two-step control on what reaches production
- Only Owner and Admin can manage users, enable or disable 2FA, manage IP restrictions, configure SSO and control Wingify execution
- Only the Owner can delete the account
- The role article does not list who can edit custom JavaScript or CSS, view recordings, export data or manage API tokens, so treat those capabilities as unverified per role and test them with a non-admin user before relying on them

**Attack Prevented:** Privilege escalation, insider misuse, unreviewed changes reaching visitors

#### ClickOps Implementation

**Step 1: Map people to roles**
1. Builders and analysts who draft experiments: **Design**
2. A small group who approve and launch: **Publish**
3. Read-only stakeholders: **Browse**
4. Two named people at most: **Admin**; one **Owner**

**Step 2: Review quarterly**
1. Navigate to the account's user list and compare against HR and IdP membership
2. Remove users who no longer need access; transfer ownership through Wingify Support when the Owner changes

**Automation:** Unverified: search results indicate the API reference has user list, create, update and delete endpoints with role values Browse, Design, Publish and Admin, but developers.vwo.com returned HTTP 403 to automated retrieval on 2026-12-18, so no endpoint, header or field name is asserted here and no API pack is shipped.

---

### 2.2 Restrict Vendor Support Access to Your Account

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.8 |
| NIST 800-53 | AC-2, AC-3 |

#### Description
Leave the option that lets Wingify staff into your account off by default, enable it for a bounded troubleshooting window only, and limit who can open support tickets.

#### Rationale
**Why This Matters:**
- Support staff access to the account is access to your publishing path and recordings
- The security page offers a checkbox to allow the Wingify team to access your account and a separate allow-list of emails or domains that may contact support

**Attack Prevented:** Vendor-side insider or compromised support account abuse, social-engineered support requests

#### ClickOps Implementation

**Step 1: Disable standing access**
1. Navigate to: **Settings** → **Accounts** → **Security**
2. Uncheck **Allow Wingify team to access your account**; tick it only for a named support case and untick it after

**Step 2: Restrict ticket creators**
1. Open **Support Ticket Access** and list the email addresses or domains permitted to contact support

**Automation:** Unverified: no write interface could be confirmed (developers.vwo.com returned HTTP 403, 2026-12-18).

---

### 2.3 Turn On Admin Alerts for Logins and Account Changes

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 8.2, 8.11 |
| NIST 800-53 | AU-6, SI-4 |

#### Description
Enable the email alerts to account Admins for login attempts and account changes, and route them to a monitored shared mailbox.

#### Rationale
**Why This Matters:**
- No admin audit or activity log was found in the documentation reviewed; these alerts are the only documented change signal, so they must reach a place someone reads
- The break-glass account's use should always page someone

**Attack Prevented:** Undetected account takeover and settings changes

#### ClickOps Implementation

**Step 1: Enable alerts**
1. Navigate to: **Settings** → **Accounts** → **Security**
2. Enable the email alerts for login attempts and account changes
3. Point the Admin addresses at a monitored shared mailbox with a filter rule that escalates break-glass logins

**Automation:** ClickOps only: no audit-log or alert-configuration interface was found in the help center pages reviewed (help.wingify.com security-settings article, 2026-12-18). This is a bounded negative on those pages, not a claim about the whole product.

---

### 2.4 Know and Rehearse the Kill Switches

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 17.4 |
| NIST 800-53 | IR-4, CP-10 |

#### Description
Wingify documents per-workspace controls to stop SmartCode execution and to disable URL redirections. Record who may use them and test them before an incident.

#### Rationale
**Why This Matters:**
- If an experiment breaks the site or a publishing account is compromised, the fastest containment is to stop Wingify executing at all
- Only Owners and Admins can use these controls, so the on-call path must include one of them

**Attack Prevented:** Prolonged exposure during a bad publish or account compromise

#### ClickOps Implementation

**Step 1: Locate the controls**
1. Navigate to: **Settings** → **Accounts** → **Security**
2. Find **Control Wingify execution** (stop or resume per workspace) and **Disable redirections** (global URL redirection, per workspace)

**Step 2: Rehearse**
1. In a staging workspace, stop and resume execution and confirm campaigns stop and restart as expected
2. Add the steps to the web incident runbook with the named Owner or Admin who can perform them

**Automation:** Unverified: no write interface could be confirmed (developers.vwo.com returned HTTP 403, 2026-12-18).

---

## 3. Consent and Data Capture

### 3.1 Gate SmartCode on Visitor Consent

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.4 |
| NIST 800-53 | PT-3, SC-8 |

#### Description
Enable Wingify's cookie-consent option for the site, block Wingify completely until consent, and have your consent manager tell SmartCode the visitor's state.

#### Rationale
**Why This Matters:**
- Wingify states that obtaining consent is the customer's responsibility and offers three behaviors while consent is pending: completely block (the default), partially block, or do not block
- In complete-block mode no cookies are written and no campaigns or tracking run until consent, and Wingify stops working immediately when a visitor declines
- A consent manager that only blocks by cookie name will miss renamed cookies; the consent manager needs rules covering both the new and old Wingify cookie prefixes (wingify and vwo patterns)
- For consent managers without a built-in integration, Wingify documents a small JavaScript interface that sets a consent state of 1 (accepted), 2 (pending) or 3 (declined)

**Attack Prevented:** Tracking and recording of visitors who have not consented, regulatory exposure

#### Prerequisites
- A consent manager that fires events on save (the bridge in the code pack targets Osano's documented events)
- Decision from your privacy team on which consent category covers Wingify

#### ClickOps Implementation

**Step 1: Enable consent handling for the site**
1. Navigate to: **Profile** → **Configuration** → **Websites and Apps** → **Connected** → select the site → **Code** tab
2. Tick **EnableCookie Consent**
3. Under **Manage Wingify behaviour when cookie consent is pending** choose **Completely Block Wingify**
4. Optionally set the consent-detection timeout and the blurred-background option

**Step 2: Tell your consent manager about the cookies**
1. Add rules for the Wingify cookie families to the consent manager's allow-list for the category you chose: the `_wingify` prefix and, for older installs, the `_vwo` and `_vis` patterns, plus the experiment cookies named in the article
2. Note the consent cookie values: 1 accepted, 2 pending, 3 declined

**Step 3: Deliver the state to SmartCode**
1. Load the consent bridge below after the consent manager's script and before SmartCode

**Step 4: Verify**
1. In a fresh private window confirm no Wingify cookies or tracking requests appear before you accept, that they appear after you accept, and that they stop after you withdraw consent

#### Code Implementation

{% include pack-code.html vendor="wingify" section="3.1" %}

---

### 3.2 Restrict SmartCode to Registered Websites and Apps

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 12.2 |
| NIST 800-53 | SC-7, CM-7 |

#### Description
Turn on the account setting that limits SmartCode usage to the websites and apps you registered.

#### Rationale
**Why This Matters:**
- SmartCode identifies your account in its URL, so a copy of the snippet on a staging site, a scraped clone or a phishing page would otherwise be able to report into your account
- The security page documents a checkbox to restrict SmartCode usage to registered websites and apps
- Wingify's public documentation describes this as limiting data collection from unregistered domains; it does not stop the script being served to a page or authenticate the code, so it complements and does not replace 4.1

**Attack Prevented:** Account-data pollution and visitor tracking from unregistered or cloned sites

#### ClickOps Implementation

**Step 1: Register every real site, then restrict**
1. Navigate to: **Profile** → **Configuration** → **Websites and Apps** and make sure every production and staging hostname is registered
2. Navigate to: **Settings** → **Accounts** → **Security**
3. Tick **Restrict SmartCode usage to registered websites and apps**
4. Re-test each registered site afterward

**Automation:** Unverified: no write interface could be confirmed (developers.vwo.com returned HTTP 403, 2026-12-18).

---

### 3.3 Minimize What Session Recordings and Heatmaps Capture

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.1, 3.3 |
| NIST 800-53 | SI-12, PT-2, AC-3 |

#### Description
Keep Wingify's default key-press anonymization on, mask any element that may show personal data, and exclude pages that should never be recorded.

#### Rationale
**Why This Matters:**
- Recordings replay what a visitor saw and did; on pages with forms, demo requests and account details that can include contact and business data
- Wingify anonymizes all key presses by default and documents an `nls_protected` class that turns text into asterisks, numbers into zeros and dates into 1970-01-01
- Areas anonymized by default cannot be whitelisted; whitelisting exemptions is an Owner-only action, anonymization rules are Owner and Admin
- The Anonymize option does not hide images, and canvas elements are off by default and are not masked when enabled
- Excluded URLs are not recorded, though sampling still counts against them
- No retention setting for recordings or heatmaps was found on the pages reviewed, so confirm retention in the contract and in the account

**Attack Prevented:** Personal data captured in vendor storage, exposure through replay access

#### Prerequisites
- Owner or Admin role to edit anonymization rules; Owner to whitelist

#### ClickOps Implementation

**Step 1: Confirm defaults**
1. Navigate to: **Behavior Analytics** → **Session Recordings** → **Settings** → **Configuration**
2. Leave key-press anonymization on

**Step 2: Mask and exclude**
1. Use **Hide all text on HTML body** for pages where text itself is sensitive
2. Add CSS selectors under **Anonymize** for elements that can hold personal data, or add the `nls_protected` class in the site's components
3. List pages that must never be recorded (login, account, internal tools, payment) under **Exclude URL**
4. Leave **Show Canvas elements in recordings** off unless a use case requires it, and add `nls_protected` to the parent of any canvas that must stay out

**Step 3: Verify**
1. Record a test session on a page with a form and confirm typed values and masked elements replay as masked

**Automation:** Unverified: no API for recording privacy configuration could be confirmed (developers.vwo.com returned HTTP 403, 2026-12-18). The `nls_protected` class is applied in your own site code and needs no pack.

---

### 3.4 Keep Personal Data Out of Experiment Attributes and Integrations

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.1, 3.12 |
| NIST 800-53 | PT-2, SC-7, SI-12 |

#### Description
Pass only experiment and variation identifiers, never contact details, into marketing automation, tag managers and Wingify custom attributes.

#### Rationale
**Why This Matters:**
- Wingify's terms and compliance guidance place responsibility for lawful collection with the customer, and expect personal data to be limited to what the agreement and data processing addendum cover
- Experiment-to-CRM hidden-field patterns are common on marketing sites and are an easy way for identifiers to flow to additional processors
- Tag managers add another party that can read the same data layer

**Attack Prevented:** Data over-collection, uncontrolled onward transfer to additional processors

#### ClickOps Implementation

**Step 1: Inventory the data flows**
1. List every integration enabled on the account and every attribute, event and URL parameter sent to Wingify
2. For each, record whether it can contain an email address, name or free text

**Step 2: Remove or hash**
1. Remove personal fields from attributes and event properties; use internal opaque IDs
2. For CRM hidden fields, send only the experiment and variation identifiers

**Automation:** Unverified: attribute and integration configuration surfaces were not retrieved (developers.vwo.com returned HTTP 403 and the integration help articles were not read, 2026-12-18).

---

### 3.5 Know the Visitor-Data Access and Deletion Process

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.5 |
| NIST 800-53 | SI-12, PT-5 |

#### Description
Wingify supports access and deletion for one visitor by their Wingify UUID; document who submits these and how the request ties to your privacy-request workflow.

#### Rationale
**Why This Matters:**
- Privacy requests that cover visitor data held by a processor need a repeatable path
- The security page documents a UUID field that, once submitted, leads Wingify Support to contact you; it is a support-mediated process, not an instant self-service delete

**Attack Prevented:** Missed privacy-request obligations

#### ClickOps Implementation

**Step 1: Document the path**
1. Navigate to: **Settings** → **Accounts** → **Security** and locate the UUID access and delete field
2. Record how a visitor's UUID is found (the `_wingify_uuid` cookie, or `_vwo_uuid` on older installs) and who in privacy operations is authorized to submit it

**Automation:** ClickOps only for the console path reviewed: the security-settings article documents a UI field and Support follow-up (help.wingify.com, 2026-12-18); no deletion API was verified.

---

## 4. Site Integration

### 4.1 Constrain SmartCode on Your Pages with CSP

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 16.1, 2.5 |
| NIST 800-53 | SI-7, SC-18, CM-7 |

#### Description
Publish a Content Security Policy that restricts script sources, allow the Wingify hosts SmartCode needs, and audit the deployed page to prove it.

#### Rationale
**Why This Matters:**
- SmartCode is third-party JavaScript executing with full access to your page; a CSP that sets only frame-ancestors does not limit scripts at all
- Wingify's help center tells customers with a CSP to allow its rules and lists CSP error codes in the visual editor; the exact directive and host list is published only inside the console, so this guide does not guess it
- Wingify's SmartCode Debugger includes CSP error, warning and nonce-compatibility checks, which makes the allow-list testable before launch
- Subresource integrity is not an option for SmartCode because its content is generated per account and served dynamically; the compensating controls are CSP, vendor assurance and monitoring
- Wingify documents that the script's `defer` attribute is not supported and that loading it through a tag manager causes flicker, so it is usually loaded directly and early
- Wingify's official Next.js component accepts a nonce through its script attributes, so a nonce-based CSP is supported for that framework; there is no public statement on `strict-dynamic`
- Wingify's Domain Delegation (a customer-owned subdomain that serves the script) and reverse-proxy options let you serve and inspect the script from a host you control, but a custom subdomain must then also be added to `script-src` and `connect-src`
- Allow-lists do not detect altered content from an allowed host. On 2026-11-16 attackers injected loader code into the project JavaScript of Optimizely Web Experimentation customers; the malicious code was served from Optimizely's own CDN with valid certificates, so host allow-lists did not help ([SecureWorld summary](https://www.secureworld.io/industry-news/third-party-script-hijack-optimjack)). No equivalent Wingify incident was found, but the architecture is structurally the same, which is why 1.1, 2.1 and 5.1 matter as much as the CSP

**Real-World Incidents:**
- Optimizely Web Experimentation project-JavaScript injection, November 2026 (about 188 snippets across 178 organizations per the SecureWorld summary; initial access reported inconsistently across sources)

**Attack Prevented:** Script injection through a compromised or malicious third-party dependency, unreviewed script additions

#### Prerequisites
- Control of the site's response headers
- Console access to the CSP page for the exact required hosts

#### ClickOps Implementation

**Step 1: Get the required rules**
1. Sign in and open the CSP page at **Websites and Apps** → the CSP page referenced from the help article "How to Whitelist Wingify in Your Website's Content Security Policy (CSP)"
2. Copy the directives it lists for your account

**Step 2: Apply and test**
1. Add them to the site's CSP in report-only mode first, then enforce
2. Run the **SmartCode Debugger** CSP checks against the page and fix reported violations
3. If you use nonces, run the nonce compatibility check

**Step 3: Audit the deployed page**
1. Run the audit script below against the production URL; exit code 1 means no restricting CSP

#### Code Implementation

{% include pack-code.html vendor="wingify" section="4.1" %}

---

### 4.2 Load SmartCode Once, From the Application, Not Through Tag Managers

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 2.5, 16.4 |
| NIST 800-53 | CM-2, CM-3 |

#### Description
Install the SmartCode snippet in the site's shared layout under change control, instead of through a tag manager container that many people can edit.

#### Rationale
**Why This Matters:**
- A tag manager adds an extra publishing path for the same script, and anyone who can publish a container can change what loads on every page
- Wingify documents that tag-manager loading is asynchronous and can cause flicker, which is the problem experimentation tooling most wants to avoid
- Changes to a code-reviewed layout are visible in review history

**Attack Prevented:** Unreviewed script changes, duplicate or conflicting snippet loads

#### ClickOps Implementation

**Step 1: Install from the console snippet**
1. Navigate to: **Profile** → **Configuration** → **Websites and Apps** → **Connected** → select the site → **Code** tab and copy the snippet
2. Add it to the shared head of the application layout through code review

**Step 2: Remove duplicates**
1. Search tag-manager containers and page templates for older SmartCode copies and remove them

**Automation:** ClickOps only: the snippet is generated per account in the console Code tab, behind login, so no public interface to emit it could be verified (help.wingify.com, 2026-12-18). Presence is auditable with the pack under 4.1.

---

## 5. AI and Automation Surfaces

### 5.1 Authorize the Claude Connector With the Lowest Permission Level

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.8, 5.4 |
| NIST 800-53 | AC-6, AC-2 |

#### Description
Wingify offers a connector that lets Claude work with account data. Authorize it with the lowest permission level that fits, keep write and delete tools on confirmation, and keep it away from running campaigns.

#### Rationale
**Why This Matters:**
- The authorization step lets the approver choose the permission level granted to Claude (Admin, Publish and Design are shown as examples), so approving as an Owner can hand an AI agent publishing power
- The help article states Wingify does not allow modifying running campaigns through Claude, and describes an "Always allow" setting in Claude for write and delete tools such as campaign start, pause and delete; leaving those on confirmation keeps a human in the loop
- Wingify's hosted connector uses regional addresses (US, EU and Asia hosts exist); authorize against the address that matches your account's data region
- Tools follow Wingify roles: at Design level an assistant can create and edit campaigns and variation code; at Publish level it can start, pause and roll out variations and manage feature flags, which is production-changing power
- Third-party connectors reachable through the same connector are off by default and can only be enabled by an Owner or Admin
- The tool list is not in the Claude article, so test the permission model in a non-production workspace first

**Attack Prevented:** Prompt-injection or agent error leading to unwanted campaign launches or deletions, over-broad delegated access

#### ClickOps Implementation

**Step 1: Authorize narrowly**
1. Add the Wingify connector from Claude's connector directory using the address for your region
2. In the authorization dialog select **Design** (or the lowest level that works), not Admin or Publish

**Step 2: Keep confirmations on**
1. In Claude, open the connector's configuration and leave write and delete tools on confirmation rather than **Always allow**

**Step 3: Review**
1. List the connectors authorized by users in the account each quarter and remove unneeded ones

**Automation:** Unverified: Wingify's connector article (help.wingify.com, retrieved 2026-12-18) lists no tools, scopes or revocation interface. Confirm before relying on any automation.

---

### 5.2 Require Human Review of AI-Generated Variation Code

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 16.4 |
| NIST 800-53 | CM-3, SA-11 |

#### Description
Treat variation code generated by an assistant as untrusted until a second person has reviewed it, and use the Design and Publish role split to enforce that.

#### Rationale
**Why This Matters:**
- Variation JavaScript runs in visitors' browsers on your origin
- Generated code can include extra network calls, third-party URLs or inline handlers that a CSP will then block or, worse, allow
- Wingify's role table already separates drafting from launching, which is the natural place for the review

**Attack Prevented:** Malicious or defective variation code reaching production

#### ClickOps Implementation

**Step 1: Split duties**
1. Assign drafters **Design** and approvers **Publish** (see 2.1) and require approvers to read variation code and network calls before launch

**Step 2: Review checklist**
1. No calls to unapproved hosts, no inline event handlers, no collection of form field values, no personal data in attributes

**Automation:** ClickOps only: this is a review process on top of Wingify's role model, with no product setting to automate.

---

## 6. Compliance Quick Reference

### SOC 2 Trust Services Criteria Mapping

| Control ID | Wingify Control | Guide Section |
|-----------|-----------------|---------------|
| CC6.1 | SSO, MFA, login restrictions | [1.1](#11-configure-and-enforce-saml-single-sign-on) |
| CC6.2 | Least-privilege roles | [2.1](#21-apply-least-privilege-roles) |
| CC6.6 | SmartCode registration and CSP | [3.2](#32-restrict-smartcode-to-registered-websites-and-apps) |
| CC7.2 | Admin alerts | [2.3](#23-turn-on-admin-alerts-for-logins-and-account-changes) |
| P6.1 | Consent gating | [3.1](#31-gate-smartcode-on-visitor-consent) |

### NIST 800-53 Rev 5 Mapping

| Control | Wingify Control | Guide Section |
|---------|-----------------|---------------|
| IA-2 | SSO and MFA | [1.1](#11-configure-and-enforce-saml-single-sign-on) |
| AC-6 | Least privilege | [2.1](#21-apply-least-privilege-roles) |
| PT-3 | Consent-gated processing | [3.1](#31-gate-smartcode-on-visitor-consent) |
| SI-7 | Script integrity controls | [4.1](#41-constrain-smartcode-on-your-pages-with-csp) |
| CM-3 | Change control for scripts and variations | [4.2](#42-load-smartcode-once-from-the-application-not-through-tag-managers) |

---

## Appendix A: Edition and Tier Compatibility

| Capability | Plan |
|------------|------|
| SAML 2.0 SSO | Enterprise only, per the SSO article |
| Account 2FA, IP and location restriction, roles, admin alerts | Documented without a stated plan restriction; confirm for your plan |
| Session recordings and heatmaps (Behavior Analytics) | Plan-dependent; retention was not documented on the pages reviewed |
| Claude connector | Region-specific; plan and role requirements not stated in the article |

## Appendix B: References

**Official Wingify (VWO) Documentation:**
- [Help Center](https://help.wingify.com/hc/en-us)
- [Configure Security Settings in Your Wingify Account](https://help.wingify.com/hc/en-us/articles/58796734098201-Configure-Security-Settings-in-Your-Wingify-Account)
- [Enable Single Sign-on in Wingify](https://help.wingify.com/hc/en-us/articles/58797112227225-Enable-Single-Sign-on-in-Wingify)
- [Roles and Permissions in Wingify](https://help.wingify.com/hc/en-us/articles/58759151167769-Roles-and-Permissions-in-Wingify)
- [Configuring Wingify SmartCode for Your Website's Cookie Consent](https://help.wingify.com/hc/en-us/articles/58793817111961-Configuring-Wingify-SmartCode-for-Your-Website-s-Cookie-Consent)
- [How to secure your visitors data in Wingify Session Recordings](https://help.wingify.com/hc/en-us/articles/58760372362649-How-to-secure-your-visitors-data-in-Wingify-Session-Recordings)
- [How to Whitelist Wingify in Your Website's CSP](https://help.wingify.com/hc/en-us/articles/58822043671449-How-to-Whitelist-Wingify-in-Your-Website-s-Content-Security-Policy-CSP)
- [Configure a Custom Wingify Connector in Claude](https://help.wingify.com/hc/en-us/articles/58792563478553-Configure-a-Custom-Wingify-Connector-in-Claude)

**Related vendor documentation:**
- [Osano CMP JavaScript API](https://developers.osano.com/cmp/javascript-api/developer-documentation-consent-javascript-api)

**API and Developer Documentation:**
- [Wingify (VWO) Developer Portal](https://developers.vwo.com/) (returned HTTP 403 to automated retrieval on 2026-12-18)

**Security Incidents:**
- No public security incidents affecting the Wingify platform were identified in the sources reviewed for this draft. Tier 3 and 4 research was not completed in this pass.

**Baselines:** No CIS Benchmark, DISA STIG or CISA SCuBA baseline for Wingify or VWO was found in this pass; this is an unverified gap, not a confirmed absence.

---

## Changelog

| Date | Version | Maturity | Changes | Author |
|------|---------|----------|---------|--------|
| 2026-12-18 | 0.1.0 | ai-drafted | Initial draft. Console controls from the Wingify help center (SSO, roles, security settings, SmartCode consent, recordings privacy, connector); one browser-side consent-bridge pack and one read-only page-audit pack. Developer API reference was inaccessible to automated retrieval (HTTP 403), so no API pack is shipped and API-dependent automation is recorded as Unverified. | Claude Code (Sonnet 5.5) |

---

## Contributing

Found an issue or want to improve this guide?

- **Report outdated information:** [Open an issue](https://github.com/grcengineering/how-to-harden/issues) with tag `content-outdated`
- **Propose new controls:** [Open an issue](https://github.com/grcengineering/how-to-harden/issues) with tag `new-control`
- **Submit improvements:** See [Contributing Guide](/contributing/)
