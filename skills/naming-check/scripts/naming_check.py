#!/usr/bin/env python3
"""Asks a decision model which naming rules the functions a change adds or edits break.

Usage:
  naming_check.py                    # working tree and staged, plus untracked files
  naming_check.py --range <base>...  # a branch
  naming_check.py src/a.ts src/b.rs  # every function in these files
  naming_check.py --dry-run          # list the functions without calling a model
  naming_check.py --conversions      # only Rust functions that should be From impls, no model call
  naming_check.py --json             # machine-readable
  naming_check.py --limit 500        # allow a run over more functions
  naming_check.py --model <name>     # ask another model from MODELS

NAMING_MODEL sets the model when --model does not. Each model names the environment
variables it needs in MODELS.
"""

import argparse
import ast
import concurrent.futures
import dataclasses
import functools
import http
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, NotRequired, TypedDict


@dataclasses.dataclass(frozen=True)
class Model:
    """A model that takes System One requests.

    It gets a state, and questions it answers with a probability. `{NAME}` in the URL
    is filled from the environment.
    """

    name: str
    url: str
    key_variable: str
    # The score from which each check objects. Tune them for each model and version:
    # Jev's moved between 1.14 and 1.16
    cut_offs: dict[str, float]


JEV = Model(
    "jev-1.16.0",
    "https://api.typesafe.ai/v1/systemone",
    "TYPESAFE_API_KEY",
    {"noun": 0.7, "untrue": 0.75, "ambiguous": 0.4, "number": 0.5, "casual": 0.4},
)
# To add a model, add it here and to the table in SKILL.md
MODELS = {model.name: model for model in (JEV,)}
DEFAULT_MODEL = JEV.name

# Guards against sending, or stalling on, a bundle or a whole repository
MAX_FILE_BYTES = 500_000
MAX_FUNCTIONS = 300
MAX_CALLS = 6
MAX_CALL_LENGTH = 300
MAX_ATTEMPTS = 4
MAX_VARIABLES_PER_REQUEST = 20
# Shorter names, such as `i` and `e`, follow conventions and not wording
MIN_VARIABLE_LENGTH = 3
SCRIPT_EXTENSIONS = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs")
RUST_EXTENSIONS = (".rs",)
EXTENSIONS = SCRIPT_EXTENSIONS + RUST_EXTENSIONS
# Names Rust fixes by convention
RUST_FIXED_NAMES = {"main", "new"}
PREDICATES = {
    "is",
    "are",
    "has",
    "have",
    "can",
    "should",
    "was",
    "were",
    "does",
    "did",
    "will",
    "requires",
    "matches",
    "contains",
}
VERBS_FILE = Path(__file__).resolve().parent.parent / "verbs.json"
# Plain verbs with no entry in verbs.json
PLAIN_VERBS = {"list", "delete", "upload", "is", "assert", "expect", "make", "mock", "handle", "run"}

# The rule behind each check
RULES = {
    "noun": "start with a verb for what the body does, not a noun for its result",
    "untrue": "the verb means what verbs.json says it means",
    "ambiguous": "no vague, ambiguous or invented words",
    "number": "a noun's number fits its verb: listCupboardItems, never listCupboard",
    "casual": "the precise term an engineer would use, not casual wording or slang",
}

# The cut-offs were tuned on this exact wording and grouping
WORDING_QUESTIONS = {
    "ambiguous": {
        "type": "noul",
        "instructions": (
            "True or false: `function.name` uses a word that is ambiguous, invented, or attaches to "
            "the wrong noun, so a reader could read it more than one way."
        ),
    },
}
CONVENTION_QUESTIONS = {
    "noun": {
        "type": "noul",
        "instructions": (
            "True or false: the first word of `function.name` is a noun or an adjective, so the name "
            "describes a thing or a result and not an action. Ignore a leading `maybe` or "
            "`dangerous`, and count `is` or `has` as a verb."
        ),
    },
    "untrue": {
        "type": "noul",
        "instructions": (
            "True or false: going by `conventions`, the verb `function.name` starts with promises "
            "something that `function.source` does not do."
        ),
    },
}
FORM_QUESTIONS = {
    "number": {
        "type": "noul",
        "instructions": (
            "True or false: a noun in `function.name` is singular where it should be plural, or "
            "plural where it should be singular. Judge the word itself, not what the thing contains: "
            "`list` takes a plural noun, so `listCupboard` is wrong even though a cupboard holds many"
            " things, and `listCupboardItems` is right. A function that returns one thing takes a "
            "singular noun."
        ),
    },
}
CASUAL_INSTRUCTIONS = (
    "True or false: {name} is casual, conversational or slang wording, and not the precise technical "
    "term a professional software engineer would use."
)

# The first and last line of a change
Lines = tuple[int, int]
# The check that objects, and what it says
Finding = tuple[str, str]
State = dict[str, Any]
Questions = dict[str, dict[str, str]]


class Variable(TypedDict):
    """A variable or parameter that a function declares."""

    name: str
    line: int


class Function(TypedDict):
    path: str
    name: str
    exported: bool
    line: int
    end_line: int
    source: str
    variables: NotRequired[list[Variable]]
    commit: NotRequired[str | None]
    # Rust only
    owner: NotRequired[str | None]
    is_test_code: NotRequired[bool]


class RustBlock(TypedDict):
    start: int
    end: int
    owner: str | None
    is_trait_impl: bool


class Answer(TypedDict):
    noul: float


