#!/usr/bin/env python3
"""Tests for naming_check.py. Nothing reaches a model: scores are made up.

Usage: test_naming_check.py
"""

import contextlib
import dataclasses
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
import naming_check as naming  # noqa: E402

JEV = naming.JEV
# A model on a host that puts the account in the address
HOSTED = naming.Model("hosted-1", "https://example.com/{HOSTED_ACCOUNT}/run", "HOSTED_KEY", JEV.cut_offs)


class RepoTestCase(unittest.TestCase):
    """Runs each test inside a fresh git repository."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        self.outside = Path(folder.name) / "outside"
        self.outside.mkdir()
        repo = Path(folder.name) / "repo"
        repo.mkdir()
        os.chdir(repo)
        subprocess.run(["git", "init", "-q"], check=True)

    def copy_fixture(self, name, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURES / name, path)

    def commit_all(self):
        subprocess.run(["git", "add", "."], check=True)
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *identity, "commit", "-qm", "x"], check=True)

    def run_script(self, *args):
        return subprocess.run(
            [SCRIPTS / "naming_check.py", *args], capture_output=True, text=True, check=False
        )

    def list_names(self, *args):
        out = self.run_script("--dry-run", *args).stdout
        return [line.split(" — ")[1] for line in out.splitlines()]


class ObjectionTest(unittest.TestCase):
    def list_objections(self, name, **scores):
        return naming.list_objections(name, dict.fromkeys(naming.RULES, 0) | scores, JEV.cut_offs)

    def test_each_check_objects_from_its_cut_off(self):
        for check, cut in JEV.cut_offs.items():
            with self.subTest(check):
                self.assertEqual(self.list_objections("footer", **{check: cut}), [check])
                self.assertEqual(self.list_objections("footer", **{check: cut - 0.01}), [])

    def test_a_name_that_starts_with_a_verb_is_no_noun(self):
        names = [
            "getFooter",
            "to_footer",
            "isStored",
            "has_footer",
            "dangerousCreateFooter",
            "maybe_fetch_footer",
            "_build_footer",
            "mockFooter",
        ]
        for name in names:
            with self.subTest(name):
                self.assertEqual(self.list_objections(name, noun=0.9), [])

    def test_a_noun_that_only_looks_like_a_verb_is_still_a_noun(self):
        for name in ("storedFooter", "maybeFooter", "tokenFooter", "issueFooter"):
            with self.subTest(name):
                self.assertEqual(self.list_objections(name, noun=0.9), ["noun"])

    def test_several_checks_can_object_to_one_name(self):
        self.assertEqual(
            self.list_objections("getFooter", untrue=0.9, ambiguous=0.9), ["untrue", "ambiguous"]
        )


class RequestTest(RepoTestCase):
    def test_conventions_go_only_with_noun_and_untrue(self):
        self.copy_fixture("get_name.ts", "a.ts")
        [function] = naming.list_target_functions({"a.ts": None}, None)
        requests = naming.build_requests(function, naming.list_conventions())

        self.assertEqual(
            [list(questions) for _, questions in requests], [["ambiguous"], ["noun", "untrue"], ["number"]]
        )
        self.assertEqual(["conventions" in state for state, _ in requests], [False, True, False])
        for state, _ in requests:
            self.assertEqual(state["function"]["name"], "getName")
            self.assertEqual(state["function"]["language"], "TypeScript")

    def test_verbs_that_share_a_convention_go_as_one_entry(self):
        verbs = {row["verbs"] for row in naming.list_conventions()}
        self.assertLessEqual({"get", "build", "parse, serialize", "find"}, verbs)

    def test_one_line_lists_every_rule_a_name_is_predicted_to_break(self):
        self.copy_fixture("footer.ts", "a.ts")
        self.copy_fixture("header.ts", "b.ts")

        def answer(_, state, questions):
            is_noun = state["function"]["name"] in ("footer", "header")
            return {
                "model": "test-model",
                "answers": {
                    check: {"noul": {"noun": 0.9, "ambiguous": 0.5}.get(check, 0.1) if is_noun else 0.1}
                    for check in questions
                },
            }

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(naming, "ask_model", answer),
            mock.patch.object(sys, "argv", ["naming_check.py", "a.ts", "b.ts"]),
            mock.patch.dict(os.environ, TYPESAFE_API_KEY="unused"),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            naming.main()

        prediction = (
            "test-model predicts that this name breaks "
            "`noun` (0.90, cut-off 0.7) and `ambiguous` (0.50, cut-off 0.4)"
        )
        self.assertEqual(
            out.getvalue().splitlines(),
            [
                f"a.ts:1 — footer — {prediction}",
                f"b.ts:2 — header — {prediction}",
            ],
        )
        self.assertEqual(err.getvalue(), "2 of 4 names raised by test-model.\n")

    def test_a_casual_variable_is_reported_with_its_function(self):
        self.copy_fixture("casual_names.ts", "a.ts")
        scores = {"casual": 0.9, "stuff": 0.95}

        def answer(_, state, questions):
            return {
                "model": "test-model",
                "answers": {check: {"noul": scores.get(check, 0.1)} for check in questions},
            }

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(naming, "ask_model", answer),
            mock.patch.object(sys, "argv", ["naming_check.py", "a.ts"]),
            mock.patch.dict(os.environ, TYPESAFE_API_KEY="unused"),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            naming.main()

        predicts = "test-model predicts that this name breaks"
        self.assertEqual(
            out.getvalue().splitlines(),
            [
                f"a.ts:1 — grabHost — {predicts} `casual` (0.90, cut-off 0.4)",
                f"a.ts:2 — stuff in grabHost — {predicts} `casual` (0.95, cut-off 0.4)",
            ],
        )
        self.assertEqual(err.getvalue(), "2 of 3 names raised by test-model.\n")

    def test_every_variable_gets_a_question_of_its_own(self):
        names = [f"name{i}" for i in range(naming.MAX_VARIABLES_PER_REQUEST + 1)]
        self.copy_fixture("casual_names.ts", "a.ts")
        [function] = naming.list_target_functions({"a.ts": None}, None)
        function["variables"] = [{"name": name, "line": 1} for name in names]
        _, *requests = naming.build_casual_requests(function)
        self.assertEqual([name for _, questions in requests for name in questions], names)
        self.assertEqual(len(requests), 2)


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
        result = self.run_script("--dry-run", "--range=--output=written.txt")
        self.assertFalse(Path("written.txt").exists())
        self.assertIn("git failed", result.stderr)

    def test_an_added_line_that_looks_like_a_diff_header_names_no_file(self):
        self.copy_fixture("late_function.ts", self.outside / "a.ts")
        self.copy_fixture("two_functions.ts", "a.ts")
        self.commit_all()
        self.copy_fixture("fake_diff_header.ts", "a.ts")
        self.assertEqual(self.list_names(), ["second"])

    def test_a_symlink_is_not_followed(self):
        self.copy_fixture("get_name.ts", self.outside / "a.ts")
        Path("link.ts").symlink_to(self.outside / "a.ts")
        Path("folder").symlink_to(self.outside)
        self.assertEqual(self.list_names(), [])
        self.assertIn("outside this repository", self.run_script("--dry-run", "link.ts").stderr)
        self.assertIn("outside this repository", self.run_script("--dry-run", "folder/a.ts").stderr)

    def test_a_named_file_must_be_source(self):
        self.copy_fixture("get_name.ts", "notes.txt")
        self.assertIn("not TypeScript", self.run_script("--dry-run", "notes.txt").stderr)

    def test_an_unknown_range_is_an_error(self):
        self.copy_fixture("get_name.ts", "a.ts")
        self.commit_all()
        result = self.run_script("--dry-run", "--range", "missing...")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing", result.stderr)

    def test_a_range_is_read_from_its_end_commit(self):
        self.copy_fixture("two_functions.ts", "a.ts")
        self.commit_all()
        self.copy_fixture("two_functions_second_edited.ts", "a.ts")
        self.commit_all()
        self.copy_fixture("two_functions_moved_down.ts", "a.ts")
        for diff_range in ("HEAD~1...", "HEAD~1..HEAD", "HEAD^!"):
            with self.subTest(diff_range):
                self.assertEqual(self.list_names("--range", diff_range), ["second"])
        self.commit_all()
        self.assertEqual(self.list_names("--range", "HEAD~2..HEAD~1"), ["second"])

    def test_a_deleted_line_counts_as_a_change_to_the_function_that_held_it(self):
        self.copy_fixture("two_functions.ts", "a.ts")
        self.commit_all()
        self.copy_fixture("two_functions_line_deleted.ts", "a.ts")
        self.assertEqual(self.list_names(), ["second"])
        self.copy_fixture("two_functions_second_deleted.ts", "a.ts")
        self.assertEqual(self.list_names(), [])

    def test_changes_are_found_under_any_file_name_and_diff_setting(self):
        paths = ["café.ts", "with space.ts", 'quo"te.ts', "plain.ts"]
        for path in paths[:3]:
            self.copy_fixture("get_name.ts", path)
        self.assertEqual(len(self.list_names()), 3)

        self.copy_fixture("get_name.ts", "plain.ts")
        self.commit_all()
        for path in paths:
            self.copy_fixture("get_name_changed.ts", path)
        for setting in ("diff.noprefix", "diff.mnemonicPrefix"):
            with self.subTest(setting):
                subprocess.run(["git", "config", setting, "true"], check=True)
                self.assertEqual(len(self.list_names()), 4)
                subprocess.run(["git", "config", "--unset", setting], check=True)

    def test_a_staged_file_is_listed_before_the_first_commit(self):
        self.copy_fixture("get_name.ts", "a.ts")
        subprocess.run(["git", "add", "a.ts"], check=True)
        self.assertEqual(self.list_names(), ["getName"])

    def test_a_file_that_is_not_utf_8_does_not_stop_the_run(self):
        self.copy_fixture("latin_1.ts", "a.ts")
        self.copy_fixture("get_name.ts", "b.ts")
        self.assertEqual(self.list_names(), ["getAccent", "getName"])

    def test_a_large_file_is_skipped_and_reported(self):
        self.copy_fixture("get_name.ts", "a.ts")
        os.truncate("a.ts", naming.MAX_FILE_BYTES + 1)
        result = self.run_script("--dry-run")
        self.assertEqual(result.stdout, "")
        self.assertIn("skipped a.ts", result.stderr)

    def test_more_functions_than_the_limit_are_not_sent(self):
        self.copy_fixture("two_functions.ts", "a.ts")
        self.assertIn("2 functions is over the limit of 1", self.run_script("--limit", "1").stderr)

    def test_a_missing_key_is_named_before_anything_is_sent(self):
        self.copy_fixture("get_name.ts", "a.ts")
        with mock.patch.dict(os.environ, NAMING_MODEL="", TYPESAFE_API_KEY=""):
            self.assertIn("jev-1.16.0 needs TYPESAFE_API_KEY,", self.run_script().stderr)

    def test_the_model_option_overrides_the_environment(self):
        self.copy_fixture("get_name.ts", "a.ts")
        with mock.patch.dict(os.environ, NAMING_MODEL="missing", TYPESAFE_API_KEY=""):
            self.assertIn("unknown model missing: choose from jev-1.16.0", self.run_script().stderr)
            self.assertIn("jev-1.16.0 needs", self.run_script("--model", "jev-1.16.0").stderr)

    def test_json_output_is_json_when_nothing_changed(self):
        self.assertEqual(json.loads(self.run_script("--json").stdout), [])

    def test_callers_in_untracked_files_are_found(self):
        self.copy_fixture("get_name.ts", "a.ts")
        self.copy_fixture("get_name_caller.ts", "b.ts")
        [function] = naming.list_target_functions({"a.ts": None}, None)
        self.assertEqual(
            naming.collect_calls(function), (FIXTURES / "get_name_caller.ts").read_text().splitlines()
        )

    def test_callers_are_read_from_the_end_commit_of_a_range(self):
        self.copy_fixture("get_name.ts", "a.ts")
        self.copy_fixture("get_name_caller.ts", "b.ts")
        self.commit_all()
        Path("b.ts").unlink()
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        [function] = naming.list_target_functions({"a.ts": None}, commit)
        self.assertEqual(
            naming.collect_calls(function), (FIXTURES / "get_name_caller.ts").read_text().splitlines()
        )


class ModelTest(unittest.TestCase):
    """Runs a server in place of the model, so the real HTTP client is under test."""

    def start_server(self, handle):
        seen = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append({"path": self.path, "key": self.headers["Authorization"], "model": body["model"]})
                handle(self, len(seen))

            def do_GET(self):
                seen.append({"path": self.path, "key": self.headers["Authorization"]})
                self.send_error(404)

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_port}/", seen

    def ask(self, url, model=JEV):
        with (
            mock.patch.object(time, "sleep"),
            mock.patch.dict(
                os.environ, TYPESAFE_API_KEY="typesafe", HOSTED_KEY="hosted", HOSTED_ACCOUNT="a/b"
            ),
        ):
            return naming.ask_model(dataclasses.replace(model, url=url), {}, {})

    def test_each_model_gets_its_own_key_name_and_address(self):
        reply = (FIXTURES / "reply.json").read_bytes()
        wrapped_reply = (FIXTURES / "reply_wrapped.json").read_bytes()
        for model, body, key in ((JEV, reply, "typesafe"), (HOSTED, wrapped_reply, "hosted")):
            with self.subTest(model.name):
                url, seen = self.start_server(lambda request, _, body=body: self.send_body(request, body))
                self.assertEqual(self.ask(url + "{HOSTED_ACCOUNT}/run", model), json.loads(reply))
                self.assertEqual(seen, [{"path": "/a%2Fb/run", "key": f"Bearer {key}", "model": model.name}])

    def test_variables_in_the_address_are_needed_as_well_as_the_key(self):
        with mock.patch.dict(os.environ, HOSTED_KEY="", HOSTED_ACCOUNT=""):
            self.assertEqual(naming.list_missing_variables(HOSTED), ["HOSTED_ACCOUNT", "HOSTED_KEY"])

    @staticmethod
    def send_body(request, body):
        request.send_response(200)
        request.end_headers()
        request.wfile.write(body)

    def test_a_redirect_does_not_carry_the_key_to_another_server(self):
        other, seen_by_other = self.start_server(lambda request, _: request.send_error(404))

        def redirect(request, _):
            request.send_response(302)
            request.send_header("Location", other)
            request.end_headers()

        url, _ = self.start_server(redirect)
        with self.assertRaisesRegex(SystemExit, "302"):
            self.ask(url)
        self.assertEqual(seen_by_other, [])

    def test_a_dropped_connection_and_a_reply_that_is_not_json_are_retried(self):
        replies = [None, b"unavailable", b"{}"]

        def handle(request, attempt):
            if reply := replies[attempt - 1]:
                self.send_body(request, reply)

        url, seen = self.start_server(handle)
        self.assertEqual(self.ask(url), {})
        self.assertEqual(len(seen), len(replies))

    def test_a_server_that_never_answers_ends_with_a_message(self):
        url, seen = self.start_server(lambda *_: None)
        with self.assertRaisesRegex(SystemExit, "could not get an answer from jev"):
            self.ask(url)
        self.assertEqual(len(seen), 4)


class TypeScriptTest(RepoTestCase):
    def test_declarations_and_arrow_functions_are_listed(self):
        self.copy_fixture("declarations.ts", "a.ts")
        self.assertEqual(self.list_names("a.ts"), ["getName", "toId"])

    def test_variables_belong_to_the_innermost_function_and_exclude_destructured_names(self):
        self.copy_fixture("variables.ts", "a.ts")
        outer, inner = naming.list_target_functions({"a.ts": None}, None)
        self.assertEqual(
            [(variable["name"], variable["line"]) for variable in outer["variables"]],
            [
                ("retryLimit", 1),
                ("recipient", 2),
                ("lines", 3),
                ("row", 3),
                ("cell", 3),
                ("line", 4),
                ("total", 5),
            ],
        )
        self.assertEqual([variable["name"] for variable in inner["variables"]], ["price", "amount"])

    def test_a_statement_that_starts_with_a_bracket_is_not_part_of_the_function_above(self):
        self.assertEqual(self.list_spans("bracket_statement.ts"), [("setUp", 1, 3)])

    def test_jsx_does_not_move_a_functions_end(self):
        self.assertEqual(
            self.list_spans("components.tsx"),
            [
                ("ItemList", 1, 3),
                ("Notice", 5, 7),
                ("Nested", 9, 17),
                ("Short", 19, 19),
                ("toPair", 21, 23),
                ("isLess", 25, 27),
                ("last", 29, 31),
            ],
        )

    def list_spans(self, name):
        functions = naming.collect_functions(name, (FIXTURES / name).read_text())
        return [(function["name"], function["line"], function["end_line"]) for function in functions]


class RustTest(RepoTestCase):
    def test_a_method_carries_its_type_and_a_nested_helper_does_not(self):
        self.copy_fixture("methods.rs", "a.rs")
        self.assertEqual(self.list_names("a.rs"), ["Cache::load", "helper", "free"])

    def test_variables_are_listed_from_parameters_patterns_and_closures(self):
        self.copy_fixture("variables.rs", "a.rs")
        [function] = naming.list_target_functions({"a.rs": None}, None)
        self.assertEqual(
            " ".join(variable["name"] for variable in function["variables"]),
            "reader is_valid buffer name value length index byte label item sum next",
        )

    def test_trait_impls_new_and_main_are_left_out(self):
        self.copy_fixture("trait_impls.rs", "a.rs")
        self.assertEqual(self.list_names("a.rs"), ["Name::apply", "Store::provided"])

    def test_tests_are_left_out(self):
        self.copy_fixture("test_functions.rs", "a.rs")
        self.assertEqual(self.list_names("a.rs"), ["kept"])

    def test_tests_with_another_attribute_are_left_out(self):
        self.copy_fixture("test_attributes.rs", "a.rs")
        self.assertEqual(self.list_names("a.rs"), ["kept"])

    def test_a_raw_string_ends_at_its_own_marker(self):
        self.copy_fixture("raw_strings.rs", "a.rs")
        self.assertEqual(self.list_names("a.rs"), ["first", "second"])

    def test_braces_in_literals_and_comments_do_not_move_a_functions_end(self):
        self.copy_fixture("literals.rs", "a.rs")
        self.assertEqual(self.list_names("a.rs"), ["first", "second"])

        self.commit_all()
        self.copy_fixture("literals_changed.rs", "a.rs")
        self.assertEqual(self.list_names(), ["second"])

    def test_only_plain_conversions_between_own_types_are_raised(self):
        self.copy_fixture("conversions.rs", "a.rs")
        out = self.run_script("--conversions", "a.rs").stdout
        self.assertEqual(out, (FIXTURES / "conversions_output.txt").read_text())


if __name__ == "__main__":
    unittest.main()
