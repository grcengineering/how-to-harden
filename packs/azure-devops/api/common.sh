#!/usr/bin/env bash
# Shared GET transport for the Azure DevOps Services assessment packs.
# Callers choose the Microsoft host and resource. The delegated Entra bearer
# is supplied through a header on stdin, never logged or placed in curl argv.
ado_init() {
  [[ ${AZDO_ORG:-} =~ ^[A-Za-z0-9][A-Za-z0-9-]*$ &&
     ${AZDO_ENTRA_TOKEN:-} =~ ^[A-Za-z0-9._~-]+$ ]] || {
    echo "Set AZDO_ORG and inject a delegated AZDO_ENTRA_TOKEN" >&2; return 2;
  }
}
ado_get() {
  local url=$1
  shift
  printf 'Authorization: Bearer %s\n' "$AZDO_ENTRA_TOKEN" |
    curl -q --proto '=https' --fail --silent --show-error --max-time 60 --header @- --get "$url" "$@"
}
