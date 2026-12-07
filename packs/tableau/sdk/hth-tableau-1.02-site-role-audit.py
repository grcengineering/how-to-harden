#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: tableau-1.2
#   guide: https://howtoharden.com/guides/tableau/#12-implement-site-roles
#   profile: L1
#   mode: read-only
#   requires: tableauserverclient, TABLEAU_SERVER, TABLEAU_SITE, TABLEAU_PAT_NAME and TABLEAU_PAT_SECRET (site user inventory), MAX_ADMINS
# Dependencies: tableau/server-client-python (tableauserverclient).
# https://tableau.github.io/server-client-python/docs/api-ref
import os
import sys
from urllib.parse import urlsplit

import tableauserverclient as TSC
from collections import Counter

# HTH Guide Excerpt: begin api-audit-site-roles
def audit(server, maximum):
    if maximum < 0:
        raise ValueError("invalid threshold")
    roles = Counter()
    for user in TSC.Pager(server.users):
        if not user.site_role:
            raise ValueError("missing site role")
        roles[user.site_role] += 1
    if not roles:
        raise ValueError("empty site inventory")
    for role, count in sorted(roles.items()):
        print(f"{role}: {count}")
    admins = sum(roles[role] for role in ("ServerAdministrator", "SiteAdministratorCreator", "SiteAdministratorExplorer"))
    print(f"Site administrative roles: {admins}, maximum: {maximum}")
    return int(admins > maximum)
# HTH Guide Excerpt: end api-audit-site-roles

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
            sys.exit(audit(server, int(os.environ.get("MAX_ADMINS", "3"))))
    except Exception:
        print("UNKNOWN: incomplete site evidence or session failure", file=sys.stderr)
        sys.exit(2)
