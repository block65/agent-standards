---
name: trigger-diff-check-not-bugs
tags: [trigger]
max_turns: 3
allowed_tools: [Read, Glob, Grep, Skill]
---

Does the retry function in src/api/retry.ts have a bug when the server returns 503?
