#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: tableau-3.2
#   guide: https://howtoharden.com/guides/tableau/#32-embedding-security
#   profile: L2
#   mode: read-only
#   requires: tableauserverclient, requests, TABLEAU_SERVER, TABLEAU_SITE, TABLEAU_PAT_NAME and TABLEAU_PAT_SECRET (site administrator)
# Dependencies: tableau/server-client-python (tableauserverclient).
# https://tableau.github.io/server-client-python/docs/api-ref
import os
import sys
from urllib.parse import urlsplit

import tableauserverclient as TSC
import xml.etree.ElementTree as ET
import requests

# HTH Guide Excerpt: begin api-audit-connected-apps
# Use the SDK's site session for the documented direct-trust REST resource.
# https://help.tableau.com/current/api/rest_api/en-us/REST/rest_api_ref_connected_app.htm
def assess(xml):
    root = ET.fromstring(xml)
    apps = root.find("{*}connectedApplications")
    if apps is None:
        raise ValueError("missing connected app inventory")
    unrestricted = empty = 0
    for app in apps.findall("{*}connectedApplication"):
        enabled = app.findtext("{*}enabled")
        if enabled == "false":
            continue
        mode = app.findtext("{*}unrestrictedEmbedding")
        if enabled != "true" or mode not in {"true", "false"}:
            raise ValueError("missing or unknown policy")
        unrestricted += mode == "true"
        empty += mode == "false" and not (app.findtext("{*}domainSafelist") or "").strip()
    print(f"Unrestricted enabled apps: {unrestricted}; restricted apps with empty domain list: {empty}")
    # An empty restricted list blocks embedding. Report it separately for availability review.
    return int(bool(unrestricted))
# HTH Guide Excerpt: end api-audit-connected-apps


# HTH Guide Excerpt: begin api-read-connected-apps
def audit(server):
    url = f"{server.server_address}/api/{server.version}/sites/{server.site_id}/connected-apps/direct-trust"
    response = requests.get(url, headers={"X-Tableau-Auth": server.auth_token, "Accept": "application/xml"},
                            timeout=30, allow_redirects=False)
    if response.status_code != 200:
        raise ValueError("cannot read direct-trust inventory")
    return assess(response.content)
# HTH Guide Excerpt: end api-read-connected-apps

if __name__ == "__main__":
    try:
        host = os.environ["TABLEAU_SERVER"].rstrip("/")
        parsed = urlsplit(host)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("expected an approved HTTPS server")
        server = TSC.Server(host)
        server.version = os.environ.get("TABLEAU_API_VERSION", "3.26")
        auth = TSC.PersonalAccessTokenAuth(os.environ["TABLEAU_PAT_NAME"], os.environ["TABLEAU_PAT_SECRET"],
                                           site_id=os.environ.get("TABLEAU_SITE", ""))
        with server.auth.sign_in(auth):
            sys.exit(audit(server))
    except Exception:
        print("UNKNOWN: incomplete site evidence or session failure", file=sys.stderr)
        sys.exit(2)