class Reply(TypedDict):
    model: str
    answers: dict[str, Answer]


class Result(TypedDict):
    path: str
    line: int
    name: str
    exported: bool
    owner: str | None
    # The function that declares it, where the name is a variable's
    declared_in: NotRequired[str]
    model: NotRequired[str]
    scores: NotRequired[dict[str, float]]
    findings: list[Finding]


@dataclasses.dataclass
class Frame:
    """What an open `{}`, template literal, tag or element holds, with its brace depth."""

    kind: str
    depth: int = 0


def list_conventions() -> list[dict[str, str]]:
    """Lists the entries of verbs.json as the model gets them."""
    entries = json.loads(VERBS_FILE.read_text())
    return [{"verbs": ", ".join(entry["verbs"]), "convention": entry["convention"]} for entry in entries]


@functools.cache
def list_verbs() -> set[str]:
    """Lists the leading words that are verbs, so are never a noun."""
    return PLAIN_VERBS | {verb for row in list_conventions() for verb in row["verbs"].split(", ")}


def run_git(*args: str, allowed_codes: tuple[int, ...] = (0,)) -> str:
    """Returns what git prints, and stops the run when git fails.

    Empty output would read as nothing to check.
    """
    done = subprocess.run(["git", *args], capture_output=True, stdin=subprocess.DEVNULL, check=False)
    if done.returncode not in allowed_codes:
        raise SystemExit(f"git failed: {done.stderr.decode(errors='replace').strip()}")
    # decoded here because text mode turns a lone carriage return into a new line
    return done.stdout.decode(errors="replace")


def find_end_commit(diff_range: str | None) -> str | None:
    """Returns the commit a range ends at, or None when it ends at the working tree."""
    if not diff_range:
        return None
    out = run_git("rev-parse", "--end-of-options", diff_range)
    commits = [line for line in out.splitlines() if re.fullmatch(r"\^?[0-9a-f]{40,64}", line)]
    return commits[0] if len(commits) > 1 else None


def find_diff_base() -> str:
    """Returns HEAD, or the empty tree in a repository without a commit."""
    head = run_git("rev-parse", "--verify", "--quiet", "HEAD", allowed_codes=(0, 1)).strip()
    return head or run_git("hash-object", "-t", "tree", "--stdin").strip()


