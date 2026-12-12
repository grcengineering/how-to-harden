# Microsoft Copilot Chat: work-account access source reconciliation

Scoped review on 2026-12-07 against HTH main `33dd829`. The Microsoft 365 Copilot guide previously covered public web grounding, advanced package upload, labeled content and audit activity. It did not cover the effective work-account audience for Copilot Chat. The Copilot Studio guide governs building and publishing agents, not access to Copilot Chat.

| Candidate | Primary evidence | Disposition |
|---|---|---|
| Pinning vs. use | [Pin Copilot Chat](https://learn.microsoft.com/en-us/copilot/microsoft-365/pin-copilot) and [manage Copilot Chat](https://learn.microsoft.com/en-us/copilot/manage-copilot-chat) | 1.3 treats pinning as visibility, not a denial decision. |
| Scoped deployment and broad block | [Manage Copilot Chat](https://learn.microsoft.com/en-us/copilot/manage-copilot-chat) | 1.3 separates scope and tenant-wide block, which includes licensed users. Use controlled work-account observations on covered clients; personal accounts are separate. |
| Teams assignments and migration | [Teams app-centric management](https://learn.microsoft.com/en-us/microsoftteams/app-centric-management) | 1.3 distinguishes unified from separate management and app access from pinning. |
| Managed Edge | [Manage Copilot Chat](https://learn.microsoft.com/en-us/copilot/manage-copilot-chat) | Separate Edge policy from service access. Do not substitute a browser shortcut or broad domain filter for product configuration. |

## Automation and verification limits

Microsoft documents the application assignments and client controls above. An interface for collecting the combined, effective access outcome was not verified in Graph/REST, CLI/PowerShell, Terraform, SDK, native configuration or SIEM documentation. Tenant group membership and application installation alone are not equivalent to effective access. Existing offline monitoring and Copilot audit packs remain mapped to their original controls. Section 1.3 therefore records a manual evidence gap, with expected outcomes by client, rather than adding a misleading Code Pack. No tenant changes, credential use or live access tests occurred.

This is a source-first review of one access boundary, not a whole-product currency or Microsoft Trust Center review. Public assurance material is not evidence for a customer-specific assignment or outcome. No ATT&CK, ATLAS or D3FEND technique was added: the documented issue is a rollout and application entitlement boundary, with no precise taxonomy match verified in this pass.
