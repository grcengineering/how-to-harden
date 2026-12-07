#!/usr/bin/env bash
# Print a Vault server configuration fragment to stdout for operator review.
# HTH Pack Contract: v1
#   control: hashicorp-vault-3.1
#   guide: https://howtoharden.com/guides/hashicorp-vault/#31-configure-tls-and-api-security
#   profile: L1
#   mode: read-only
#   requires: Bash, approved advertised API and cluster DNS names (local template output)
# https://developer.hashicorp.com/vault/docs/configuration/listener/tcp
set -euo pipefail

# HTH Guide Excerpt: begin cli-tls-listener
# Supply the advertised API and cluster DNS names. Install the certificate
# files at the listed paths through your approved deployment mechanism.
dns='^[a-zA-Z0-9]([a-zA-Z0-9.-]*[a-zA-Z0-9])?$'
if [[ $# != 2 || ! $1 =~ $dns || ! $2 =~ $dns ]]; then
  echo 'Supply API and cluster DNS names' >&2; exit 2
fi
cat <<VAULT_HCL
listener "tcp" {
  address       = "0.0.0.0:8200"
  tls_cert_file = "/vault/certs/vault.crt"
  tls_key_file  = "/vault/certs/vault.key"
  tls_min_version = "tls12"
  tls_cipher_suites = "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384,TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256"

  # Client certificate verification (L2)
  tls_require_and_verify_client_cert = true
  tls_client_ca_file = "/vault/certs/client-ca.crt"
}

# API address
api_addr = "https://$1:8200"
cluster_addr = "https://$2:8201"
VAULT_HCL
# HTH Guide Excerpt: end cli-tls-listener
