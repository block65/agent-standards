# Pull Request Authoring

## Title, label and issue

GitHub writes a project's release notes from the titles of the pull requests
merged since the last release, so the title is the change's record. Title a
pull request in plain words for what it does for the people who use the
product, never as a conventional-commit subject; the commits keep the
[Git](git.md) format.

BAD:

```text
fix([scope]): handle missing [Field] in [Handler]
```

GOOD:

```text
Show [Record]s that have no [Field] on the [Page]
```

Where the project has `area/*` labels, label a pull request with the one for
the surface its change shows in, since the release notes group by it. Work no
user sees takes the project's internal area.

Every pull request has an issue, and one issue may have several pull requests.
A pull request that fully resolves its issue carries `Closes #N` so a squash
keeps the auto-close.

Push the branch to the canonical repository and open the pull request there,
never from a fork: GitHub runs no `pull_request` workflow on a pull request
from a fork of a private repository, so it merges with no CI.

Before opening a pull request, run the `jev-naming` skill over the branch and
rename what it rules on, so naming is settled before a reviewer reads the diff.

## Body

The body states why, not what. A body writable from `git diff` alone gets
rewritten as why.

Write at most two paragraphs of prose, in the present tense, describing the tree
after the merge. State what the change enables, who gains from it, and by how
much where that is measurable. Add a line where one of these applies:

- a rejected alternative a reviewer would otherwise propose, with the reason
- an order the merge depends on: a migration, a dependent release, a flag to
  flip first
- verification performed by hand

Keep it forward-looking. A fix states the failure it removes in one line, and
a migration names what a consumer changes; leave out the prior behaviour and
denials of worries nobody raised.

Outside a release pull request, name no version: the number depends on what
merges first, so the release notes carry it.

Leave the diff and the mechanism to the files; a paraphrase goes stale on the
next push and, under a squash merge, becomes the commit message.

Where the project checks in a pull request template, fill its fields and add no
others. With no template, write the body without headings (no `## Summary`,
`## Changes`, `## Test plan`), per-file or per-commit walkthroughs, a repeat of
the title, or the branch's own history.

Add a task list (`- [ ]`) only when the author will tick it before merge.

BAD: narrates the mechanism, states no gain, denies an unraised worry

```text
[Component] includes only the [Item]s its [Caller]s use, because each names
them at build time and the bundler drops the rest. [Property] is unchanged.
```

GOOD: states the gain, its size, and the work left for consumers

```text
[Consumer] ships [Measure] less [Resource]. A [Caller] on the default [Setting]
needs no change; one that set [Option] names its [Item]s through [Api].
```
