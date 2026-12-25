#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: chatgpt-dots-5.1
#   guide: https://howtoharden.com/guides/chatgpt-dots/#51-keep-dots-out-of-workspaces-and-populations-that-require-residency-ekm-or-zero-retention
#   profile: L3
#   mode: read-only
#   requires: bash; HTH_CONFIRM_US_CODEX_RESIDENCY=yes; reviewed impact on incompatible products
# Source: https://learn.chatgpt.com/docs/enterprise/managed-configuration (fetched 2026-12-20)
# Source: https://learn.chatgpt.com/docs/enterprise/agent-security (fetched 2026-12-20)
# Source: https://learn.chatgpt.com/docs/enterprise/dots-security (fetched 2026-12-20)
# Emits native TOML only. Review and deliver to the documented plane manually.
set -euo pipefail
umask 077
# HTH Guide Excerpt: begin native-requirements
HTH_PROFILE_LEVEL="${HTH_PROFILE_LEVEL:-1}"
[[ "$HTH_PROFILE_LEVEL" =~ ^[1234]$ && "$HTH_PROFILE_LEVEL" -ge 3 ]] || { echo 'This pack requires HTH_PROFILE_LEVEL=3 or higher (1-4)' >&2; exit 2; }
[[ "${HTH_CONFIRM_US_CODEX_RESIDENCY:-}" = yes ]] || { echo 'Set HTH_CONFIRM_US_CODEX_RESIDENCY=yes only for the documented US Codex restriction; enabling enforce_residency in a cloud policy disables Allow local computer access for Work and dots.' >&2; exit 2; }
printf '%s\n' '# requirements.toml; NOT a dots storage-region selector.' '# Enabling enforce_residency in any cloud policy disables Allow local computer access for Work and dots; it does not disable Work Cloud or dots by itself.' 'enforce_residency = "us"'
# HTH Guide Excerpt: end native-requirements