def collect_changed_lines(diff_range: str | None) -> dict[str, list[Lines] | None]:
    """Maps each changed source file to the first and last line of every change in it.

    An untracked file maps to None, since it is new throughout.
    """
    diff = run_git(
        "-c", "core.quotePath=false", "diff", "-U0", "--inter-hunk-context=0", "--no-color", "--no-ext-diff",
        "--no-textconv", "--no-relative", "--submodule=short", "--src-prefix=a/", "--dst-prefix=b/",
        "--end-of-options", diff_range or find_diff_base(),
    )  # fmt: skip
    changed: dict[str, list[Lines]] = {}
    path = None
    removed = added = 0
    for line in diff.split("\n"):
        # inside a hunk, an added `++ b/x` looks like a file header
        if removed or added:
            removed -= line.startswith("-")
            added -= line.startswith("+")
            continue
        if line.startswith("+++ "):
            path = parse_diff_path(line[4:])
            continue
        match = re.match(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
        if not match:
            continue
        removed, start, added = int(match[1] or "1"), int(match[2]), int(match[3] or "1")
        if path and path.endswith(EXTENSIONS):
            # a deletion lies between two lines, so only a function holding both changed
            lines = (start, start + added - 1) if added else (start + 1, start)
            changed.setdefault(path, []).append(lines)
    if diff_range:
        return {**changed}
    untracked = run_git("ls-files", "-z", "--others", "--exclude-standard").split("\0")
    return {**changed, **dict.fromkeys(path for path in untracked if path.endswith(EXTENSIONS))}


def parse_diff_path(header: str) -> str | None:
    """Returns the path a `+++` line names, or None for a deleted file."""
    # git ends a path that holds a space with a tab, and quotes one that holds a control character
    path = ast.literal_eval(header) if header.startswith('"') else header.removesuffix("\t")
    return path[2:] if path.startswith("b/") else None


def read_source(path: str, commit: str | None) -> str | None:
    """Returns a file's text, or None for a file to leave alone.

    A symlink is one, since it can point outside the repository.
    """
    if commit:
        content = run_git("show", "--end-of-options", f"{commit}:{path}").encode()
    else:
        file = Path(path)
        if file.is_symlink() or not file.is_file() or not file.resolve().is_relative_to(Path.cwd()):
            return None
        content = file.read_bytes()
    if len(content) > MAX_FILE_BYTES:
        print(f"skipped {path}: over {MAX_FILE_BYTES // 1000} KB", file=sys.stderr)
        return None
    return content.decode(errors="replace").replace("\r\n", "\n")


# A type parameter list, which a .tsx file has to tell from an element: `<T,>` or `<T extends U>`
JSX_TYPE_PARAMETERS = re.compile(r"<\s*(?:const\s+)?[\w$]+\s*(?:,|extends\s+[\w$({\[\"'])")
JSX_OPENING = re.compile(r"<\s*(?P<name>[A-Za-z_$][\w$.:-]*)?")


def is_jsx_start(text: str, i: int, last_significant: str) -> bool:
    """Whether the `<` at `i` opens an element, going by the code before it."""
    opening = JSX_OPENING.match(text, i)
    if not opening:
        return False
    is_expression = last_significant in "(,=:[!&|?{};" or (
        last_significant == ">" and re.search(r"=>\s*$", text[max(0, i - 200) : i])
    )
    if not is_expression and not re.search(
        r"\b(?:return|default|case|yield|await)\s*$", text[max(0, i - 12) : i]
    ):
        return False
    after = text[opening.end() : opening.end() + 1]
    if not opening["name"]:
        return after == ">"
    if JSX_TYPE_PARAMETERS.match(text, i):
        return False
    # `<T>(value: T) => T` is a type unless something closes the tag
    return after != ">" or text.find(f"</{opening['name']}", i) != -1


def blank_out_non_code(text: str, has_jsx: bool = False) -> str:
    """Replaces strings, comments, regex literals and JSX with spaces.

    Newlines and the code inside `{}` stay, so brace and keyword scans see only code.
    An element becomes a pair of parentheses, which keeps it one expression.
    """
    out = list(text)
    i, n = 0, len(text)
    stack = [Frame("code")]
    last_significant = ""

    def blank(start: int, end: int) -> None:
        for k in range(start, min(end, n)):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        ch = text[i]
        two = text[i : i + 2]
        frame = stack[-1]
        if frame.kind == "template":
            if ch == "`":
                stack.pop()
                last_significant = "`"
                i += 1
            elif two == "${":
                stack.append(Frame("code"))
                blank(i, i + 1)
                last_significant = "{"
                i += 2
            else:
                width = 2 if ch == "\\" else 1
                blank(i, i + width)
                i += width
            continue
        if frame.kind == "children":
            if ch == "{":
                stack.append(Frame("code"))
                last_significant = "{"
                i += 1
            elif two == "</":
                end = text.find(">", i)
                end = n if end == -1 else end
                blank(i, end)
                if end < n:
                    out[end] = ")"
                stack.pop()
                last_significant = ")"
                i = end + 1
            elif ch == "<":
                out[i] = "("
                stack.append(Frame("tag"))
                i += 1
            else:
                blank(i, i + 1)
                i += 1
            continue
        if two in ("//", "/*"):
            end = text.find("\n" if two == "//" else "*/", i + 2)
            end = n if end == -1 else end + (0 if two == "//" else 2)
            blank(i, end)
            i = end
            continue
        if frame.kind == "tag":
            if ch in "\"'":
                end = text.find(ch, i + 1)
                end = n if end == -1 else end + 1
                blank(i, end)
                i = end
                continue
            if ch == "{":
                stack.append(Frame("code"))
                last_significant = "{"
            elif two == "/>":
                blank(i, i + 1)
                out[i + 1] = ")"
                stack.pop()
                last_significant = ")"
                i += 1
            elif ch == ">" and frame.depth == 0:
                blank(i, i + 1)
                stack[-1] = Frame("children")
            else:
                # type arguments, as in `<List<Item> items={items} />`
                frame.depth += (ch == "<") - (ch == ">")
                blank(i, i + 1)
            i += 1
            continue
        if ch == "}" and frame.depth == 0 and len(stack) > 1:
            stack.pop()
            i += 1
            continue
        frame.depth += (ch == "{") - (ch == "}")
        if ch in "\"'":
            end = i + 1
            while end < n and text[end] != ch and text[end] != "\n":
                end += 2 if text[end] == "\\" else 1
            blank(i + 1, end)
            i = end + 1
            last_significant = ch
            continue
        if ch == "`":
            stack.append(Frame("template"))
            i += 1
            continue
        if has_jsx and ch == "<" and is_jsx_start(text, i, last_significant):
            out[i] = "("
            stack.append(Frame("tag"))
            i += 1
            continue
        if ch == "/" and (
            last_significant in "(,=:[!&|?{};+-*%<>~^"
            or re.search(r"\b(return|typeof|case|in|of)\s*$", text[max(0, i - 8) : i])
        ):
            end, in_class = i + 1, False
            while end < n and text[end] != "\n":
                if text[end] == "\\":
                    end += 2
                    continue
                if text[end] == "[":
                    in_class = True
                elif text[end] == "]":
                    in_class = False
                elif text[end] == "/" and not in_class:
                    break
                end += 1
            blank(i + 1, end)
            i = end + 1
            last_significant = "/"
            continue
        if not ch.isspace():
            last_significant = ch
        i += 1
    return "".join(out)


def find_matching(code: str, start: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    for k in range(start, len(code)):
        if code[k] == open_ch:
            depth += 1
        elif code[k] == close_ch:
            depth -= 1
            if depth == 0:
                return k
    return len(code) - 1


def find_body_end(code: str, params_open: int) -> int:
    """Returns where the function whose parameter list opens at `params_open` ends."""
    k = find_matching(code, params_open, "(", ")") + 1
    while k < len(code):
        arrow = code.startswith("=>", k)
        if code[k] == "{" or arrow:
            if arrow:
                k += 2
                while k < len(code) and code[k].isspace():
                    k += 1
                if k < len(code) and code[k] != "{":
                    return find_expression_end(code, k)
            end = find_matching(code, k, "{", "}")
            rest = code[end + 1 :].lstrip()
            # an object type in the return annotation, so the body is the next block
            if rest[:1] in ("{", "|", "&", ">") or rest.startswith("=>") or code[end + 1 : end + 2] == "[":
                k = end + 1
                continue
            return end
        if code[k] in "(<":
            k = find_matching(code, k, code[k], ")" if code[k] == "(" else ">") + 1
            continue
        k += 1
    return len(code) - 1


def find_expression_end(code: str, k: int) -> int:
    depth = 0
    while k < len(code):
        ch = code[k]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                return k - 1
            depth -= 1
        elif ch in ";," and depth == 0:
            return k - 1
        elif (
            ch == "\n"
            and depth == 0
            and not code[k + 1 :].lstrip().startswith((".", "?", ":", "+", "-", "*", "&&", "||"))
        ):
            return k - 1
        k += 1
    return len(code) - 1


DECLARATION = re.compile(
    r"^[ \t]*(?P<export>export\s+(?:default\s+)?)?(?:async\s+)?"
    r"function\s*\*?\s*(?P<name>[A-Za-z_$][\w$]*)\s*(?:<[^(]*>)?\s*\(",
    re.M,
)
ASSIGNMENT = re.compile(
    r"^[ \t]*(?P<export>export\s+)?(?:const|let)\s+(?P<name>[A-Za-z_$][\w$]*)\s*(?::[^=\n]+)?="
    r"\s*(?:async\s+)?(?:function\b[^(]*)?(?=\(|[A-Za-z_$][\w$]*\s*=>)",
    re.M,
)


def collect_functions(path: str, text: str) -> list[Function]:
    return (
        collect_rust_functions(path, text)
        if path.endswith(RUST_EXTENSIONS)
        else collect_script_functions(path, text)
    )


def collect_script_functions(path: str, text: str) -> list[Function]:
    """Lists the named functions in a file.

    Those are declarations, and arrow functions or function expressions assigned to a
    const or let.
    """
    code = blank_out_non_code(text, has_jsx=not path.endswith((".ts", ".mts", ".cts")))
    found = []
    for match in DECLARATION.finditer(code):
        found.append(build_function(path, text, match, find_body_end(code, match.end() - 1)))
    for match in ASSIGNMENT.finditer(code):
        after = match.end()
        if code.startswith("(", after):
            close = find_matching(code, after, "(", ")")
            is_function = "function" in match[0] or re.match(
                r"\s*(?::[^=;{]*?)?=>", code[close + 1 : close + 300]
            )
            if is_function:
                found.append(build_function(path, text, match, find_body_end(code, after)))
            continue
        arrow = code.index("=>", after) + 2
        while arrow < len(code) and code[arrow].isspace():
            arrow += 1
        end = (
            find_matching(code, arrow, "{", "}")
            if code.startswith("{", arrow)
            else find_expression_end(code, arrow)
        )
        found.append(build_function(path, text, match, end))
    return sorted(found, key=lambda function: function["line"])


RUST_NON_CODE = re.compile(
    # an unclosed string runs to the end, so that no later match scans the file again
    r"""//[^\n]*
    | \b[bc]?r(?P<hashes>\#*)"
    | "(?:\\.|[^"\\])*"?
    | '(?:\\(?:u\{[^}]*\}|x[0-9a-fA-F]{2}|.)|[^\\'\n])'
    | /\*""",
    re.X | re.S,
)
RUST_FUNCTION = re.compile(
    r"^[ \t]*(?P<export>pub(?:\s*\([^)]*\))?\s+)?"
    r"(?:(?:default|const|async|unsafe|extern(?:\s+\"[^\"]*\")?)\s+)*fn\s+(?P<name>(?:r\#)?\w+)",
    re.M,
)
RUST_BLOCK = re.compile(r"^[ \t]*(?:pub(?:\s*\([^)]*\))?\s+)?(?:unsafe\s+)?(?P<kind>impl|trait)\b", re.M)
RUST_TEST_MODULE = re.compile(r"#\[cfg\(test\)\]\s*(?:pub(?:\s*\([^)]*\))?\s+)?mod\s+\w+\s*(?=\{)")
RUST_TEST = re.compile(r"#\[(?:\w+::)*(?:\w*test|test_case)\b[^\]]*\]")


def blank_out_rust_non_code(text: str) -> str:
    """Replaces strings, character literals and nested comments with spaces.

    Newlines stay, and so does a lifetime such as `'a`, which has no closing quote.
    """
    out: list[str] = []
    i = 0
    while match := RUST_NON_CODE.search(text, i):
        end = match.end()
        if match[0] == "/*":
            depth = 1
            while depth and (mark := re.compile(r"/\*|\*/").search(text, end)):
                depth += 1 if mark[0] == "/*" else -1
                end = mark.end()
            if depth:
                end = len(text)
        elif match["hashes"] is not None:
            closing = '"' + match["hashes"]
            end = text.find(closing, end)
            end = len(text) if end == -1 else end + len(closing)
        out += [text[i : match.start()], re.sub(r"[^\n]", " ", text[match.start() : end])]
        i = end
    return "".join([*out, text[i:]])


def find_rust_body(code: str, start: int) -> int | None:
    """Returns where the block after a header opens, or None if it ends in `;`."""
    depth = 0
    for k in range(start, len(code)):
        if code[k] in "([":
            depth += 1
        elif code[k] in ")]":
            depth -= 1
        elif depth == 0 and code[k] in "{;":
            return k if code[k] == "{" else None
    return None


def collect_rust_blocks(code: str) -> list[RustBlock]:
    """Lists each impl and trait block with the type it belongs to."""
    blocks: list[RustBlock] = []
    for match in RUST_BLOCK.finditer(code):
        body = find_rust_body(code, match.end())
        if body is None:
            continue
        # generics can nest, as in `impl<T: Into<Vec<u8>>> Name<T>`
        header = code[match.end() : body].strip()
        while header != (header := re.sub(r"(?<!-)<[^<>]*>", "", header)):
            pass
        header = re.split(r"\bwhere\b", header)[0]
        is_trait_impl = match["kind"] == "impl" and re.search(r"\bfor\b", header) is not None
        owner = re.match(r"\s*(?:\w+::)*(\w+)", header)
        blocks.append(
            {
                "start": body,
                "end": find_matching(code, body, "{", "}"),
                "owner": owner[1] if owner else None,
                "is_trait_impl": is_trait_impl,
            }
        )
    return blocks


def find_rust_attributes(code: str, start: int) -> str:
    """Returns the attribute lines directly above the line that starts at `start`."""
    top = start
    while top > 0:
        above = code.rfind("\n", 0, top - 1) + 1
        line = code[above:top].strip()
        if line and not line.startswith("#["):
            break
        top = above
    return code[top:start]


def collect_rust_functions(path: str, text: str) -> list[Function]:
    """Lists the functions whose names the author chose.

    That leaves out trait impls, tests and the names Rust fixes.
    """
    code = blank_out_rust_non_code(text)
    blocks = collect_rust_blocks(code)
    test_modules = [
        (match.end(), find_matching(code, match.end(), "{", "}")) for match in RUST_TEST_MODULE.finditer(code)
    ]
    found: list[Function] = []
    enclosing_ends: list[tuple[int, int]] = []
    for match in RUST_FUNCTION.finditer(code):
        body = find_rust_body(code, match.end())
        if body is None:
            continue
        end = find_matching(code, body, "{", "}")
        # a helper declared inside another function belongs to no impl
        enclosing_ends = [(start, stop) for start, stop in enclosing_ends if stop > match.start()]
        outer_start = max((start for start, _ in enclosing_ends), default=-1)
        enclosing_ends.append((body, end))
        around = [
            block
            for block in blocks
            if block["start"] < match.start() < block["end"] and block["start"] > outer_start
        ]
        if (
            match["name"] in RUST_FIXED_NAMES
            or (around and around[-1]["is_trait_impl"])
            or RUST_TEST.search(find_rust_attributes(code, match.start()))
        ):
            continue
        owner = around[-1]["owner"] if around else None
        is_test_code = "tests" in Path(path).parts or any(
            start < match.start() < stop for start, stop in test_modules
        )
        found.append({**build_function(path, text, match, end), "owner": owner, "is_test_code": is_test_code})
    return found


RUST_CONVERSION = re.compile(
    r"""fn\s+\w+\s*(?:<[^(]*>)?\s*\(\s*
    (?:mut\s+)?(?P<param>\w+)\s*:\s*(?P<borrow>&\s*(?:'\w+\s+)?)?(?:\w+::)*(?P<source>\w+)(?:<'\w+>)?\s*,?\s*\)
    \s*->\s*(?P<result>Result<\s*)?(?:\w+::)*(?P<target>\w+)[^{;]*\{\s*
    (?P<body>.*)\}\s*\Z""",
    re.X | re.S,
)


@functools.cache
def read_rust_types(commit: str | None) -> set[str]:
    """Names of the structs and enums this repository defines."""
    out = search_repo(["-h", "-o", "-E", "-e", r"(struct|enum) +[A-Za-z0-9_]+"], commit, RUST_EXTENSIONS)
    return {line.split()[-1] for line in out.splitlines()}


def find_conversion_trait(function: Function) -> str | None:
    """Returns the trait to use for a free function that only converts between two repository types.

    Error types are left out, since a `From` would let `?` apply the conversion
    anywhere, and so is test code, where such a function fills in fixture values.
    """
    if not function["path"].endswith(RUST_EXTENSIONS) or function["owner"] or function["is_test_code"]:
        return None
    code = blank_out_rust_non_code(function["source"])
    match = RUST_CONVERSION.search(code)
    if not match or re.search(r"\basync\b", code[: match.start()]):
        return None
    source, target, body = match["source"], match["target"], match["body"]
    if (
        source == target
        or target.endswith("Error")
        or not {source, target} <= read_rust_types(function["commit"])
    ):
        return None
    # one expression that maps the value, so nothing is loaded or connected on the way
    is_mapping = re.match(rf"match\s+\*?{match['param']}\s*\{{|(?:\w+::)*{target}\s*\{{", body)
    # and it always succeeds: a `From` must not panic
    can_panic = re.search(r"\b(?:panic|unreachable|todo|unimplemented)!|\.(?:unwrap|expect)\(", body)
    if not is_mapping or can_panic or ";" in body or "?" in body:
        return None
    borrow = "&" if match["borrow"] else ""
    return f"{'TryFrom' if match['result'] else 'From'}<{borrow}{source}> for {target}"


RUST_LET = re.compile(r"\blet\s+(?P<pattern>[^=;{]*?)\s*(?:(?<!:):(?!:)|=|;)")
RUST_FOR = re.compile(r"\bfor\s+(?P<pattern>[^{;]*?)\s+in\b")
RUST_CLOSURE = re.compile(r"(?:[(,=]|\bmove)\s*\|(?P<pattern>[^|]*)\|")
RUST_PARAMETER = re.compile(r"[(,]\s*(?:mut\s+)?(?P<name>[a-z_]\w*)\s*:(?!:)")
# A name that a pattern binds, and not a path, a variant or a type
RUST_BINDING = re.compile(r"(?<![\w:'])(?!(?:mut|ref)\b)[a-z_]\w*\b(?!\s*(?:::|\())")
SCRIPT_VARIABLE = re.compile(r"\b(?:const|let|var)\s+(?P<name>[A-Za-z_$][\w$]*)")
SCRIPT_BARE_PARAMETER = re.compile(r"(?<![\w$.])(?P<name>[A-Za-z_$][\w$]*)\s*=>")
SCRIPT_PARAMETER = re.compile(r"\s*(?:\.\.\.)?(?P<name>[A-Za-z_$][\w$]*)")


def find_rust_variables(code: str) -> list[tuple[int, str]]:
    """Finds the names that parameters, `let`, `for` and closures bind, with their offsets."""
    body = find_rust_body(code, 0)
    found = [(match.start("name"), match["name"]) for match in RUST_PARAMETER.finditer(code, 0, body or 0)]
    for declaration in (RUST_LET, RUST_FOR, RUST_CLOSURE):
        for match in declaration.finditer(code, body or 0):
            # a closure's parameters can carry types
            pattern = re.sub(r"(?<!:):(?!:)[^,]*", lambda type_: " " * len(type_[0]), match["pattern"])
            found += [
                (match.start("pattern") + name.start(), name[0]) for name in RUST_BINDING.finditer(pattern)
            ]
    return found


def find_script_variables(code: str) -> list[tuple[int, str]]:
    """Finds the names that parameters, `const`, `let` and `var` declare, with their offsets.

    That leaves out destructured names, which another declaration chose.
    """
    found = [
        (match.start("name"), match["name"])
        for declaration in (SCRIPT_VARIABLE, SCRIPT_BARE_PARAMETER)
        for match in declaration.finditer(code)
    ]
    for opening in re.finditer(r"\(", code):
        start = opening.end()
        close = find_matching(code, start - 1, "(", ")")
        is_parameter_list = re.search(
            r"\bfunction\b\s*\*?\s*[\w$]*\s*(?:<[^()]*>)?\s*$", code[: start - 1]
        ) or re.match(r"\s*(?::[^=;{]*?)?=>", code[close + 1 : close + 300])
        if not is_parameter_list:
            continue
        depth = 0
        is_start = True
        for i in range(start, close):
            if is_start and (match := SCRIPT_PARAMETER.match(code, i, close)):
                found.append((match.start("name"), match["name"]))
            is_start = code[i] == "," and depth == 0
            # the `>` of an arrow closes nothing
            if code[i] in "([{<":
                depth += 1
            elif code[i] in ")]}" or (code[i] == ">" and code[i - 1] != "="):
                depth -= 1
    return found


def collect_variables(function: Function, others: list[Function]) -> list[Variable]:
    """Lists the variables a function declares, without those of a listed function inside it."""
    source = function["source"]
    if function["path"].endswith(RUST_EXTENSIONS):
        found = find_rust_variables(blank_out_rust_non_code(source))
    else:
        has_jsx = not function["path"].endswith((".ts", ".mts", ".cts"))
        found = find_script_variables(blank_out_non_code(source, has_jsx=has_jsx))
    inner = [
        (other["line"], other["end_line"])
        for other in others
        if function["line"] < other["line"] and other["end_line"] <= function["end_line"]
    ]
    variables: dict[str, Variable] = {}
    for offset, name in sorted(found):
        line = function["line"] + source.count("\n", 0, offset)
        is_inner = any(first <= line <= last for first, last in inner)
        if len(name) >= MIN_VARIABLE_LENGTH and name != function["name"] and not is_inner:
            variables.setdefault(name, {"name": name, "line": line})
    return list(variables.values())


def build_conversion_findings(function: Function) -> list[Finding]:
    trait = find_conversion_trait(function)
    return [("conversion", f"reads as a plain conversion; consider `impl {trait}`")] if trait else []


def build_function(path: str, text: str, match: re.Match[str], end: int) -> Function:
    start = match.start() + len(match[0]) - len(match[0].lstrip())
    return {
        "path": path,
        "name": match["name"],
        "exported": bool(match["export"]),
        "line": text.count("\n", 0, start) + 1,
        "end_line": text.count("\n", 0, end) + 1,
        "source": text[start : end + 1],
    }


def is_generated(text: str) -> bool:
    """A file marked `@generated` near its top is a tool's output, named by its generator."""
    return "@generated" in "\n".join(text.split("\n", 5)[:5])


def search_repo(options: list[str], commit: str | None, extensions: tuple[str, ...]) -> str:
    """Runs git grep over a commit, or over the working tree with untracked files."""
    where = [commit] if commit else ["--untracked"]
    globs = [f"*{ext}" for ext in extensions]
    return run_git(
        "grep",
        "-I",
        "--no-color",
        "--no-column",
        "--no-recurse-submodules",
        *options,
        *where,
        "--",
        *globs,
        allowed_codes=(0, 1),
    )


def collect_calls(function: Function) -> list[str]:
    """Lists lines elsewhere in the repository that use the function."""
    name = function["name"]
    is_rust = function["path"].endswith(RUST_EXTENSIONS)
    extensions = RUST_EXTENSIONS if is_rust else SCRIPT_EXTENSIONS
    out = search_repo(["-z", "-n", "-w", "-F", "-e", name], function["commit"], extensions)
    calls = []
    for line in filter(None, out.split("\n")):
        path, _, rest = line.partition("\0")
        path = path.removeprefix(f"{function['commit']}:")
        number, _, content = rest.partition("\0")
        if path == function["path"] and function["line"] <= int(number or 0) <= function["end_line"]:
            continue
        # a minified line can be a whole program
        content = content.strip()[:MAX_CALL_LENGTH]
        if content.startswith("import ") or re.search(rf"\b(?:function|fn)\s+{re.escape(name)}\b", content):
            continue
        # Rust names are often common words, so only a call counts
        if is_rust and not re.search(rf"\b{re.escape(name)}(?:::<.*>)?\(", content):
            continue
        calls.append(content)
        if len(calls) == MAX_CALLS:
            break
    return calls


class RefuseRedirects(urllib.request.HTTPRedirectHandler):
    """Fails on a redirect, since following one would hand the API key to its host."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def list_missing_variables(model: Model) -> list[str]:
    """Lists the environment variables a model needs that are not set."""
    needed = [*re.findall(r"\{(\w+)\}", model.url), model.key_variable]
    return [name for name in needed if not os.environ.get(name)]


def ask_model(model: Model, state: State, questions: Questions) -> Reply:
    url = re.sub(r"\{(\w+)\}", lambda match: urllib.parse.quote(os.environ[match[1]], safe=""), model.url)
    body = json.dumps({"model": model.name, "state": state, "questions": questions}).encode()
    headers = {
        "Authorization": f"Bearer {os.environ[model.key_variable]}",
        "Content-Type": "application/json",
    }
    opener = urllib.request.build_opener(RefuseRedirects)
    attempt = 0
    while True:
        attempt += 1
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with opener.open(request, timeout=120) as response:
                reply = json.load(response)
                # some hosts wrap the answer in an envelope
                answer: Reply = reply.get("result", reply)
                return answer
        except urllib.error.HTTPError as err:
            is_temporary = err.code >= http.HTTPStatus.INTERNAL_SERVER_ERROR
            is_temporary |= err.code == http.HTTPStatus.TOO_MANY_REQUESTS
            if not is_temporary or attempt == MAX_ATTEMPTS:
                raise SystemExit(
                    f"{model.name} returned {err.code} {http.client.responses.get(err.code, '')}".strip()
                )
        # a timeout, a dropped connection, and a reply that is not JSON
        except (OSError, http.client.HTTPException, ValueError) as err:
            if attempt == MAX_ATTEMPTS:
                raise SystemExit(f"could not get an answer from {model.name}: {err!r}")
        time.sleep(2 * attempt)


def get_language(path: str) -> str:
    if path.endswith(RUST_EXTENSIONS):
        return "Rust"
    return "TypeScript" if path.endswith((".ts", ".tsx", ".mts", ".cts")) else "JavaScript"


def build_result(function: Function, findings: list[Finding]) -> Result:
    return {
        "path": function["path"],
        "line": function["line"],
        "name": function["name"],
        "exported": function["exported"],
        "owner": function.get("owner"),
        "findings": findings,
    }


def build_requests(function: Function, conventions: list[dict[str, str]]) -> list[tuple[State, Questions]]:
    """Builds the state and questions of each request about one function."""
    state = {
        "function": {
            "language": get_language(function["path"]),
            "exported": function["exported"],
            "method_of": function.get("owner"),
            "name": function["name"],
            "source": function["source"],
            "calls": collect_calls(function),
        }
    }
    return [
        (state, WORDING_QUESTIONS),
        ({**state, "conventions": conventions}, CONVENTION_QUESTIONS),
        (state, FORM_QUESTIONS),
    ]


def build_casual_requests(function: Function) -> list[tuple[State, Questions]]:
    """Builds the requests about the wording of a function's name and its variables' names.

    Each name has its own question: asked about a whole function at once, the model
    misses one casual name among plain ones.
    """
    state = {
        "function": {
            "language": get_language(function["path"]),
            "name": function["name"],
            "source": function["source"],
        }
    }
    casual = CASUAL_INSTRUCTIONS.format(name="`function.name`")
    requests: list[tuple[State, Questions]] = [(state, {"casual": {"type": "noul", "instructions": casual}})]
    names = [variable["name"] for variable in function.get("variables", [])]
    for start in range(0, len(names), MAX_VARIABLES_PER_REQUEST):
        questions = {
            name: {
                "type": "noul",
                "instructions": CASUAL_INSTRUCTIONS.format(
                    name=f"the name `{name}`, declared in `function.source`,"
                ),
            }
            for name in names[start : start + MAX_VARIABLES_PER_REQUEST]
        }
        requests.append((state, questions))
    return requests


def list_objections(name: str, scores: dict[str, float], cut_offs: dict[str, float]) -> list[str]:
    """Lists the checks that object to a name, given the model's score for each."""
    unmarked = re.sub(r"^(maybe|dangerous)_?(?=[A-Za-z])", "", name)
    word = re.sub(r"^_*([a-z]*).*", r"\1", unmarked[:1].lower() + unmarked[1:], flags=re.S)
    starts_with_verb = word in PREDICATES or word in list_verbs()
    return [
        check
        for check, cut in cut_offs.items()
        if scores[check] >= cut and not (check == "noun" and starts_with_verb)
    ]


def judge(function: Function, conventions: list[dict[str, str]], model: Model) -> list[Result]:
    """Scores a function's name, then the names of its variables."""
    scores: dict[str, float] = {}
    answered_by = set()
    name_request, *variable_requests = build_casual_requests(function)
    for state, questions in [*build_requests(function, conventions), name_request]:
        reply = ask_model(model, state, questions)
        answered_by.add(reply["model"])
        scores |= {check: reply["answers"][check]["noul"] for check in questions}
    objections = [
        (check, RULES[check]) for check in list_objections(function["name"], scores, model.cut_offs)
    ]
    result = build_result(function, build_conversion_findings(function) + objections)
    result["model"] = ", ".join(sorted(answered_by))
    result["scores"] = scores
    results = [result]

    casual_scores: dict[str, float] = {}
    for state, questions in variable_requests:
        answers = ask_model(model, state, questions)["answers"]
        casual_scores |= {name: answers[name]["noul"] for name in questions}
    for variable in function.get("variables", []):
        score = casual_scores[variable["name"]]
        is_casual = score >= model.cut_offs["casual"]
        results.append(
            {
                "path": function["path"],
                "line": variable["line"],
                "name": variable["name"],
                "exported": False,
                "owner": None,
                "declared_in": format_name(function),
                "findings": [("casual", RULES["casual"])] if is_casual else [],
                "model": result["model"],
                "scores": {"casual": score},
            }
        )
    return results


def format_name(function: Function | Result) -> str:
    owner = function.get("owner")
    return f"{owner}::{function['name']}" if owner else function["name"]


def resolve_named_files(files: list[str], root: Path) -> list[str]:
    """Returns each named file relative to the root.

    Refuses a file the script has no business sending: one outside the repository, or
    not source it can read.
    """
    paths = []
    for name in files:
        path = Path(name).resolve()
        if not path.is_file():
            raise SystemExit(f"no such file: {name}")
        if not path.is_relative_to(root):
            raise SystemExit(f"outside this repository: {name}")
        if not path.name.endswith(EXTENSIONS):
            raise SystemExit(f"not TypeScript, JavaScript or Rust: {name}")
        paths.append(str(path.relative_to(root)))
    return paths


def list_target_functions(targets: dict[str, list[Lines] | None], commit: str | None) -> list[Function]:
    """Lists the functions that the changed lines of each file touch."""
    functions: list[Function] = []
    for path, changes in sorted(targets.items()):
        text = read_source(path, commit)
        if text is None or is_generated(text):
            continue
        in_file = collect_functions(path, text)
        for function in in_file:
            if changes is None or any(
                function["line"] <= last and first <= function["end_line"] for first, last in changes
            ):
                variables = collect_variables(function, in_file)
                functions.append({**function, "variables": variables, "commit": commit})
    return functions


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("files", nargs="*")
    parser.add_argument("--range", dest="diff_range")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--conversions", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--limit", type=int, default=MAX_FUNCTIONS)
    parser.add_argument("--model", default=os.environ.get("NAMING_MODEL") or DEFAULT_MODEL)
    args = parser.parse_args()
    if args.model not in MODELS:
        parser.error(f"unknown model {args.model}: choose from {', '.join(MODELS)}")
    model = MODELS[args.model]
    if args.files and args.diff_range:
        parser.error("name files or give --range, not both")

    root = Path(run_git("rev-parse", "--show-toplevel").removesuffix("\n")).resolve()
    # Paths are relative to where the caller stands, so resolve them before moving
    named = resolve_named_files(args.files, root)
    os.chdir(root)

    targets = dict.fromkeys(named) if named else collect_changed_lines(args.diff_range)
    functions = list_target_functions(targets, find_end_commit(args.diff_range))

    if args.dry_run:
        for function in functions:
            print(f"{function['path']}:{function['line']} — {format_name(function)}")
        return

    if not functions:
        print("[]" if args.json else "No changed functions.")
        return
    results: list[Result]
    if args.conversions:
        results = [build_result(function, build_conversion_findings(function)) for function in functions]
    else:
        if len(functions) > args.limit:
            raise SystemExit(
                f"{len(functions)} functions is over the limit of {args.limit}: "
                "name fewer files, or raise it with --limit"
            )
        if missing := list_missing_variables(model):
            raise SystemExit(f"{model.name} needs {' and '.join(missing)}, not set in the environment")
        conventions = list_conventions()
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            judged = pool.map(lambda function: judge(function, conventions, model), functions)
            results = [result for results_of_one in judged for result in results_of_one]

    if args.json:
        print(json.dumps(results, indent=1))
        return
    flagged = [r for r in results if r["findings"]]
    for result in flagged:
        # the script finds a conversion itself, without the model
        claims = [f"{kind}: {reason}" for kind, reason in result["findings"] if kind not in RULES]
        broken = [
            f"`{kind}` ({result['scores'][kind]:.2f}, cut-off {model.cut_offs[kind]})"
            for kind, _ in result["findings"]
            if kind in RULES
        ]
        if broken:
            claims.append(f"{result['model']} predicts that this name breaks {' and '.join(broken)}")
        place = f" in {result['declared_in']}" if "declared_in" in result else ""
        print(f"{result['path']}:{result['line']} — {format_name(result)}{place} — {'; '.join(claims)}")
    by = "" if args.conversions else f" by {', '.join(sorted({r['model'] for r in results}))}"
    print(f"{len(flagged)} of {len(results)} names raised{by}.", file=sys.stderr)


if __name__ == "__main__":
    main()
