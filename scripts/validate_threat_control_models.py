"""Check typed model records, guide references and directed conceptual paths offline."""
import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import yaml

DOCS = Path(__file__).resolve().parents[1] / "docs"
KINDS = {"actor", "identity", "entry", "boundary", "service", "asset"}
EFFECTS = {"blocks", "limits", "detects"}
ZONE_STYLES = {"external", "tenant", "vendor", "boundary", "operations"}
STRIDE = ("Spoofing", "Tampering", "Repudiation", "Information disclosure", "Denial of service",
          "Elevation of privilege")
# PHANTOM-B 1.0 (Shostack): letters only, the framework has no ids.
PHANTOM_B = {"P": "Prompt injection", "H": "Hallucination", "A": "Anthropomorphization",
             "N": "Non-explainable answers", "T": "Training issues and poisoning", "O": "Over-reliance on a model",
             "M": "Missing security engineering", "B": "Biases"}
PASTA = "threat_analysis weakness attack_path impact"
ISO_DAY = re.compile(r"20\d\d-[01]\d-[0-3]\d")
SOURCE_DATE = re.compile(r"((Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) )?(19|20)\d\d")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(record, keys, where, optional=""):
    """Every required key, plus only the named optional diagram keys."""
    require(isinstance(record, dict) and set(keys.split()) <= set(record) <= set(keys.split()) | set(optional.split()),
            f"{where}: expected fields {keys}" + (f" (optional: {optional})" if optional else ""))


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0


def point(value):
    return isinstance(value, list) and len(value) == 2 and all(map(number, value))


def drawn(edge):
    return not (isinstance(edge, dict) and edge.get("drawn") is False)


def edge_ends(name, edge, nodes):
    """An edge is [from, to], [from, to, label] or a mapping with drawing hints.
    drawn: false marks a hop that only attack paths use; it is not drawn as a flow."""
    if isinstance(edge, dict):
        fields(edge, "from to", name, "label drawn points label_at")
        ends = [edge["from"], edge["to"]]
        require(string(edge.get("label")) or edge.get("drawn") is False, f"{name}: a drawn flow needs a label")
        require(edge.get("label") is None or string(edge["label"]), f"{name}: invalid edge label")
        require(edge.get("drawn", True) in (True, False), f"{name}: drawn must be true or false")
        points = edge.get("points")
        require(points is None or (isinstance(points, list) and len(points) >= 2 and all(map(point, points))),
                f"{name}: points must be a list of [x, y] pairs")
        at = edge.get("label_at")
        require(at is None or (isinstance(at, list) and len(at) == 3 and number(at[0]) and number(at[1])
                               and at[2] in {"start", "middle", "end"}), f"{name}: label_at must be [x, y, anchor]")
    else:
        require(isinstance(edge, list) and len(edge) in (2, 3), f"{name}: expected directed pair of known nodes")
        require(len(edge) == 3, f"{name}: a drawn flow needs a label")
        require(string(edge[2]), f"{name}: invalid edge label")
        ends = edge[:2]
    require(all(string(n) and n in nodes for n in ends) and ends[0] != ends[1],
            f"{name}: expected directed pair of known nodes")
    return tuple(ends)


def validate_layout(model, nodes):
    styles = model["zone_styles"]
    require(isinstance(styles, dict) and set(styles) == set(model["zones"])
            and all(v in ZONE_STYLES for v in styles.values()), "zone_styles must give every zone a known style")
    layout = model.get("layout")
    if layout is None:
        require(not any({"col", "row"} & set(n) for n in nodes.values()), "node col and row need a layout")
        return
    fields(layout, "columns rows", "layout", "node_height size zones")
    boxes = layout.get("zones", {})
    require(isinstance(boxes, dict) and set(boxes) <= set(model["zones"])
            and all(isinstance(b, list) and len(b) in (4, 6) and all(map(number, b)) for b in boxes.values()),
            "layout: zones must map zone names to [x, y, width, height] or [x, y, width, height, label x, label y]")
    columns, rows = layout["columns"], layout["rows"]
    require(isinstance(columns, list) and columns and all(map(point, columns)), "layout: columns must be [x, width] pairs")
    require(isinstance(rows, list) and rows and all(map(number, rows)), "layout: rows must be y values")
    require(number(layout.get("node_height", 50)), "layout: invalid node_height")
    require("size" not in layout or point(layout["size"]), "layout: size must be [width, height]")
    taken = set()
    for name, node in nodes.items():
        require(isinstance(node.get("col"), int) and isinstance(node.get("row"), int)
                and 0 <= node["col"] < len(columns) and 0 <= node["row"] < len(rows),
                f"{name}: a layout needs a col and row inside it")
        require((node["col"], node["row"]) not in taken, f"{name}: two nodes share one layout cell")
        taken.add((node["col"], node["row"]))


