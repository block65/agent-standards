---
name: naming-check
description: "Asks a decision model, Jev by default, which naming rules the functions and variables a change adds or edits break, then rules on what it raises. Covers TypeScript, JavaScript and Rust. Use when the user says 'check my function names', 'naming check', 'jev naming', 'are these names any good', 'is this name casual or slang', or asks whether a function's name fits its body. Pass file paths as args to check every function in those files instead of a diff."
allowed-tools: Bash(${CLAUDE_PLUGIN_ROOT}/skills/naming-check/scripts/naming_check.py *), Bash(git symbolic-ref --short refs/remotes/origin/HEAD), Read, Edit
---

Run the bundled script once, always by the path
`${CLAUDE_PLUGIN_ROOT}/skills/naming-check/scripts/naming_check.py` so the shell
expands the variable. If `$CLAUDE_PLUGIN_ROOT` is empty, stop and report back.

```
naming_check.py                    # working tree and staged, plus untracked files
naming_check.py --range <base>...  # a branch, before its pull request
naming_check.py src/a.ts src/b.rs  # every function in these files
naming_check.py --dry-run          # list the functions it would send, no model call
naming_check.py --conversions      # only the `conversion` check below, no model call
naming_check.py --json             # machine-readable
naming_check.py --limit 500        # allow more functions than the default 300
naming_check.py --model <name>     # ask another model from the table below
```

`<base>` is what `git symbolic-ref --short refs/remotes/origin/HEAD` prints;
resolve it, never assume it.

| model                     | sends to | environment variables |
| :------------------------ | :------- | :-------------------- |
| `jev-1.16.0`, the default | TypeSafe | `TYPESAFE_API_KEY`    |

Use the default unless the user names another; `NAMING_MODEL` in the environment
changes it. If a variable is unset, ask the user for it; never search files for
it. The script sends each changed function's source, and up to six lines from the
repository that mention its name, to the company in the table, so ask before
running it on code the user has not cleared to send there. Symlinks, files marked
`@generated` and files over 500 KB are skipped, and so are Rust trait impls, test
functions, `new` and `main`, whose names are not up for review. Helpers in test
code are checked.

The script only reads. Rename only when the caller asked for fixes; otherwise
report.

## The checks

The model answers one narrow question per rule, in four requests for each
function, and one more for every 20 variables and parameters it declares. A check
objects when the score reaches its cut-off. These are the cut-offs for Jev.

| check       | objects from | rule                                                                      |
| :---------- | :----------- | :------------------------------------------------------------------------ |
| `noun`      | 0.7          | Start with a verb for what the body does, not a noun for its result.      |
| `untrue`    | 0.75         | The verb means what `verbs.json` says it means.                           |
| `ambiguous` | 0.4          | No vague, ambiguous or invented words.                                    |
| `number`    | 0.5          | A noun's number fits its verb: `listCupboardItems`, never `listCupboard`. |
| `casual`    | 0.4          | The precise term an engineer would use, not casual wording or slang.      |

`casual` also covers variables and parameters. The other checks cover function
names only.

`noun` never objects to a name that starts with a verb from `verbs.json`,
another plain verb such as `list` or `delete`, or a predicate such as `is` or
`has`.

## Act on the output

Each line names the rules in the table above that the model predicts a name breaks,
each with its score and the cut-off. A prediction can be wrong, so read the
function, its callers and the rule, and decide whether you agree. The model does
not suggest names. When you agree, read these before you choose a new name:

- `${CLAUDE_PLUGIN_ROOT}/engineering/naming.md` says how to choose one.
- `${CLAUDE_PLUGIN_ROOT}/skills/naming-check/verbs.json` says what each verb
  promises.

The goal is a name that says what the function does. Raising no prediction is a side
effect of that, so never choose a name to lower a score. A function without an
objection has not been cleared either: read it and judge its name too.

How far to trust each check with Jev, from reviewing its objections to this
repository's own code with the scores in view:

- `noun` and `untrue` are likely right: 12 of 13 and 5 of 6 were. A Rust method
  that only returns a field, or works a value out from them, may be named for that
  value, as in `log.root()`, so dismiss `noun` there.
- `ambiguous` is a question to check: 15 of 31 were right. Most of the wrong ones
  objected to the project's own terms or to a product name, so dismiss it when
  the word is one the project defines. A higher score is not proof.
- `number` has not objected to anything there yet.
- `casual` is a question to check: 14 of 21 were right. Dismiss it for the
  project's own terms, and for a name that is plain but short.

`conversion` is a Rust function that only turns one of the repository's types
into another. Make it the `From` or `TryFrom` impl named in the finding, unless
it also fills in values its input does not decide. The script finds these
itself, without the model.

## Limits

- Jev scores the same question up to about 0.1 differently between runs, and
  occasionally more, so a name near a cut-off can come and go. Do not rerun to
  make an objection disappear.
- The cut-offs were tuned on `jev-1.16.0` and moved between versions.
  The output names the version that answered.
- The script sends `verbs.json` to the model with `noun` and `untrue`, so edit it
  to change what they check against, then check the cut-offs again: changing the
  wording moves the scores. A verb that is not listed has its plain meaning.
- `number` misses a singular container noun, such as `listInbox`.
- `casual` misses an everyday verb that is not slang, such as `take_string` for a
  function that reads one. Look for those yourself.
- Fields, types, constants outside a function, destructured names in TypeScript
  and JavaScript, names in Rust `match` arms, and variables of one or two letters
  are not checked. In TypeScript and JavaScript neither are class and object
  methods, and an arrow function with type parameters or a function type on its
  variable.
- No check looks for a name for a time such as `getCreatedAt`. Use the
  tense-less form, `create_time`.

## Rules the checks do not cover

In TypeScript and JavaScript, a function that can return nothing or do nothing
is prefixed `maybe`; in Rust, `Option` says so. A short pair of result
constructors such as `ok(data)` and `error(err)` may stay short for readability.

In Rust, also check whether the function should exist under any name:

- `conversion` covers one argument of the repository's own types. Where a
  function converts two arguments that always travel together, they belong in one
  type, which then has the `From`.
- A lookup on a tree takes the name a DOM library gives the same lookup.

Report one line per name you would change, `path:line — name → newName — reason
in one clause`, and nothing before the list. Under it, list the related names that
have to change with it: types, enum variants, variables, constants, tests and files.
