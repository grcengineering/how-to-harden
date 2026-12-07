#!/usr/bin/env bash
# Docker Hub §2.4. Docker Buildx inspects the immutable manifest. Sigstore verifies its signer.
# HTH Pack Contract: v1
#   control: dockerhub-2.4
#   guide: https://howtoharden.com/guides/dockerhub/#24-verify-images-with-cosignsigstore
#   profile: L2
#   mode: read-only
#   requires: Docker Buildx, Cosign, registry read access, approved digest-qualified reference, signer and issuer
# https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/
# https://docs.sigstore.dev/cosign/verifying/verify/
set -euo pipefail

# HTH Guide Excerpt: begin cli-cosign-image-verification
# Supply the approved docker.io repository@digest, exact certificate identity
# and HTTPS OIDC issuer from your release policy, independently of the image.
if [[ $# != 3 || ! $1 =~ ^docker\.io/([a-z0-9]+([._-]+[a-z0-9]+)*/)+[a-z0-9]+([._-]+[a-z0-9]+)*@sha256:[a-f0-9]{64}$ ||
      -z $2 || $2 == -* || $2 =~ [[:space:][:cntrl:]] || ! $3 =~ ^https://[a-zA-Z0-9.-]+(/[a-zA-Z0-9._/-]*)?$ ]]; then
  echo 'Usage: supply docker.io/namespace/image@sha256:DIGEST, exact signer, and HTTPS issuer' >&2
  exit 2
fi
docker buildx imagetools inspect "$1" >/dev/null
cosign verify --certificate-identity "$2" --certificate-oidc-issuer "$3" "$1" >/dev/null
echo 'Signature verified for the supplied digest, signer and issuer.'
# HTH Guide Excerpt: end cli-cosign-image-verification
