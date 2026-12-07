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


def edge_ends(name, edge, nodes):
    """An edge is [from, to], [from, to, label] or a mapping with drawing hints.
    drawn: false marks a hop that only attack paths use; it is not drawn as a flow."""
    if isinstance(edge, dict):
        fields(edge, "from to", name, "label drawn points label_at")
        ends = [edge["from"], edge["to"]]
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
        require(len(edge) == 2 or string(edge[2]), f"{name}: invalid edge label")
        ends = edge[:2]
    require(all(string(n) and n in nodes for n in ends) and ends[0] != ends[1],
            f"{name}: expected directed pair of known nodes")
    return tuple(ends)


def validate_layout(model, nodes):
    styles = model.get("zone_styles")
    if styles is not None:
        require(isinstance(styles, dict) and set(styles) <= set(model["zones"])
                and all(v in ZONE_STYLES for v in styles.values()), "invalid zone_styles")
    layout = model.get("layout")
    if layout is None:
        require(not any({"col", "row"} & set(n) for n in nodes.values()), "node col and row need a layout")
        return
    fields(layout, "columns rows", "layout", "node_height size")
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


def mappings(ids, allowed, catalogs):
    require(isinstance(ids, list) and len(ids) == len(set(ids)), "invalid mapping list")
    for identifier in ids:
        entry = catalogs.get(identifier, {})
        require(entry.get("catalog") in allowed and entry.get("status") == "active",
                f"unverified or retired taxonomy ID {identifier}")


def taxonomy(docs):
    data = load_yaml((docs / "_data/threat_control_taxonomy.yml").read_text())
    hosts = {"attack": "attack.mitre.org", "atlas": "atlas.mitre.org", "d3fend": "d3fend.mitre.org"}
    for identifier, item in data["techniques"].items():
        fields(item, "catalog name url status", identifier)
        url = urlsplit(item["url"])
        require(string(item["name"]) and item["catalog"] in hosts and url.scheme == "https"
                and url.netloc == hosts[item["catalog"]], f"{identifier}: invalid native taxonomy reference")
    return data["techniques"]


def validate(model, guide, catalogs=None):
    if catalogs is None:
        catalogs = taxonomy(DOCS)
    fields(model, "scope caveats zones nodes edges threats controls guide_gaps", "model", "zone_styles layout")
    require(string(model["scope"]), "missing scope")
    for key in ("zones", "caveats"):
        items = model[key]
        require(isinstance(items, list) and items and all(map(string, items)), f"invalid {key}")
    require(len(set(model["zones"])) == len(model["zones"]), "duplicate zone")
    require(isinstance(model["guide_gaps"], list) and all(map(string, model["guide_gaps"])), "invalid guide gaps")
    nodes = records(model, "nodes", r"[a-z][a-z0-9-]*")
    for name, node in nodes.items():
        fields(node, "label kind zone", name, "sub col row")
        require(string(node["label"]) and node["kind"] in KINDS and node["zone"] in model["zones"]
                and ("sub" not in node or string(node["sub"])), f"{name}: invalid node")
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
        fields(threat, "title impact target path mappings", name, "description marker")
        mappings(threat["mappings"], {"atlas", "attack"}, catalogs)
        require(string(threat["title"]) and string(threat["impact"]) and threat["target"] in nodes
                and ("description" not in threat or string(threat["description"])), f"{name}: invalid threat")
        try:
            validate_path(threat, edges, nodes)
            if "marker" in threat:
                on_path = {edges[threat["path"][0]][0], *(edges[e][1] for e in threat["path"])}
                require(threat["marker"] in on_path, f"marker {threat['marker']!r} is not on the attack path")
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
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
    controls = records(model, "controls", r"[1-9]\d*\.[1-9]\d*")
    for number, control in controls.items():
        require(number in published, f"{number}: no published guide control")
        fields(control, "at coverage basis d3fend monitoring", number, "coverage_notes")
        mappings(control["d3fend"], {"d3fend"}, catalogs)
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
        notes = control.get("coverage_notes", {})
        require(isinstance(notes, dict) and set(notes) <= set(coverage) and all(map(string, notes.values())),
                f"{number}: coverage_notes must explain threats in coverage")
    require(published == set(controls), f"published controls missing: {sorted(published - set(controls))}")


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


def inventory(docs, full=False):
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
    catalogs = taxonomy(docs)
    for slug, file in files.items():
        try:
            model = load_yaml(file.read_text())
            validate(model, guides[slug], catalogs)
            generated_file = pack_data / f"{slug}.yml"
            generated = load_yaml(generated_file.read_text()) if generated_file.exists() else {}
            count = check_linkage(slug, model, guides[slug], packs / slug / "monitoring", generated or {})
        except (AttributeError, KeyError, OSError, ValueError, TypeError, yaml.YAMLError) as error:
            raise ValueError(f"{file.name}: {error}") from error
        print(f"{slug}: {len(model['threats'])} paths, {len(model['controls'])} controls, {count} linked checks")
    missing = sorted(guides.keys() - files.keys())
    print(f"{len(guides)} guides; {len(files)} validated models; {len(missing)} missing")
    if full and missing:
        raise ValueError("full coverage failed; missing: " + ", ".join(missing))
    return missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--incremental", action="store_true", help="validate all authored models and pack links")
    group.add_argument("--full", action="store_true", help="also require a model for every guide slug")
    parser.add_argument("--list-missing", action="store_true", help="print remaining slugs in incremental mode")
    args = parser.parse_args()
    missing = inventory(DOCS, full=args.full)
    if args.list_missing:
        print("\n".join(missing))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, yaml.YAMLError) as error:
        sys.exit(str(error))