def string(value):
    return isinstance(value, str) and bool(value.strip()) and value.strip().lower() not in {
        "todo", "tbd", "placeholder", "[placeholder]"
    }


def records(model, key, pattern):
    items = model[key]
    require(isinstance(items, dict) and items, f"{key}: expected nonempty mapping")
    for name in items:
        require(string(name) and re.fullmatch(pattern, name), f"{key}: invalid ID {name!r}")
    return items


def validate_path(threat, edges, nodes):
    path = threat["path"]
    require(isinstance(path, list) and path, "missing path edges")
    previous = None
    for edge in path:
        require(string(edge) and edge in edges, f"unknown path edge {edge!r}")
        source, destination = edges[edge]
        if previous is None:
            require(nodes[source]["kind"] == "actor", "path must start at the threat actor")
        else:
            require(source == previous, f"disconnected or reversed path edge {edge!r} after {previous}")
        previous = destination
    require(previous == threat["target"], f"path does not reach {threat['target']!r}")


def validate_story(threat, model, nodes):
    """Optional numbered steps (one short action per path hop) and the outcome the attack ends in.
    An outcome is drawn in a layout cell that no part uses, so it needs a hand layout."""
    steps = threat.get("steps")
    if steps is not None:
        require(isinstance(steps, list) and len(steps) == len(threat["path"]) and all(map(string, steps)),
                "steps must give one action for each hop of the path")
        require(all(len(step) <= 32 for step in steps), "each step must be 32 characters or fewer")
    outcome = threat.get("outcome")
    if outcome is None:
        return
    fields(outcome, "label sub", "outcome", "cell points")
    require(string(outcome["label"]) and string(outcome["sub"]), "outcome: needs a label and a sub")
    layout = model.get("layout")
    cell = outcome.get("cell")
    if cell is not None:
        require(layout is not None, "outcome: a cell needs a layout")
        require(isinstance(cell, list) and len(cell) == 2 and all(isinstance(v, int) and v >= 0 for v in cell)
                and cell[0] < len(layout["columns"]) and cell[1] < len(layout["rows"]),
                "outcome: cell must be [col, row] inside the layout")
        require(not any((n.get("col"), n.get("row")) == tuple(cell) for n in nodes.values()),
                "outcome: cell is already used by a part")
    points = outcome.get("points")
    require(points is None or (cell is not None and isinstance(points, list) and len(points) >= 2 and all(map(point, points))),
            "outcome: points must be a list of [x, y] pairs, with a cell")


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        pairs = self.construct_pairs(node, deep=deep)
        result = {}
        for key, value in pairs:
            require(key not in result, f"duplicate YAML key {key!r}")
            result[key] = value
        return result


def load_yaml(text):
    return yaml.load(text, Loader=UniqueLoader)


def framework_rows(rows, catalog, catalogs, where, optional=""):
    """[{id, tactic}] rows whose id is active in the named catalog and whose tactic is one of its tactics."""
    require(isinstance(rows, list), f"{where}: expected a list")
    seen = set()
    for row in rows:
        fields(row, "id tactic", where, optional)
        entry = catalogs.get(row["id"], {})
        require(entry.get("catalog") == catalog and entry.get("status") == "active",
                f"{where}: unverified or retired taxonomy ID {row['id']}")
        require(row["tactic"] in entry.get("tactics", []),
                f"{where}: {row['id']} is not in tactic {row['tactic']!r} (catalog: {entry.get('tactics')})")
        require((row["id"], row["tactic"]) not in seen, f"{where}: duplicate {row['id']}")
        seen.add((row["id"], row["tactic"]))


