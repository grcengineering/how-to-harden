#!/usr/bin/env python3
"""Run every offline test file, and prove every test file runs on GitHub.

Why this exists: `.github/workflows/test.yml` used to name each pack's tests by
hand, and nothing noticed a test file that no workflow ran. Seventeen test
files, including Sift's, passed locally and never ran on GitHub.

  run    Find the offline test files by name and run them. `make test` and the
         Content Lint job both call this, so a new test file needs no wiring.
  check  Fail when a test file is run by no workflow, or when a vendor has pack
         scripts but no test file that runs on GitHub.
  list   Print what `run` would run.

Test files are found by name:
  tests/test_*.py      unittest modules (run with `unittest discover`)
  scripts/test-*.py    standalone Python scripts
  scripts/test-*.ts    Bun tests

Exceptions and known debt live in tests/test-wiring.yml, each with a reason.
Only PyYAML is needed (it is in requirements-ci.txt).
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WIRING = ROOT / "tests" / "test-wiring.yml"
WORKFLOW_DIRS = (ROOT / ".github" / "workflows", ROOT / ".github" / "actions")
MAKEFILE = ROOT / "Makefile"
RUNNER = "scripts/offline-tests.py"

TEST_GLOBS = ("tests/test_*.py", "scripts/test-*.py", "scripts/test-*.ts")
# A "pack script" is executable code. Terraform, queries and config data are
# checked by other jobs and are not counted here.
SCRIPT_SUFFIXES = {".sh", ".py", ".ps1", ".js", ".mjs", ".cjs", ".ts", ".go", ".groovy", ".rb"}


# ─── Discovery ───────────────────────────────────────────────────────────────

def discover() -> list[str]:
    found: set[str] = set()
    for pattern in TEST_GLOBS:
        found.update(p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern) if p.is_file())
    return sorted(found)


def load_wiring() -> dict:
    data = yaml.safe_load(WIRING.read_text()) or {}
    debt = data.get("vendors_without_tests") or []
    if not isinstance(debt, list) or not all(isinstance(v, str) for v in debt):
        sys.exit(f"{WIRING.relative_to(ROOT)}: 'vendors_without_tests' must be a list of vendor directory names")
    data["vendors_without_tests"] = set(debt)
    for key in ("run_elsewhere", "not_run"):
        data[key] = data.get(key) or {}
        if not isinstance(data[key], dict):
            sys.exit(f"{WIRING.relative_to(ROOT)}: '{key}' must be a mapping of entry -> reason")
        for entry, reason in data[key].items():
            if not isinstance(reason, str) or not reason.strip():
                sys.exit(f"{WIRING.relative_to(ROOT)}: '{key}' entry {entry!r} needs a reason")
    return data


def matches_any(path: str, patterns) -> list[str]:
    return [p for p in patterns if fnmatch.fnmatchcase(path, p)]


def runner_files(files: list[str], wiring: dict) -> list[str]:
    skip = list(wiring["run_elsewhere"]) + list(wiring["not_run"])
    return [f for f in files if not matches_any(f, skip)]


# ─── run ─────────────────────────────────────────────────────────────────────

def command_for(path: str) -> list[str]:
    name = Path(path).name
    if path.startswith("tests/"):
        return [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", name]
    if path.endswith(".py"):
        return [sys.executable, path]
    bun = shutil.which("bun")
    if not bun:
        raise SystemExit(f"bun is required to run {path}; install bun (CI pins 1.4.4)")
    # --timeout matches the slowest existing suite (cognition-refresh).
    return [bun, "test", "--timeout", "30000", f"./{path}"]


def cmd_run(args) -> int:
    wiring = load_wiring()
    files = runner_files(discover(), wiring)
    if args.only:
        files = [f for f in files if matches_any(f, args.only)]
    if not files:
        print("offline-tests: no test files selected", file=sys.stderr)
        return 1
    gha = os.environ.get("GITHUB_ACTIONS") == "true"
    results: list[tuple[str, int, float]] = []
    for path in files:
        print(f"::group::{path}" if gha else f"── {path}", flush=True)
        start = time.monotonic()
        rc = subprocess.run(command_for(path), cwd=ROOT).returncode
        elapsed = time.monotonic() - start
        if gha:
            print("::endgroup::", flush=True)
        results.append((path, rc, elapsed))
        if rc != 0 and gha:
            print(f"::error file={path}::{path} failed (exit {rc})", flush=True)
    failed = [r for r in results if r[1] != 0]
    print(f"\noffline-tests: {len(results) - len(failed)} passed, {len(failed)} failed, of {len(results)} files")
    for path, rc, elapsed in results:
        print(f"  {'PASS' if rc == 0 else 'FAIL'}  {elapsed:6.1f}s  {path}")
    return 1 if failed else 0


def cmd_list(args) -> int:
    for path in runner_files(discover(), load_wiring()):
        print(path)
    return 0


# ─── check: which test files does some workflow run? ────────────────────────

def strip_comments(text: str) -> str:
    return "\n".join(re.sub(r"(^|\s)#.*$", "", line) for line in text.splitlines())


def workflow_commands() -> list[tuple[str, str]]:
    """Every `run:` script in every workflow and local composite action."""
    out: list[tuple[str, str]] = []

    def walk(node, source):
        if isinstance(node, dict):
            if isinstance(node.get("run"), str):
                out.append((source, node["run"]))
            for value in node.values():
                walk(value, source)
        elif isinstance(node, list):
            for value in node:
                walk(value, source)

    for base in WORKFLOW_DIRS:
        if not base.is_dir():
            continue
        for path in sorted(list(base.rglob("*.yml")) + list(base.rglob("*.yaml"))):
            doc = yaml.safe_load(path.read_text())
            walk(doc, path.relative_to(ROOT).as_posix())
    return out


def make_rules() -> dict[str, dict]:
    """Target -> {deps, recipe}. Enough of make for this repo's Makefile."""
    rules: dict[str, dict] = {}
    current: list[str] = []
    text = MAKEFILE.read_text().replace("\\\n", " ")
    for line in text.splitlines():
        if line.startswith("\t"):
            for target in current:
                rules[target]["recipe"].append(line[1:])
            continue
        m = re.match(r"^([A-Za-z0-9_. -]+?)\s*:(?!=)\s*(.*)$", line)
        if m and not line.startswith("."):
            targets = m.group(1).split()
            deps = m.group(2).split("##")[0].split()
            for target in targets:
                rules.setdefault(target, {"deps": [], "recipe": []})["deps"].extend(deps)
            current = targets
        elif line.strip() and not line.startswith("#"):
            current = []
    return rules


