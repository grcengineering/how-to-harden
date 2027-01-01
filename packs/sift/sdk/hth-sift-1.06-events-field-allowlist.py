#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: sift-1.6
#   guide: https://howtoharden.com/guides/sift/#16-send-only-named-fields-to-the-events-api
#   profile: L1
#   mode: mutating
#   requires: Python 3.9+, Sift's official "Sift" Python library, SIFT_API_KEY
# =============================================================================
# HTH Sift Control 1.6: Send Only Named Fields to the Events API
# Profile Level: L1 (Crawl)
# Frameworks: NIST SI-12, AC-4, PT-2
# Client.track(event, properties) in Sift's library (6.2.0, read 2027-01-01):
#   https://github.com/SiftScience/sift-python
# Reserved events and fields: https://developers.sift.com/docs/curl/events-api/overview
# Sift accepts reserved ($) and custom fields alike. No server-side setting that
# rejects unnamed fields was found in its docs, so the filter has to run here.
# =============================================================================

# HTH Guide Excerpt: begin events-field-allowlist
import logging

log = logging.getLogger("sift.allowlist")

# Event -> the only fields it may carry. Use dots for nested fields; a list such
# as $items is checked item by item. An event that is not listed is never sent.
NAMED_FIELDS = {
    "$login": {"$user_id", "$session_id", "$login_status"},
    "$create_account": {"$user_id", "$session_id"},
    "$create_order": {
        "$user_id", "$session_id", "$order_id", "$amount", "$currency_code",
        "$billing_address.$country", "$items.$item_id", "$items.$quantity",
    },
}


def split_fields(value, named, path=""):
    """Return (what may be sent, names of what was removed)."""
    if isinstance(value, list):
        parts = [split_fields(item, named, path) for item in value]
        return [kept for kept, _ in parts if kept not in (None, {}, [])], set().union(*(d for _, d in parts))
    if isinstance(value, dict):
        kept, dropped = {}, set()
        for name, item in value.items():
            keep, drop = split_fields(item, named, f"{path}.{name}" if path else name)
            dropped |= drop
            if keep not in (None, {}, []):
                kept[name] = keep
        return kept, dropped
    return (value, set()) if path in named else (None, {path})


def track_named(client, event, properties, **options):
    """Use in place of client.track everywhere in your code."""
    if event not in NAMED_FIELDS:
        raise ValueError(f"event {event!r} is not approved for Sift")
    kept, dropped = split_fields(dict(properties), NAMED_FIELDS[event])
    if dropped:
        # Names only. The removed values must not reach your logs either.
        log.warning("removed unnamed Sift fields from %s: %s", event, ", ".join(sorted(dropped)))
    return client.track(event, kept, **options)
# HTH Guide Excerpt: end events-field-allowlist


if __name__ == "__main__":
    import os

    import sift

    client = sift.Client(api_key=os.environ["SIFT_API_KEY"])  # use a sandbox key first
    track_named(client, "$login", {
        "$user_id": "test-user-1", "$session_id": "test-session-1", "$login_status": "$success",
    })
