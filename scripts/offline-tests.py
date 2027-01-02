#!/usr/bin/env python3
"""Run every offline test file, and prove every test file runs on GitHub.

Why this exists: `.github/workflows/test.yml` used to name each pack's tests by
hand, and nothing noticed a test file that no workflow ran. Seventeen test
files, including Sift's, passed locally and never ran on GitHub.

  run    Find the offline test files by name and run them. `make test` and the
         Content Lint job both call this, so a new test file needs no wiring.
  check  Fail when a test file is run by no pull-request workflow, or when a
         pack folder with scripts has no test that runs on GitHub.
         --touched also fails when this branch adds or changes a pack script in
         a folder with no test, even one listed as known debt.
  list   Print what `run` would run.

Test files are found by name:
  tests/test_*.py      unittest modules (run with `unittest discover`)
  scripts/test-*.py    standalone Python scripts
  scripts/test-*.ts    Bun tests
  packs/**/*_test.go   Go tests beside a Go pack (`go test`)
  packs/**/*.tftest.hcl, *.tftest.json
                       Terraform tests (`terraform test` or `tofu test`)
The Go and Terraform tests need a toolchain and pinned dependencies, so `run`
never runs them and a workflow of their own must.

A test names the pack folders it exercises in a header line, for example:
  # hth-covers: packs/sift/api packs/sift/monitoring
(`//` instead of `#` in a Bun test). A pack folder is `packs/<vendor>/<type>`.

Exceptions and known debt live in tests/test-wiring.yml, each with a reason.
Only PyYAML is needed (it is in requirements-ci.txt).
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RUNNER = "scripts/offline-tests.py"
WIRING = "tests/test-wiring.yml"

TEST_GLOBS = ("tests/test_*.py", "scripts/test-*.py", "scripts/test-*.ts", "packs/**/*_test.go",
              "packs/**/*.tftest.hcl", "packs/**/*.tftest.json")
# Tests that need a toolchain and pinned dependencies (go mod download,
# terraform init). `run` never runs them; their own workflow must, or the
# check fails.
TOOLCHAIN_TESTS = ("_test.go", ".tftest.hcl", ".tftest.json")
SKIP_DIRS = {"node_modules", "vendor", ".git"}
# A "pack script" is executable code. Terraform, queries and config data are
# checked by other jobs and are not counted here.
SCRIPT_SUFFIXES = {".sh", ".py", ".ps1", ".js", ".mjs", ".cjs", ".ts", ".go", ".groovy", ".rb"}
# Events that run a workflow for a pull request. A workflow that only runs on
# workflow_dispatch, schedule, push or release does not gate a pull request.
PR_EVENTS = {"pull_request"}


# ─── Discovery ───────────────────────────────────────────────────────────────

def discover(root: Path) -> list[str]:
    found: set[str] = set()
    for pattern in TEST_GLOBS:
        found.update(p.relative_to(root).as_posix() for p in root.glob(pattern)
                     if p.is_file() and not SKIP_DIRS & set(p.relative_to(root).parts))
    return sorted(found)


def load_wiring(root: Path) -> dict:
    path = root / WIRING
    data = yaml.safe_load(path.read_text()) or {}
    for key in ("run_elsewhere", "not_run"):
        data[key] = data.get(key) or {}
        if not isinstance(data[key], dict):
            sys.exit(f"{WIRING}: '{key}' must be a mapping of entry -> reason")
        for entry, reason in data[key].items():
            if not isinstance(reason, str) or not reason.strip():
                sys.exit(f"{WIRING}: '{key}' entry {entry!r} needs a reason")
    debt = data.get("folders_without_tests") or {}
    if not isinstance(debt, dict) or not all(
        isinstance(v, str) and isinstance(t, list) and all(isinstance(x, str) for x in t) for v, t in debt.items()
    ):
        sys.exit(f"{WIRING}: 'folders_without_tests' must map a vendor to a list of pack types")
    data["folders_without_tests"] = {f"packs/{v}/{t}" for v, types in debt.items() for t in types}
    return data


def matches_any(path: str, patterns) -> list[str]:
    return [p for p in patterns if fnmatch.fnmatchcase(path, p)]


def runner_files(files: list[str], wiring: dict) -> list[str]:
    """What `run` runs. Never Go or Terraform tests: their workflow must, or the check fails."""
    skip = list(wiring["run_elsewhere"]) + list(wiring["not_run"])
    return [f for f in files if not f.endswith(TOOLCHAIN_TESTS) and not matches_any(f, skip)]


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
    wiring = load_wiring(ROOT)
    files = runner_files(discover(ROOT), wiring)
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
    for path in runner_files(discover(ROOT), load_wiring(ROOT)):
        print(path)
    return 0


# ─── check: which workflow steps run for a pull request? ────────────────────

def is_disabled(node: dict) -> bool:
    """A job or step that never runs (`if:` is the literal false), or whose
    failure cannot fail the pull request (`continue-on-error` set to anything
    but false, including an expression)."""
    cond = node.get("if")
    if cond is False:
        return True
    if isinstance(cond, str) and re.fullmatch(r"\s*(\$\{\{\s*)?false(\s*\}\})?\s*", cond):
        return True
    return node.get("continue-on-error", False) not in (False, "false")


def triggers(doc: dict) -> set[str]:
    on = doc.get("on", doc.get(True))  # YAML 1.1 reads a bare `on:` key as True
    if isinstance(on, str):
        return {on}
    if isinstance(on, list):
        return set(on)
    if isinstance(on, dict):
        return set(on)
    return set()


def pr_run_scripts(root: Path) -> list[tuple[str, str, str]]:
    """Every `run:` script a pull request can reach.

    Returns (source, script, working directory). Counts workflows triggered by
    pull_request, the reusable workflows and local composite actions their
    jobs call, and skips jobs and steps that never run or cannot fail the
    pull request. Unused actions and dispatch-only workflows do not count.
    """
    out: list[tuple[str, str, str]] = []
    seen: set[str] = set()

    def load(rel: str):
        path = root / rel
        if not path.is_file():
            return None
        return yaml.safe_load(path.read_text()) or {}

    def default_dir(node) -> str:
        run = ((node or {}).get("defaults") or {}).get("run") or {}
        return run.get("working-directory") or ""

    def steps(step_list, source, cwd=""):
        for step in step_list or []:
            if not isinstance(step, dict) or is_disabled(step):
                continue
            if isinstance(step.get("run"), str):
                out.append((source, step["run"], step.get("working-directory") or cwd))
            uses = step.get("uses")
            if isinstance(uses, str) and uses.startswith("./"):
                action(uses[2:].rstrip("/"))

    def action(rel_dir: str):
        for name in ("action.yml", "action.yaml"):
            rel = f"{rel_dir}/{name}"
            if rel in seen:
                return
            doc = load(rel)
            if doc is not None:
                seen.add(rel)
                runs = doc.get("runs") or {}
                if runs.get("using") == "composite":
                    steps(runs.get("steps"), rel)
                return

    def workflow(rel: str):
        if rel in seen:
            return
        seen.add(rel)
        doc = load(rel)
        if not doc:
            return
        for job in (doc.get("jobs") or {}).values():
            if not isinstance(job, dict) or is_disabled(job):
                continue
            uses = job.get("uses")
            if isinstance(uses, str) and uses.startswith("./"):
                workflow(uses[2:].split("@")[0])
            steps(job.get("steps"), rel, default_dir(job) or default_dir(doc))

    wf_dir = root / ".github" / "workflows"
    if wf_dir.is_dir():
        for path in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
            doc = yaml.safe_load(path.read_text()) or {}
            if triggers(doc) & PR_EVENTS:
                workflow(path.relative_to(root).as_posix())
    return out


# ─── check: a small shell reader ────────────────────────────────────────────
#
# It credits a test file only when a command that executes code is given it:
# an interpreter (python, bun, bash, node, pytest) with the file as its script
# or test argument, the file run directly, `unittest discover`, `go test` on
# the file's package, `terraform test` or `tofu test` in the file's folder
# (fmt, init, validate and plan run no test), a `for` loop whose body hands the
# loop variable to an interpreter, or a make target whose recipe does one of
# those. Paths are read from the step's working-directory and any `cd`.
# `echo scripts/test-x.py`, comments, `make -n`, `go test -c` and
# `offline-tests.py run <subset>` credit nothing.

SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", "((", "))", ";;", "\n"}
RESERVED = {"do", "then", "else", "elif", "{", "}", "!"}
WRAPPERS = {"env", "time", "exec", "command", "nice", "nohup", "sudo"}
INTERPRETER = re.compile(r"(?:.*/)?(python(?:3(?:\.\d+)?)?|bun|node|bash|sh|pytest|deno)")
TEST_PATH = re.compile(r"(?:scripts|tests)/[A-Za-z0-9_.*?\[\]-]+")
UNKNOWN_DIR = "\0"  # after `cd $VAR`: relative paths can no longer be resolved
DRY_RUN = {"-n", "--dry-run", "--just-print", "--recon", "-q", "--question", "-p", "--print-data-base"}
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")


def tokenize(script: str) -> list[str]:
    """Shell words and operators, with comments dropped and newlines kept."""
    script = script.replace("\\\n", " ").replace("$(MAKE)", "make").replace("${MAKE}", "make")
    tokens: list[str] = []
    for line in script.splitlines():
        line = line.lstrip()
        line = line.lstrip("@-+") if line[:1] in "@-+" else line  # make recipe prefixes
        lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|()")
        lexer.whitespace_split = True
        try:
            tokens.extend(lexer)
        except ValueError:  # unbalanced quotes: fall back to plain words
            tokens.extend(line.split())
        tokens.append("\n")
    return tokens


def simple_commands(tokens: list[str]) -> list[list[str]]:
    commands: list[list[str]] = []
    current: list[str] = []
    for tok in tokens:
        if tok in SEPARATORS or (not current and tok in RESERVED):
            if current:
                commands.append(current)
            current = []
            continue
        if not current and tok in {"done", "fi", "esac"}:
            commands.append([tok])
            continue
        current.append(tok)
    if current:
        commands.append(current)
    return commands


def strip_prefix(words: list[str]) -> list[str]:
    """Drop `VAR=value`, and wrappers such as env and timeout."""
    i = 0
    while i < len(words):
        w = words[i]
        if ASSIGNMENT.match(w):
            i += 1
        elif w in WRAPPERS:
            i += 1
            while i < len(words) and (words[i].startswith("-") or ASSIGNMENT.match(words[i])):
                i += 1
        elif w == "timeout":
            i += 1
            while i < len(words) and words[i].startswith("-"):
                i += 1
            i += 1  # the duration
        else:
            break
    return words[i:]


def resolve(word: str, cwd: str) -> str | None:
    """A relative path, as seen from the repository root; None if unknowable."""
    if word.startswith(("/", "$", "~")) or cwd == UNKNOWN_DIR:
        return None
    path = posixpath.normpath(posixpath.join(cwd, word)) if cwd else posixpath.normpath(word)
    return None if path.startswith("..") else path


def test_path(word: str, cwd: str = "") -> str | None:
    path = resolve(word, cwd)
    return path if path and TEST_PATH.fullmatch(path) else None


def discover_pattern(args: list[str]) -> str:
    start, pattern = ".", "test*.py"
    positional = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-s", "--start-directory") and i + 1 < len(args):
            start, i = args[i + 1], i + 2
            continue
        if a in ("-p", "--pattern") and i + 1 < len(args):
            pattern, i = args[i + 1], i + 2
            continue
        if a in ("-t", "--top-level-directory") and i + 1 < len(args):
            i += 2
            continue
        if not a.startswith("-"):
            positional.append(a)
        i += 1
    if positional:
        start = positional[0]
        if len(positional) > 1:
            pattern = positional[1]
    return f"{start.rstrip('/')}/{pattern}"


SHALLOW = "shallow:"  # a pattern that must not reach into subfolders


def pattern_matches(path: str, pattern: str) -> bool:
    """fnmatch, whose * also crosses "/"; a SHALLOW pattern stays in its folder."""
    if pattern.startswith(SHALLOW):
        pattern = pattern[len(SHALLOW):]
        if path.count("/") != pattern.count("/"):
            return False
    return fnmatch.fnmatchcase(path, pattern)


GO_VALUE_FLAGS = {"-run", "-skip", "-timeout", "-tags", "-p", "-parallel", "-count", "-cpu", "-bench",
                  "-benchtime", "-coverprofile", "-covermode", "-coverpkg", "-exec", "-o", "-vet", "-shuffle"}


def go_test_patterns(args: list[str], cwd: str) -> list[str]:
    """`go test [flags] [packages]`: the _test.go files of each local package."""
    packages, i = [], 0
    if any(a in ("-c", "-list") or a.startswith("-list=") for a in args):
        return []  # compiles or lists tests without running them
    while i < len(args):
        a = args[i]
        if a.startswith("-"):
            i += 2 if a in GO_VALUE_FLAGS else 1
            continue
        packages.append(a)
        i += 1
    out = []
    for pkg in packages or ["."]:
        if not pkg.startswith("."):
            continue  # an import path, not a folder in this repository
        recursive = pkg.endswith("/...")
        folder = resolve(pkg.removesuffix("/...") or ".", cwd)
        if folder is not None:
            base = "" if folder == "." else folder + "/"
            out.append(f"{base}*_test.go" if recursive else f"{SHALLOW}{base}*_test.go")
    return out


def terraform_test_patterns(args: list[str], cwd: str) -> list[str]:
    """`terraform [-chdir=DIR] test [options]`: the tests Terraform would run.

    Terraform reads *.tftest.hcl and *.tftest.json from the working folder and
    from its test directory (default `tests`), not from deeper folders.
    `-filter` narrows the run to the files named. Any other subcommand
    (fmt, init, validate, plan) runs no test.
    """
    folder, i = cwd, 0
    while i < len(args) and args[i].startswith("-"):
        if args[i].startswith("-chdir="):
            folder = resolve(args[i].split("=", 1)[1], cwd)
            if folder is None:
                return []
        i += 1
    if args[i:i + 1] != ["test"]:
        return []
    test_dir, filters, rest, j = "tests", [], args[i + 1:], 0
    while j < len(rest):
        a = rest[j]
        for name in ("-test-directory", "-filter"):
            value = None
            if a.startswith(name + "="):
                value = a.split("=", 1)[1]
            elif a == name and j + 1 < len(rest):
                value, j = rest[j + 1], j + 1
            if value is not None:
                if name == "-filter":
                    filters.append(value)
                else:
                    test_dir = value
        j += 1
    base = "" if folder in ("", ".") else folder
    if filters:
        return [p for f in filters if (p := resolve(f, base))]
    out = []
    for where in (base, resolve(test_dir, base)):
        if where is None:
            continue
        prefix = "" if where in ("", ".") else where + "/"
        out += [f"{SHALLOW}{prefix}*.tftest.hcl", f"{SHALLOW}{prefix}*.tftest.json"]
    return out


class Reach:
    """What a set of commands runs: test file patterns, and the full runner."""

    def __init__(self):
        self.patterns: set[str] = set()
        self.runner = False
        self.cwd = ""  # relative to the repository root


def interpret(words: list[str], reach: Reach, loop_vars: dict[str, list[str]], make_target) -> None:
    words = strip_prefix(words)
    if not words:
        return
    verb, args = words[0], words[1:]

    if verb == "cd":
        target = [a for a in args if a != "--"]
        reach.cwd = resolve(target[0], reach.cwd) or UNKNOWN_DIR if target else UNKNOWN_DIR
        if reach.cwd == ".":
            reach.cwd = ""
        return

    if verb in ("pushd", "popd"):
        reach.cwd = UNKNOWN_DIR
        return

    direct = test_path(verb, reach.cwd)
    if direct:
        reach.patterns.add(direct)
        if direct == RUNNER and args == ["run"]:
            reach.runner = True
        return

    if verb == "make":
        if reach.cwd:
            return  # another folder's Makefile
        if any(a in DRY_RUN or a.startswith(("-C", "-f", "--directory", "--file", "--makefile")) for a in args):
            return
        if any(a.startswith("-") and not a.startswith("--") and set(a[1:]) & set("nqpCf") for a in args):
            return  # combined short flags such as -kn
        for target in args:
            if not target.startswith("-") and not ASSIGNMENT.match(target):
                make_target(target)
        return

    if verb in ("xargs",):
        interpret([w for w in args if not w.startswith("-")], reach, loop_vars, make_target)
        return

    if verb == "go":
        if args[:1] == ["test"]:
            reach.patterns.update(go_test_patterns(args[1:], reach.cwd))
        return

    if posixpath.basename(verb) in ("terraform", "tofu"):
        reach.patterns.update(terraform_test_patterns(args, reach.cwd))
        return

    m = INTERPRETER.fullmatch(verb)
    if not m:
        return
    kind = m.group(1)
    rest = list(args)

    def expand(word: str) -> list[str]:
        for var, items in loop_vars.items():
            if word in (f"${var}", f"${{{var}}}"):
                return items
        p = test_path(word, reach.cwd)
        return [p] if p else []

    if kind.startswith("python"):
        while rest and rest[0].startswith("-") and rest[0] not in ("-m", "-c"):
            rest = rest[1:]
        if not rest or rest[0] == "-c":
            return
        if rest[0] == "-m" and len(rest) > 1:
            module, margs = rest[1], rest[2:]
            if module == "unittest" and margs[:1] == ["discover"]:
                pattern = resolve(discover_pattern(margs[1:]), reach.cwd)
                if pattern:
                    reach.patterns.add(pattern)
            elif module == "unittest":
                for a in margs:
                    reach.patterns.update(expand(a))
            elif module == "pytest":
                for a in margs:
                    reach.patterns.update(expand(a))
            return
        script = expand(rest[0])
        reach.patterns.update(script)
        if script == [RUNNER] and rest[1:] == ["run"]:
            reach.runner = True
        return

    if kind == "bun":
        if rest[:1] == ["test"]:
            i = 1
            while i < len(rest):
                a = rest[i]
                if a in ("--timeout", "--preload", "--rerun-each", "--test-name-pattern", "-t"):
                    i += 2
                    continue
                if not a.startswith("-"):
                    reach.patterns.update(expand(a))
                i += 1
            return
        if rest[:1] == ["run"]:
            rest = rest[1:]
        rest = [a for a in rest if not a.startswith("-")]
        if rest:
            reach.patterns.update(expand(rest[0]))
        return

    if kind == "pytest":
        for a in rest:
            reach.patterns.update(expand(a))
        return

    # bash, sh, node, deno: the first operand is the script.
    while rest and rest[0].startswith("-"):
        if rest[0] == "-c" and len(rest) > 1:
            scan(rest[1], reach, make_target, reach.cwd)
            return
        rest = rest[1:]
    if kind == "deno" and rest[:1] in (["run"], ["test"]):
        rest = [a for a in rest[1:] if not a.startswith("-")]
    if rest:
        reach.patterns.update(expand(rest[0]))


def scan(script: str, reach: Reach, make_target, cwd: str = "") -> None:
    """Credit what one shell script runs, starting in folder cwd."""
    outer, reach.cwd = reach.cwd, cwd
    loops: list[tuple[str, list[str]]] = []
    for words in simple_commands(tokenize(script)):
        if words[0] == "done":
            if loops:
                loops.pop()
            continue
        if words[0] == "for" and len(words) >= 3 and words[2] == "in":
            items = [p for w in words[3:] if (p := test_path(w, reach.cwd))]
            loops.append((words[1], items))
            continue
        interpret(words, reach, dict(loops), make_target)
    reach.cwd = outer


def make_rules(root: Path) -> dict[str, dict]:
    """Target -> {deps, recipe}. Enough of make for this repo's Makefile."""
    rules: dict[str, dict] = {}
    makefile = root / "Makefile"
    if not makefile.is_file():
        return rules
    current: list[str] = []
    text = makefile.read_text().replace("\\\n", " ")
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


