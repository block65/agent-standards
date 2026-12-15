#!/usr/bin/env python3
"""Asks Jev whether the functions a change adds or edits are named for what they do.

Usage:
  jev_naming.py                    # working tree and staged, plus untracked files
  jev_naming.py --range <base>...  # a branch
  jev_naming.py src/a.ts           # every function in these files
  jev_naming.py --dry-run          # list the functions without calling Jev
  jev_naming.py --json             # machine-readable

Needs TYPESAFE_API_KEY in the environment.
"""

import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.14.0"
EXTENSIONS = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs")
PREDICATE_PREFIXES = {"is", "are", "has", "have", "can", "should", "was", "were", "does", "did", "will", "requires", "matches", "contains"}
VERBS_FILE = Path(__file__).resolve().parent.parent / "house-verbs.md"
NAME_THRESHOLD = 0.5


def read_house_verbs():
    """Reads the verb table in house-verbs.md as (verb, meaning) pairs."""
    verbs = []
    in_table = False
    for line in VERBS_FILE.read_text().splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if re.fullmatch(r":?-+:?", cells[0]):
            in_table = True
            continue
        if not in_table or len(cells) != 2 or not re.fullmatch(r"[a-z]+", cells[0]):
            continue
        meaning = cells[1].replace("\\*", "*")
        verbs.append((cells[0], meaning or cells[0]))
    return verbs


def run_git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False).stdout


def collect_changed_lines(diff_range):
    """Maps each changed source file to the line numbers the change adds."""
    args = ["diff", "-U0", "--no-color", "--no-ext-diff"]
    args += [diff_range] if diff_range else ["HEAD"]
    changed = {}
    path = None
    for line in run_git(*args).splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            continue
        match = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)
        if match and path and path.endswith(EXTENSIONS):
            start, count = int(match[1]), int(match[2] or "1")
            changed.setdefault(path, set()).update(range(start, start + count))
    if not diff_range:
        for path in run_git("ls-files", "--others", "--exclude-standard").splitlines():
            if path.endswith(EXTENSIONS):
                changed[path] = None
    return changed


def blank_out_non_code(text):
    """Replaces strings, comments and regex literals with spaces, keeping newlines,
    so brace and keyword scans see only code."""
    out = list(text)
    i, n = 0, len(text)
    template_depth = []
    last_significant = ""

    def blank(start, end):
        for k in range(start, end):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        ch = text[i]
        two = text[i : i + 2]
        if template_depth and ch == "}" and template_depth[-1] == 0:
            template_depth.pop()
            i = scan_template(text, i + 1, blank, template_depth)
            continue
        if ch == "{" and template_depth:
            template_depth[-1] += 1
        elif ch == "}" and template_depth:
            template_depth[-1] -= 1
        if two == "//":
            end = text.find("\n", i)
            end = n if end == -1 else end
            blank(i, end)
            i = end
            continue
        if two == "/*":
            end = text.find("*/", i + 2)
            end = n if end == -1 else end + 2
            blank(i, end)
            i = end
            continue
        if ch in "\"'":
            end = i + 1
            while end < n and text[end] != ch and text[end] != "\n":
                end += 2 if text[end] == "\\" else 1
            blank(i + 1, min(end, n))
            i = end + 1
            last_significant = ch
            continue
        if ch == "`":
            i = scan_template(text, i + 1, blank, template_depth)
            last_significant = "`"
            continue
        if ch == "/" and (last_significant in "(,=:[!&|?{};+-*%<>~^" or re.search(r"\b(return|typeof|case|in|of)\s*$", text[max(0, i - 8) : i])):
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
            blank(i + 1, min(end, n))
            i = end + 1
            last_significant = "/"
            continue
        if not ch.isspace():
            last_significant = ch
        i += 1
    return "".join(out)


def scan_template(text, i, blank, template_depth):
    """Blanks a template literal from `i` up to its end or its next `${`."""
    start = i
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == "`":
            blank(start, i)
            return i + 1
        if text[i : i + 2] == "${":
            blank(start, i)
            template_depth.append(0)
            return i + 2
        i += 1
    blank(start, i)
    return i


def find_matching(code, start, open_ch, close_ch):
    depth = 0
    for k in range(start, len(code)):
        if code[k] == open_ch:
            depth += 1
        elif code[k] == close_ch:
            depth -= 1
            if depth == 0:
                return k
    return len(code) - 1