def sourced(rows, keys, sources, where):
    """Incidents and public use: each row cites a model source by key."""
    require(isinstance(rows, list), f"{where}: expected a list")
    for row in rows:
        fields(row, keys, where)
        require(all(map(string, row.values())) and row["source"] in sources, f"{where}: unknown or empty source")
    return {row["source"] for row in rows}


def cited_keys(keys, sources, where):
    """Vendor-check pages and changed-since notes cite model sources by key."""
    require(isinstance(keys, list) and all(k in sources for k in keys) and len(set(keys)) == len(keys),
            f"{where}: sources must be distinct keys of the model's sources")
    return set(keys)


def taxonomy(docs):
    data = load_yaml((docs / "_data/threat_control_taxonomy.yml").read_text())
    hosts = {"attack": "attack.mitre.org", "atlas": "atlas.mitre.org", "d3fend": "d3fend.mitre.org"}
    for identifier, item in data["techniques"].items():
        fields(item, "catalog name tactics url status", identifier)
        url = urlsplit(item["url"])
        require(string(item["name"]) and item["catalog"] in hosts and url.scheme == "https"
                and url.netloc == hosts[item["catalog"]] and isinstance(item["tactics"], list),
                f"{identifier}: invalid native taxonomy reference")
    techniques = dict(data["techniques"])
    for identifier, item in (data.get("campaigns") or {}).items():
        fields(item, "name url first_seen last_seen techniques", identifier)
        require(re.fullmatch(r"C\d{4}", identifier) and item["url"] == f"https://attack.mitre.org/campaigns/{identifier}/",
                f"{identifier}: invalid campaign reference")
        techniques[identifier] = {**item, "catalog": "campaign", "status": "active"}
    return techniques


