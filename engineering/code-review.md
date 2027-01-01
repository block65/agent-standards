# Code Review Standards

Report every defect found, including the uncertain and low-severity ones, each
with its confidence and severity. Rank and drop them after the pass: a severity
bar applied while reading silently costs real defects.

Defects recur in these places; the list is not the limit of the search.

- A new pattern, helper mechanism or term where the codebase already has a
  precedent for the case. Find the sibling that solved it and copy its form;
  where the project keeps a glossary, name things only with its terms, and add
  a term there before using it.
- More code than the result needs. Of two versions that achieve the same result,
  the shorter is generally better. Code that exists only to handle problems the
  design created is a sign to change the design.
- Copy-pasted code, and a change to one function in a set that misses its
  counterparts.
- Data split or reshaped only to be reassembled later in the same path.
- A frame that narrows a value only to pass it on; see
  [Narrowing](narrowing.md).
- A `??` default that is not the absent case's defined behaviour: a sentinel,
  an arbitrary value, or a workaround for a parameter typed looser than its use.
- Log levels and log messages that do not match what happened.
- An error logged below the outer handler where the request entered (an HTTP
  error handler, a scheduled or queue handler). Inner code throws or returns a
  structured error, and that handler logs it once, at a level set by its code.
- An error message that tells the reader to run a command. Name what is missing
  and where it lives (`[VAR] is unset in this checkout's .env`); a command in a
  message goes stale when the command is renamed.
- A lint warning in the changed lines. A warning that the existing code still
  trips is not a licence for new code; fix it, and never turn a rule off for
  convenience.
- One language written inside another, in a string or heredoc: a shell script
  holding Python, a test holding a source sample. Put it in a file of its own
  type, where it can be highlighted, formatted and checked.
- Inconsistent terminology.
- A renamed type whose old name survives in nearby comments and variables.
- A comment the change left behind; see [Comments](comments.md).
- Surrounding code left broken because it was "not part of the change".

Write a tool for a check that will recur, instead of a one-off script.