def reach_of(scripts: list[tuple[str, str, str]], root: Path) -> tuple[dict[str, set[str]], bool]:
    """Pattern -> the workflow files that run it, and whether the full runner runs."""
    rules = make_rules(root)
    found: dict[str, set[str]] = {}
    runner = False
    for source, script, cwd in scripts:
        done: set[str] = set()
        reach = Reach()

        def make_target(target: str, reach=reach, done=done):
            if target in done or target not in rules:
                return
            done.add(target)
            for dep in rules[target]["deps"]:
                make_target(dep)
            for line in rules[target]["recipe"]:  # make runs each recipe line in its own shell
                scan(line.replace("$$", "$"), reach, make_target)

        start = (resolve(cwd, "") or UNKNOWN_DIR) if cwd else ""
        scan(script, reach, make_target, "" if start == "." else start)
        for p in reach.patterns:
            found.setdefault(p, set()).add(source)
        runner = runner or reach.runner
    return found, runner


def coverage(root: Path, files: list[str], wiring: dict) -> tuple[dict[str, list[str]], bool]:
    """Map each test file to the pull-request workflows that run it."""
    found, runner_used = reach_of(pr_run_scripts(root), root)
    runs: dict[str, list[str]] = {f: [] for f in files}
    for pattern, sources in found.items():
        for f in files:
            if pattern_matches(f, pattern):
                runs[f].extend(sorted(sources))
    if runner_used:
        for f in runner_files(files, wiring):
            runs[f].append(f"{RUNNER} run")
    return runs, runner_used


