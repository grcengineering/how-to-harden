---
layout: guide
title: "LastPass Business Hardening Guide"
vendor: "LastPass"
slug: "lastpass"
tier: "2"
category: "Identity"
description: "Enterprise password manager hardening for LastPass Business including MFA policies, admin controls, and security dashboard"
version: "0.1.3"
maturity: ["ai-drafted"]
last_updated: "2026-12-06"
---

## Overview

LastPass is a widely-deployed enterprise password manager protecting credentials for **millions of users** across businesses worldwide. As a central vault for sensitive credentials, API keys, and secure notes, LastPass security configurations directly impact credential hygiene and breach prevention. Following the 2022 security incidents, proper hardening has become critical for organizations continuing to use the platform.

### Intended Audience
- Security engineers managing password management
- IT administrators configuring LastPass Business
- GRC professionals assessing credential security
- Third-party risk managers evaluating password managers

### How to Use This Guide
- **L1 (Crawl):** Essential controls for all organizations
- **L2 (Walk):** Enhanced controls for security-sensitive environments
- **L3 (Run):** Strictest controls for regulated industries

### Scope
This guide covers LastPass Business admin policies, MFA configuration, security dashboard utilization, and integration security.

> **Currency-review scope limitation (2026-08).** During this revision, LastPass's primary Tier 1 documentation host (`support.lastpass.com`) **could not be reached for verification** — automated fetching failed on a TLS certificate-chain error, and a real-browser render also timed out. The only LastPass-owned source verified in this pass was `blog.lastpass.com`. Console paths, policy names, and settings in this guide that derive from the support site therefore carry the currency of the previous revision and were **not** re-verified against current vendor documentation. Verify them manually against the admin console before relying on them, and treat any discrepancy as the guide being stale rather than the console being wrong.

---

## Table of Contents