MAKE_CALL = re.compile(r"(?:^|[\s;&|(])(?:make|\$\(MAKE\))((?:\s+(?:-\S+|[A-Za-z0-9_.-]+))+)")


def expand_make(commands: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Add the recipes of every make target a workflow reaches."""
    rules = make_rules()
    seen: set[str] = set()
    out = list(commands)
    queue = list(commands)
    while queue:
        source, text = queue.pop()
        for m in MAKE_CALL.finditer(strip_comments(text)):
            for target in m.group(1).split():
                if target.startswith("-") or target in seen or target not in rules:
                    continue
                stack = [target]
                while stack:
                    t = stack.pop()
                    if t in seen or t not in rules:
                        continue
                    seen.add(t)
                    stack.extend(rules[t]["deps"])
                    recipe = "\n".join(rules[t]["recipe"])
                    item = (f"{source} → make {t}", recipe)
                    out.append(item)
                    queue.append(item)
    return out


PATH_TOKEN = re.compile(r"(?<![\w/.-])(?:\./)?((?:scripts|tests)/[A-Za-z0-9_.*?\[\]-]+)")
DISCOVER = re.compile(r"unittest\s+discover\b([^\n;&|]*)")


def referenced_patterns(text: str) -> set[str]:
    """Paths and globs a shell script names. Loops and wildcards count."""
    text = strip_comments(text)
    found = {m.group(1) for m in PATH_TOKEN.finditer(text)}
    for m in DISCOVER.finditer(text):
        args = m.group(1)
        start = re.search(r"(?:-s|--start-directory)\s+['\"]?([^'\"\s]+)", args)
        pattern = re.search(r"(?:-p|--pattern)\s+['\"]?([^'\"\s]+)", args)
        directory = (start.group(1) if start else ".").rstrip("/")
        found.add(f"{directory}/{pattern.group(1) if pattern else 'test*.py'}".removeprefix("./"))
    return found


def coverage(files: list[str], wiring: dict) -> tuple[dict[str, list[str]], bool]:
    """Map each test file to the workflow commands that run it."""
    commands = expand_make(workflow_commands())
    runs: dict[str, list[str]] = {f: [] for f in files}
    runner_used = False
    for source, text in commands:
        patterns = referenced_patterns(text)
        if RUNNER in patterns and re.search(r"offline-tests\.py['\"]?\s+run\b", text):
            runner_used = True
        for f in files:
            if matches_any(f, patterns):
                runs[f].append(source)
    if runner_used:
        for f in runner_files(files, wiring):
            runs[f].append(f"{RUNNER} run")
    return runs, runner_used


# ─── check: does every vendor with pack scripts have a test? ────────────────

def vendors_with_scripts() -> list[str]:
    vendors = []
    for vendor in sorted(p for p in (ROOT / "packs").iterdir() if p.is_dir()):
        if any(f.is_file() and f.suffix in SCRIPT_SUFFIXES for f in vendor.rglob("*")):
            vendors.append(vendor.name)
    return vendors


# A test file only counts for a vendor if it opens pack files at all
# (`packs/...` or a quoted "packs" path part). Threat & Control Model tests that
# only name vendors in a list do not count.
OPENS_PACKS = re.compile(r"packs/|[\"']packs[\"']")
PACK_TYPES = "api|cli|sdk|config|terraform|db|siem|monitoring"


def vendor_is_tested(vendor: str, texts: dict[str, str]) -> bool:
    v = re.escape(vendor)
    needle = re.compile(
        rf"packs/{v}(?:/|[\"'])"                # packs/sift/api/..., "packs/sift"
        rf"|(?<![\w-])hth-{v}-\d"                # a pack file name: hth-sift-1.03-...
        rf"|[\"']{v}[\"']"                      # ROOT / "packs" / "sift", or a slug list
        rf"|(?<![\w-]){v}/(?:{PACK_TYPES})/"   # 'humanlayer/cli/...' joined under packs
    )
    return any(OPENS_PACKS.search(t) and needle.search(t) for t in texts.values())


def cmd_check(args) -> int:
    wiring = load_wiring()
    files = discover()
    problems: list[str] = []

    runs, runner_used = coverage(files, wiring)
    if not runner_used:
        problems.append(f"no workflow runs `{RUNNER} run` (directly or through make)")

    for f in files:
        if runs[f] and matches_any(f, wiring["not_run"]):
            problems.append(f"{f}: listed under not_run in tests/test-wiring.yml, but a workflow runs it; remove the entry")
        if not runs[f] and not matches_any(f, wiring["not_run"]):
            why = "listed under run_elsewhere, but that workflow does not run it" if matches_any(f, wiring["run_elsewhere"]) else "no workflow runs it"
            problems.append(f"{f}: {why}")
    for key in ("run_elsewhere", "not_run"):
        for entry in wiring[key]:
            if not matches_any_file(entry, files):
                problems.append(f"tests/test-wiring.yml {key}: {entry!r} matches no test file; remove it")

    ran = [f for f in files if runs[f]]
    texts = {f: (ROOT / f).read_text(errors="replace") for f in ran}
    vendors = vendors_with_scripts()
    debt = wiring["vendors_without_tests"]
    tested_count = 0
    for vendor in vendors:
        tested = vendor_is_tested(vendor, texts)
        tested_count += tested
        if not tested and vendor not in debt:
            problems.append(
                f"packs/{vendor}/ has pack scripts but no test file that runs on GitHub names it. "
                f"Add tests/test_{vendor.replace('-', '_')}_packs.py or scripts/test-{vendor}-packs.py "
                f"that exercises packs/{vendor}/ offline"
            )
        if tested and vendor in debt:
            problems.append(f"packs/{vendor}/ now has a test; remove it from vendors_without_tests in tests/test-wiring.yml")
    for vendor in sorted(debt):
        if vendor not in vendors:
            problems.append(f"vendors_without_tests: {vendor!r} has no pack scripts any more; remove it")

    covered = sum(1 for f in files if runs[f])
    print(f"test wiring: {covered} of {len(files)} test files run on GitHub; "
          f"{tested_count} of {len(vendors)} vendors with pack scripts have a test "
          f"({len(debt)} listed as known debt)")
    if args.verbose:
        for f in files:
            print(f"  {f}: {', '.join(sorted(set(runs[f]))) or 'NOT RUN'}")
    if problems:
        gha = os.environ.get("GITHUB_ACTIONS") == "true"
        print(f"\ntest wiring: {len(problems)} problem(s):", file=sys.stderr)
        for p in problems:
            print(f"::error::{p}" if gha else f"  - {p}", file=sys.stderr)
        return 1
    print("test wiring: OK")
    return 0


def matches_any_file(pattern: str, files: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(f, pattern) for f in files)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run the offline test files")
    run.add_argument("only", nargs="*", help="optional globs to run a subset, e.g. 'scripts/test-sspm-*'")
    run.set_defaults(func=cmd_run)
    check = sub.add_parser("check", help="fail when a test file or vendor is not covered")
    check.add_argument("-v", "--verbose", action="store_true", help="show what runs each test file")
    check.set_defaults(func=cmd_check)
    sub.add_parser("list", help="print the files `run` would run").set_defaults(func=cmd_list)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