# ─── check: does every pack folder with scripts have a test? ────────────────

def is_pack_script(root: Path, path: Path) -> bool:
    """Pack code, not the pack's own tests (a Go package keeps its tests beside it)."""
    return (path.is_file() and path.suffix in SCRIPT_SUFFIXES and not path.name.endswith("_test.go")
            and not SKIP_DIRS & set(path.relative_to(root).parts))


def pack_folders(root: Path) -> dict[str, list[str]]:
    """packs/<vendor>/<type> -> its scripts. Scripts at packs/<vendor>/ are
    shared helpers and belong to every folder of that vendor."""
    folders: dict[str, list[str]] = {}
    packs = root / "packs"
    if not packs.is_dir():
        return folders
    for f in sorted(packs.rglob("*")):
        if not is_pack_script(root, f):
            continue
        parts = f.relative_to(root).parts
        if len(parts) >= 4:
            folders.setdefault("/".join(parts[:3]), []).append(f.relative_to(root).as_posix())
    return folders


HEADER = re.compile(r"^[ \t]*(?:#|//)[ \t]*hth-covers:(.*)$", re.M)


def declared(text: str) -> list[str]:
    return [w.rstrip(",") for m in HEADER.finditer(text) for w in m.group(1).split()]


def folder_of(path: str) -> str | None:
    """packs/<vendor>/<type> for a pack script, or packs/<vendor> for a shared helper."""
    parts = path.split("/")
    if parts[0] != "packs" or len(parts) < 3:
        return None
    return "/".join(parts[:3]) if len(parts) >= 4 else "/".join(parts[:2])


