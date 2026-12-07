#!/usr/bin/env python3
# HTH Pack Contract: v1
#   control: tableau-3.1
#   guide: https://howtoharden.com/guides/tableau/#31-workbook-protection
#   profile: L1
#   mode: read-only
#   requires: tableauserverclient, TABLEAU_SERVER, TABLEAU_SITE, TABLEAU_PAT_NAME and TABLEAU_PAT_SECRET (site projects, groups and permissions)
# Dependencies: tableau/server-client-python (tableauserverclient).
# https://tableau.github.io/server-client-python/docs/api-ref
import os
import sys
from urllib.parse import urlsplit

import tableauserverclient as TSC

# HTH Guide Excerpt: begin api-flag-all-users-grants
def audit(server):
    group_ids = {group.id for group in TSC.Pager(server.groups) if group.name == "All Users"}
    if len(group_ids) != 1 or None in group_ids:
        raise ValueError("cannot identify the built-in group")
    unlocked = grants = projects = 0
    for project in TSC.Pager(server.projects):
        projects += 1
        if project.content_permissions not in {"ManagedByOwner", "LockedToProject", "LockedToProjectWithoutNested"}:
            raise ValueError("unknown project permission mode")
        unlocked += project.content_permissions == "ManagedByOwner"
        server.projects.populate_permissions(project)
        for rule in project.permissions:
            if rule.grantee.tag_name == "group" and rule.grantee.id in group_ids:
                for mode in rule.capabilities.values():
                    if mode not in {"Allow", "Deny"}:
                        raise ValueError("unknown permission mode")
                    grants += mode == "Allow"
    if not projects:
        raise ValueError("empty project inventory")
    print(f"Projects: {projects}, owner-managed: {unlocked}, direct All Users allows: {grants}")
    return int(bool(unlocked or grants))
# HTH Guide Excerpt: end api-flag-all-users-grants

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