def find_body_end(code, params_open):
    """Returns the index of the last character of the function that starts its
    parameter list at `params_open`."""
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
            if rest[:1] in ("{", "|", "&", ">", "[") or rest.startswith("=>"):
                k = end + 1
                continue
            return end
        if code[k] in "(<":
            k = find_matching(code, k, code[k], ")" if code[k] == "(" else ">") + 1
            continue
        k += 1
    return len(code) - 1


def find_expression_end(code, k):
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
        elif ch == "\n" and depth == 0 and not code[k + 1 :].lstrip().startswith((".", "?", ":", "+", "-", "*", "&&", "||")):
            return k - 1
        k += 1
    return len(code) - 1


DECLARATION = re.compile(
    r"^[ \t]*(?P<export>export\s+(?:default\s+)?)?(?:async\s+)?function\s*\*?\s*(?P<name>[A-Za-z_$][\w$]*)\s*(?:<[^(]*>)?\s*\(",
    re.M,
)
ASSIGNMENT = re.compile(
    r"^[ \t]*(?P<export>export\s+)?(?:const|let)\s+(?P<name>[A-Za-z_$][\w$]*)\s*(?::[^=\n]+)?=\s*(?:async\s+)?(?:function\b[^(]*)?(?=\(|[A-Za-z_$][\w$]*\s*=>)",
    re.M,
)


def collect_functions(path):
    """Lists the named functions in a file: declarations, and arrow functions or
    function expressions assigned to a const or let."""
    text = Path(path).read_text()
    code = blank_out_non_code(text)
    found = []
    for match in DECLARATION.finditer(code):
        found.append(build_function(path, text, match, find_body_end(code, match.end() - 1)))
    for match in ASSIGNMENT.finditer(code):
        after = match.end()
        if code.startswith("(", after):
            close = find_matching(code, after, "(", ")")
            is_function = "function" in match[0] or re.match(r"\s*(?::[^=;{]*?)?=>", code[close + 1 : close + 300])
            if is_function:
                found.append(build_function(path, text, match, find_body_end(code, after)))
            continue
        arrow = code.index("=>", after) + 2
        while arrow < len(code) and code[arrow].isspace():
            arrow += 1
        end = find_matching(code, arrow, "{", "}") if code.startswith("{", arrow) else find_expression_end(code, arrow)
        found.append(build_function(path, text, match, end))
    return sorted(found, key=lambda function: function["line"])


def build_function(path, text, match, end):
    start = match.start() + len(match[0]) - len(match[0].lstrip())
    return {
        "path": path,
        "name": match["name"],
        "exported": bool(match["export"]),
        "line": text.count("\n", 0, start) + 1,
        "end_line": text.count("\n", 0, end) + 1,
        "source": text[start : end + 1],
    }


def is_generated(path):
    """A file marked `@generated` near its top is a tool's output, named by its generator."""
    with open(path, encoding="utf-8", errors="replace") as handle:
        head = "".join(handle.readline() for _ in range(5))
    return "@generated" in head


def get_name_verb(name):
    """The name's leading word, with maybe/dangerous dropped and every question
    prefix read as `is`."""
    bare = re.sub(r"^(maybe|dangerous)(?=[A-Z])", "", name)
    words = re.split(r"(?=[A-Z])", bare)
    word = next((w for w in words if w), "").lower()
    return "is" if word in PREDICATE_PREFIXES else word


def collect_calls(name, function):
    """Lines elsewhere in the repository that use the function, at most six."""
    out = run_git("grep", "-n", "-w", "-I", "-e", name, "--", *(f"*{ext}" for ext in EXTENSIONS))
    calls = []
    for line in out.splitlines():
        path, _, rest = line.partition(":")
        number, _, content = rest.partition(":")
        if path == function["path"] and function["line"] <= int(number or 0) <= function["end_line"]:
            continue
        content = content.strip()
        if content.startswith("import ") or re.search(rf"\bfunction\s+{re.escape(name)}\b", content):
            continue
        calls.append(content)
        if len(calls) == 6:
            break
    return calls