def is_covered(folder: str, covered: dict) -> bool:
    if folder.count("/") == 1:  # a helper at packs/<vendor>/ needs a test of any of its folders
        return any(c.startswith(folder + "/") for c in covered)
    return folder in covered


def touched_pack_scripts(root: Path, base: str | None) -> list[str]:
    """Pack scripts this branch adds or changes against its merge base."""
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)

    refs = [base] if base else [r for r in (
        f"origin/{os.environ['GITHUB_BASE_REF']}" if os.environ.get("GITHUB_BASE_REF") else None,
        "origin/main", "main") if r]
    merge_base = None
    for ref in refs:
        if git("rev-parse", "--verify", "-q", ref).returncode == 0:
            out = git("merge-base", "HEAD", ref)
            if out.returncode == 0 and out.stdout.strip():
                merge_base = out.stdout.strip()
                break
    if not merge_base:
        raise SystemExit(f"check --touched: no merge base with {', '.join(refs)} "
                         "(shallow clone? CI needs fetch-depth: 0)")
    changed = git("diff", "--name-only", "--diff-filter=AMRC", merge_base, "--", "packs")
    untracked = git("ls-files", "--others", "--exclude-standard", "--", "packs")
    if changed.returncode or untracked.returncode:
        raise SystemExit(f"check --touched: git failed: {changed.stderr or untracked.stderr}")
    paths = set(changed.stdout.splitlines()) | set(untracked.stdout.splitlines())
    return sorted(p for p in paths if is_pack_script(root, root / p))


