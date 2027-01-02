#!/usr/bin/env python3
# hth-covers: packs/azure-devops/api packs/azure-devops/cli packs/bitbucket/config packs/dockerhub/cli
# hth-covers: packs/hashicorp-vault/cli packs/hashicorp-vault/config packs/tableau/api packs/tableau/sdk
# hth-covers: packs/wiz/api
"""Offline regressions for legacy Code Pack replacements. No network, SDK login or host installation."""
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
FAKE = "synthetic.fixture"
UID = "12345678-abcd-4321-abcd-123456789abc"


class Packs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.bin = self.folder / "bin"
        self.bin.mkdir()
        self.env = {"PATH": str(self.bin) + ":/usr/bin:/bin", "HOME": temp.name, "TRACE": str(self.folder / "trace")}
        for name in ("jq", "python3"):
            (self.bin / name).symlink_to(shutil.which(name))
        for name in ("curl", "docker", "cosign", "vault", "cmd.exe", "git"):
            self.stub(name, 'echo "unexpected tool call" >&2; exit 99')

    def stub(self, name, body):
        path = self.bin / name
        path.write_text('#!/bin/bash\nset -eu\nprintf "%s\\n" "$*" >> "$TRACE"\n' + body + '\n')
        path.chmod(0o700)

    def execute(self, pattern, *args, env=None):
        path, = (ROOT / "packs").glob(pattern)
        result = subprocess.run(["bash", str(path), *args], cwd=self.folder, env={**self.env, **(env or {})},
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertNotIn(FAKE, result.stdout + result.stderr)
        return result

    def trace(self):
        file = self.folder / "trace"
        return file.read_text() if file.exists() else ""

    def test_vault_mount_assessment(self):
        self.stub("vault", '[[ "$*" == "auth list -format=json" ]] || exit 91; printf "%s" "$INVENTORY"')
        for raw, code in [('{"staff/":{"type":"oidc"}}', 0), ('{"custom/":{"type":"approle"}}', 1),
                          ('{"staff/":{}}', 2), ('{}', 2), ('', 2), ('not-json', 2)]:
            with self.subTest(raw=raw):
                result = self.execute("hashicorp-vault/cli/*1.01-configure*", "oidc", env={"INVENTORY":raw})
                self.assertEqual(result.returncode, code, result.stderr)
        before = self.trace()
        self.assertEqual(self.execute("hashicorp-vault/cli/*1.01-configure*", "-self").returncode, 2)
        self.assertEqual(self.trace(), before)

    def test_docker_pins_identity_and_propagates_failure(self):
        self.stub("docker", '[[ "$*" == "buildx imagetools inspect $IMAGE" ]]')
        self.stub("cosign", '[[ "$*" == "verify --certificate-identity $SIGNER --certificate-oidc-issuer $ISSUER $IMAGE" ]]; exit "$STATUS"')
        image = "docker.io/team/app@sha256:" + "a" * 64
        signer, issuer = "release@example.invalid", "https://issuer.example.invalid"
        for code in (0, 1):
            result = self.execute("dockerhub/cli/*2.04*", image, signer, issuer,
                                  env={"STATUS":str(code), "IMAGE":image, "ISSUER":issuer, "SIGNER":signer})
            self.assertEqual(result.returncode, code, result.stderr)
        before = self.trace()
        for bad in (image[:-1], "docker.io/team/app:latest", image + " ", "--help"):
            self.assertEqual(self.execute("dockerhub/cli/*2.04*", bad, signer, issuer).returncode, 2)
        self.assertEqual(self.trace(), before)

    def test_config_outputs_and_collisions(self):
        pattern = "hashicorp-vault/config/*6.01*.sh"
        for provider in ("awskms", "azurekeyvault", "gcpckms"):
            result = self.execute(pattern, provider)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout.count('seal "'), 1)
            self.assertIn(f'seal "{provider}"', result.stdout)
            self.assertNotIn("client_secret", result.stdout)
        self.assertNotEqual(self.execute(pattern, "both").returncode, 0)
        listener = self.execute("hashicorp-vault/config/*3.01*.sh", "api.example.invalid", "node.example.invalid").stdout
        self.assertIn('tls_require_and_verify_client_cert = true', listener)
        self.assertIn('https://api.example.invalid:8200', listener)
        self.assertNotEqual(self.execute("hashicorp-vault/config/*3.01*.sh", 'bad"name', 'node').returncode, 0)
        self.assertIn('tls_min_version = "tls12"', listener)
        pipeline = yaml.safe_load(self.execute("bitbucket/config/*4.03*.sh").stdout)
        self.assertIn("--no-verification", pipeline["pipelines"]["default"][0]["step"]["script"][0])
        self.assertFalse(self.trace())
        self.stub("git", 'if [[ "$1" == rev-parse ]]; then echo true; fi')
        self.assertEqual(self.execute("bitbucket/config/*4.03*.sh", "install-local").returncode, 0)
        self.assertIn("secrets --register-aws", self.trace())
        path, = (ROOT / "packs/hashicorp-vault/config").glob("*5.02*.yml")
        workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(workflow["on"], "workflow_dispatch")
        self.assertEqual(workflow["jobs"]["deploy"]["steps"][0]["with"]["path"], "github-actions")

    def azure(self, section, **extra):
        return self.execute("azure-devops/api/*" + section + "*.sh", env={"AZDO_ENTRA_TOKEN":FAKE, "AZDO_ORG":"fixture",
                                "AZDO_PROJECT_ID":UID, "AZDO_ENDPOINT_ID":UID, "START_TIME":"2026-01-01T00:00:00Z",
                                "END_TIME":"2026-01-02T00:00:00Z", **extra})

    def test_azure_pat_pages_and_delegated_boundary(self):
        self.stub("curl", '''read -r header; [[ "$header" == "Authorization: Bearer $AZDO_ENTRA_TOKEN" ]]
[[ "$*" == *"displayFilterOption=active"* ]]
if [[ "$*" == *"continuationToken=more"* ]]; then
  echo '{"patTokens":[], "continuationToken":""}'
else
  echo '{"patTokens":[{"scope":"vso.build","validTo":"2026-01-01","token":"synthetic.fixture"}],"continuationToken":"more"}'
fi''')
        result = self.azure("1.03")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"scope":"vso.build","validTo":"2026-01-01"})
        self.assertEqual(self.trace().count("vssps.dev.azure.com/fixture"), 2)
        self.assertNotIn(FAKE, self.trace())
        self.stub("curl", "echo '{}'")
        self.assertNotEqual(self.azure("1.03").returncode, 0)

    def test_azure_connection_redaction_and_scope(self):
        self.stub("curl", """printf '{"id":"%s","type":"azurerm","authorization":{"scheme":"WorkloadIdentityFederation","parameters":{"private":"synthetic.fixture"}}}' "$AZDO_ENDPOINT_ID" """)
        result = self.azure("2.02")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"type":"azurerm", "scheme":"WorkloadIdentityFederation"})
        self.assertNotIn("PUT", self.trace())
        self.assertNotEqual(self.azure("2.02", AZDO_PROJECT_ID="../out").returncode, 0)
        self.stub("curl", """echo '{"id":"wrong","type":"azurerm","authorization":{"scheme":"Manual"}}'""")
        self.assertNotEqual(self.azure("2.02").returncode, 0)

    def test_azure_log_pages(self):
        self.stub("curl", '''if [[ "$*" == *"continuationToken=after"* ]]; then
 echo '{"decoratedAuditLogEntries":[], "hasMore":false,"continuationToken":"ignored"}'
else
 echo '{"decoratedAuditLogEntries":[{"timestamp":"test","actionId":"Fixture","data":"synthetic.fixture"}],"hasMore":true,"continuationToken":"after"}'
fi''')
        result = self.azure("6.01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"timestamp":"test","actionId":"Fixture"})
        self.assertEqual(self.trace().count("auditservice.dev.azure.com/fixture"), 2)
        self.stub("curl", """echo '{"decoratedAuditLogEntries":[],"hasMore":true}'""")
        self.assertNotEqual(self.azure("6.01").returncode, 0)

    def test_windows_agent_explicit_registration(self):
        pattern = "azure-devops/cli/*3.03*.sh"
        self.assertEqual(self.execute(pattern).returncode, 2)
        self.assertFalse(self.trace())
        (self.folder / "config.cmd").touch()
        self.stub("cmd.exe", '[[ "$VSTS_AGENT_INPUT_AUTH" == pat ]]')
        env = {"OS":"Windows_NT","VSTS_AGENT_INPUT_URL":"https://dev.azure.com/fixture","VSTS_AGENT_INPUT_POOL":"pool",
               "VSTS_AGENT_INPUT_AGENT":"fixture","VSTS_AGENT_INPUT_WINDOWSLOGONACCOUNT":"svc","VSTS_AGENT_INPUT_TOKEN":FAKE}
        self.assertEqual(self.execute(pattern, "register-service", env=env).returncode, 0)
        self.assertIn("config.cmd --unattended --runAsService", self.trace())
        self.assertNotIn(FAKE, self.trace())

    def test_wiz_read_only_sample(self):
        self.stub("curl", '''body=$(cat)
[[ "$body" == *auditLogEntries* && "$body" != *mutation* && "$body" != *sourceIP* ]]
[[ "$(cat /dev/fd/3)" == "Authorization: Bearer $WIZ_TOKEN" ]]
echo "$PAGE"''')
        env = {"WIZ_API_URL":"https://api.us17.app.wiz.io/graphql", "WIZ_TOKEN":FAKE}
        result = self.execute("wiz/api/*3.02*.sh",env={**env,"PAGE":json.dumps({"data":{"auditLogEntries":{
            "nodes":[{"status":"SUCCESS","action":"Fixture","timestamp":"test"}],"pageInfo":{"hasNextPage":True}}}})})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["more"],True)
        for data in ("{}", '{"errors":[{"message":"synthetic.fixture"}]}', ''):
            self.assertNotEqual(self.execute("wiz/api/*3.02*.sh", env={**env,"PAGE":data}).returncode, 0)

    def sdk(self, sec):
        path, = (ROOT / "packs/tableau/sdk").glob("*" + sec + "*.py")
        with patch.dict(sys.modules, {"tableauserverclient": Obj(Pager=iter), "requests": Obj()}):
            return runpy.run_path(str(path))

    def test_site_role_counts(self):
        audit = self.sdk("1.02")["audit"]
        server = Obj(users=[Obj(site_role="Viewer"), Obj(site_role="SiteAdministratorCreator")])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(audit(server, 1), 0)
            self.assertEqual(audit(server, 0), 1)
            with self.assertRaises(ValueError): audit(Obj(users=[]), 3)

    def test_distinguish_allow_from_deny_and_owner_from_lock(self):
        audit = self.sdk("3.01")["audit"]
        class Projects(list):
            def populate_permissions(self, project): pass
        rule = Obj(grantee=Obj(tag_name="group",id="group"),capabilities={"Read":"Deny"})
        item = Obj(content_permissions="LockedToProject",permissions=[rule])
        server = Obj(groups=[Obj(id="group", name="All Users")],projects=Projects([item]))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(audit(server), 0)
            rule.capabilities["Read"]="Allow"
            self.assertEqual(audit(server), 1)
            rule.capabilities["Read"]="Deny"
            item.content_permissions="ManagedByOwner"
            self.assertEqual(audit(server), 1)
            item.content_permissions=None
            with self.assertRaises(ValueError): audit(server)

    def test_connected_app_policy(self):
        assess = self.sdk("3.02")["assess"]
        def body(mode):
            return "<tsResponse><connectedApplications><connectedApplication><enabled>true</enabled><unrestrictedEmbedding>" + mode + "</unrestrictedEmbedding></connectedApplication></connectedApplications></tsResponse>"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(assess(body("true")), 1)
            self.assertEqual(assess(body("false")), 0)
            with self.assertRaises(ValueError): assess(body("invalid"))
            with self.assertRaises(ValueError): assess("<error/>")

    def test_tableau_cloud_manager_export(self):
        self.stub("curl", '''case "$*" in
  *pat/login*) read -r login; [[ "$login" == *synthetic.fixture* ]]; echo '{"sessionToken":"session","tenantId":"12345678-abcd-4321-abcd-123456789abc"}' ;;
  *activitylog*)
    [[ "$(cat /dev/fd/3)" == 'x-tableau-session-token: session' ]]
    if [[ "$*" == *--get* ]]; then echo '{"files":[{"path":"test/one","size":3}]}'
    else read -r payload; [[ "$payload" == '{"files":["test/one"]}' ]]
      printf '{"files":[{"path":"test/one","url":"https://%s/one?s=synthetic.fixture"}]}\n' "${DOWNLOAD_HOST:-fixture.s3.us-east-1.amazonaws.com}"
    fi ;;
  *--config*) read -r config; [[ "$config" == *fixture.s3.us-east-1.amazonaws.com* ]]
    printf abc > "${!#}" ;;
  *) exit 90 ;;
esac''')
        env={"TCM_PAT_SECRET":FAKE,"START_TIME":"2026-01-01T00:00:00Z","END_TIME":"2026-01-02T00:00:00Z"}
        result=self.execute("tableau/api/*4.02*.sh",env=env)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual((self.folder/"activity-log/0.data").read_bytes(),b"abc")
        self.assertEqual(json.loads((self.folder/"activity-log/manifest.json").read_text())["files"][0]["path"],"test/one")
        self.assertNotIn(FAKE,self.trace())
        bad = self.execute("tableau/api/*4.02*.sh", env={**env, "OUT_DIR":"unknown-host", "DOWNLOAD_HOST":"unexpected.invalid"})
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse((self.folder/"unknown-host/manifest.json").exists())
        self.assertNotEqual(self.execute("tableau/api/*4.02*.sh",env=env).returncode,0)
        self.assertNotEqual(self.execute("tableau/api/*4.02*.sh",env={**env,"OUT_DIR":"invalid","END_TIME":"2026-02-28T00:00:00Z"}).returncode,0)

if __name__ == "__main__":
    unittest.main(verbosity=2)
