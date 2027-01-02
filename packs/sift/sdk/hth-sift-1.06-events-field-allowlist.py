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
import re

log = logging.getLogger("sift.allowlist")
# A removed name is logged only if it looks like a field name. Anything else can
# hold personal data or a line break that forges a log line.
LOGGABLE = re.compile(r"[$A-Za-z0-9_]{1,64}")

# Event -> the only fields it may carry. Use dots for nested fields; a list such
# as $items is checked item by item. An event that is not listed is never sent.
# Names are compared key by key: a key that holds a dot, or is empty, never matches.
NAMED_FIELDS = {
    "$login": {"$user_id", "$session_id", "$login_status"},
    "$create_account": {"$user_id", "$session_id"},
    "$create_order": {
        "$user_id", "$session_id", "$order_id", "$amount", "$currency_code",
        "$billing_address.$country", "$items.$item_id", "$items.$quantity",
    },
}


def split_fields(value, named, path=()):
    """Return (what may be sent, paths of what was removed). Paths are tuples of keys."""
    if isinstance(value, list):
        parts = [split_fields(item, named, path) for item in value]
        return [kept for kept, _ in parts if kept not in (None, {}, [])], set().union(*(d for _, d in parts))
    if isinstance(value, dict):
        kept, dropped = {}, set()
        for name, item in value.items():
            keep, drop = split_fields(item, named, path + (name,))
            dropped |= drop
            if keep not in (None, {}, []):
                kept[name] = keep
        return kept, dropped
    return (value, set()) if path in named else (None, {path})


def track_named(client, event, properties, **options):
    """Use in place of client.track everywhere in your code."""
    if event not in NAMED_FIELDS:
        raise ValueError(f"event {event!r} is not approved for Sift")
    named = {tuple(name.split(".")) for name in NAMED_FIELDS[event]}
    kept, dropped = split_fields(dict(properties), named)
    if dropped:
        # Names only. The removed values must not reach your logs either.
        safe = [p for p in dropped if all(isinstance(k, str) and LOGGABLE.fullmatch(k) for k in p)]
        shown, other = sorted({".".join(p) for p in safe}), len(dropped) - len(safe)
        log.warning("removed unnamed Sift fields from %s: %s", event,
                    ", ".join(shown + ([f"<other> x{other}"] if other else [])))
    return client.track(event, kept, **options)
# HTH Guide Excerpt: end events-field-allowlist


if __name__ == "__main__":
    import os

    import sift

    client = sift.Client(api_key=os.environ["SIFT_API_KEY"])  # use a sandbox key first
    track_named(client, "$login", {
        "$user_id": "test-user-1", "$session_id": "test-session-1", "$login_status": "$success",
    })