def check(root: Path, touched: list[str] | None = None) -> tuple[list[str], list[str]]:
    """Return (problems, summary lines)."""
    wiring = load_wiring(root)
    files = discover(root)
    problems: list[str] = []

    runs, runner_used = coverage(root, files, wiring)
    if not runner_used:
        problems.append(f"no pull-request workflow runs `{RUNNER} run` (directly or through make)")

    for f in files:
        if runs[f] and matches_any(f, wiring["not_run"]):
            problems.append(f"{f}: listed under not_run in {WIRING}, but a workflow runs it; remove the entry")
        if not runs[f] and not matches_any(f, wiring["not_run"]):
            why = ("listed under run_elsewhere, but no pull-request workflow runs it"
                   if matches_any(f, wiring["run_elsewhere"]) else "no pull-request workflow runs it")
            problems.append(f"{f}: {why}")
    for key in ("run_elsewhere", "not_run"):
        for entry in wiring[key]:
            if not any(fnmatch.fnmatchcase(f, entry) for f in files):
                problems.append(f"{WIRING} {key}: {entry!r} matches no test file; remove it")

    folders = pack_folders(root)
    covered: dict[str, list[str]] = {}
    for f in files:
        text = (root / f).read_text(errors="replace")
        for folder in declared(text):
            if folder not in folders:
                problems.append(f"{f}: hth-covers names {folder}, which is not a pack folder with scripts")
                continue
            vendor = folder.split("/")[1]
            body = HEADER.sub("", text)
            if vendor not in body:
                problems.append(f"{f}: hth-covers names {folder}, but the test never mentions {vendor!r}")
                continue
            if runs[f]:
                covered.setdefault(folder, []).append(f)

    debt = wiring["folders_without_tests"]
    for folder in folders:
        if folder in covered and folder in debt:
            problems.append(f"{folder} now has a test ({covered[folder][0]}); remove it from "
                            f"folders_without_tests in {WIRING}")
        if folder not in covered and folder not in debt:
            problems.append(f"{folder}/ has pack scripts but no test that runs on GitHub covers it. "
                            f"Add or extend a test that runs them offline, with the line "
                            f"`# hth-covers: {folder}` (see create-code-pack Phase 4 step 6)")
    for folder in sorted(debt - set(folders)):
        problems.append(f"folders_without_tests: {folder} has no pack scripts any more; remove it")

    touched_msg = ""
    if touched is not None:
        bad = sorted({folder_of(p) for p in touched if folder_of(p) and not is_covered(folder_of(p), covered)})
        for folder in bad:
            names = ", ".join(p for p in touched if folder_of(p) == folder)
            problems.append(f"{folder}: this branch adds or changes {names}, and no test that runs on "
                            f"GitHub covers {folder}. Known debt does not excuse a change: add a test with "
                            f"`# hth-covers: {folder}`")
        touched_msg = f"; {len(touched)} pack script(s) touched on this branch"

    summary = [
        f"test wiring: {sum(1 for f in files if runs[f])} of {len(files)} test files run on GitHub; "
        f"{len(covered)} of {len(folders)} pack folders have a test "
        f"({len(debt & set(folders))} listed as known debt){touched_msg}"
    ]
    return problems, summary + [f"  {f}: {', '.join(sorted(set(runs[f]))) or 'NOT RUN'}" for f in files]


