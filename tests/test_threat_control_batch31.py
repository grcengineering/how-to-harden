# hth-covers: packs/grok-api/monitoring packs/grok-bot/monitoring packs/grok-build/monitoring packs/grok/monitoring
# hth-covers: packs/hugging-face/monitoring packs/openai-ads/monitoring packs/perplexity/monitoring packs/weights-biases/monitoring
"""Exercise the eight guides' local projections and product boundaries."""
import json
import subprocess
import sys

import test_threat_control_batch19 as fixture_contract


class AiProductObservations(fixture_contract.SecurityPlatformObservations):
    guides = (
        "grok", "grok-api", "grok-bot", "grok-build", "perplexity",
        "openai-ads", "hugging-face", "weights-biases",
    )

    def check_observation(self, path, fixture, baseline_path):
        super().check_observation(path, fixture, baseline_path)
        capture = fixture["capture"]
        baseline_path.write_text(json.dumps(fixture["approval"]))
        wrong_context = {
            "product_surface": "Cursor desktop",
            "policy_layer": "user",
            "root_owned": False,
            "effective_discovery": False,
            "entitlement": "personal",
            "retention_resource": "messages",
            "policy_enabled": False,
            "policy_scope": "member",
            "workload": "audio",
            "link_state": "unknown",
            "expiry_field_present": False,
            "terminal_page": False,
            "explicit_allowlist": False,
            "retention_entitlement_confirmed": False,
            "sso_mode": "Managed",
            "deployment": "self-managed",
            "all_grant_paths_reviewed": False,
            "feed_type": "hotel",
            "credential_kind": "OAuth",
            "truncated": True,
            "deduplicated": False,
            "billing_model": "prepaid",
            "limit_type": "daily",
            "currency_alias": "differentCurrency",
            "start_date": "2026-12-02",
            "end_date": "2026-12-09",
            "operation_kind": "terminate_vm",
            "single_member_item": False,
            "completed_operation": False,
            "pixel_source": "image-tag",
            "initialization_present": False,
        }
        for key in capture.keys() & wrong_context.keys():
            with self.subTest(field=key):
                result = subprocess.run(
                    [sys.executable, str(path), str(baseline_path)],
                    input=json.dumps({**capture, key: wrong_context[key]}),
                    text=True, capture_output=True, timeout=5,
                )
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (2, "UNKNOWN\n", ""))
