#!/usr/bin/env bash
# validate-guides.sh — Pre-push regression tests for HTH guides and pack data
#
# Catches issues that break GitHub Pages Jekyll builds:
#   1. Invalid YAML in _data/packs/*.yml
#   2. Bare code blocks without language identifiers
#   3. Malformed table separators (column count mismatch)
#   4. Tables missing required blank lines (kramdown)
#   5. Invalid frontmatter categories (5b: maturity sets, 5c: platform integrity)
#   6. Required frontmatter fields
#   7. Required structural sections
#   8. Unescaped Liquid syntax ({{ outside code blocks)
#
# Usage: bash scripts/validate-guides.sh
# Exit code: 0 = all pass, 1 = failures found

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# Git Bash for Windows: native-exe python3 can't open POSIX /c/... paths.
# Use Windows-style paths for everything handed to python, and force UTF-8
# so Windows python doesn't fall back to cp1252 when reading guides.
if command -v cygpath &>/dev/null; then
  REPO_ROOT="$(cygpath -m "${REPO_ROOT}")"
fi
export PYTHONUTF8=1
GUIDES_DIR="${REPO_ROOT}/docs/_guides"
DATA_DIR="${REPO_ROOT}/docs/_data/packs"

FAIL_COUNT=0
WARN_COUNT=0

# `|| true`: under `set -e`, ((FAIL_COUNT++)) returns the PRE-increment value, so
# the very first failure returned 0 and killed the script — the run printed the
# FAIL headline, then no detail lines, no later tests and no summary. A gate that
# goes quiet exactly when it fires is worse than no gate.
fail() { echo "  FAIL: $1"; ((FAIL_COUNT++)) || true; }
warn() { echo "  WARN: $1"; ((WARN_COUNT++)) || true; }
pass() { echo "  PASS: $1"; }

echo "═══ HTH Guide Validation ═══"
echo ""

