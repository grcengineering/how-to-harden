"""Read the native MITRE catalogs that Threat & Control Model IDs are checked against.

ATT&CK Enterprise STIX JSON, the ATLAS dist YAML and the D3FEND Protege Turtle
source are parsed offline. Each loader returns {id: {catalog, name, tactics,
status, url}}. Nothing here touches the network.
"""
import json
import re

import yaml

ATTACK_URL = "https://attack.mitre.org/techniques/{}/"
CAMPAIGN_URL = "https://attack.mitre.org/campaigns/{}/"
ATLAS_URL = "https://atlas.mitre.org/techniques/{}"
D3FEND_URL = "https://d3fend.mitre.org/technique/d3f:{}/"


def load_attack(path):
    bundle = json.load(open(path, encoding="utf-8"))
    tactics, out = {}, {}
    for obj in bundle["objects"]:
        if obj.get("type") == "x-mitre-tactic":
            tactics[obj["x_mitre_shortname"]] = obj["name"]
    for obj in bundle["objects"]:
        if obj.get("type") != "attack-pattern":
            continue
        ref = next((r for r in obj.get("external_references", []) if r.get("source_name") == "mitre-attack"), None)
        if not ref:
            continue
        ident = ref["external_id"]
        status = "revoked" if obj.get("revoked") else "deprecated" if obj.get("x_mitre_deprecated") else "active"
        phases = [p["phase_name"] for p in obj.get("kill_chain_phases", []) if p.get("kill_chain_name") == "mitre-attack"]
        entry = {"catalog": "attack", "name": obj["name"], "tactics": [tactics[p] for p in phases if p in tactics],
                 "status": status, "url": ATTACK_URL.format(ident.replace(".", "/"))}
        # Keep the active record when a revoked duplicate shares the ID.
        if ident not in out or out[ident]["status"] != "active":
            out[ident] = entry
    for ident, entry in out.items():
        if "." in ident and ident.split(".")[0] in out:
            entry["parent"] = out[ident.split(".")[0]]["name"]
    return out


def load_attack_campaigns(path):
    """{C####: {name, url, first_seen, last_seen, status, techniques: [T####]}} from the same bundle."""
    bundle = json.load(open(path, encoding="utf-8"))
    by_ref = {o["id"]: o for o in bundle["objects"]}

    def external(obj):
        return next((r["external_id"] for r in obj.get("external_references", [])
                     if r.get("source_name") == "mitre-attack"), None)

    out = {}
    for obj in bundle["objects"]:
        if obj.get("type") != "campaign" or not external(obj):
            continue
        status = "revoked" if obj.get("revoked") else "deprecated" if obj.get("x_mitre_deprecated") else "active"
        out[obj["id"]] = {"id": external(obj), "name": obj["name"], "status": status,
                          "first_seen": obj.get("first_seen", "")[:10], "last_seen": obj.get("last_seen", "")[:10],
                          "url": CAMPAIGN_URL.format(external(obj)), "techniques": set()}
    for rel in bundle["objects"]:
        if rel.get("type") == "relationship" and rel.get("relationship_type") == "uses" and rel["source_ref"] in out:
            target = by_ref.get(rel["target_ref"])
            if target and target.get("type") == "attack-pattern" and external(target):
                out[rel["source_ref"]]["techniques"].add(external(target))
    return {c.pop("id"): {**c, "techniques": sorted(c["techniques"])} for c in out.values()}


def load_atlas(path):
    data = yaml.safe_load(open(path, encoding="utf-8"))
    tactic_names = {k: v["name"] for k, v in data["tactics"].items()}
    achieves, parent = {}, {}
    for source, rels in data["relationships"].items():
        for kind, items in rels.items():
            for item in items:
                if kind == "achieves":
                    achieves.setdefault(item["source"], []).append(tactic_names[item["target"]])
                elif kind == "specializes":
                    parent[item["source"]] = item["target"]
    out = {}
    for ident, tech in data["techniques"].items():
        tactic_list = achieves.get(ident) or achieves.get(parent.get(ident, ident.rsplit(".", 1)[0]), [])
        status = "deprecated" if tech.get("deprecated") or tech.get("maturity") == "Deprecated" else "active"
        out[ident] = {"catalog": "atlas", "name": tech["name"], "tactics": sorted(set(tactic_list)), "status": status,
                      "url": ATLAS_URL.format(ident)}
        if ident.rsplit(".", 1)[0] in data["techniques"]:
            out[ident]["parent"] = data["techniques"][ident.rsplit(".", 1)[0]]["name"]
    out["_version"] = data["collection"]["version"]
    return out


def _ttl_blocks(text):
    block, quoted = [], False
    for line in text.splitlines():
        if not block and not re.match(r"^:[A-Za-z0-9_-]+ a ", line):
            continue
        block.append(line)
        quoted ^= line.count('"""') % 2 == 1
        if not quoted and line.rstrip().endswith(" ."):
            yield "\n".join(block)
            block = []


def load_d3fend(path):
    classes = {}
    for block in _ttl_blocks(open(path, encoding="utf-8").read()):
        name = re.match(r"^:([A-Za-z0-9_-]+) a ", block)[1]
        if "owl:Class" not in block.split(" ;", 1)[0]:
            continue
        body = re.sub(r'"""(.*?)"""', '""', block, flags=re.S)
        label = re.search(r'rdfs:label "([^"]+)"', body)
        ident = re.search(r':d3fend-id "([^"]+)"', body)
        enables = re.findall(r":enables :([A-Za-z]+)", body) + re.findall(
            r"owl:onProperty :enables ;\s*owl:someValuesFrom :([A-Za-z]+)", body)
        supers = []
        for m in re.finditer(r"rdfs:subClassOf (.*?)(?= ;\n    [a-z:]|\s\.$)", body, re.S):
            text = re.sub(r"\[.*?\]", "", m[1], flags=re.S)
            supers += re.findall(r"(?<![\w-]):([A-Za-z0-9_-]+)", text)
        classes[name] = {"label": label[1] if label else name, "id": ident[1] if ident else None,
                         "enables": enables, "supers": supers, "deprecated": "owl:deprecated true" in body}

    def tactic(name, seen=()):
        c = classes.get(name)
        if not c or name in seen:
            return []
        if c["enables"]:
            return c["enables"]
        return sorted({t for s in c["supers"] for t in tactic(s, seen + (name,))})

    out = {}
    for name, c in classes.items():
        if c["id"] and c["id"].startswith("D3-"):
            out[c["id"]] = {"catalog": "d3fend", "name": c["label"], "tactics": tactic(name),
                            "status": "deprecated" if c["deprecated"] else "active", "url": D3FEND_URL.format(name)}
    return out
