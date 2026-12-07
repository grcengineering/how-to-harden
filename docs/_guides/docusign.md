---
layout: guide
title: "DocuSign Hardening Guide"
vendor: "DocuSign"
slug: "docusign"
tier: "2"
category: "Productivity"
description: "eSignature platform hardening for DocuSign including SSO configuration, session security, and admin controls"
version: "0.1.3"
maturity: ["ai-drafted"]
last_updated: "2026-12-05"
---

## Overview

DocuSign is the leading eSignature platform used by **over 1 million customers** worldwide for digital agreements, contracts, and document workflows. As a repository for sensitive business documents and legally binding agreements, DocuSign security configurations directly impact document integrity and regulatory compliance.

### Intended Audience
- Security engineers managing business applications
- IT administrators configuring DocuSign Enterprise
- GRC professionals assessing document security
- Legal/compliance teams managing agreement workflows

### How to Use This Guide
- **L1 (Crawl):** Essential controls for all organizations
- **L2 (Walk):** Enhanced controls for security-sensitive environments
- **L3 (Run):** Strictest controls for regulated industries

### Scope
This guide covers DocuSign eSignature security configurations including admin tools, SSO, security settings, and compliance features.

> **Verification note (2026-08):** DocuSign's support and developer documentation sites render as JavaScript single-page applications and were not externally verifiable to automated tooling during this pass. The console navigation paths and the plan-compatibility matrix below reflect the last state this guide was able to verify and warrant an authenticated, in-browser re-check against your own tenant before you rely on them. Treat any path that does not match your console as documentation drift, not as a missing feature.

---

## Table of Contents