1. [Authentication & MFA](#1-authentication--mfa)
2. [Admin Policies](#2-admin-policies)
3. [Security Dashboard](#3-security-dashboard)
4. [Monitoring & Compliance](#4-monitoring--compliance)
5. [Compliance Quick Reference](#5-compliance-quick-reference)

---

## 1. Authentication & MFA

### 1.1 Require Multi-Factor Authentication

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.5 |
| NIST 800-53 | IA-2(1) |

#### Description
Require MFA for all users accessing their LastPass vault.

#### Rationale
**Why This Matters:**
- Password vault contains all stored credentials
- MFA prevents unauthorized access from stolen master passwords
- CISA recommends FIDO2-based MFA as gold standard
- The 2022 incidents demonstrated that encrypted vault data can leave the platform; a master password alone is a single point of failure for everything stored inside

**Attack Prevented:** Account takeover from a stolen or cracked master password, credential stuffing, phishing of a password-only login, SIM-swap against weaker second factors

#### ClickOps Implementation

**Step 1: Enable MFA Policy**
1. Navigate to: **Admin Dashboard** → **Settings** → **Policies**
2. Search for **Require Multi-Factor Authentication**
3. Enable the policy
4. Configure settings:
   - Apply to all users
   - No exceptions for admin accounts

**Step 2: Configure Allowed MFA Methods**
1. Navigate to: **Policies** → Search for **multifactor**
2. Configure allowed methods:
   - **LastPass Authenticator:** Push notifications (recommended)
   - **FIDO2/WebAuthn:** Hardware keys (most secure)
   - **Google Authenticator:** TOTP app
   - **YubiKey:** Hardware token
3. Disable less secure methods if possible:
   - SMS (vulnerable to SIM swap)
   - Email (vulnerable to account compromise)

**Step 3: Set MFA Prompting Frequency**
1. Configure how often MFA is required:
   - **Every login:** Most secure
   - **Every 30 days:** Balanced
   - **Trust device:** Least secure
2. For L2/L3, require MFA at every login

**Time to Complete:** ~20 minutes

#### Code Implementation

{% include pack-code.html vendor="lastpass" section="1.1" %}

---

### 1.2 Configure SSO Integration

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 6.3, 12.5 |
| NIST 800-53 | IA-2, IA-8 |

#### Description
Integrate LastPass with your identity provider for centralized authentication.

#### Rationale
**Why This Matters:**
- Centralizing authentication in your corporate IdP enforces consistent MFA, conditional access, and password policy across every LastPass login
- Directory sync automatically deprovisions departed employees, eliminating orphaned vault accounts that retain access to stored credentials
- Federation removes standalone LastPass logins that bypass IdP session controls and are harder to monitor and revoke
- A single IdP control plane gives security teams one place to instantly cut a compromised user off from every stored secret

**Attack Prevented:** Orphaned-account access, credential sprawl, inconsistent MFA enforcement, slow offboarding

#### ClickOps Implementation

**Step 1: Configure Federated Login**
1. Navigate to: **Admin Dashboard** → **Settings** → **Federated Login**
2. Select identity provider:
   - Active Directory
   - Microsoft Entra ID
   - Google Workspace
   - Okta

**Step 2: Configure Directory Sync**
1. Install LastPass AD Connector (for on-prem)
2. Or configure cloud directory sync
3. Configure sync settings:
   - User provisioning
   - Group synchronization
   - Automatic deprovisioning

**Step 3: Test and Enable**
1. Test with pilot group
2. Verify SSO authentication
3. Roll out to organization

---

### 1.3 Configure Trusted Devices

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 13.7 |
| NIST 800-53 | AC-17 |

#### Description
Configure trusted device policies to control vault access.

#### Rationale
**Why This Matters:**
- Limiting the number and duration of trusted devices shrinks the window where a stolen or unmanaged device can silently unlock the vault
- Requiring periodic re-verification forces a fresh authentication if a device is later lost, sold, or compromised
- Restricting trust to managed or corporate devices keeps the vault off personal and unknown endpoints that lack EDR and patching
- Without device controls, a single remembered device becomes a standing bypass around MFA

**Attack Prevented:** Stolen-device vault access, MFA bypass via remembered devices, access from unmanaged endpoints

#### ClickOps Implementation

**Step 1: Configure Device Trust Policy**
1. Navigate to: **Policies** → Search for **trusted device**
2. Configure:
   - Maximum trusted devices per user
   - Device trust duration
   - Require re-verification period

**Step 2: Configure Device Restrictions**
1. Consider restricting to:
   - Managed devices only
   - Specific OS versions
   - Corporate networks only (L3)

#### Code Implementation

{% include pack-code.html vendor="lastpass" section="1.3" %}

---

## 2. Admin Policies

### 2.1 Enable Master Password Requirements

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 5.2 |
| NIST 800-53 | IA-5 |

#### Description
Configure master password requirements for all LastPass users.

#### Rationale
**Why This Matters:**
- The master password is the root secret that decrypts every credential in a user's vault — its strength alone determines vault security
- Long, high-complexity master passwords resist brute-force and dictionary attacks against exfiltrated, encrypted vault backups
- High PBKDF2 iteration counts dramatically raise the cost of offline cracking if encrypted vault data is ever stolen
- Blocking master passwords that contain the account email prevents trivially guessable root secrets

**Attack Prevented:** Offline vault cracking, brute-force, dictionary attacks, weak-master-password compromise

#### ClickOps Implementation

**Step 1: Configure Password Policy**
1. Navigate to: **Admin Dashboard** → **Settings** → **Policies**
2. Search for **master password**
3. Configure requirements:
   - **Minimum length:** 16+ characters (critical for vault security)
   - **Require complexity:** Mixed case, numbers, symbols
   - **Password iterations:** 600,000+ (PBKDF2)
4. Enable **Prevent master password from containing account email**

**Step 2: Configure Password Change Requirements**
1. Optionally require periodic password changes
2. Modern guidance suggests strong passwords without forced rotation
3. Require change if compromise suspected

#### Code Implementation

{% include pack-code.html vendor="lastpass" section="2.1" %}

---

### 2.2 Configure Sharing Restrictions

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.3 |
| NIST 800-53 | AC-3 |

#### Description
Control how credentials can be shared within and outside the organization.

#### Rationale
**Why This Matters:**
- Uncontrolled sharing lets corporate credentials leak into personal vaults and to external parties outside organizational control
- Hiding passwords on shared items lets a user use a credential without ever seeing or copying the plaintext secret
- Restricting external sharing prevents exfiltration of credentials to accounts the organization cannot audit or revoke
- Tight emergency-access controls stop sharing features from becoming a backdoor around normal access reviews

**Attack Prevented:** Credential exfiltration, data leakage to personal and external accounts, insider misuse, unauthorized secret disclosure

#### ClickOps Implementation

**Step 1: Configure Sharing Policies**
1. Navigate to: **Policies** → Search for **sharing**
2. Enable the policy LastPass names **Prohibit Sharing Except for Shared Folders** — this forces every credential handoff through an administered shared folder, where membership is visible and revocable, instead of through ad-hoc user-to-user shares that leave no manageable record
3. Configure the remaining sharing settings:
   - **Sharing with personal accounts:** Disable or restrict
   - **Sharing outside organization:** Disable (L2) or require approval
   - **Hide passwords:** Enable to prevent viewing shared passwords

**Step 2: Configure Emergency Access**
1. Navigate to: **Policies** → Search for **emergency access**
2. Configure:
   - Allow/disallow emergency access
   - Set wait period (if allowed)
   - Require admin approval

#### Code Implementation

{% include pack-code.html vendor="lastpass" section="2.2" %}

---

### 2.3 Restrict Personal Account Linking

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 3.3 |
| NIST 800-53 | AC-3 |

#### Description
Prevent users from linking personal LastPass accounts to business accounts.

#### Rationale
**Why This Matters:**
- Account linking lets business credentials flow into personal vaults that the organization cannot monitor, audit, or wipe
- Personal accounts often have weaker master passwords and MFA, lowering the security of any business secrets copied into them
- Blocking linking keeps a clean boundary so offboarding fully removes a user's access to corporate credentials
- Prevents shadow copies of sensitive secrets persisting on personal devices after an employee leaves

**Attack Prevented:** Data exfiltration to personal vaults, persistent access after offboarding, audit evasion

> **Vendor conflict — LastPass recommends the opposite; this guide does not follow it.** LastPass's own admin-policy guidance recommends **allowing** users to link a personal account, on the adoption argument that a user who can keep personal credentials in the same client is less likely to store corporate secrets in an unmanaged browser or personal password manager. That is a real usability benefit and a real shadow-IT reduction, and it is why the vendor's default position is permissive.
>
> **This guide keeps the stricter position — prohibit linking — because of the risk delta:** a linked personal vault is a destination the organization cannot audit, cannot wipe, and cannot reach at offboarding. Credentials that cross that boundary leave the administered estate permanently, and the linkage survives on the user's personal devices after their corporate account is deprovisioned. The vendor's argument optimizes for adoption; this guide optimizes for containment.
>
> **If you follow the vendor's position instead,** treat it as an accepted risk with compensating controls: keep [2.2](#22-configure-sharing-restrictions) sharing restrictions tight so business records cannot be shared into the personal vault, monitor the activity log for linkage events, and document the acceptance. Source for the vendor position: [Three LastPass Admin Policies to Enable Today](https://blog.lastpass.com/posts/three-lastpass-admin-policies-to-enable-today).

#### ClickOps Implementation

**Step 1: Configure Linking Policy**
1. Navigate to: **Policies** → Search for **personal account**
2. Enable **Prohibit linking personal accounts**
3. This prevents data migration between personal and business vaults

**Step 2: Communicate Policy**
1. Notify users of restriction
2. Provide guidance for separate account management
3. Document approved workflows
4. Provide a sanctioned alternative for personal credential storage so the restriction does not simply push users to an unmanaged tool — this is the risk LastPass's permissive guidance is aimed at

---

### 2.4 Configure Admin Permission Levels

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 5.4 |
| NIST 800-53 | AC-6(1) |

#### Description
Implement least privilege for LastPass administration.

#### Rationale
**Why This Matters:**
- Admin roles can change policies, reset users, and reach shared folders — over-provisioned admins massively expand the blast radius of any compromise
- Limiting Super Admins to a few essential personnel reduces the number of accounts whose takeover can disable security controls org-wide
- Scoping helpdesk staff to password resets only keeps routine support roles from holding policy-altering power
- Quarterly access reviews catch privilege creep and strip standing admin rights from users who no longer need them

**Attack Prevented:** Privilege escalation, admin account takeover, insider abuse, blast-radius expansion

#### ClickOps Implementation

**Step 1: Review Admin Roles**
1. Navigate to: **Admin Dashboard** → **Users**
2. Review available permission levels:
   - **Super Admin:** Full access (limit to 2-3)
   - **Admin:** User and policy management
   - **Helpdesk Admin:** Password resets only
   - **User:** Standard access

**Step 2: Assign Minimum Roles**
1. Reserve Super Admin for essential personnel
2. Use Helpdesk Admin for Tier 1 support
3. Document admin assignments

**Step 3: Regular Access Review**
1. Quarterly review of admin access
2. Remove unnecessary privileges
3. Document changes

#### Code Implementation

{% include pack-code.html vendor="lastpass" section="2.4" %}

---

## 3. Security Dashboard

### 3.1 Monitor Security Score

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 4.1 |
| NIST 800-53 | SI-4 |

#### Description
Use the Security Dashboard to monitor organization password health.

#### Rationale
**Why This Matters:**
- Continuous visibility into weak, reused, and old passwords surfaces the credential-hygiene gaps attackers exploit first
- MFA-adoption metrics reveal which users are still exposed to single-factor compromise so they can be remediated
- Tracking the score over time turns password hygiene into a measurable, accountable program rather than a one-time cleanup
- Spotting weak master passwords early reduces the chance that an exfiltrated vault can be cracked offline

**Attack Prevented:** Credential stuffing, password-reuse exploitation, undetected weak-credential exposure

#### ClickOps Implementation

**Step 1: Access Security Dashboard**
1. Navigate to: **Admin Dashboard** → **Reporting** → **Security Dashboard**
2. Review overall security score
3. Identify areas for improvement

**Step 2: Review Key Metrics**
1. Monitor:
   - **Master password strength:** Organization average
   - **Reused passwords:** Number of duplicates
   - **Weak passwords:** Below strength threshold
   - **Old passwords:** Not changed in 90+ days
   - **MFA adoption:** Percentage enrolled

**Step 3: Set Improvement Targets**
1. Establish security score targets
2. Create remediation plan for weak areas
3. Track progress over time

---

### 3.2 Enable Dark Web Monitoring

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 16.4 |
| NIST 800-53 | SI-4 |

#### Description
Enable dark web monitoring to detect compromised credentials.

#### Rationale
**Why This Matters:**
- Early detection of leaked credentials lets you rotate them before attackers use them for account takeover
- Breaches at third-party sites expose reused passwords; monitoring flags which stored credentials need immediate change
- Tying alerts to a defined response process turns a breach signal into fast, repeatable remediation
- Shrinking the gap between a credential being exposed and being rotated limits attacker dwell time

**Attack Prevented:** Credential stuffing, account takeover via leaked passwords, reuse-based compromise

#### ClickOps Implementation

**Step 1: Enable Monitoring**
1. Navigate to: **Policies** → Search for **dark web monitoring**
2. Enable **Dark Web Monitoring** for business accounts

**Step 2: Configure Alerts**
1. Configure notification recipients
2. Set up incident response procedures
3. Document credential rotation process

**Step 3: Respond to Alerts**
1. When credential detected, immediately rotate
2. Investigate how credential was compromised
3. Update security awareness training

---

### 3.3 Audit Weak and Reused Passwords

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 5.2 |
| NIST 800-53 | IA-5 |

#### Description
Regularly audit and remediate weak and reused passwords.

#### Rationale
**Why This Matters:**
- Reused passwords let a single breached site cascade into compromise of every account sharing that credential
- Weak passwords are quickly defeated by automated guessing and brute-force tooling
- Proactive auditing and user notification drives remediation before attackers find the same weaknesses
- Deadlines and follow-up enforcement prevent known-bad credentials from lingering indefinitely

**Attack Prevented:** Credential stuffing, password-reuse cascade, brute-force cracking

#### ClickOps Implementation

**Step 1: Generate Report**
1. Navigate to: **Reporting** → **Security Reports**
2. Generate weak password report
3. Generate reused password report

**Step 2: Notify Users**
1. Send notifications to affected users
2. Provide password change guidance
3. Set remediation deadline

**Step 3: Track Remediation**
1. Monitor Security Dashboard for improvements
2. Follow up with non-compliant users
3. Consider policy enforcement

---

## 4. Monitoring & Compliance

### 4.1 Configure Audit Logging

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 8.2 |
| NIST 800-53 | AU-2 |

#### Description
Enable and review audit logs for security events.

#### Rationale
**Why This Matters:**
- Audit logs provide the forensic record needed to detect, investigate, and scope a credential compromise
- Monitoring failed logins and emergency-access requests surfaces brute-force and unauthorized-access attempts in progress
- Exporting to a SIEM enables correlation with other signals and retention beyond the platform's native defaults
- Logging admin and sharing actions creates accountability and detects insider misuse or policy tampering

**Attack Prevented:** Undetected breach, insider misuse, audit gaps, delayed incident response

#### ClickOps Implementation

**Step 1: Access Audit Logs**
1. Navigate to: **Admin Dashboard** → **Reporting** → **Activity Log**
2. Review logged events:
   - Login attempts
   - Password changes
   - Sharing activity
   - Admin actions

**Step 2: Export Logs**
1. Export logs for retention
2. Configure SIEM integration if available
3. Set up automated exports

**Key Events to Monitor:**
- Failed login attempts (brute force)
- Master password changes
- Emergency access requests
- Sharing to external users
- Admin privilege changes

---

### 4.2 Configure Login Alerts

**Profile Level:** L1 (Crawl)

| Framework | Control |
|-----------|---------|
| CIS Controls | 8.11 |
| NIST 800-53 | SI-4 |

#### Description
Enable alerts for suspicious login activity.

#### Rationale
**Why This Matters:**
- Alerts on new-device, new-location, and failed logins give early warning of account-takeover attempts
- Notifying on master-password changes flags an attacker attempting to lock out the legitimate owner
- Real-time delivery lets security teams respond while an intrusion is still in progress rather than after the fact
- Escalation paths ensure critical authentication anomalies are not lost in routine notification noise

**Attack Prevented:** Account takeover, credential theft, brute-force login attempts, unauthorized access

#### ClickOps Implementation

**Step 1: Configure Alert Policies**
1. Navigate to: **Policies** → Search for **alerts**
2. Enable relevant alerts:
   - Login from new device
   - Login from new location
   - Failed login attempts
   - Master password change

**Step 2: Configure Notification**
1. Set notification recipients
2. Configure escalation for critical alerts
3. Test alert delivery

#### Code Implementation

{% include pack-code.html vendor="lastpass" section="4.2" %}

---

### 4.3 Implement Geofencing

**Profile Level:** L2 (Walk)

| Framework | Control |
|-----------|---------|
| CIS Controls | 13.5 |
| NIST 800-53 | AC-17 |

#### Description
Restrict LastPass access based on geographic location.

#### Rationale
**Why This Matters:**
- Blocking access from countries where you have no users removes a large swath of automated attack traffic
- Geographic anomalies are a strong signal of credential theft, since stolen credentials are often used from unexpected regions
- Pairing location violations with step-up MFA or admin alerts adds defense in depth without fully trusting geography
- Reduces exposure to credential-stuffing and brute-force campaigns originating from high-risk regions

**Attack Prevented:** Credential stuffing from foreign infrastructure, account takeover from anomalous locations, automated attack traffic

#### ClickOps Implementation

**Step 1: Configure Geofencing**
1. Navigate to: **Policies** → Search for **geofencing**
2. Configure allowed countries/regions
3. Configure blocked countries

**Step 2: Configure Response**
1. Set action for violations:
   - Block access
   - Require additional MFA
   - Alert administrators

**Security Note:** Location spoofing can bypass geofencing. Use in combination with other controls, not as sole protection.

---

## 5. Compliance Quick Reference

### SOC 2 Trust Services Criteria Mapping

| Control ID | LastPass Control | Guide Section |
|-----------|------------------|---------------|
| CC6.1 | MFA enforcement | [1.1](#11-require-multi-factor-authentication) |
| CC6.1 | Master password policy | [2.1](#21-enable-master-password-requirements) |
| CC6.2 | Admin roles | [2.4](#24-configure-admin-permission-levels) |
| CC6.6 | Sharing restrictions | [2.2](#22-configure-sharing-restrictions) |
| CC7.2 | Audit logging | [4.1](#41-configure-audit-logging) |

### NIST 800-53 Rev 5 Mapping

| Control | LastPass Control | Guide Section |
|---------|------------------|---------------|
| IA-2(1) | MFA | [1.1](#11-require-multi-factor-authentication) |
| IA-5 | Password policy | [2.1](#21-enable-master-password-requirements) |
| AC-3 | Sharing controls | [2.2](#22-configure-sharing-restrictions) |
| AC-6(1) | Least privilege | [2.4](#24-configure-admin-permission-levels) |
| AU-2 | Audit logging | [4.1](#41-configure-audit-logging) |

---

## Appendix A: Plan Compatibility

| Feature | Teams | Business | Enterprise |
|---------|-------|----------|------------|
| MFA | Basic | ✅ | ✅ |
| Admin Policies | Limited | 100+ | 100+ |
| Directory Sync | ❌ | ✅ | ✅ |
| Federated Login | ❌ | ❌ | ✅ |
| Security Dashboard | Basic | ✅ | ✅ |
| Dark Web Monitoring | ❌ | ✅ | ✅ |
| Advanced Reporting | ❌ | ✅ | ✅ |

---

## Appendix B: Post-Breach Considerations

Following the 2022 LastPass security incidents, consider:

1. **Assess Risk:** Determine if your vault data was affected
2. **Rotate Credentials:** Change all stored passwords, especially for critical systems
3. **Increase Master Password Strength:** Use 16+ character passwords
4. **Increase Iterations:** Ensure PBKDF2 iterations are 600,000+
5. **Enable MFA:** If not already enabled
6. **Consider Alternatives:** Evaluate if LastPass meets your risk tolerance

---

## Appendix C: References

**Official LastPass Documentation:**
- [Three Admin Policies to Enable Today](https://blog.lastpass.com/posts/three-lastpass-admin-policies-to-enable-today)
- [How to Enforce Strong Password Policies](https://blog.lastpass.com/posts/how-to-enforce-strong-password-policies)
- [How to Set Up Multi-Factor Authentication](https://blog.lastpass.com/posts/how-to-set-up-multi-factor-authentication-to-protect-your-business)
- [LastPass Support](https://support.lastpass.com/) *(host unverifiable to automated tooling as of 2026-08 — TLS/rendering issues; verify manually)*
- [Admin Best Practices](https://support.lastpass.com/s/document-item?language=en_US&bundleId=lastpass&topicId=LastPass/admin_best_practices.html) *(host unverifiable to automated tooling as of 2026-08 — TLS/rendering issues; verify manually)*
- [Enable MFA for Admins](https://support.lastpass.com/s/document-item?language=en_US&bundleId=lastpass&topicId=LastPass/Enable_Multifactor_Authentication_Admins.html) *(host unverifiable to automated tooling as of 2026-08 — TLS/rendering issues; verify manually)*

**API & Developer Resources:**
- [LastPass Enterprise API](https://support.lastpass.com/s/document-item?language=en_US&bundleId=lastpass&topicId=LastPass/api_enterprise.html) *(host unverifiable to automated tooling as of 2026-08 — TLS/rendering issues; verify manually)*

**Compliance Frameworks:**
- SOC 2 Type II, SOC 3, ISO 27001, ISO 27701, BSI C5, FIDO2 Server Certified

**Security Incidents:**
- **August 2022:** Threat actor compromised a developer's laptop, gaining access to LastPass's development environment and stealing source code and internal system secrets.
- **November-December 2022:** Using information from the first breach, the attacker targeted a DevOps engineer's home computer via a third-party media software vulnerability, installed a keylogger, captured credentials, and exfiltrated encrypted customer vault backups along with unencrypted metadata (website URLs, email addresses, billing info). See [Appendix B](#appendix-b-post-breach-considerations) for remediation guidance.
- **March 2023:** Investigation confirmed no threat actor activity since October 2022. LastPass increased PBKDF2 iterations and implemented additional security controls.
- **2025:** Federal investigators linked approximately $150M in cryptocurrency theft to credentials stolen in the 2022 LastPass breach.

---

## Changelog

| Date | Version | Maturity | Changes | Author |
|------|---------|----------|---------|--------|
| 2026-12-06 | 0.1.3 | ai-drafted | Link offline monitoring Code Packs for sections 1.1, 1.3, 2.1, 2.2, 2.4, 4.2. | Codex |
| 2026-08-08 | 0.1.2 | ai-drafted | Document the vendor conflict in 2.3 (LastPass recommends allowing personal account linking; this guide keeps the stricter prohibition, with the risk delta and a compatibility path); name the literal "Prohibit Sharing Except for Shared Folders" policy in 2.2; add missing Attack Prevented line to 1.1; record the Tier 1 source-unreachability scope limitation in the Overview; annotate support.lastpass.com references as manually-verifiable-only; drop Trust Center, Compliance Center, and marketing references | Claude Code (Opus 5) |
| 2026-06-29 | 0.1.1 | ai-drafted | Add cheat-sheet Description and Rationale for all controls | Claude Code (Opus 4.8) |
| 2025-02-05 | 0.1.0 | ai-drafted | Initial guide with MFA, policies, and security dashboard | Claude Code (Opus 4.5) |

**Source coverage note:** This revision is a **limited-scope** pass. LastPass's primary Tier 1 documentation host was unreachable to verification tooling (see the scope limitation in the Overview); only `blog.lastpass.com` was verified. **No Tier 2 benchmark coverage was confirmed** for LastPass (no CIS Benchmark, DISA STIG, or CISA SCuBA baseline located for this product). Tier 3/4 independent research was **not surveyed** for this revision.

---

## Contributing

Found an issue or want to improve this guide?

- **Report outdated information:** [Open an issue](https://github.com/grcengineering/how-to-harden/issues) with tag `content-outdated`
- **Propose new controls:** [Open an issue](https://github.com/grcengineering/how-to-harden/issues) with tag `new-control`
- **Submit improvements:** See [Contributing Guide](/contributing/)
