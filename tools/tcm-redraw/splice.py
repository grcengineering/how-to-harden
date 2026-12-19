#!/usr/bin/env python3
"""Splice a diagram spec into a Threat & Control Model YAML, keeping the rest of the file's text.
usage: tcm_splice.py MODEL.yml SPEC.yml
SPEC keys: add_sources, drop_sources, set (top-level keys), threats {tid: {k: v}}, controls_at {cid: [..]}"""
import re, sys, yaml

class D(yaml.SafeDumper):
    pass
def _seq(d, v):
    flow = all(not isinstance(x, (dict, list)) for x in v) or all(isinstance(x, list) and all(not isinstance(y, (dict, list)) for y in x) for x in v)
    return d.represent_sequence('tag:yaml.org,2002:seq', v, flow_style=flow)
def _map(d, v):
    return d.represent_mapping('tag:yaml.org,2002:map', v.items(), flow_style=False)
D.add_representer(list, _seq)
D.add_representer(dict, _map)

def dump(obj, indent):
    s = yaml.dump(obj, Dumper=D, sort_keys=False, width=120, allow_unicode=True)
    pad = ' ' * indent
    return ''.join(pad + l if l.strip() else l for l in s.splitlines(True))

def blocks(lines, indent, start=0, end=None):
    """Yield (key, i, j) for keys at exact indent within lines[start:end]."""
    end = len(lines) if end is None else end
    pat = re.compile(r'^' + ' ' * indent + r"([^\s#\-'][^:]*?|'[^']*'):(\s|$)")
    idx = []
    for i in range(start, end):
        m = pat.match(lines[i])
        if m and (indent == 0 or not lines[i][indent].isspace()):
            idx.append((m.group(1).strip("'\""), i))
        elif lines[i].strip() and not lines[i].startswith(' ' * indent) and not lines[i].startswith('#') and indent:
            end = i; break
    out = []
    for n, (k, i) in enumerate(idx):
        j = idx[n + 1][1] if n + 1 < len(idx) else end
        out.append((k, i, j))
    return out

def main(model, spec_path):
    lines = open(model).read().splitlines(True)
    spec = yaml.safe_load(open(spec_path))
    top = lambda: {k: (i, j) for k, i, j in blocks(lines, 0)}
    # sources
    if spec.get('add_sources') or spec.get('drop_sources'):
        t = top(); i, j = t['sources']
        src = {k: (a, b) for k, a, b in blocks(lines, 2, i + 1, j)}
        for k in spec.get('drop_sources', []):
            if k in src:
                a, b = src[k]; lines[a:b] = [''] * (b - a)
        new = ''.join(dump({k: v}, 2) for k, v in (spec.get('add_sources') or {}).items() if k not in src)
        lines[j:j] = [new]
        lines = ''.join(lines).splitlines(True)
    # top-level sets
    order = ['parts_label', 'diagram_description', 'zones', 'zone_styles', 'layout', 'nodes', 'edges']
    for k, v in (spec.get('set') or {}).items():
        t = top()
        if k in t:
            i, j = t[k]; lines[i:j] = [dump({k: v}, 0)]
        else:
            later = [o for o in order[order.index(k) + 1:] if o in t] if k in order else []
            at = t[later[0]][0] if later else t['threats'][0]
            lines[at:at] = [dump({k: v}, 0)]
        lines = ''.join(lines).splitlines(True)
    for k in spec.get('unset', []):
        t = top()
        if k in t: i, j = t[k]; lines[i:j] = []
    # threats
    for tid, ch in (spec.get('threats') or {}).items():
        t = top(); i, j = t['threats']
        th = {k: (a, b) for k, a, b in blocks(lines, 2, i + 1, j)}
        a, b = th[tid]
        sub = blocks(lines, 4, a + 1, b)
        keys = [k for k, _, _ in sub]
        body = {k: ''.join(lines[x:y]) for k, x, y in sub}
        for k, v in ch.items():
            body[k] = dump({k: v}, 4) if v is not None else ''
            if k not in keys:
                anchor = {'steps': 'path', 'outcome': 'steps'}.get(k, 'description')
                keys.insert(keys.index(anchor) + 1 if anchor in keys else len(keys), k)
        lines[a + 1:b] = [body[k] for k in keys]
        lines = ''.join(lines).splitlines(True)
    for cid, at in (spec.get('controls_at') or {}).items():
        t = top(); i, j = t['controls']
        cs = {k: (a, b) for k, a, b in blocks(lines, 2, i + 1, j)}
        a, b = cs[str(cid)]
        sub = {k: (x, y) for k, x, y in blocks(lines, 4, a + 1, b)}
        x, y = sub['at']; lines[x:y] = [dump({'at': at}, 4)]
        lines = ''.join(lines).splitlines(True)
    open(model, 'w').write(''.join(lines))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