1. [Authentication & SSO](#1-authentication--sso)
2. [Security Settings](#2-security-settings)
3. [Admin Controls](#3-admin-controls)
4. [Monitoring & Compliance](#4-monitoring--compliance)
5. [Compliance Quick Reference](#5-compliance-quick-reference)

---

## 1. Authentication & SSO

### 1.1 Configure SAML Single Sign-On

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.3, 12.5 |
| NIST 800-53 | IA-2, IA-8 |

#### Description
Configure SAML SSO to centralize authentication and enforce organizational security policies.

#### Rationale
**Why This Matters:**
- Enterprise SSO ties DocuSign access to corporate identity
- Enables enforcement of MFA through IdP
- Supports just-in-time provisioning
- Critical for SOC 2 and ISO 27001 compliance

**Attack Prevented:** Credential theft, phishing, password reuse, shadow accounts outside centralized identity governance

#### Prerequisites
- DocuSign Enterprise plan
- Domain verified in DocuSign Admin
- SAML 2.0 compatible IdP

#### ClickOps Implementation

**Step 1: Access SSO Configuration**
1. Navigate to: **DocuSign Admin** → **Identity Providers**
2. Click **Add Identity Provider**
3. Select SAML 2.0

**Step 2: Configure IdP Settings**
1. Enter IdP metadata:
   - Entity ID
   - SSO URL
   - Certificate
2. Download DocuSign SP metadata for IdP configuration

**Step 3: Configure IdP Application**
1. Create SAML application in IdP
2. Configure attribute mappings:
   - Email (required)
   - First name, last name (optional)
3. Assign users/groups

**Step 4: Enforce SSO**
1. Test SSO authentication
2. Check **Require all users to login with SSO only**
3. Configure backup admin access

**Time to Complete:** ~1 hour

#### Code Implementation

{% include pack-code.html vendor="docusign" section="1.1" %}

---

### 1.2 Enforce Multi-Factor Authentication

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.5 |
| NIST 800-53 | IA-2(1) |

#### Description
Require MFA for all DocuSign users.

#### Rationale
**Why This Matters:**
- MFA blocks account takeover even when a password is phished, leaked, or reused from another breach
- DocuSign accounts can send legally binding agreements, so a single compromised login can authorize fraudulent contracts
- Enforcing MFA through the IdP or native settings closes the gap left by password-only authentication

**Attack Prevented:** Credential stuffing, phishing, password reuse, account takeover

#### ClickOps Implementation

**Step 1: Enable MFA via SSO**
1. Configure MFA enforcement in your IdP
2. All SSO users will require MFA
3. Verify MFA is enforced before login

**Step 2: Native DocuSign MFA (if not using SSO)**
1. Navigate to: **Admin** → **Security Settings**
2. Enable two-factor authentication
3. Configure allowed methods

**Step 3: Session Control**
1. Configure conditional access policies in IdP
2. Enable session control for data protection
3. Configure re-authentication requirements

---

### 1.3 Configure User Provisioning

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 5.3 |
| NIST 800-53 | AC-2 |

#### Description
Configure automated user provisioning and deprovisioning.

#### Rationale
**Why This Matters:**
- Automated provisioning ties the DocuSign account lifecycle to the authoritative IdP, so access is granted and revoked centrally
- Automatic deprovisioning removes a departed employee's access immediately, eliminating orphaned accounts that retain document and signing rights
- JIT and SCIM assign roles from IdP attributes, preventing over-privileged accounts created by manual error

**Attack Prevented:** Orphaned-account access, insider misuse, privilege creep, manual provisioning errors

#### ClickOps Implementation

**Step 1: Enable JIT Provisioning**
1. Configure SSO with JIT provisioning enabled
2. User accounts created on first login
3. Roles assigned based on IdP attributes

**Step 2: Configure SCIM (if available)**
1. Navigate to: **Admin** → **User Management** → **SCIM**
2. Generate SCIM token
3. Configure IdP SCIM integration

**Step 3: Configure Automatic Deprovisioning**
1. Ensure disabled IdP users lose DocuSign access
2. Test deprovisioning workflow
3. Document offboarding procedures

#### Code Implementation

{% include pack-code.html vendor="docusign" section="1.3" %}

---

## 2. Security Settings

### 2.1 Configure Session Security

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.2 |
| NIST 800-53 | AC-12 |

#### Description
Configure session timeout and security settings.

#### Rationale
**Why This Matters:**
- Idle and maximum session timeouts limit the window an attacker can use a hijacked or unattended session
- Shared or public devices left logged in expose the ability to send and sign envelopes on the user's behalf
- Re-authentication for sensitive operations adds a checkpoint before high-impact actions

**Attack Prevented:** Session hijacking, unattended-session abuse, token replay

#### ClickOps Implementation

**Step 1: Configure Session Timeout**
1. Navigate to: **Admin** → **Security Settings**
2. Configure session settings:
   - Idle timeout: 15-30 minutes
   - Maximum session: 8 hours
3. Apply to all users

**Step 2: Configure Fixed Web Session Length**
1. Set fixed session length if needed
2. Configure re-authentication for sensitive operations

#### Code Implementation

{% include pack-code.html vendor="docusign" section="2.1" %}

---

### 2.2 Configure Document Security

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.11 |
| NIST 800-53 | SC-8, SC-28 |

#### Description
Configure document encryption and security settings.

#### Rationale
**Why This Matters:**
- Encryption at rest and TLS in transit protect document contents from interception and storage-layer exposure
- Least-privilege permissions ensure only authorized users can send envelopes, access templates, or view audit trails
- Retention and purging policies reduce the volume of sensitive data exposed if an account is compromised

**Attack Prevented:** Data interception, unauthorized document access, data exposure from over-retention

#### ClickOps Implementation

**Step 1: Verify Encryption**
1. DocuSign uses AES 256-bit encryption at rest
2. TLS 1.2+ for data in transit
3. Verify certificate-based signatures

**Step 2: Configure Access Permissions**
1. Navigate to: **Admin** → **Permissions**
2. Configure who can:
   - Send envelopes
   - Access templates
   - View audit trails
3. Apply least privilege

**Step 3: Configure Retention**
1. Set document retention policies
2. Configure automatic purging if needed
3. Comply with legal holds

#### Code Implementation

{% include pack-code.html vendor="docusign" section="2.2" %}

---

### 2.3 Configure Envelope Security

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.11 |
| NIST 800-53 | SC-8 |

#### Description
Configure enhanced security for sensitive envelopes.

#### Rationale
**Why This Matters:**
- Signer authentication (access code, phone, SMS, knowledge-based) verifies the recipient is who they claim before they sign
- Without recipient verification, an intercepted envelope link can be signed by an impostor
- Envelope expiration limits how long an unsigned, potentially intercepted agreement remains actionable

**Attack Prevented:** Signature fraud, recipient impersonation, envelope interception, stale-link abuse

#### ClickOps Implementation

**Step 1: Configure Signing Authentication**
1. Navigate to: **Account** → **Signing Settings**
2. Configure signer authentication:
   - Email verification
   - Access code
   - Phone authentication
   - SMS verification
   - Knowledge-based authentication

**Step 2: Configure Envelope Expiration**
1. Set default expiration periods
2. Configure reminders
3. Enable notifications

#### Code Implementation

{% include pack-code.html vendor="docusign" section="2.3" %}

---

## 3. Admin Controls

### 3.1 Implement Role-Based Access Control

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 5.4 |
| NIST 800-53 | AC-6 |

#### Description
Configure role-based permissions for DocuSign administration.

#### Rationale
**Why This Matters:**
- Least-privilege roles ensure users hold only the permissions their job requires, shrinking the blast radius of any compromised account
- Restricting Account Administrator to essential personnel limits who can change security settings, manage users, or alter branding
- Granular permissions separate template, user, and API management so a single account cannot abuse every function

**Attack Prevented:** Privilege escalation, lateral movement, insider misuse, over-privileged account compromise

#### ClickOps Implementation

**Step 1: Review Permission Profiles**
1. Navigate to: **Admin** → **Permission Profiles**
2. Review available profiles:
   - Account Administrator
   - Sender
   - Viewer
3. Create custom profiles as needed

**Step 2: Assign Appropriate Roles**
1. Limit Account Administrator to essential personnel
2. Use Sender for standard users
3. Use Viewer for read-only access

**Step 3: Configure Permission Settings**
1. Configure granular permissions:
   - Template management
   - User management
   - Branding settings
   - API access

#### Code Implementation

{% include pack-code.html vendor="docusign" section="3.1" %}

---

### 3.2 Centralize Admin Management

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 5.4 |
| NIST 800-53 | AC-6(1) |

#### Description
Use DocuSign Admin Tools for centralized management across accounts.

#### Rationale
**Why This Matters:**
- Centralized administration applies consistent security policies across all linked accounts, preventing weak configurations from drifting in isolated accounts
- Managing SSO and users centrally eliminates the inconsistent enforcement that occurs when each account is configured separately
- Bulk operations let security settings be applied uniformly rather than per-user, reducing the chance a user is missed

**Attack Prevented:** Configuration drift, inconsistent policy enforcement, shadow-admin gaps

#### ClickOps Implementation

**Step 1: Configure Admin Tools**
1. Navigate to: **DocuSign Admin**
2. Link multiple accounts if applicable
3. Configure centralized policies

**Step 2: Configure Bulk Operations**
1. Use bulk user management
2. Apply consistent security settings
3. Manage SSO centrally

#### Code Implementation

{% include pack-code.html vendor="docusign" section="3.2" %}

---

### 3.3 Configure API Security

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.11 |
| NIST 800-53 | SC-12 |

#### Description
Secure DocuSign API access and integrations.

#### Rationale
**Why This Matters:**
- Integration keys are long-lived credentials that, if leaked, allow automated sending and access to envelopes outside the UI
- Removing unused integrations and granting minimum scopes shrinks the attack surface available to a compromised key
- OAuth 2.0 and regular key rotation limit how long a stolen credential remains valid, and monitoring surfaces abuse early

**Attack Prevented:** API key theft, over-scoped integration abuse, automated envelope fraud, supply chain compromise

#### ClickOps Implementation

**Step 1: Manage Integration Keys**
1. Navigate to: **Apps and Keys**
2. Review existing integration keys
3. Remove unused integrations

**Step 2: Configure API Permissions**
1. Grant minimum required scopes
2. Use OAuth 2.0 authentication
3. Rotate keys regularly

**Step 3: Monitor API Usage**
1. Review API call logs
2. Alert on unusual patterns
3. Set rate limiting

---

## 4. Monitoring & Compliance

### 4.1 Configure Audit Trails

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 8.2 |
| NIST 800-53 | AU-2 |

#### Description
Enable comprehensive audit logging for compliance.

#### Rationale
**Why This Matters:**
- Audit trails and envelope certificates provide tamper-evident records needed to investigate incidents and prove document integrity
- Tracking admin and configuration changes detects unauthorized modifications to security settings or permissions
- Without comprehensive logging, account compromise and insider abuse can go undetected and forensics become impossible

**Attack Prevented:** Undetected intrusion, repudiation, tampering, insider abuse

#### ClickOps Implementation

**Step 1: Access Audit Trails**
1. Navigate to: **Reports** → **Audit Trail**
2. Review envelope audit certificates
3. Export for compliance documentation

**Step 2: Configure Admin Activity Logs**
1. Review admin actions
2. Track configuration changes
3. Monitor user management

**Key Events to Monitor:**
- User login events
- Envelope sends and completions
- Template changes
- Admin configuration changes
- Permission modifications

---

### 4.2 Configure Compliance Features

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 8.11 |
| NIST 800-53 | CA-7 |

#### Description
Enable compliance-specific features for regulated industries.

#### Rationale
**Why This Matters:**
- Tamper-evident logging and certificates of completion preserve the legal defensibility of signed agreements
- Retention policies and legal holds ensure required records are preserved and not prematurely destroyed
- Advanced audit features supply the evidence regulated industries need to satisfy auditors and compliance frameworks

**Attack Prevented:** Evidence tampering, record destruction, compliance gaps, repudiation of signed agreements

#### ClickOps Implementation

**Step 1: Enable Advanced Audit**
1. Configure advanced audit features
2. Enable tamper-evident logging
3. Configure certificate of completion

**Step 2: Configure Retention**
1. Set retention policies per document type
2. Configure legal holds
3. Enable compliance exports

#### Code Implementation

{% include pack-code.html vendor="docusign" section="4.2" %}

---

## 5. Compliance Quick Reference

### SOC 2 Trust Services Criteria Mapping

| Control ID | DocuSign Control | Guide Section |
|-----------|------------------|---------------|
| CC6.1 | SSO/MFA | [1.1](#11-configure-saml-single-sign-on) |
| CC6.2 | RBAC | [3.1](#31-implement-role-based-access-control) |
| CC6.7 | Encryption | [2.2](#22-configure-document-security) |
| CC7.2 | Audit trails | [4.1](#41-configure-audit-trails) |
| CC7.3 | Compliance features | [4.2](#42-configure-compliance-features) |

### NIST 800-53 Rev 5 Mapping

| Control | DocuSign Control | Guide Section |
|---------|------------------|---------------|
| IA-2 | SSO | [1.1](#11-configure-saml-single-sign-on) |
| IA-2(1) | MFA | [1.2](#12-enforce-multi-factor-authentication) |
| AC-2 | User provisioning | [1.3](#13-configure-user-provisioning) |
| AC-6 | Least privilege | [3.1](#31-implement-role-based-access-control) |
| AU-2 | Audit logging | [4.1](#41-configure-audit-trails) |

---

## Appendix A: Plan Compatibility

| Feature | Personal | Standard | Business Pro | Enterprise |
|---------|----------|----------|--------------|------------|
| SSO | ❌ | ❌ | ❌ | ✅ |
| MFA | Basic | Basic | Basic | ✅ |
| Admin Tools | ❌ | ❌ | ✅ | ✅ |
| Advanced Authentication | ❌ | ❌ | ✅ | ✅ |
| API Access | ❌ | ❌ | ✅ | ✅ |

---

## Appendix B: References

**Official DocuSign Documentation:**
- [Support Center](https://support.docusign.com/s/?language=en_US)
- [Security Settings Guide](https://support.docusign.com/guides/ndse-admin-guide-security-settings)
- [Security Recommendations and Best Practices](https://support.docusign.com/s/document-item?bundleId=ieh1606952453299&topicId=swt1606952443828.html)

**API & Developer Documentation:**
- [eSignature REST API Reference](https://developers.docusign.com/docs/esign-rest-api/reference/)
- [DocuSign Developer Center](https://developers.docusign.com/)

**Compliance Frameworks:**
- SOC 1 Type II, SOC 2 Type II, ISO 27001:2022, ISO 27017, ISO 27018
- PCI DSS v4.0 compliant
- Annual business continuity and disaster recovery testing per ISO 27001 controls

Attestation reports and certificate scopes are distributed by DocuSign under NDA; request them through your account team rather than relying on a public marketing summary.

**Security Incidents:**
- No major public security incidents identified affecting the DocuSign platform directly. DocuSign has been a frequent target of phishing campaigns impersonating the service, but these are social engineering attacks against end users rather than platform compromises.

---

## Changelog

| Date | Version | Maturity | Changes | Author |
|------|---------|----------|---------|--------|
| 2026-12-05 | 0.1.3 | ai-drafted | Link offline monitoring Code Packs for sections 1.1, 1.3, 2.1, 2.2, 2.3, 3.1, 3.2, 4.2. | Codex |
| 2026-08-08 | 0.1.2 | ai-drafted | Structural pass only — Tier 1 sources unreachable (DocuSign support/developer docs render as SPAs and could not be fetched or verified this pass), so no content refresh was possible. Removed Trust Center and marketing security pages from References per the hardening-source standard, added the missing Attack Prevented line to 1.1, and added an Overview verification note flagging console paths and the plan matrix for authenticated re-check. Tier 2 (CIS/DISA/CISA) and Tier 3/4 expert sources not surveyed this pass. | Claude Code (Opus 5) |
| 2026-06-29 | 0.1.1 | ai-drafted | Add cheat-sheet Description and Rationale for all controls | Claude Code (Opus 4.8) |
| 2025-02-05 | 0.1.0 | ai-drafted | Initial guide with SSO, security settings, and admin controls | Claude Code (Opus 4.5) |

---

## Contributing

Found an issue or want to improve this guide?

- **Report outdated information:** [Open an issue](https://github.com/grcengineering/how-to-harden/issues) with tag `content-outdated`
- **Propose new controls:** [Open an issue](https://github.com/grcengineering/how-to-harden/issues) with tag `new-control`
- **Submit improvements:** See [Contributing Guide](/contributing/)
