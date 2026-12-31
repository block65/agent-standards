#!/usr/bin/env python3
"""Tests for jev_naming.py. Nothing reaches Jev: scores are made up.

Usage: test_jev_naming.py
"""

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
import jev_naming as jev  # noqa: E402


class RepoTestCase(unittest.TestCase):
    """Runs each test inside a fresh git repository."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        subprocess.run(["git", "init", "-q"], check=True)

    def copy_fixture(self, name, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURES / name, path)

    def commit_all(self):
        subprocess.run(["git", "add", "."], check=True)
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *identity, "commit", "-qm", "x"], check=True)

    def run_script(self, *args):
        return subprocess.run([SCRIPTS / "jev_naming.py", *args], capture_output=True, text=True, check=False)

    def list_names(self, *args):
        out = self.run_script("--dry-run", *args).stdout
        return [line.split(" — ")[1] for line in out.splitlines()]


class ObjectionTest(unittest.TestCase):
    def list_objections(self, name, **scores):
        return jev.list_objections(name, dict.fromkeys(jev.CHECKS, 0) | scores)

    def test_each_check_objects_from_its_cut_off(self):
        for check, (cut, _) in jev.CHECKS.items():
            with self.subTest(check):
                self.assertEqual(self.list_objections("footer", **{check: cut}), [check])
                self.assertEqual(self.list_objections("footer", **{check: cut - 0.01}), [])

    def test_a_name_that_starts_with_a_verb_is_no_noun(self):
        names = ["getFooter", "to_footer", "isStored", "has_footer", "dangerousCreateFooter", "maybe_fetch_footer", "_build_footer", "mockFooter"]
        for name in names:
            with self.subTest(name):
                self.assertEqual(self.list_objections(name, noun=0.9), [])

    def test_a_noun_that_only_looks_like_a_verb_is_still_a_noun(self):
        for name in ("storedFooter", "maybeFooter", "tokenFooter", "issueFooter"):
            with self.subTest(name):
                self.assertEqual(self.list_objections(name, noun=0.9), ["noun"])

    def test_several_checks_can_object_to_one_name(self):
        self.assertEqual(self.list_objections("getFooter", untrue=0.9, ambiguous=0.9), ["untrue", "ambiguous"])


class RequestTest(RepoTestCase):
    def test_conventions_go_only_with_noun_and_untrue(self):
        self.copy_fixture("get_name.ts", "a.ts")
        [function] = jev.collect_functions("a.ts")
        requests = jev.build_requests(function, jev.list_conventions())

        self.assertEqual([list(questions) for _, questions in requests], [["ambiguous"], ["noun", "untrue"], ["number"]])
        self.assertEqual(["conventions" in state for state, _ in requests], [False, True, False])
        for state, _ in requests:
            self.assertEqual(state["function"]["name"], "getName")
            self.assertEqual(state["function"]["language"], "TypeScript")

    def test_conventions_come_from_every_table(self):
        verbs = {row["verbs"] for row in jev.list_conventions()}
        self.assertLessEqual({"get", "build", "parse, serialize", "find"}, verbs)

    def test_an_objection_prints_its_rule_and_the_nearest_clean_names(self):
        self.copy_fixture("footer.ts", "a.ts")
        self.copy_fixture("header.ts", "b.ts")

        def answer(state, questions):
            is_noun = state["function"]["name"] in ("footer", "header")
            return {"model": "jev-test", "answers": {check: {"noul": 0.9 if check == "noun" and is_noun else 0.1} for check in questions}}

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(jev, "ask_jev", answer),
            mock.patch.object(sys, "argv", ["jev_naming.py", "a.ts", "b.ts"]),
            mock.patch.dict(os.environ, TYPESAFE_API_KEY="unused"),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            jev.main()

        rule = "start with a verb for what the body does, not a noun for its result"
        self.assertEqual(
            out.getvalue().splitlines(),
            [
                f"a.ts:1 — footer — JUDGE noun — {rule}",
                "  names no check objected to: getHere, getThere",
                f"b.ts:2 — header — JUDGE noun — {rule}",
                "  names no check objected to: getThere, getHere",
            ],
        )
        self.assertEqual(err.getvalue(), "2 of 4 functions raised by jev-test.\n")


class TargetTest(RepoTestCase):
    def test_paths_resolve_from_a_subdirectory(self):
        self.copy_fixture("inner.rs", "crate/src/a.rs")
        os.chdir("crate")
        self.assertEqual(self.list_names("src/a.rs"), ["inner"])
        self.assertNotEqual(self.run_script("--dry-run", "src/missing.rs").returncode, 0)

    def test_a_range_is_not_read_as_a_git_option(self):
        self.copy_fixture("get_name.ts", "a.ts")
        self.commit_all()
        self.copy_fixture("get_name_changed.ts", "a.ts")
        self.run_script("--dry-run", "--range=--output=written.txt")
        self.assertFalse(Path("written.txt").exists())


class TypeScriptTest(RepoTestCase):
    def test_declarations_and_arrow_functions_are_listed(self):
        self.copy_fixture("declarations.ts", "a.ts")
        self.assertEqual(self.list_names("a.ts"), ["getName", "toId"])


class RustTest(RepoTestCase):
    def test_a_method_carries_its_type_and_a_nested_helper_does_not(self):
        self.copy_fixture("methods.rs", "a.rs")
        self.assertEqual(self.list_names("a.rs"), ["Cache::load", "helper", "free"])

    def test_trait_impls_new_and_main_are_left_out(self):
        self.copy_fixture("trait_impls.rs", "a.rs")
        self.assertEqual(self.list_names("a.rs"), ["Name::apply", "Store::provided"])

    def test_tests_are_left_out(self):
        self.copy_fixture("test_functions.rs", "a.rs")
        self.assertEqual(self.list_names("a.rs"), ["kept"])

    def test_braces_in_literals_and_comments_do_not_move_a_functions_end(self):
        self.copy_fixture("literals.rs", "a.rs")
        self.assertEqual(self.list_names("a.rs"), ["first", "second"])

        self.commit_all()
        self.copy_fixture("literals_changed.rs", "a.rs")
        self.assertEqual(self.list_names(), ["second"])

    def test_only_plain_conversions_between_own_types_are_raised(self):
        self.copy_fixture("conversions.rs", "a.rs")
        subprocess.run(["git", "add", "a.rs"], check=True)
        out = self.run_script("--conversions", "a.rs").stdout
        self.assertEqual(
            [line.split("`")[1] for line in out.splitlines()],
            ["impl From<WireSide> for Side", "impl From<&Flow> for View", "impl TryFrom<Flow> for View"],
        )


if __name__ == "__main__":
    unittest.main()
