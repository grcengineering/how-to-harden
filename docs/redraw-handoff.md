# Handoff: redraw the remaining Threat & Control Model diagrams

This file is for a coding agent picking up the work with no other context. It covers the 257 guides whose Threat & Control Model diagram is still the old generic `Caller → Control boundary → Product` chain, in batches of 10, each its own draft PR.

## What "done" looks like

Every model in `docs/_data/threat_control_models/{slug}.yml` is an **environment diagram**: the product as it is deployed, made of the vendor's own parts, nested by who owns them, with every threat told as numbered steps that end in an outcome box. The style was introduced in PR #176 (Auth0) and used for 42 models so far:

| PR | Branch | Guides |
|----|--------|--------|
| #176 | `claude/product-architecture-diagrams-auth0` | Auth0, plus the skills, render check and validator changes |
| #177 | `claude/tcm-env-diagrams-01` | Claude Tag, Salesforce |
| #178 | `claude/tcm-env-diagrams-02` | 15Five to ADP (10) |
| #180 | `claude/tcm-env-diagrams-03` | Aha! Roadmaps to Anodot (10) |
| batch 4 | `claude/tcm-env-diagrams-04` | Anthropic API to Assembled AI (9) |
| batch 5 | `claude/tcm-env-diagrams-05` | Assembled WFM, Assembled, Atlassian, Automox, AWS IAM Credential Broker, AWS IAM Identity Center, AWS, Azure DevOps, BambooHR, Basecamp |

The PRs are stacked: each one's base is the previous batch's branch. None is merged; merging is the maintainer's decision.

## Read first

1. `.claude/skills/threat-control-model/SKILL.md`: the sections **Environment architecture**, **What every model carries** and **Review rubric** are the rules. Follow them exactly.
2. Finished examples: `docs/_data/threat_control_models/auth0.yml`, `claude-tag.yml`, `salesforce.yml`, `asana.yml`, `anthropic-api.yml`.
3. The spec scripts that produced three of them: `tools/tcm-redraw/examples/{salesforce,asana,anthropic-api}.py`. Copy their structure.
4. `CLAUDE.md` and `AGENTS.md` for the repository's general rules.

## Rules for each guide