def validate(model, guide, catalogs=None):
    if catalogs is None:
        catalogs = taxonomy(DOCS)
    fields(model, "scope caveats ai_components sources zones zone_styles nodes edges threats controls guide_gaps vendor_check",
           "model", "layout campaign parts_label diagram_description")
    for key in ("parts_label", "diagram_description"):
        if key in model:
            require(string(model[key]), f"{key} must be text")
    require(string(model["scope"]), "missing scope")
    ai = model["ai_components"]
    require(ai in (True, False), "ai_components must be true or false")
    sources = model["sources"]
    require(isinstance(sources, dict), "sources must be a mapping")
    for key, source in sources.items():
        fields(source, "title date by url", f"source {key}")
        require(re.fullmatch(r"[a-z0-9][a-z0-9-]*", key) and all(map(string, source.values()))
                and SOURCE_DATE.search(source["date"]) and re.fullmatch(r"https://[^\s]+", source["url"]),
                f"source {key}: needs a title, a date with a year, who published it and an https URL")
    campaign = model.get("campaign")
    if campaign is not None:
        fields(campaign, "id note", "campaign")
        require(catalogs.get(campaign["id"], {}).get("catalog") == "campaign" and string(campaign["note"]),
                f"campaign: {campaign['id']} is not a verified ATT&CK campaign")
    cited = set()
    for key in ("zones", "caveats"):
        items = model[key]
        require(isinstance(items, list) and items and all(map(string, items)), f"invalid {key}")
    require(len(set(model["zones"])) == len(model["zones"]), "duplicate zone")
    require(isinstance(model["guide_gaps"], list) and all(map(string, model["guide_gaps"])), "invalid guide gaps")
    nodes = records(model, "nodes", r"[a-z][a-z0-9-]*")
    for name, node in nodes.items():
        fields(node, "label sub kind zone", name, "col row sources")
        require(string(node["label"]) and string(node["sub"]) and node["kind"] in KINDS and node["zone"] in model["zones"],
                f"{name}: invalid node")
        if "sources" in node:
            # The official pages that show this part exists and behaves as drawn.
            require(node["sources"], f"{name}: node sources must name at least one source")
            cited |= cited_keys(node["sources"], sources, f"{name} sources")
    validate_layout(model, nodes)
    edges = {name: edge_ends(name, edge, nodes)
             for name, edge in records(model, "edges", r"[a-z][a-z0-9-]*").items()}
    reachable = {n for n in nodes if nodes[n]["kind"] == "actor"}
    while True:
        more = {end for start, end in edges.values() if start in reachable} - reachable
        if not more:
            break
        reachable.update(more)
    threats = records(model, "threats", r"t[1-9][0-9]*")
    for name, threat in threats.items():
        fields(threat, "title impact description target marker path stride attack atlas phantom_b pasta incidents",
               name, "ai_note steps outcome")
        require(string(threat["title"]) and string(threat["impact"]) and threat["target"] in nodes
                and string(threat["description"]), f"{name}: invalid threat")
        try:
            validate_path(threat, edges, nodes)
            on_path = {edges[threat["path"][0]][0], *(edges[e][1] for e in threat["path"])}
            on_path |= {e for e in threat["path"] if drawn(model["edges"][e])}
            require(threat["marker"] in on_path, f"marker {threat['marker']!r} is not a part or drawn flow on the attack path")
            validate_story(threat, model, nodes)
            stride = threat["stride"]
            require(isinstance(stride, list) and stride and len(set(stride)) == len(stride)
                    and all(s in STRIDE for s in stride), f"stride must list categories from {STRIDE}")
            require(isinstance(threat["attack"], list) and threat["attack"], "needs at least one ATT&CK technique")
            framework_rows(threat["attack"], "attack", catalogs, "attack", "campaign")
            for row in threat["attack"]:
                if "campaign" in row:
                    require(row["campaign"] is True and campaign
                            and row["id"] in catalogs[campaign["id"]]["techniques"],
                            f"attack: ATT&CK does not record {row['id']} for the model's campaign")
            framework_rows(threat["atlas"], "atlas", catalogs, "atlas")
            letters = threat["phantom_b"]
            require(isinstance(letters, list), "phantom_b must be a list")
            for row in letters:
                fields(row, "letter why", "phantom_b")
                require(row["letter"] in PHANTOM_B and string(row["why"]), f"phantom_b: unknown letter {row['letter']!r}")
            require(len({r["letter"] for r in letters}) == len(letters), "phantom_b: duplicate letter")
            if not ai:
                require(not threat["atlas"] and not letters and "ai_note" not in threat,
                        "a model with no AI components shows ATLAS and PHANTOM-B as not applicable")
            else:
                require(bool(threat["atlas"]) == bool(letters), "atlas and phantom_b are both filled or both empty")
                require(bool(threat["atlas"]) != string(threat.get("ai_note")),
                        "an AI model needs ATLAS and PHANTOM-B rows, or an ai_note saying why neither applies")
            fields(threat["pasta"], PASTA, "pasta")
            require(all(map(string, threat["pasta"].values())), "pasta: every stage needs text")
            cited |= sourced(threat["incidents"], "source summary", sources, "incidents")
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
    told = [n for n, t in threats.items() if "steps" in t or "outcome" in t]
    if told:
        # A diagram that tells one threat as numbered steps tells them all, each ending in its outcome.
        untold = [n for n, t in threats.items() if "steps" not in t or "outcome" not in t
                  or ("layout" in model and "cell" not in t["outcome"])]
        require(not untold, f"every threat needs steps and an outcome (with a cell in a hand layout): {untold}")
    require(reachable == nodes.keys(), f"disconnected model nodes: {sorted(nodes.keys() - reachable)}")
    # Also reject two independent actor-to-asset islands inside one model.
    connected = {next(iter(nodes))}
    while True:
        neighbors = {n for edge in edges.values() if connected.intersection(edge) for n in edge}
        if neighbors <= connected:
            break
        connected.update(neighbors)
    require(connected == nodes.keys(), "disconnected model components")
    published = set()
    for section in re.finditer(r"^### (\d+\.\d+) [^\n]+\n(.*?)(?=^#{1,3} |\Z)", guide, re.M | re.S):
        if re.search(r"^\*\*Profile Level:\*\*", section[2], re.M):
            require(section[1] not in published, f"duplicate guide control {section[1]}")
            published.add(section[1])
            # The model's guideline panel shows these two parts of the guide text.
            require(re.search(r"^\*\*Why This Matters:\*\*", section[2], re.M),
                    f"{section[1]}: guide control lacks **Why This Matters:**")
            require(re.search(r"^\*\*Attack Prevented:\*\*\s*\S", section[2], re.M),
                    f"{section[1]}: guide control lacks **Attack Prevented:**")
    check = model["vendor_check"]
    fields(check, "checked_on baseline result sources", "vendor_check", "reason")
    require(all(isinstance(check[k], str) and ISO_DAY.fullmatch(check[k]) for k in ("checked_on", "baseline"))
            and check["baseline"] <= check["checked_on"],
            "vendor_check: checked_on and baseline must be quoted YYYY-MM-DD dates, baseline first")
    require(check["result"] in {"changes", "none", "unchecked"}, "vendor_check: result must be changes, none or unchecked")
    require((check["result"] == "unchecked") == string(check.get("reason")),
            "vendor_check: give a reason exactly when the result is unchecked")
    require(check["result"] == "unchecked" or check["sources"],
            "vendor_check: list the official vendor pages that were read")
    cited |= cited_keys(check["sources"], sources, "vendor_check")
    changed = False
    controls = records(model, "controls", r"[1-9]\d*\.[1-9]\d*")
    for number, control in controls.items():
        require(number in published, f"{number}: no published guide control")
        fields(control, "at coverage coverage_notes basis d3fend monitoring public_use", number,
               "d3fend_note changed_since_guide")
        changes = control.get("changed_since_guide", [])
        require(isinstance(changes, list) and ("changed_since_guide" not in control or changes),
                f"{number}: changed_since_guide must be a non-empty list of sourced notes")
        for change in changes:
            fields(change, "note date sources", f"{number} changed_since_guide")
            require(string(change["note"]) and SOURCE_DATE.search(str(change["date"])) and change["sources"],
                    f"{number}: a changed-since note needs text, a date with a year and an official source")
            cited |= cited_keys(change["sources"], sources, f"{number} changed_since_guide")
        changed |= bool(changes)
        countermeasures = control["d3fend"]
        require(isinstance(countermeasures, list), f"{number}: d3fend must be a list")
        for row in countermeasures:
            fields(row, "id", f"{number} d3fend", "fit")
            entry = catalogs.get(row["id"], {})
            require(entry.get("catalog") == "d3fend" and entry.get("status") == "active",
                    f"{number}: unverified or retired taxonomy ID {row['id']}")
            require("fit" not in row or string(row["fit"]), f"{number}: empty d3fend fit note")
        require(len({r["id"] for r in countermeasures}) == len(countermeasures), f"{number}: duplicate d3fend id")
        require(bool(countermeasures) != string(control.get("d3fend_note")),
                f"{number}: map D3FEND techniques, or give a d3fend_note saying why none fits")
        cited |= sourced(control["public_use"], "source company summary", sources, f"{number} public_use")
        require(string(control["basis"]), f"{number}: missing coverage evidence")
        signal = control["monitoring"]
        require(isinstance(signal, dict) and signal.get("status") in {"pack", "gap"}, f"{number}: invalid monitoring status")
        keys = "source configuration functional trigger failure unknown status"
        if signal["status"] == "pack":
            keys += " technique"
        fields(signal, keys, number)
        require(all(string(v) for v in signal.values()) and re.fullmatch(r"https://[^\s]+", signal["source"]),
                f"{number}: incomplete monitoring evidence")
        locations = control["at"]
        require(isinstance(locations, list) and locations and all(n in nodes for n in locations),
                f"{number}: unknown enforcement point")
        coverage = control["coverage"]
        require(isinstance(coverage, dict) and coverage
                and all(t in threats and effect in EFFECTS for t, effect in coverage.items()),
                f"{number}: invalid coverage")
        notes = control["coverage_notes"]
        require(isinstance(notes, dict) and set(notes) == set(coverage) and all(map(string, notes.values())),
                f"{number}: coverage_notes must explain every threat in coverage")
    require(changed == (check["result"] == "changes"),
            "vendor_check: result is changes exactly when a control has a changed_since_guide note")
    require(published == set(controls), f"published controls missing: {sorted(published - set(controls))}")
    require(cited == set(sources), f"sources not cited by any node, incident, public use or vendor check: {sorted(set(sources) - cited)}")


