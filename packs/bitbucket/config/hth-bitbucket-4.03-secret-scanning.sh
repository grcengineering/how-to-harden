#!/usr/bin/env bash
# HTH Pack Contract: v1
#   control: bitbucket-4.3
#   guide: https://howtoharden.com/guides/bitbucket/#43-scan-for-secrets-in-commits
#   profile: L1
#   mode: mutating
#   requires: Bash; local install requires git-secrets and an approved clone; pipeline requires an approved build image with TruffleHog v3
# Bitbucket Cloud §4.3. Emit pipeline configuration or explicitly install
# locally in the current repository using an already installed git-secrets.
# https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/
# https://github.com/awslabs/git-secrets
set -euo pipefail

# HTH Guide Excerpt: begin cli-secret-scan-pipeline
emit_pipeline() {
  cat <<'BITBUCKET_YAML'
pipelines:
  default:
    - step:
        name: Secret Scan
        script:
          # Use your approved runner image with TruffleHog v3 preinstalled.
          - trufflehog filesystem . --no-verification --no-update --fail --fail-on-scan-errors >/dev/null 2>&1
BITBUCKET_YAML
}
# HTH Guide Excerpt: end cli-secret-scan-pipeline

# HTH Guide Excerpt: begin cli-git-secrets-setup
install_local() {
  [[ $(git rev-parse --is-inside-work-tree) == true ]] || return 2
  git secrets --install
  git secrets --register-aws
  git secrets --add 'PRIVATE KEY'
  git secrets --add 'api[_-]?key'
}
# HTH Guide Excerpt: end cli-git-secrets-setup

case "${1:-emit-pipeline}" in
  emit-pipeline) emit_pipeline ;;
  install-local) install_local ;;
  *) echo "Choose emit-pipeline or install-local" >&2; exit 2 ;;
esac
