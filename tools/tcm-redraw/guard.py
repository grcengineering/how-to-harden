#!/usr/bin/env python3
"""guard.py SLUG... : compare each model with HEAD; print any change outside diagram fields."""
import subprocess, sys, yaml
DIAG_TOP = {'parts_label', 'diagram_description', 'zones', 'zone_styles', 'layout', 'nodes', 'edges', 'sources'}
DIAG_T = {'path', 'steps', 'outcome', 'target', 'marker'}
bad = 0
for s in sys.argv[1:]:
    p = f'docs/_data/threat_control_models/{s}.yml'
    old = yaml.safe_load(subprocess.run(['git', 'show', f'HEAD:{p}'], capture_output=True, text=True).stdout)
    new = yaml.safe_load(open(p))
    probs = []
    for k in set(old) | set(new):
        if k in DIAG_TOP or k in ('threats', 'controls'): continue
        if old.get(k) != new.get(k): probs.append(f'top {k} changed')
    for k, v in old.get('sources', {}).items():
        if new['sources'].get(k) != v: probs.append(f'source {k} changed/removed')
    if set(old['threats']) != set(new['threats']): probs.append('threat ids changed')
    for t in old['threats']:
        for f in set(old['threats'][t]) | set(new['threats'].get(t, {})):
            if f in DIAG_T: continue
            if old['threats'][t].get(f) != new['threats'].get(t, {}).get(f): probs.append(f'{t}.{f} changed')
    if set(old['controls']) != set(new['controls']): probs.append('control ids changed')
    for c in old['controls']:
        for f in set(old['controls'][c]) | set(new['controls'].get(c, {})):
            if f == 'at': continue
            if old['controls'][c].get(f) != new['controls'].get(c, {}).get(f): probs.append(f'control {c}.{f} changed')
    n = len(new['nodes']); ns = sum(1 for x in new['nodes'].values() if x.get('sources'))
    print(f"{s}: nodes {n} (sourced {ns}); {'OK' if not probs else '; '.join(probs)}")
    bad += bool(probs)
sys.exit(1 if bad else 0)
