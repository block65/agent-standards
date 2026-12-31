# Tool Discipline

- Invoke a skill with the Skill tool, never its underlying scripts.
- A subagent loads only what its brief points at. A brief for code work names
  `agent-standards/index.md` and the modules the task needs.
- To load a standards file, reference it by path for the agent to Read, or
  `@import` it, never through a shell command such as `cat`.
- Judge a typecheck, lint or test run by its exit code, never by grepping its
  output: coloured output puts escape codes inside the text a grep looks for
  (`tsc --pretty` between `error` and `TS2322`), so a failing run counts zero.
- Do not save memories. Memory is scoped to one directory and shared with no
  one else, so nothing saved there reaches another project or person. When the
  user states a rule meant to last, propose adding it to these standards.

## Fix the code, not the check

A passing check is a side effect, never the goal:

| Goal                               | Side effect                     |
| :--------------------------------- | :------------------------------ |
| No bugs                            | Tests pass                      |
| Well structured, readable code     | No lint errors                  |
| Types that say what the values are | The type check passes           |
| Names that say what the code does  | The naming check raises nothing |

Run the project's checks on what you changed, and any others the language
standard asks for, to find out what you got wrong. When one fails, work out what
it says about the code and fix that. Never edit code, a test or a rule only to
turn a check green. A pass does not prove the code is right, so report what the
change does and how you know.