def catalog_index(path):
    """Authoring aid: check ids against a whole-catalog index from build_threat_control_taxonomy.py --index,
    before the taxonomy is regenerated. CI always checks against the committed taxonomy."""
    import json
    data = json.loads(Path(path).read_text())
    out = dict(data["techniques"])
    for identifier, item in data["campaigns"].items():
        out[identifier] = {**item, "catalog": "campaign"}
    return out


def guide_index(docs):
    guides = {}
    for file in sorted((docs / "_guides").glob("*.md")):
        body = file.read_text()
        header = re.match(r"^---\n(.*?)\n---(?:\n|$)", body, re.S)
        require(header, f"{file}: missing frontmatter")
        slug = load_yaml(header[1]).get("slug")
        require(string(slug) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug), f"{file}: invalid slug")
        require(slug not in guides, f"{file}: duplicate guide slug {slug}")
        guides[slug] = body
    require(guides, "no guides found")
    return guides


def check_linkage(slug, model, guide, source_dir, generated):
    expected = {}
    for num, control in model["controls"].items():
        signal = control["monitoring"]
        if signal["status"] == "gap":
            continue
        key = signal["technique"]
        require(re.fullmatch("monitor-" + re.escape(slug + "-" + num.replace(".", "-")) + r"-[a-z][a-z0-9-]*", key),
                f"mismatched monitoring ID {key}")
        require(key not in expected, f"duplicate monitoring ID {key}")
        expected[key] = num

    sources = {}
    for file in sorted(source_dir.glob("*")):
        match = re.fullmatch("hth-" + re.escape(slug) + r"-(\d+)\.(\d+)-[\w-]+\.py", file.name)
        require(match, f"unexpected monitoring pack {file}")
        num = f"{int(match[1])}.{int(match[2])}"
        code = file.read_text()
        begin = re.findall(r"^# HTH Guide Excerpt: begin (\S+)$", code, re.M)
        end = re.findall(r"^# HTH Guide Excerpt: end (\S+)$", code, re.M)
        require(len(begin) == 1 and begin == end, f"{file}: missing or duplicate monitor excerpt")
        key = begin[0]
        require(key not in sources, f"duplicate source monitoring ID {key}")
        link = f"https://howtoharden.com/guides/{slug}/#{slug}/tm-{num.replace('.', '-')}/{key}"
        guide_links = re.findall(r"^#   guide: (.+)$", code, re.M)
        model_links = re.findall(r"^#   model: (.+)$", code, re.M)
        if model_links:
            # A native pack contract can require a static guide anchor as well.
            heading = re.search(r"^### (" + re.escape(num) + r" [^\n]+)$", guide, re.M)
            require(heading, f"{file}: missing numbered guide heading")
            anchor = re.sub(r"[^a-z0-9 -]", "", heading[1].lower()).replace(" ", "-")
            require(guide_links == [f"https://howtoharden.com/guides/{slug}/#{anchor}"],
                    f"{file}: mismatched guide heading backlink")
        require((model_links or guide_links) == [link], f"{file}: mismatched monitoring backlink")
        if key in expected:
            source = model["controls"][expected[key]]["monitoring"]["source"]
            require(re.search(r"^# Source \(reviewed \d{4}-\d{2}-\d{2}\): " + re.escape(source) + r"$", code, re.M),
                    f"{file}: mismatched vendor evidence source")
        region = code.partition("# HTH Guide Excerpt: begin " + key + "\n")[2].partition("# HTH Guide Excerpt: end " + key)[0]
        sources[key] = (num, file.name, region.rstrip())
    entries = {}
    for num, types in generated.items():
        if "monitoring" not in types:
            continue
        pack = types["monitoring"]
        name = pack["filename"]
        require(pack["source_url"] == f"https://github.com/grcengineering/how-to-harden/blob/main/packs/{slug}/monitoring/{name}",
                f"{num}: mismatched source URL")
        require(pack["excerpts"], f"{num}: empty monitoring pack")
        for key, entry in pack["excerpts"].items():
            require(key not in entries, f"duplicate generated monitoring ID {key}")
            entries[key] = (num, name, entry["content"].rstrip())
    require(expected == {k: v[0] for k, v in sources.items()}, f"{slug}: missing, orphan or mismatched monitoring source")
    require(sources == entries, f"{slug}: missing, orphan or mismatched generated monitoring entry")
    for num in expected.values():
        section = re.search(r"^### " + re.escape(num) + r" .*?(?=^#{2,3} |\Z)", guide, re.M | re.S)
        include = '{% include pack-code.html vendor="' + slug + '" section="' + num + '"'
        require(section and include in section[0], f"{num}: missing monitoring Code Pack include")
        require(guide.count(include) == 1, f"{num}: duplicate monitoring Code Pack include")
    return len(expected)


