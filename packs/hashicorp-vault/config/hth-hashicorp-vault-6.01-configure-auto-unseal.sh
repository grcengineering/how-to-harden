#!/usr/bin/env bash
# Print a Vault server configuration fragment to stdout for operator review.
# HTH Pack Contract: v1
#   control: hashicorp-vault-6.1
#   guide: https://howtoharden.com/guides/hashicorp-vault/#61-configure-auto-unseal
#   profile: L2
#   mode: read-only
#   requires: Bash, selected cloud seal provider (local template output)
# https://developer.hashicorp.com/vault/docs/configuration/seal
set -euo pipefail

# HTH Guide Excerpt: begin cli-auto-unseal
# Print exactly one example stanza. Supply identity via the cloud runtime.
case "${1:-}" in
  awskms)
    cat <<'VAULT_HCL'
seal "awskms" {
  region     = "us-east-1"
  kms_key_id = "alias/vault-unseal-key"
}
VAULT_HCL
    ;;
  azurekeyvault)
    cat <<'VAULT_HCL'
seal "azurekeyvault" {
  tenant_id      = "your-tenant-id"
  client_id      = "your-client-id"
  vault_name     = "vault-unseal"
  key_name       = "vault-key"
}
VAULT_HCL
    ;;
  gcpckms)
    cat <<'VAULT_HCL'
seal "gcpckms" {
  project     = "your-project"
  region      = "us-east1"
  key_ring    = "vault"
  crypto_key  = "unseal"
}
VAULT_HCL
    ;;
  *) echo "Select awskms, azurekeyvault, or gcpckms" >&2; exit 2 ;;
esac
# HTH Guide Excerpt: end cli-auto-unseal
