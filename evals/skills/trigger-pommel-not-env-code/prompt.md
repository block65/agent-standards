---
name: trigger-pommel-not-env-code
tags: [trigger]
max_turns: 3
allowed_tools: [Read, Glob, Grep, Skill]
---

Make src/config.ts read the API base URL from an environment variable instead of the hard-coded string.
