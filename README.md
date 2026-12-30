# agent-standards

Shared coding standards for AI agents on Block65 projects.

## Usage

Add as a git submodule:

```sh
git submodule add git@github.com:block65/agent-standards.git agent-standards
```

Then load the standards from the consuming project's own `AGENTS.md`, as in the
[example](#example) below. The `AGENTS.md` at the root of this repo is for agents
that work on the standards themselves: do not copy or import it.

## Plugin

The submodule supplies the standards only. The skills and hooks ship as the
`block65-tools` Claude Code plugin, which is installed once per machine and
applies to every project:

```text
/plugin install block65-tools --marketplace block65/agent-standards
```

The plugin does not load the standards into a session. That still takes the
submodule and the `AGENTS.md` lines below.

## Example

For a rust crate, in your project's `AGENTS.md`:

```md
**Always:** Read `agent-standards/index.md`, then follow all "Always load" standards listed there.
**Before writing or modifying Rust code:** Read `agent-standards/lang/rust.md` and follow it.
```

See [`examples/AGENTS.md`](examples/AGENTS.md) for a complete file.

`index.md` is the barrel, so a new "Always load" entry needs no AGENTS.md edit
in consuming repos. Consumers track latest, not a pin: set the submodule branch
to `main` and sync with `git submodule update --remote agent-standards`, wired
into the repo's bootstrap/sync task so it runs on every pull. Pin a SHA only
when a repo explicitly opts out of latest. Only hardcode task-specific
standards.

## Assumptions

These standards assume the `compend` CLI (from the `block65/compend` repo) is on
PATH. Standards docs defer library and language _facts_ to it rather than
copying them (e.g. `lang/rust.md` → `compend get rust-book <topic>`). Where it
is not installed, follow the standards alone; do not substitute web fetches for
compend lookups.

Code review runs through the `pear` CLI, which carries its own `pear-review`
skill (`pear skill install`). The reviewer reads the diff in a browser; the
agent attaches to the review and services comments as they arrive. See pear's
own README for usage: it is a tool, not a standard, so nothing here restates it.