# ─── Test 1: YAML validity of pack data files ───────────────────────────────
echo "▸ Test 1: Pack data YAML validity"
if [ -d "${DATA_DIR}" ]; then
  yaml_failures=0
  for f in "${DATA_DIR}"/*.yml; do
    [ -f "$f" ] || continue
    # Git Bash for Windows: python3 is a native exe that can't open POSIX paths
    pyf="$f"
    command -v cygpath &>/dev/null && pyf=$(cygpath -w "$f")
    if ! python3 -c "
import yaml, sys
with open(r'${pyf}', encoding='utf-8') as fh:
    try:
        yaml.safe_load(fh)
    except yaml.YAMLError as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
" 2>/tmp/hth-yaml-err; then
      fail "$(basename "$f"): $(cat /tmp/hth-yaml-err)"
      ((yaml_failures++))
    fi
  done
  [ $yaml_failures -eq 0 ] && pass "All $(ls "${DATA_DIR}"/*.yml 2>/dev/null | wc -l) pack YAML files valid"
else
  warn "No pack data directory found at ${DATA_DIR}"
fi
echo ""

# ─── Tests 2-4: Python-based content validation ─────────────────────────────
# Uses Python for performance — bash while-read loops over 116 large files are too slow
content_results=$(GUIDES_DIR="${GUIDES_DIR}" python3 << 'PYEOF'
import os, re, glob

guides_dir = os.environ["GUIDES_DIR"]
files = sorted(glob.glob(os.path.join(guides_dir, "*.md")))

bare_issues = []
sep_issues = []
table_issues = []
liquid_issues = []

for fpath in files:
    with open(fpath, 'r') as f:
        lines = f.readlines()

    fname = os.path.basename(fpath)
    in_code = False
    prev_stripped = ""

    for i, line in enumerate(lines):
        stripped = line.strip()

        # Track code block state
        if stripped.startswith('```'):
            if not in_code:
                in_code = True
                # Test 2: Check if this is a bare opening fence
                if stripped == '```':
                    bare_issues.append(f"{fname}:L{i+1}")
            else:
                in_code = False
            prev_stripped = stripped
            continue

        if in_code:
            prev_stripped = stripped
            continue

        # Test 3: Malformed table separators
        no_spaces = stripped.replace(' ', '')
        if stripped.startswith('|') and all(c in '|-' for c in no_spaces):
            sep_pipes = stripped.count('|')
            # Check if previous line is a header row
            if prev_stripped.startswith('|') and '|' in prev_stripped[1:]:
                prev_no_spaces = prev_stripped.replace(' ', '')
                if not all(c in '|-' for c in prev_no_spaces):
                    header_pipes = prev_stripped.count('|')
                    if sep_pipes > header_pipes + 1:
                        sep_issues.append(f"{fname}:L{i+1}: separator has {sep_pipes} pipes, header has {header_pipes}")

        # Test 4: Tables missing blank lines before
        is_table = stripped.startswith('|') and '|' in stripped[1:]
        if is_table and i > 0:
            prev = lines[i-1].strip()
            prev_is_table = prev.startswith('|') and '|' in prev[1:]
            prev_is_code = prev.startswith('```')
            if prev and not prev_is_table and prev != '---' and not prev_is_code:
                table_issues.append(f"{fname}:L{i+1}: missing blank line before table")

        # Test 8: Unescaped Liquid syntax ({{ or {%) outside code blocks
        if '{{' in stripped and '{% raw %}' not in stripped:
            liquid_issues.append(f"{fname}:L{i+1}: unescaped '{{{{}}' in: {stripped[:60]}")

        prev_stripped = stripped

# Output results as sections separated by markers
print("===BARE===")
print(len(bare_issues))
for issue in bare_issues[:20]:
    print(f"    {issue}")

print("===SEP===")
print(len(sep_issues))
for issue in sep_issues[:20]:
    print(f"    {issue}")

print("===TABLE===")
print(len(table_issues))
for issue in table_issues[:20]:
    print(f"    {issue}")

print("===LIQUID===")
print(len(liquid_issues))
for issue in liquid_issues[:20]:
    print(f"    {issue}")
PYEOF
)

# Parse Test 2 results
echo "▸ Test 2: Code blocks have language identifiers"
bare_section=$(echo "$content_results" | sed -n '/===BARE===/,/===SEP===/p' | sed '$d' | tail -n +2)
bare_count=$(echo "$bare_section" | head -1)
if [ "$bare_count" -gt 0 ]; then
  fail "${bare_count} bare code blocks found:"
  echo "$bare_section" | tail -n +2
  [ "$bare_count" -gt 20 ] && echo "    ... and $((bare_count - 20)) more"
else
  pass "All code blocks have language identifiers"
fi
echo ""

# Parse Test 3 results
echo "▸ Test 3: Table separator column counts match headers"
sep_section=$(echo "$content_results" | sed -n '/===SEP===/,/===TABLE===/p' | sed '$d' | tail -n +2)
sep_count=$(echo "$sep_section" | head -1)
if [ "$sep_count" -gt 0 ]; then
  fail "${sep_count} malformed table separators found:"
  echo "$sep_section" | tail -n +2
else
  pass "All table separators match header column counts"
fi
echo ""

# Parse Test 4 results
echo "▸ Test 4: Tables have required blank lines (kramdown)"
table_section=$(echo "$content_results" | sed -n '/===TABLE===/,/===LIQUID===/p' | sed '$d' | tail -n +2)
table_count=$(echo "$table_section" | head -1)
if [ "$table_count" -gt 0 ]; then
  fail "${table_count} tables missing blank lines:"
  echo "$table_section" | tail -n +2
else
  pass "All tables have required blank lines"
fi
echo ""

# Parse Test 8 results
echo "▸ Test 8: No unescaped Liquid syntax outside code blocks"
liquid_section=$(echo "$content_results" | sed -n '/===LIQUID===/,$p' | tail -n +2)
liquid_count=$(echo "$liquid_section" | head -1)
if [ "$liquid_count" -gt 0 ]; then
  fail "${liquid_count} unescaped Liquid expressions found:"
  echo "$liquid_section" | tail -n +2
else
  pass "No unescaped Liquid syntax found"
fi
echo ""

# ─── Tests 5-7: Python-based frontmatter and structure validation ────────────
meta_results=$(GUIDES_DIR="${GUIDES_DIR}" python3 << 'PYEOF'
import os, re, glob

guides_dir = os.environ["GUIDES_DIR"]
files = sorted(glob.glob(os.path.join(guides_dir, "*.md")))

VALID_CATS = {"Identity", "Security", "DevOps", "Data", "Productivity", "HR/Finance", "Marketing", "IaC", "IT Operations", "AI/ML Platform"}
# The maturity matrix: three STAGES (drafted -> reviewed -> validated) x two
# AGENTS (ai = artificial intelligence, ni = natural intelligence, i.e. a
# person). The six are not mutually exclusive, so `maturity` is a SET:
#
#     maturity: ["ai-drafted", "ai-validated"]
#
# This test exists because an unrecognised value does NOT fail anywhere else:
# docs/_includes/status-set.html falls through to a bare {% else %} that assigns
# "ai-drafted", so a typo'd or invented status silently publishes a guide whose
# banner contradicts its own frontmatter. That is the one failure mode of this
# matrix that produces zero red, so it is caught here instead.
VALID_MATURITY = {"ai-drafted", "ni-drafted", "ai-reviewed", "ni-reviewed", "ai-validated", "ni-validated"}
REQUIRED_FIELDS = ["layout", "vendor", "slug", "category", "description", "version", "maturity", "last_updated"]
REQUIRED_SECTIONS = ["Overview", "Intended Audience", "How to Use This Guide", "Scope", "Changelog"]

cat_issues = []
mat_issues = []
plat_issues = []
guides = {}
fm_issues = []
struct_issues = []

for fpath in files:
    with open(fpath, 'r') as f:
        content = f.read()
        lines = content.split('\n')

    fname = os.path.basename(fpath)

    # Extract frontmatter (between first and second ---)
    fm_match = re.match(r'^---\s*\n(.*?)\n---', content, re.DOTALL)
    fm_text = fm_match.group(1) if fm_match else ""
    fm_fields = {}
    for line in fm_text.split('\n'):
        m = re.match(r'^(\w[\w_]*):\s*(.*)', line)
        if m:
            fm_fields[m.group(1)] = m.group(2).strip().strip('"').strip("'")

    # Test 5: Valid categories
    cat_val = fm_fields.get("category", "")
    if cat_val and cat_val not in VALID_CATS:
        cat_issues.append(f"{fname}: invalid category '{cat_val}'")

    # Test 5b: Maturity must be a non-empty set of statuses the site can render,
    # and the set must be internally honest about its own order.
    mat_val = fm_fields.get("maturity", "")
    if mat_val:
        if not (mat_val.startswith("[") and mat_val.endswith("]")):
            mat_issues.append(f"{fname}: invalid maturity '{mat_val}' (expected a list, e.g. [\"ai-drafted\"] — maturity is a set, not a scalar)")
        else:
            inner = mat_val[1:-1].strip()
            members = [p.strip().strip('"').strip("'") for p in inner.split(",")] if inner else []
            members = [p for p in members if p]
            if not members:
                mat_issues.append(f"{fname}: empty maturity '{mat_val}' (expected at least one of: " + ", ".join(sorted(VALID_MATURITY)) + ")")
            else:
                bad = [p for p in members if p not in VALID_MATURITY]
                for p in bad:
                    mat_issues.append(f"{fname}: invalid maturity '{p}' (expected one of: " + ", ".join(sorted(VALID_MATURITY)) + ")")
                if not bad:
                    # Nothing can be reviewed or validated before it exists, so any
                    # higher stage has to sit on top of a *-drafted claim.
                    higher = sorted(p for p in members if p.endswith("-reviewed") or p.endswith("-validated"))
                    if higher and not any(p.endswith("-drafted") for p in members):
                        mat_issues.append(f"{fname}: maturity claims " + ", ".join(higher) + " without a *-drafted status (nothing can be reviewed or validated before it exists)")

    guides[fname[:-3]] = (fm_fields, content)

    # Test 6: Required frontmatter fields
    for field in REQUIRED_FIELDS:
        if field not in fm_fields:
            fm_issues.append(f"{fname}: missing frontmatter field '{field}'")

    # Test 7: Required structural sections
    for section in REQUIRED_SECTIONS:
        pattern = r'^#{{2,3}}\s+{}'.format(re.escape(section))
        if not re.search(pattern, content, re.MULTILINE):
            struct_issues.append(f"{fname}: missing section '{section}'")

# Test 5c: Platform integrity — the company -> platform -> product chain.
# The home page groups every guide sharing a platform_slug into one card titled
# with `platform`, and renders every other guide as its own card titled with
# `vendor`. Nothing else checks that grouping, so a company could show up twice
# (2026-10: two standalone "OpenAI" cards, and a standalone "Microsoft" card
# beside the Microsoft platform card) without a single red. Ownership itself is
# not lintable — who acquired whom is a research fact, checked by the
# create-hth-guide and update-hth-guide skills — but its fingerprints are:
#   - platform, platform_slug and product are set together or not at all
#   - each platform has one name and one hub (product "Common Controls"), or
#     every member explicitly marks a portfolio with distinct control planes
#   - the hub links every product guide, and every product guide links the hub
#   - no standalone guide carries a platform's name as its vendor
#   - no two standalone guides share a vendor (that is a platform not yet made)
platforms = {}
for slug, (fm, body) in guides.items():
    set_keys = [k for k in ("platform", "platform_slug", "product") if fm.get(k)]
    if set_keys and len(set_keys) != 3:
        plat_issues.append(f"{slug}.md: sets {', '.join(set_keys)} but platform, platform_slug and product must be set together")
    if fm.get("platform_kind") and (len(set_keys) != 3 or fm["platform_kind"] != "portfolio"):
        plat_issues.append(f"{slug}.md: platform_kind must be 'portfolio' and requires all platform fields")
    if fm.get("platform_baseline_label") and (
        len(set_keys) != 3 or fm.get("platform_kind") == "portfolio"
        or fm.get("product") == "Common Controls"
    ):
        plat_issues.append(f"{slug}.md: platform_baseline_label requires a separate Common Controls hub in the same platform")
    if fm.get("platform_slug"):
        platforms.setdefault(fm["platform_slug"], []).append(slug)
for pslug, members in sorted(platforms.items()):
    names = sorted({guides[s][0].get("platform", "") for s in members})
    if len(names) > 1:
        plat_issues.append(f"platform '{pslug}': members disagree on the platform name {names}")
    hubs = [s for s in members if guides[s][0].get("product") == "Common Controls"]
    products = [guides[s][0].get("product", "").casefold() for s in members]
    if len(set(products)) != len(products):
        plat_issues.append(f"platform '{pslug}': duplicate product labels")
    portfolio = [s for s in members if guides[s][0].get("platform_kind") == "portfolio"]
    if portfolio:
        if len(portfolio) != len(members) or len(members) < 2 or hubs:
            plat_issues.append(f"platform '{pslug}': a portfolio must have at least two uniformly marked products and no Common Controls hub")
        continue
    if len(hubs) != 1:
        plat_issues.append(f"platform '{pslug}': expected exactly one hub (product \"Common Controls\"), found {', '.join(hubs) if hubs else 'none'}")
        continue
    hub = hubs[0]
    for s in sorted(members):
        if s == hub:
            continue
        if not guides[s][0].get("platform_baseline_label") and f"/guides/{hub}/" not in guides[s][1]:
            plat_issues.append(f"{s}.md: product guide never links its hub /guides/{hub}/")
        if f"/guides/{s}/" not in guides[hub][1]:
            plat_issues.append(f"{hub}.md: hub never links its product guide /guides/{s}/")
platform_names = {}
for pslug, members in platforms.items():
    for s in members:
        label = guides[s][0].get("platform", "").casefold()
        if label in platform_names and platform_names[label] != pslug:
            plat_issues.append(f"platform '{pslug}': shares its platform name with '{platform_names[label]}'")
        platform_names[label] = pslug
standalone_by_vendor = {}
for slug, (fm, body) in sorted(guides.items()):
    if fm.get("platform_slug"):
        continue
    vendor = fm.get("vendor", "")
    if vendor.casefold() in platform_names:
        plat_issues.append(f"{slug}.md: standalone guide's vendor '{vendor}' is the name of platform '{platform_names[vendor.casefold()]}' — join that platform or correct the vendor")
    standalone_by_vendor.setdefault(vendor.casefold(), []).append(slug)
for vendor, slugs in sorted(standalone_by_vendor.items()):
    if vendor and len(slugs) > 1:
        plat_issues.append(f"vendor '{vendor}': {len(slugs)} standalone guides ({', '.join(slugs)}) — group them into one platform")

print("===CAT===")
print(len(cat_issues))
for issue in cat_issues:
    print(f"    {issue}")

print("===MAT===")
print(len(mat_issues))
for issue in mat_issues:
    print(f"    {issue}")

print("===PLAT===")
print(len(plat_issues))
for issue in plat_issues:
    print(f"    {issue}")

print("===FM===")
print(len(fm_issues))
for issue in fm_issues[:40]:
    print(f"    {issue}")

print("===STRUCT===")
print(len(struct_issues))
for issue in struct_issues[:40]:
    print(f"    {issue}")
PYEOF
)

# Parse Test 5 results
echo "▸ Test 5: Frontmatter categories are valid"
cat_section=$(echo "$meta_results" | sed -n '/===CAT===/,/===MAT===/p' | sed '$d' | tail -n +2)
cat_count=$(echo "$cat_section" | head -1)
if [ "$cat_count" -gt 0 ]; then
  fail "${cat_count} invalid categories found:"
  echo "$cat_section" | tail -n +2
else
  pass "All categories valid across $(ls "${GUIDES_DIR}"/*.md | wc -l) guides"
fi
echo ""

# Parse Test 5b results
echo "▸ Test 5b: Frontmatter maturity is a renderable, self-consistent status set"
mat_section=$(echo "$meta_results" | sed -n '/===MAT===/,/===PLAT===/p' | sed '$d' | tail -n +2)
mat_count=$(echo "$mat_section" | head -1)
if [ "$mat_count" -gt 0 ]; then
  fail "${mat_count} invalid maturity values found:"
  echo "$mat_section" | tail -n +2
else
  pass "All maturity sets render ({ai,ni}-{drafted,reviewed,validated}) and rest on a *-drafted claim"
fi
echo ""

# Parse Test 5c results
echo "▸ Test 5c: Platform grouping is consistent (linked hubs or explicit portfolios; no duplicate company cards)"
plat_section=$(echo "$meta_results" | sed -n '/===PLAT===/,/===FM===/p' | sed '$d' | tail -n +2)
plat_count=$(echo "$plat_section" | head -1)
if [ "$plat_count" -gt 0 ]; then
  fail "${plat_count} platform-integrity problems found:"
  echo "$plat_section" | tail -n +2
else
  pass "Every platform has a linked hub or an explicit portfolio, with unique product labels and no duplicate company cards"
fi
echo ""

# Parse Test 6 results
echo "▸ Test 6: Required frontmatter fields present"
fm_section=$(echo "$meta_results" | sed -n '/===FM===/,/===STRUCT===/p' | sed '$d' | tail -n +2)
fm_count=$(echo "$fm_section" | head -1)
if [ "$fm_count" -gt 0 ]; then
  fail "${fm_count} missing frontmatter fields:"
  echo "$fm_section" | tail -n +2
else
  pass "All required frontmatter fields present"
fi
echo ""

# Parse Test 7 results
echo "▸ Test 7: Required structural sections present"
struct_section=$(echo "$meta_results" | sed -n '/===STRUCT===/,$p' | tail -n +2)
struct_count=$(echo "$struct_section" | head -1)
if [ "$struct_count" -gt 0 ]; then
  fail "${struct_count} missing structural sections:"
  echo "$struct_section" | tail -n +2
else
  pass "All required structural sections present"
fi
echo ""

# ─── Summary ─────────────────────────────────────────────────────────────────
echo "═══════════════════════════════"
if [ $FAIL_COUNT -eq 0 ]; then
  echo "✅ ALL TESTS PASSED (${WARN_COUNT} warnings)"
  exit 0
else
  echo "❌ ${FAIL_COUNT} FAILURES, ${WARN_COUNT} warnings"
  exit 1
fi