def cmd_check(args) -> int:
    touched = touched_pack_scripts(ROOT, args.base) if args.touched else None
    problems, summary = check(ROOT, touched)
    print(summary[0])
    if args.verbose:
        print("\n".join(summary[1:]))
    if problems:
        gha = os.environ.get("GITHUB_ACTIONS") == "true"
        print(f"\ntest wiring: {len(problems)} problem(s):", file=sys.stderr)
        for p in problems:
            print(f"::error::{p}" if gha else f"  - {p}", file=sys.stderr)
        return 1
    print("test wiring: OK")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run the offline test files")
    run.add_argument("only", nargs="*", help="optional globs to run a subset, e.g. 'scripts/test-sspm-*'")
    run.set_defaults(func=cmd_run)
    chk = sub.add_parser("check", help="fail when a test file or pack folder is not covered")
    chk.add_argument("-v", "--verbose", action="store_true", help="show what runs each test file")
    chk.add_argument("--touched", action="store_true",
                     help="also fail when this branch adds or changes a pack script in a folder with no test")
    chk.add_argument("--base", help="git ref to diff against for --touched (default: $GITHUB_BASE_REF, origin/main, main)")
    chk.set_defaults(func=cmd_check)
    sub.add_parser("list", help="print the files `run` would run").set_defaults(func=cmd_list)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
