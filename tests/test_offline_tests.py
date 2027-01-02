"""Offline tests for scripts/offline-tests.py: the test runner and the wiring gate.

Each case builds a small repository in a temporary folder, so the gate is
proved red and green without touching this repository's own files.
"""
import importlib.util
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("offline_tests", ROOT / "scripts" / "offline-tests.py")
ot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ot)

# Built by joining, so no line of this file is itself a coverage header.
COVERS = "# " + "hth-covers:"

PR_WORKFLOW = """\
name: Test
on:
  pull_request:
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - run: |
          make test-offline
"""

MAKEFILE = "test-offline:\n\t@python3 scripts/offline-tests.py run\n"

WIRING = """\
run_elsewhere: {}
not_run: {}
folders_without_tests:
  legacy: [api]
"""


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                    *args], check=True, capture_output=True)


class Repo:
    """A minimal repository that passes the gate until a case breaks it."""

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        write(self.root, ".github/workflows/test.yml", PR_WORKFLOW)
        write(self.root, "Makefile", MAKEFILE)
        write(self.root, "tests/test-wiring.yml", WIRING)
        write(self.root, "packs/demo/api/hth-demo-1.01-check.sh", "echo demo\n")
        write(self.root, "packs/legacy/api/hth-legacy-1.01-check.sh", "echo legacy\n")
        write(self.root, "tests/test_demo_packs.py",
              f"{COVERS} packs/demo/api\n# runs packs/demo/api/hth-demo-1.01-check.sh\n")

    def close(self):
        self._tmp.cleanup()

    def problems(self, touched=None):
        return ot.check(self.root, touched)[0]

    def covered_files(self):
        wiring = ot.load_wiring(self.root)
        files = ot.discover(self.root)
        runs, runner = ot.coverage(self.root, files, wiring)
        return {f for f in files if runs[f]}, runner


class GateTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.root = self.repo.root

    def tearDown(self):
        self.repo.close()

    def workflow(self, run: str, on: str = "pull_request") -> None:
        body = textwrap.indent(run, " " * 10)
        write(self.root, ".github/workflows/extra.yml",
              f"on:\n  {on}:\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n"
              f"      - run: |\n{body}\n")

    def test_baseline_is_green(self):
        self.assertEqual(self.repo.problems(), [])

    # ── test files that no workflow runs ──

    def test_runner_removed_goes_red(self):
        write(self.root, ".github/workflows/test.yml", PR_WORKFLOW.replace("make test-offline", "make lint"))
        problems = self.repo.problems()
        self.assertTrue(any("runs `scripts/offline-tests.py run`" in p for p in problems), problems)
        self.assertTrue(any("tests/test_demo_packs.py: no pull-request workflow runs it" in p for p in problems))

    def test_commented_runner_does_not_count(self):
        write(self.root, ".github/workflows/test.yml", PR_WORKFLOW.replace(
            "make test-offline", "python3 scripts/offline-tests.py check # python3 scripts/offline-tests.py run"))
        self.assertFalse(self.repo.covered_files()[1])

    def test_runner_with_a_subset_does_not_count_as_full_runner(self):
        write(self.root, ".github/workflows/test.yml", PR_WORKFLOW.replace(
            "make test-offline", "python3 scripts/offline-tests.py run tests/test_other.py"))
        self.assertFalse(self.repo.covered_files()[1])

    def test_echo_and_dry_run_make_do_not_count(self):
        for run in ('echo "Please run make test-offline locally"', "make -n test-offline",
                    "make --dry-run test-offline", 'echo "TODO: wire scripts/test-demo.py"',
                    "cat scripts/test-demo.py"):
            with self.subTest(run=run):
                write(self.root, "scripts/test-demo.py", "print('ok')\n")
                write(self.root, ".github/workflows/test.yml", PR_WORKFLOW.replace("make test-offline", run))
                covered, runner = self.repo.covered_files()
                self.assertFalse(runner)
                self.assertNotIn("scripts/test-demo.py", covered)

    def slow_test_runs_elsewhere(self):
        write(self.root, "scripts/test-slow.py", "print('ok')\n")
        write(self.root, "tests/test-wiring.yml",
              WIRING.replace("run_elsewhere: {}", "run_elsewhere:\n  scripts/test-slow.py: needs setup"))

    def test_dispatch_only_workflow_does_not_count(self):
        self.slow_test_runs_elsewhere()
        self.workflow("python3 scripts/test-slow.py", on="workflow_dispatch")
        self.assertNotIn("scripts/test-slow.py", self.repo.covered_files()[0])

    def test_unused_composite_action_does_not_count_and_used_one_does(self):
        self.slow_test_runs_elsewhere()
        write(self.root, ".github/actions/slow/action.yml",
              "runs:\n  using: composite\n  steps:\n    - run: python3 scripts/test-slow.py\n      shell: bash\n")
        self.assertNotIn("scripts/test-slow.py", self.repo.covered_files()[0])
        write(self.root, ".github/workflows/extra.yml",
              "on: [pull_request]\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n"
              "      - uses: ./.github/actions/slow\n")
        self.assertIn("scripts/test-slow.py", self.repo.covered_files()[0])

    def test_job_behind_if_false_does_not_count(self):
        self.slow_test_runs_elsewhere()
        write(self.root, ".github/workflows/extra.yml",
              "on: pull_request\njobs:\n  j:\n    if: false\n    runs-on: ubuntu-latest\n    steps:\n"
              "      - run: python3 scripts/test-slow.py\n")
        self.assertNotIn("scripts/test-slow.py", self.repo.covered_files()[0])

    def test_real_invocations_count(self):
        cases = {
            "python3 -I scripts/test-a.py": "scripts/test-a.py",
            'FENIC_PYTHON="$(command -v python)" bun test scripts/test-b.test.ts': "scripts/test-b.test.ts",
            "bun test --timeout 30000 ./scripts/test-c.test.ts": "scripts/test-c.test.ts",
            "for t in scripts/test-d-*.py; do\n  python \"$t\"\ndone": "scripts/test-d-one.py",
            "python3 -m unittest discover -s tests -p 'test_e_*.py'": "tests/test_e_x.py",
            "timeout 60 env X=1 python3 scripts/test-f.py": "scripts/test-f.py",
        }
        for run, path in cases.items():
            with self.subTest(run=run):
                write(self.root, path, "print('ok')\n")
                self.workflow(run)
                self.assertIn(path, self.repo.covered_files()[0])

    def test_loop_that_only_prints_does_not_count(self):
        write(self.root, "scripts/test-d-one.py", "print('ok')\n")
        self.workflow('for t in scripts/test-d-*.py; do\n  echo "$t"\ndone')
        write(self.root, ".github/workflows/test.yml", PR_WORKFLOW.replace("make test-offline", "make lint"))
        self.assertNotIn("scripts/test-d-one.py", self.repo.covered_files()[0])

    def test_make_recursion_counts(self):
        write(self.root, "Makefile", MAKEFILE + "ci:\n\t$(MAKE) inner\ninner: test-offline\n")
        write(self.root, ".github/workflows/test.yml", PR_WORKFLOW.replace("make test-offline", "make ci"))
        self.assertTrue(self.repo.covered_files()[1])

    def test_continue_on_error_does_not_count(self):
        for where in ("step", "job"):
            with self.subTest(where=where):
                step = "      - run: make test-offline\n"
                job = "  lint:\n    runs-on: ubuntu-latest\n"
                if where == "step":
                    step += "        continue-on-error: true\n"
                else:
                    job += "    continue-on-error: ${{ matrix.experimental }}\n"
                write(self.root, ".github/workflows/test.yml",
                      f"on: pull_request\njobs:\n{job}    steps:\n{step}")
                self.assertFalse(self.repo.covered_files()[1])
                self.assertTrue(any("runs `scripts/offline-tests.py run`" in p for p in self.repo.problems()))

    def go_pack(self):
        write(self.root, "packs/goco/sdk/main.go", "package main\n")
        write(self.root, "packs/goco/sdk/main_test.go", f"//{COVERS[1:]} packs/goco/sdk\n\npackage main // goco\n")
        write(self.root, "packs/goco/sdk/sub/sub_test.go", "package sub\n")

    def test_go_test_in_working_directory_counts_and_removing_the_job_goes_red(self):
        self.go_pack()
        write(self.root, ".github/workflows/go.yml",
              "on: pull_request\njobs:\n  go:\n    runs-on: ubuntu-latest\n    steps:\n"
              "      - working-directory: packs/goco/sdk\n        run: go test -count=1 -v ./...\n")
        covered = self.repo.covered_files()[0]
        self.assertIn("packs/goco/sdk/main_test.go", covered)
        self.assertIn("packs/goco/sdk/sub/sub_test.go", covered)
        self.assertEqual(self.repo.problems(), [])
        (self.root / ".github/workflows/go.yml").unlink()
        problems = self.repo.problems()
        self.assertTrue(any(p.startswith("packs/goco/sdk/main_test.go: no pull-request workflow") for p in problems))
        self.assertTrue(any(p.startswith("packs/goco/sdk/ has pack scripts") for p in problems), problems)

    def test_go_test_dot_and_cd_stay_in_their_folder(self):
        self.go_pack()
        self.workflow("cd packs/goco/sdk && go test -run TestX .")
        covered = self.repo.covered_files()[0]
        self.assertIn("packs/goco/sdk/main_test.go", covered)
        self.assertNotIn("packs/goco/sdk/sub/sub_test.go", covered)

    def test_a_go_test_file_is_not_a_pack_script(self):
        self.go_pack()
        self.assertEqual(ot.pack_folders(self.root)["packs/goco/sdk"], ["packs/goco/sdk/main.go"])

    def test_go_test_that_only_compiles_or_lists_does_not_count(self):
        self.go_pack()
        for run in ("cd packs/goco/sdk && go test -c ./...", "cd packs/goco/sdk && go test -list . ./..."):
            with self.subTest(run=run):
                self.workflow(run)
                self.assertNotIn("packs/goco/sdk/main_test.go", self.repo.covered_files()[0])

    def tf_pack(self):
        write(self.root, "packs/tfco/terraform/main.tf", "# module\n")
        write(self.root, "packs/tfco/terraform/tests/safety.tftest.hcl", "run \"plan\" {}\n")
        write(self.root, "packs/tfco/terraform/root.tftest.json", "{}\n")
        write(self.root, "packs/tfco/terraform/tests/deeper/x.tftest.hcl", "run \"x\" {}\n")

    def test_terraform_test_counts_and_removing_it_goes_red(self):
        self.tf_pack()
        self.workflow("terraform -chdir=packs/tfco/terraform init -backend=false\n"
                      "terraform -chdir=packs/tfco/terraform test")
        covered = self.repo.covered_files()[0]
        self.assertIn("packs/tfco/terraform/tests/safety.tftest.hcl", covered)
        self.assertIn("packs/tfco/terraform/root.tftest.json", covered)
        self.assertNotIn("packs/tfco/terraform/tests/deeper/x.tftest.hcl", covered)  # terraform does not recurse
        (self.root / "packs/tfco/terraform/tests/deeper/x.tftest.hcl").unlink()
        self.assertEqual(self.repo.problems(), [])
        self.workflow("terraform -chdir=packs/tfco/terraform init -backend=false\n"
                      "terraform -chdir=packs/tfco/terraform validate")
        problems = self.repo.problems()
        self.assertTrue(any(p.startswith("packs/tfco/terraform/tests/safety.tftest.hcl: no pull-request")
                            for p in problems), problems)

    def test_terraform_subcommands_that_run_no_test_do_not_count(self):
        self.tf_pack()
        for run in ("terraform -chdir=packs/tfco/terraform fmt -check -recursive",
                    "terraform -chdir=packs/tfco/terraform validate",
                    "terraform -chdir=packs/tfco/terraform plan",
                    "echo terraform -chdir=packs/tfco/terraform test"):
            with self.subTest(run=run):
                self.workflow(run)
                self.assertNotIn("packs/tfco/terraform/tests/safety.tftest.hcl", self.repo.covered_files()[0])

    def test_terraform_test_reads_working_directory_cd_test_directory_and_filter(self):
        self.tf_pack()
        write(self.root, "packs/tfco/terraform/checks/other.tftest.hcl", "run \"o\" {}\n")
        cases = {
            "cd packs/tfco/terraform && tofu test": "packs/tfco/terraform/tests/safety.tftest.hcl",
            "terraform -chdir=packs/tfco/terraform test -test-directory=checks": "packs/tfco/terraform/checks/other.tftest.hcl",
            "terraform -chdir=packs/tfco/terraform test -filter=tests/safety.tftest.hcl": "packs/tfco/terraform/tests/safety.tftest.hcl",
        }
        for run, path in cases.items():
            with self.subTest(run=run):
                self.workflow(run)
                self.assertIn(path, self.repo.covered_files()[0])
        self.workflow("terraform -chdir=packs/tfco/terraform test -filter=tests/safety.tftest.hcl")
        self.assertNotIn("packs/tfco/terraform/root.tftest.json", self.repo.covered_files()[0])
        self.assertNotIn("packs/tfco/terraform/checks/other.tftest.hcl", self.repo.covered_files()[0])
        write(self.root, ".github/workflows/extra.yml",
              "on: pull_request\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n"
              "      - working-directory: packs/tfco/terraform\n        run: terraform test\n")
        self.assertIn("packs/tfco/terraform/tests/safety.tftest.hcl", self.repo.covered_files()[0])

    def test_make_loop_with_double_dollar_counts(self):
        write(self.root, "scripts/test-g-one.py", "print('ok')\n")
        write(self.root, "tests/test-wiring.yml",
              WIRING.replace("run_elsewhere: {}", "run_elsewhere:\n  scripts/test-g-*.py: needs setup"))
        write(self.root, "Makefile", MAKEFILE + 'g:\n\t@for s in scripts/test-g-*.py; do \\\n\t\tpython3 "$$s"; \\\n\tdone\n')
        self.workflow("make g")
        self.assertIn("scripts/test-g-one.py", self.repo.covered_files()[0])

    # ── pack folders that no test covers ──

    def test_new_folder_without_test_goes_red(self):
        write(self.root, "packs/newco/api/hth-newco-1.01-check.py", "print(1)\n")
        problems = self.repo.problems()
        self.assertTrue(any(p.startswith("packs/newco/api/ has pack scripts") for p in problems), problems)

    def test_mentioning_a_vendor_without_declaring_it_does_not_count(self):
        write(self.root, "packs/grok/api/hth-grok-1.01-check.py", "print(1)\n")
        write(self.root, "tests/test_demo_packs.py",
              f"{COVERS} packs/demo/api\nfake = root / 'packs' / 'x' / \"grok\"  # a fake CLI named grok\n")
        self.assertTrue(any(p.startswith("packs/grok/api/") for p in self.repo.problems()))

    def test_declared_folder_must_exist_and_be_named_in_the_test(self):
        write(self.root, "tests/test_demo_packs.py", f"{COVERS} packs/demo/api packs/ghost/api\n# demo\n")
        self.assertTrue(any("packs/ghost/api, which is not a pack folder" in p for p in self.repo.problems()))
        write(self.root, "packs/other/api/hth-other-1.01.sh", "echo\n")
        write(self.root, "tests/test_demo_packs.py", f"{COVERS} packs/demo/api packs/other/api\n# demo\n")
        self.assertTrue(any("never mentions 'other'" in p for p in self.repo.problems()))

    def test_a_declaration_in_a_test_no_workflow_runs_does_not_count(self):
        write(self.root, "tests/test-wiring.yml", WIRING.replace("not_run: {}", "not_run:\n  tests/test_demo_packs.py: demo"))
        problems = self.repo.problems()
        self.assertTrue(any(p.startswith("packs/demo/api/ has pack scripts") for p in problems), problems)

    def test_monitoring_test_does_not_cover_api_folder(self):
        write(self.root, "packs/demo/monitoring/hth-demo-1.01-monitor.py", "print(1)\n")
        self.assertTrue(any(p.startswith("packs/demo/monitoring/ has pack scripts") for p in self.repo.problems()))

    def test_debt_entry_goes_stale_when_a_test_arrives(self):
        write(self.root, "tests/test_legacy_packs.py", f"{COVERS} packs/legacy/api\n# legacy\n")
        self.assertTrue(any("remove it from folders_without_tests" in p for p in self.repo.problems()))

    # ── --touched: a change to an untested folder fails, debt or not ──

    def test_touched_debt_folder_goes_red_and_a_test_makes_it_green(self):
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "base")
        git(self.root, "checkout", "-q", "-b", "change")
        self.assertEqual(ot.touched_pack_scripts(self.root, "main"), [])
        write(self.root, "packs/legacy/api/hth-legacy-1.01-check.sh", "echo changed\n")
        touched = ot.touched_pack_scripts(self.root, "main")
        self.assertEqual(touched, ["packs/legacy/api/hth-legacy-1.01-check.sh"])
        self.assertEqual(self.repo.problems(), [])  # debt still holds without --touched
        self.assertTrue(any("Known debt does not excuse a change" in p for p in self.repo.problems(touched)))
        write(self.root, "tests/test_legacy_packs.py", f"{COVERS} packs/legacy/api\n# legacy\n")
        write(self.root, "tests/test-wiring.yml", WIRING.replace("  legacy: [api]\n", ""))
        self.assertEqual(self.repo.problems(touched), [])

    def test_touched_without_a_merge_base_fails_closed(self):
        git(self.root, "init", "-q", "-b", "other")
        with self.assertRaises(SystemExit):
            ot.touched_pack_scripts(self.root, "no-such-ref")


if __name__ == "__main__":
    unittest.main()