def ask_jev(state, questions):
    body = json.dumps({"model": MODEL, "state": state, "questions": questions}).encode()
    headers = {"Authorization": f"Bearer {os.environ['TYPESAFE_API_KEY']}", "Content-Type": "application/json"}
    for attempt in range(4):
        request = urllib.request.Request(API, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.load(response)["answers"]
        except urllib.error.HTTPError as err:
            if err.code < 500 and err.code != 429 or attempt == 3:
                raise SystemExit(f"Jev returned {err.code}: {err.read().decode()[:300]}")
        except urllib.error.URLError as err:
            if attempt == 3:
                raise SystemExit(f"could not reach Jev: {err.reason}")
        time.sleep(2 * (attempt + 1))
    return None


def build_verb_questions(verbs):
    names = ", ".join(verb for verb, _ in verbs)
    return {
        "verb": {
            "type": "choice",
            "instructions": "Which verb names what `function.source` mainly does? The function's own name is hidden as `subject`.",
            "criteria": dict(verbs),
        },
        "fits": {
            "type": "noul",
            "instructions": f"Does one of these verbs describe what `function.source` mainly does: {names}?",
        },
    }


NAME_QUESTIONS = {
    "name": {
        "type": "noul",
        "instructions": "Is `function.name` a good name for what `function.source` does, read where it is called in `function.calls`?",
        "criteria": {
            "true": {"what": "The name reflects the entirety of what the function does, and reads clearly at its call sites."},
            "false": {"what": "The name leaves out part of what the function does, names something it does not do, or is a noun for its result where a verb belongs."},
        },
    },
}


def judge(function, verbs):
    name = function["name"]
    hidden = re.sub(rf"\b{re.escape(name)}\b", "subject", function["source"])
    verb_answers = ask_jev({"function": {"source": hidden, "exported": function["exported"]}}, build_verb_questions(verbs))
    name_answers = ask_jev(
        {"function": {"name": name, "source": function["source"], "exported": function["exported"], "calls": collect_calls(name, function)}},
        NAME_QUESTIONS,
    )
    name_verb = get_name_verb(name)
    chosen = verb_answers["verb"]["choice"]
    findings = []
    if name_verb in dict(verbs):
        if chosen != name_verb:
            confidence = verb_answers["verb"]["probabilities"].get(chosen, 0)
            findings.append(("verb", f"the body reads as `{chosen}` ({confidence:.2f}), the name says `{name_verb}`"))
    elif verb_answers["fits"]["noul"] >= 0.5:
        findings.append(("uncommon-verb", f"`{name_verb}` is not a house verb; Jev reads the body as `{chosen}`"))
    score = name_answers["name"]["noul"]
    if score < NAME_THRESHOLD:
        findings.append(("name", f"Jev doubts the name reads right at its call sites ({score:.2f})"))
    return {**{k: function[k] for k in ("path", "line", "name", "exported")}, "verb": name_verb, "jev_verb": chosen, "name_score": round(score, 2), "findings": findings}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*")
    parser.add_argument("--range", dest="diff_range")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    root = run_git("rev-parse", "--show-toplevel").strip()
    if not root:
        raise SystemExit("not inside a git repository")
    os.chdir(root)

    if args.files:
        targets = {os.path.relpath(Path(f).resolve(), root): None for f in args.files}
    else:
        targets = collect_changed_lines(args.diff_range)

    functions = []
    for path, lines in sorted(targets.items()):
        if not Path(path).is_file() or is_generated(path):
            continue
        for function in collect_functions(path):
            if lines is None or any(function["line"] <= n <= function["end_line"] for n in lines):
                functions.append(function)

    if args.dry_run:
        for function in functions:
            print(f"{function['path']}:{function['line']} — {function['name']}")
        return

    if not functions:
        print("No changed functions.")
        return
    if not os.environ.get("TYPESAFE_API_KEY"):
        raise SystemExit("TYPESAFE_API_KEY is not set")

    verbs = read_house_verbs()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda function: judge(function, verbs), functions))

    if args.json:
        print(json.dumps(results, indent=1))
        return
    flagged = [r for r in results if r["findings"]]
    for result in flagged:
        for kind, reason in result["findings"]:
            print(f"{result['path']}:{result['line']} — {result['name']} — JUDGE {kind} — {reason}")
    print(f"{len(flagged)} of {len(results)} functions raised.", file=sys.stderr)


if __name__ == "__main__":
    main()
