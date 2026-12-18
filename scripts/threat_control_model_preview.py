"""Render one guide's Threat & Control Model modal as a standalone HTML page, without Jekyll.

Usage: python3 scripts/threat_control_model_preview.py REPO_ROOT SLUG OUT.html
scripts/render_threat_control_model.cjs uses it to render and check the diagram.
"""
import html, json, re, sys
from pathlib import Path
import yaml
repo = Path(sys.argv[1]); slug = sys.argv[2]; out = Path(sys.argv[3])
docs = repo / "docs"
model = yaml.safe_load((docs / f"_data/threat_control_models/{slug}.yml").read_text())
tax = yaml.safe_load((docs / "_data/threat_control_taxonomy.yml").read_text())
guide = (docs / f"_guides/{slug}.md").read_text()
fm = yaml.safe_load(guide.split("---")[1])
vendor = fm.get("vendor") or fm.get("title") or slug
ids = [r["id"] for t in model["threats"].values() for r in t.get("attack", []) + t.get("atlas", [])]
ids += [r["id"] for c in model["controls"].values() for r in c.get("d3fend", [])]
techniques = {i: tax["techniques"].get(i) for i in ids}
techniques[""] = None
camp = tax.get("campaigns", {}).get(model["campaign"]["id"]) if model.get("campaign") else None
taxonomy = {"versions": {k: tax["catalogs"][k]["version"] for k in ("attack", "atlas", "d3fend")}, "campaign": camp, "techniques": techniques}
src = (docs / "_includes/threat-control-model.html").read_text()
src = re.sub(r"\{% comment %\}.*?\{% endcomment %\}", "", src, flags=re.S)
caps = dict(re.findall(r"\{% capture (tm_\w+_icon) %\}(.*?)\{% endcapture %\}", src, flags=re.S))
src = re.sub(r"\{% capture .*?\{% endcapture %\}", "", src, flags=re.S)
src = re.sub(r"\{% assign tm_tax .*?%\}", "", src)
for k, v in caps.items():
    src = src.replace("{{ %s }}" % k, v)
src = re.sub(r"\{% for s in statuses.*?\{% endfor %\}", "", src, flags=re.S)
esc = lambda s: html.escape(s, quote=True)
src = src.replace("{{ page.slug | escape }}", esc(slug)).replace("{{ page.vendor | escape }}", esc(vendor))
src = src.replace("{{ threat_model | jsonify | escape }}", esc(json.dumps(model, default=str)))
src = src.replace("{{ tm_taxonomy | strip | escape }}", esc(json.dumps(taxonomy, default=str)))
src = src.replace("{{ threat_model.scope | escape }}", esc(model["scope"]))
src = re.sub(r"\{% for note in threat_model.caveats %\}.*?\{% endfor %\}", "".join(f"<li>{esc(c)}</li>" for c in model["caveats"]), src, flags=re.S)
gaps = model.get("guide_gaps") or []
src = re.sub(r"\{% for gap in threat_model.guide_gaps %\}.*?\{% endfor %\}", "".join(f"<li>{esc(g)}</li>" for g in gaps), src, flags=re.S)
src = re.sub(r"\{% if threat_model.guide_gaps.size > 0 %\}(.*?)\{% endif %\}", (lambda m: m.group(1)) if gaps else "", src, flags=re.S)
css = (docs / "assets/css/threat-control-model.css").read_text()
tokens = (docs / "assets/css/grce-tokens.css").read_text()
js = (docs / "assets/js/threat-control-model.js").read_text()
src = re.sub(r'<link rel="stylesheet"[^>]*>', "", src)
src = re.sub(r"<script src=[^>]*></script>", "", src)
assert "{%" not in src and "{{" not in src, re.findall(r"\{[{%].{0,60}", src)[:3]
heads = []
for m in re.finditer(r"^### (\d+\.\d+ .+)\n(?:.*\n){0,3}?\*\*Profile Level:\*\* (.+)$", guide, flags=re.M):
    heads.append(f"<h3 id=\"{esc(m.group(1).split()[0])}\">{esc(m.group(1))}</h3><p>Profile Level: {esc(m.group(2))}</p>")
page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(vendor)} Threat &amp; Control Model preview</title><meta name="claude:search" content="A preview of a How to Harden Threat and Control Model for one product. It opens a modal with an architecture diagram of the product and its environment, numbered threat markers, attack paths, a coverage matrix and a details panel for each threat and control. Similar to a threat model or data flow diagram viewer."><style>{tokens}\n{css}\nbody{{font-family:system-ui,sans-serif;margin:16px;color:#1b1b1f}} .pv-note{{font-size:14px;max-width:760px}}</style></head><body>
<p class="pv-note">Preview of the {esc(vendor)} Threat &amp; Control Model from How to Harden. It opens by itself; use the button if you close it. Choose a threat to see its numbered attack path and where it ends.</p>
<button type="button" id="tm-open" hidden>Open the Threat &amp; Control Model</button>
<div class="guide-body">{''.join(heads)}</div>
{src}
<script>{js}</script>
<script>addEventListener('load',()=>setTimeout(()=>document.getElementById('tm-open').click(),50));</script>
</body></html>"""
out.write_text(page)
print(out, len(page))
