---
name: trigger-tidy-pasted
tags: [trigger]
max_turns: 3
allowed_tools: [Read, Glob, Grep, Skill]
---

src/a.ts(1,10): error TS6133: 'Foo' is declared but its value is never read. src/b.ts(2,10): error TS1484: 'Bar' is a type and must be imported using a type-only import. Clean these up.
