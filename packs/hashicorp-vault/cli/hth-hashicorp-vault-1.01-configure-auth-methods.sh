#!/usr/bin/env bash
# HashiCorp Vault §1.1. Use a read-capable session for the intended namespace.
# HTH Pack Contract: v1
#   control: hashicorp-vault-1.1
#   guide: https://howtoharden.com/guides/hashicorp-vault/#11-implement-least-privilege-auth-methods
#   profile: L1
#   mode: mutating
#   requires: Vault CLI, jq, approved namespace and session with read access to auth mounts; optional provisioning requires write access to the selected mount
# The oidc and approle assessments are read-only; provisioning is opt-in.
# https://developer.hashicorp.com/vault/docs/commands/auth/list
set -euo pipefail

# HTH Guide Excerpt: begin cli-configure-oidc
# Optional provisioning on an already enabled mount. Pipe an independently
# reviewed JSON object to stdin. Keep the OIDC secret out of shell arguments.
if [[ ${1:-} == configure-oidc && $# == 1 ]]; then
  exec vault write auth/oidc/config -
fi
# HTH Guide Excerpt: end cli-configure-oidc

# HTH Guide Excerpt: begin cli-configure-approle
# For role configuration, provide the approved role name and pipe its complete
# JSON document to stdin (policies/TTLs/CIDRs or OIDC audience/redirects).
case "${1:-}" in
  configure-approle-role|configure-oidc-role)
    [[ $# == 2 && $2 =~ ^[A-Za-z0-9][A-Za-z0-9_-]*$ ]] || exit 2
    if [[ $1 == configure-approle-role ]]; then mount=approle; else mount=oidc; fi
    exec vault write "auth/$mount/role/$2" -
    ;;
esac
# HTH Guide Excerpt: end cli-configure-approle

# HTH Guide Excerpt: begin cli-monitor-auth
# Usage: bash hth-hashicorp-vault-1.01-configure-auth-methods.sh oidc
# Compare an expected auth type to enabled mounts. This does not prove login,
# root-token revocation, role bindings, or emergency access.
[[ $# == 1 ]] || { echo "Supply one expected auth type" >&2; exit 2; }
case "${1:-}" in
  oidc|approle) expected=$1 ;;
  *) echo "Supply an expected auth type: oidc or approle" >&2; exit 2 ;;
esac
mounts=$(vault auth list -format=json) || { echo "UNKNOWN: cannot read mounts" >&2; exit 2; }
jq -e 'type == "object" and length > 0 and all(.[]; (.type | type) == "string")' \
  <<< "$mounts" >/dev/null || { echo "UNKNOWN: invalid inventory"; exit 2; }
if jq -e --arg expected "$expected" 'any(.[]; .type == $expected)' <<< "$mounts" >/dev/null; then
  echo "PRESENT: expected auth type is enabled"
else
  echo "ABSENT: expected auth type is missing"; exit 1
fi
# HTH Guide Excerpt: end cli-monitor-auth
