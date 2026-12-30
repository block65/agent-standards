---
name: stage-hunk
description: "Stages or unstages specific hunks, or individual lines within a hunk, from a changed file in a git repo without interactive prompts. Use whenever changes need partial staging or unstaging: committing only the bug fix hunk but not the refactor, taking one line out of a block of added lines, or unstaging something that was staged by mistake. Common phrases: 'commit only the X changes', 'stage that hunk', 'stage just that line', 'only the second of those lines', 'don't include the Y part', 'unstage the refactor'."
allowed-tools: Bash(${CLAUDE_PLUGIN_ROOT}/skills/stage-hunk/scripts/stage_hunk.py *)
---

Stage or unstage part of one file with the script below, then stop: commit only
if the user asked for a commit.

1. List the hunks with their indices:
   ```
   ${CLAUDE_PLUGIN_ROOT}/skills/stage-hunk/scripts/stage_hunk.py --list-hunks <file>
   ```
2. Pass every index in one call, as numbers or ranges:
   ```
   ${CLAUDE_PLUGIN_ROOT}/skills/stage-hunk/scripts/stage_hunk.py <file> 1 3-5
   ```

To take part of a hunk, address lines instead:

```
${CLAUDE_PLUGIN_ROOT}/skills/stage-hunk/scripts/stage_hunk.py --list-lines <file>
${CLAUDE_PLUGIN_ROOT}/skills/stage-hunk/scripts/stage_hunk.py --lines <file> 2 5-7
```

A rewritten line is a `-`/`+` pair: select both to rewrite it. Selecting one
leaves the old and new lines both in the index, and the script warns.

To unstage, the flags go in exactly this order:

```
${CLAUDE_PLUGIN_ROOT}/skills/stage-hunk/scripts/stage_hunk.py --list-hunks --staged <file>
${CLAUDE_PLUGIN_ROOT}/skills/stage-hunk/scripts/stage_hunk.py --unstage <file> 2
${CLAUDE_PLUGIN_ROOT}/skills/stage-hunk/scripts/stage_hunk.py --list-lines --staged <file>
${CLAUDE_PLUGIN_ROOT}/skills/stage-hunk/scripts/stage_hunk.py --unstage --lines <file> 2
```

If the listing does not settle which hunks were meant, ask instead of guessing.
A mode change, an untracked file and a binary file have no hunks; the script
says so.
