#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-3.2
#   guide: https://howtoharden.com/guides/sift/#32-verify-decision-webhook-signatures
#   profile: L1
#   mode: read-only
#   requires: Python 3.10+, the webhook signature key from the Sift Console
# =============================================================================
# HTH Sift Control 3.2: Verify Decision Webhook Signatures
# Profile Level: L1 (Crawl)
# Frameworks: NIST SC-8, SI-10, IA-9
# Header name and "prefer SHA-256" (read 2027-01-01):
#   https://developers.sift.com/docs (Decision Webhooks, "Authentication")
# Value format "sha256=" + hex HMAC of the body, from Sift's own Java library:
#   https://github.com/SiftScience/sift-java
# =============================================================================

# HTH Guide Excerpt: begin verify-webhook-signature
import hashlib
import hmac


def is_from_sift(raw_body: bytes, signature_header: str | None, key: str) -> bool:
    """Check X-Sift-Science-Signature against the exact bytes received."""
    if not key or not signature_header:
        return False
    # Accept SHA-256 only. A "sha1=" value is refused, so nobody can downgrade you.
    expected = "sha256=" + hmac.new(key.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), signature_header.strip().encode())


# In your handler, before parsing the JSON or changing any account:
#   if not is_from_sift(request.body, request.headers.get("X-Sift-Science-Signature"), key):
#       return 401
# HTH Guide Excerpt: end verify-webhook-signature


if __name__ == "__main__":
    import os
    import sys

    # Offline check of a saved delivery: script.py body-file signature-header
    with open(sys.argv[1], "rb") as body:
        valid = is_from_sift(body.read(), sys.argv[2], os.environ["SIFT_WEBHOOK_KEY"])
    print("valid" if valid else "invalid")
    sys.exit(0 if valid else 1)