def environment_diagram(model):
    """Drawn in the environment style: a hand layout with nested zones, and every threat told as
    numbered steps ending in an outcome box."""
    return bool(model.get("layout", {}).get("zones")) and all(
        "steps" in t and "cell" in t.get("outcome", {}) for t in model["threats"].values())


def inventory(docs, full=False, only=None, index=None, generic=None):
    guides = guide_index(docs)
    files = {}
    for file in sorted((docs / "_data/threat_control_models").iterdir()):
        require(file.suffix in {".yaml", ".yml"}, f"unexpected model file {file.name}")
        require(file.stem not in files, f"duplicate model {file.stem}")
        require(file.stem in guides, f"orphan model {file.stem}")
        files[file.stem] = file
    require(files, "no models found")
    packs = docs.parent / "packs"
    for directory in packs.glob("*/monitoring"):
        require(directory.parent.name in files, f"orphan monitoring directory {directory}")
    pack_data = docs / "_data/packs"
    for file in pack_data.glob("*.yml"):
        if file.stem not in files:
            data = load_yaml(file.read_text()) or {}
            if any("monitoring" in types for types in data.values()):
                raise ValueError(f"orphan generated monitoring pack {file.stem}")
    catalogs = taxonomy(docs) if index is None else catalog_index(index)
    drawn = 0
    for slug, file in files.items():
        if only and slug not in only:
            continue
        try:
            model = load_yaml(file.read_text())
            validate(model, guides[slug], catalogs)
            generated_file = pack_data / f"{slug}.yml"
            generated = load_yaml(generated_file.read_text()) if generated_file.exists() else {}
            count = check_linkage(slug, model, guides[slug], packs / slug / "monitoring", generated or {})
        except (AttributeError, KeyError, OSError, ValueError, TypeError, yaml.YAMLError) as error:
            raise ValueError(f"{file.name}: {error}") from error
        print(f"{slug}: {len(model['threats'])} paths, {len(model['controls'])} controls, {count} linked checks")
        if environment_diagram(model):
            drawn += 1
        elif generic is not None:
            generic.append(slug)
    missing = sorted(guides.keys() - files.keys())
    print(f"{len(guides)} guides; {len(files)} validated models; {len(missing)} missing")
    if not only:
        print(f"{drawn} of {len(files)} models drawn as environment diagrams (nested zones, numbered steps, outcomes)")
    if full and missing:
        raise ValueError("full coverage failed; missing: " + ", ".join(missing))
    return missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--incremental", action="store_true", help="validate all authored models and pack links")
    group.add_argument("--full", action="store_true", help="also require a model for every guide slug")
    parser.add_argument("--list-missing", action="store_true", help="print remaining slugs in incremental mode")
    parser.add_argument("--list-generic", action="store_true",
                        help="print models not yet drawn as environment diagrams (see the threat-control-model skill)")
    parser.add_argument("--only", help="comma-separated guide slugs to validate (for authoring; CI checks all)")
    parser.add_argument("--catalog-index", help="check ids against a catalog index JSON instead of the taxonomy")
    args = parser.parse_args()
    generic = [] if args.list_generic else None
    missing = inventory(DOCS, full=args.full, only=set(args.only.split(",")) if args.only else None,
                        index=args.catalog_index, generic=generic)
    if args.list_missing:
        print("\n".join(missing))
    if args.list_generic:
        print("\n".join(generic))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, yaml.YAMLError) as error:
        sys.exit(str(error))