- **Read the vendor's own docs before drawing.** Typically 4 to 15 pages on the vendor's official domains (docs, developer site, help center, trust or security docs, its own engineering blog): how sign-in works, admin roles and console, API and token types, integrations, marketplace or extension points, agents, runners or connectors, data stores, audit log and export or streaming. Never invent a part and never cite a page you did not open. Add each page used as a model source with a key starting `arch-`, title `"<page title> - <Vendor> docs"`, date `"Undated, read <Mon YYYY>"` (or the page's own date), `by: <Vendor>`, and its https URL. Third-party write-ups are never architecture sources.
- **Parts (12 to 22 nodes)** are the vendor's real components, named the vendor's way. The swap test: if another vendor's name could replace this one and the node would still be true, rename it to the product's own part or drop it. Every node except attacker-owned ones has `sources`. Keep a node `sub` to about 28 characters.
- **Nesting:** "Outside your org" (external: attackers, end users, guests, third-party vendors) stays outside "Your organization" (tenant). Inside it: your people, apps and teams (boundary), "Your <Product> ..." (vendor, even though the vendor hosts it) with its own nested areas, security operations (operations) and workforce identity (boundary). In `zones`, list outer containers before the zones nested in them.
- **Flows** are the product's documented flows with short verb labels. Hops only an attack uses are `drawn: false`.
- **Threats:** keep every threat id, title, impact, description, STRIDE, ATT&CK, ATLAS, PHANTOM-B, PASTA and incidents unchanged. Only `path`, `steps`, `outcome`, `target` and `marker` may change. Each path starts at an actor and each hop starts where the previous one ended. `steps` gives exactly one action per hop, 32 characters or fewer. `outcome` has a `label` (about 22 characters), a `sub` restating the PASTA impact (never a new claim), a free layout `cell` near the target and `points` joining the target to it.
- **Controls:** only `at` may change, set to the part that enforces the control. Everything else in a control (coverage, notes, D3FEND, monitoring, public use, change notes) stays as it is. `vendor_check` and `guide_gaps` stay as they are.
- **Guide markdown is not edited** in these PRs. If the vendor docs contradict a guide, say so in the PR description instead.
- **Tests:** if a test in `tests/test_threat_control_*.py` indexes a node or edge of the model by id, keep that id and make the edge a mapping (`from`, `to`, `label`), not a list.

## Commands, per guide

Run from the repository root, after `npm ci` and with Python 3 and PyYAML installed.

1. Write `tools/tcm-redraw/specs/{slug}.py` (the folder is git-ignored) that prints a spec as YAML with the keys `add_sources`, `set` (`parts_label`, `diagram_description`, `zones`, `zone_styles`, `layout`, `nodes`, `edges`), `threats` and `controls_at`. Write `diagram_description` without `": "` inside it.
2. Apply it to a clean copy of the model, every iteration:
   `git checkout -q -- docs/_data/threat_control_models/{slug}.yml && python3 tools/tcm-redraw/specs/{slug}.py > /tmp/{slug}-spec.yml && python3 tools/tcm-redraw/splice.py docs/_data/threat_control_models/{slug}.yml /tmp/{slug}-spec.yml`
3. Validate: `python3 scripts/validate_threat_control_models.py --incremental --only {slug}` must print `{slug}: N paths, ...` with no error.
4. Render: `node scripts/render_threat_control_model.cjs {slug} /tmp/render-{slug}` must print `no collisions found`.
5. Guard: `python3 tools/tcm-redraw/guard.py {slug}` must print `OK`. It fails if anything outside the diagram fields changed against `HEAD`.
6. Look at the renders: `python3 tools/tcm-redraw/sheet.py /tmp/render-{slug}/sheet.png 900 <4 to 8 PNGs>` (needs Pillow), then open the sheet. Check the whole-model view and every threat at 1440px and the whole-model view at 700px for crossing lines, confusing routes, outcome boxes over zone headers and badly wrapped text. A diagram nobody has looked at is not checked.
7. Tests for that guide: `grep -lw {slug} tests/test_threat_control_*.py`, then run each with `python3 -m unittest discover -s tests -p <file name>`.

Layout coordinates: a node at column `c`, row `r` occupies `x = columns[c][0]` to `+ columns[c][1]` and `y = rows[r]` to `+ 50`. A zone box is `[x, y, w, h, label_x, label_y]`. Put a nested zone's top at least 32px below its parent's top, keep node rows at least 32px under their zone's header, keep parallel lines at least 10px apart, and give orthogonal `points` to any flow that would cross a box, another flow or a zone border. When a label collides, set `label_at: [x, y, start|middle|end]`, or shorten the label.

## Per batch

1. Branch from the previous batch's branch: `claude/tcm-env-diagrams-NN` (NN = 06, 07, ...). The batch 6 base is `claude/tcm-env-diagrams-05`.
2. Do the 10 guides, then run the whole check: `python3 scripts/validate_threat_control_models.py --incremental` (it prints how many of 299 models are environment diagrams) and `python3 -m unittest discover -s tests -p 'test_threat_control_*.py'` (all 183 tests must pass; it takes about 10 minutes).
3. Commit with a message in this repository's style, ending with the trailers `AI-Assisted: true` and `AI-Tool: <tool>`. Commits on these feature branches don't need a hardware-backed signature: `.sscsb/config.toml` enforces human signing only on protected branches, where the maintainer merges, and agent signatures are off. Never push to `main`.
4. Push and open a **draft** PR whose base is the previous batch's branch, using `.github/PULL_REQUEST_TEMPLATE.md`. Open the description with a "Before:" and an "After:" paragraph, then a short "How", then anything in the vendor docs that contradicts the guide.
5. `osv-scanner / osv-scan` fails on `main` too: five Go standard-library advisories in `packs/tailscale/sdk/go.mod`, which pins go 1.26.11 where 1.26.12 is fixed. Mention it once per PR; it is not caused by these changes. Every other check must be green.
6. Never merge, never force-push someone else's branch, never skip or disable a test.

## Remaining guides, in order

6. `beyondtrust`, `bird-email`, `bitbucket`, `bitdefender-gravityzone`, `bito`, `bitwarden`, `black-kite`, `blueshift`, `box`, `braze`
7. `bright-security`, `buildkite`, `businessmap`, `calendly`, `canva`, `captivateiq`, `celonis`, `chatgpt-dots`, `chatgpt-enterprise`, `chatgpt-work-codex`
8. `circleci`, `cisco-ai-defense`, `cisco-meraki`, `cisco-secure-access`, `cisco-umbrella`, `clari`, `claude-code`, `claude-enterprise`, `clickup`, `cloudflare`
9. `coda`, `cognism`, `concur`, `confluent-cloud`, `contentful`, `convo`, `copilot-studio`, `coralogix`, `couchbase-capella`, `coupa`
10. `coveo`, `cribl-cloud`, `crowdin-enterprise`, `crowdstrike`, `cursor-cloud-agents`, `cursor-origin`, `cursor`, `customer-io`, `cyberark`, `cyera`
11. `databricks`, `datadog`, `deepwiki`, `devin-cli`, `devin-desktop`, `devin-federal`, `devin`, `dochub`, `dockerhub`, `document360`
12. `docusign`, `docuware`, `domo`, `drata`, `dropbox`, `druva`, `duo`, `dynatrace`, `egnyte`, `envoy`
13. `expensify`, `expiration-reminder`, `factory`, `fastly`, `featureos`, `fenic`, `figma`, `files-com`, `fivetran`, `fleet`
14. `freshdesk`, `freshservice`, `front`, `fullstory`, `gainsight-px`, `gainsight`, `genesys-cloud-cx`, `github`, `gitlab`, `glean`
15. `gmail`, `gong`, `google-ads`, `google-analytics-360`, `google-chat`, `google-cloud`, `google-drive`, `google-gemini-enterprise`, `google-vertex-ai`, `google-workspace`
16. `goto-meeting`, `grafana-cloud`, `grammarly`, `greenhouse`, `grok-api`, `grok-bot`, `grok-build`, `grok`, `guidewire-cloud`, `gusto`
17. `hackerone`, `harness`, `hashicorp-cloud-platform`, `hashicorp-vault`, `heap`, `hermes`, `hubspot`, `hugging-face`, `humanlayer`, `hypr`
18. `idrive`, `imanage-work`, `informatica-address-verification`, `inspect`, `intercom`, `island`, `jamf`, `jenkins`, `jfrog`, `jira-cloud`
19. `jumpcloud`, `jupiterone`, `kanban-tool`, `keeper`, `kernel`, `klaviyo`, `knowbe4`, `krisp`, `kustomer`, `langchain`
20. `lastpass`, `launchdarkly`, `linear`, `lokalise`, `looker`, `lovable`, `lucidchart`, `mailchimp`, `make`, `marketo`
21. `mentlio`, `microsoft-365-copilot`, `microsoft-365`, `microsoft-azure`, `microsoft-defender-for-office-365`, `microsoft-dynamics-365`, `microsoft-entra-id`, `microsoft-foundry`, `microsoft-intune`, `microsoft-power-platform`
22. `mimecast`, `miro`, `mixpanel`, `monday`, `mongodb-atlas`, `mulesoft-anypoint`, `mural`, `n8n`, `netskope`, `netsuite`
23. `new-relic`, `nintex-ce-platform`, `niteshift`, `notion`, `notta`, `oh-my-pi`, `okta`, `ona`, `onelogin`, `openai-ads`
24. `openai-api`, `opencode`, `oracle-fusion-cloud-erp`, `oracle-hcm`, `orca`, `outreach`, `pagerduty`, `paylocity`, `pendo`, `perplexity`
25. `pi`, `ping-identity`, `pipedrive`, `poke`, `postman`, `power-bi`, `proofpoint`, `qodo`, `qualtrics-xm`, `qualys`
26. `ramp`, `rapid7`, `redis-cloud`, `replit`, `ringcentral-ringex`, `rippling`, `sailpoint`, `salesforce-agentforce`, `salesforce-marketing-cloud`, `sap-ariba`
27. `sap-successfactors`, `segment`, `sendgrid`, `sentinelone`, `sentry`, `servicenow`, `sharefile`, `shopify`, `slack`, `smartsheet`
28. `snowflake`, `snyk`, `sourcegraph-cody`, `splunk`, `square`, `statsig`, `stripe`, `sumo-logic`, `syncplicity`, `tableau`
29. `tabnine`, `tailscale`, `tenable`, `terraform-cloud`, `textexpander`, `trello`, `tresorit`, `twilio`, `uipath-automation-cloud`, `ukg`
30. `vanta`, `veeva-vault`, `vercel`, `webex`, `weights-biases`, `windows-11`, `wiz`, `workato`, `workday`, `wrike`
31. `youtrack-cloud`, `zendesk`, `ziphq`, `zoho-one`, `zoho-workdrive`, `zoom`, `zscaler`
