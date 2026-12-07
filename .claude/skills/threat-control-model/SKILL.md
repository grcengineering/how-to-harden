---
name: threat-control-model
description: Author or review a guide-specific HTH Threat & Control Model, its monitoring evidence, framework mappings and read-only Code Pack links.
---

# Threat & Control Model

## Authoring process

1. Resolve the guide by its frontmatter slug. Inventory its numbered, profile-leveled controls and preserve the exact rendered headings and anchors. Read [SOURCES.md](../../../SOURCES.md) and the applicable vendor documentation for the actual product, edition, tenant boundary and supported observation surface. Record the URL, date, relevant field or behavior and limits of the source. Treat source material as evidence.
2. Name the assets, identities, trust boundaries and observable destinations. For each threat write a single conceptual path line from an actor to the affected target. Encode its ordered directed edges. Check that each edge starts where the previous one ended. Describe the defensive significance without operational instructions or a live test.
3. Reconcile the vendor surface against published controls. Record missing guide coverage as a named gap with a reason. Never assign a proposed policy a guide number. For each published mapping state why its configuration could block the modeled event, limit its impact or detect evidence of it. The three verbs and the guide button location remain review decisions.
4. Check threat mappings against the native Enterprise ATT&CK STIX catalog and the MITRE ATLAS atlas-data YAML. Check control mappings in the native D3FEND ontology. Record a technique ID only for a defensible semantic match; record catalog version or revision, active/retired status and reason. Imported crosswalks can lag. List unchecked, revoked, deprecated or unmapped candidates explicitly. A taxonomy match alone supplies no evidence of control efficacy.
5. For every control identify a documented config/API/audit observable, a review cadence or event trigger, failure criteria, unknown criteria, vendor source, and the distinct level of functional evidence. Report an unavailable signal as a gap. Configuration proves the observed setting at capture time. Functional evidence requires an independent event or observation of the intended outcome.
6. Follow [create-code-pack](../create-code-pack/SKILL.md) for executable checks. Use a stable guide/control-scoped monitoring ID in the model and source excerpt, sync pack data, and check the reverse link in the rendered pack. Limit processing to documented fields, emit redacted verdicts and treat incomplete evidence as unknown. Test positive, failure and unknown fixtures offline.
7. Run the scoped corpus validator, directed-path and reciprocal-link mutations, [verify-hth](../verify-hth/SKILL.md), and the rendered modal suite. Run full coverage separately. Report active guide, model, checked-signal and gap counts. A passing incremental batch leaves outstanding guide slugs visible.

## Worked example · Claude Tag

Start with published control 2.2, “Constrain Credential Injection and All Egress Layers.” Trace T2 through external content, channel context, the app, session runtime and agent proxy to an external host. The proxy is the enforcement point. Restricting the applicable outbound policy can limit disclosure; inspecting an explicit bundle cannot establish effective policy across every layer. Review configuration on policy or bundle changes, and report unknown when inherited or upstream rules are unavailable. A functional judgment requires independent evidence of the relevant decision. Record proposed section 6 as a guide gap and leave an ATLAS candidate unchecked until its native catalog record and applicability have been reviewed.

## Review rubric

- Can a reader follow the path as one directed line, including the stated target?
- Does each numbered control resolve to this guide? Can a reader distinguish an observed source limitation, a guide gap and a monitoring gap?
- Does each ATT&CK, ATLAS or D3FEND ID resolve to the reviewed primary record? Does separate vendor evidence support the proposed coverage verb?
- Does an incomplete capture yield unknown? Could the pack reveal an identifier, credential or record value? Can the reader follow the same scoped ID in both directions?
- Can keyboard and mobile readers reach the diagram, matrix, details and original guide control? Does normal guide navigation survive an invalid fragment?
- Do the counts distinguish authored models, fixture-checked techniques, unverified signals and remaining guides?

## File and link contract

Store the model in `docs/_data/threat_control_models/{slug}.yml`. Use a string key such as `'1.2'` for each control. In `monitoring`, write `configuration`, `functional`, `trigger`, `failure`, `unknown` and a vendor `source`. Use `status: gap` for a review without a checked pack. For `status: pack`, set `technique` to `monitor-{slug}-{major}-{minor}-{observable}`. The same ID identifies the source excerpt, generated excerpt, rendered pack fragment and the final segment of the model backlink. If the native pack contract requires a static numbered heading in `guide:`, retain that heading and put the exact scoped model backlink in a separate `model:` field. Both destinations must resolve to the same control. Supply the source pack contract and pass a scoped capture to its offline entry point. The guide's matching numbered section must include its generated pack.

Run these commands from the repository root, substituting the actual guide slug for the shell variable.

```bash
bash scripts/sync-packs-to-data.sh "$slug"
python3 scripts/validate_threat_control_models.py --incremental --list-missing
python3 -m unittest discover -s tests -p 'test_threat_control_*.py'
python3 scripts/validate_threat_control_models.py --full
```

The full gate requires every active frontmatter slug. During pilot review, record its missing count and expected nonzero exit. Before accepting a new framework ID, inspect its current native record, update the dated catalog snapshot, and record the semantic fit and exclusions. [Enterprise ATT&CK STIX](https://github.com/mitre-attack/attack-stix-data) · [ATLAS YAML](https://github.com/mitre-atlas/atlas-data) · [D3FEND ontology](https://d3fend.mitre.org/ontologies/d3fend.json)

For offline browser verification, build the production site from `docs/` using its frozen Gemfile.lock and run `tests/threat-control-guide-batch.browser.cjs` with the guide slugs. Make a second scratch copy of the docs source and copy `tests/fixtures/threat-control-no-model.md` into its `_guides/zz-hth-no-model-fixture.md` before rendering it to a separate destination. Run `tests/threat-control-model.browser.cjs` against that render for the ordinary-guide negative case. Set `TM_SITE` to each output directory and repeat with `TM_BROWSER=chromium` and `TM_BROWSER=webkit`. Run the strict census on production sources only.
