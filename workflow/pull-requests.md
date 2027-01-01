# Pull Request Authoring

Follow [Writing (Base)](../writing/base.md) in the title and body, but write
each paragraph of the body on one line: GitHub shows every line break in it.

## Title, label and issue

GitHub's generated release notes copy the title of each pull request merged
since the last release, word for word. Title a pull request in plain words for
what it does for the people who use the product, never as a conventional-commit
subject; the commits keep the [Git](git.md) format. When squash merging, give
the squash commit a conventional-commit subject and leave the title plain.

BAD:

```text
fix([scope]): handle missing [Field] in [Handler]
```

GOOD:

```text
Show [Record]s that have no [Field] on the [Page]
```

Where the project has `area/*` labels, label a pull request with the one for
the surface its change shows in; generated release notes group by label where
`.github/release.yml` says so. Work no user sees takes the project's internal
area.

Every pull request has an issue, and one issue may have several pull requests.
A pull request that fully resolves its issue carries `Closes #N` so a squash
keeps the auto-close.

Push the branch to the canonical repository and open the pull request there,
never from a fork: GitHub runs no `pull_request` workflow on a pull request
from a fork of a private repository, so it merges with no CI.

## Body

The body states why, not what. A body writable from `git diff` alone gets
rewritten as why.

Write at most two paragraphs of prose. A fix explains the issue it fixes, to a
reader who has never met it: what goes wrong for the user, what triggers it, and
what it costs them, then one sentence on what happens now. Any other change, in
the present tense, states what it enables, who gains from it, and by how much
where that is measurable. Add a line where one of these applies:

- a rejected alternative a reviewer would otherwise propose, with the reason
- an order the merge depends on: a migration, a dependent release, a flag to
  flip first
- verification performed by hand

A migration names what a consumer changes. Outside a fix, leave out the prior
behaviour. Leave out denials of worries nobody raised.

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

GOOD: a fix, explaining the issue

```text
[Action] on a [Record] fails when [Condition]. The [Page] shows [Symptom], and
the user has to [Workaround], which costs [Measure] each time. [Action] now
completes.
```

## Review findings

Before asking for approval, fix every valid review finding, a bot's included,
push, and resolve its thread. Answer a finding that is wrong with the reason. A
bare link to an open pull request in the user's own repository is a request to
do this. Resolve a thread with the GraphQL `resolveReviewThread` mutation, since
`gh pr` has no command for it.
