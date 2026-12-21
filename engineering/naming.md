# Naming

Applies to function names in every language. The language standards add their
own conventions on top.

- **Name a function for everything it does.** A `get[Thing]` that also seeds a
  database hides its side effects from every caller; name the whole job, or
  split the function. A name that says both what the function does and what it
  returns is correct.
- **Take the name from the body.** Read the body and write one sentence for what
  it does to what: "it merges [Partial] into [Base] and returns the result".
  Take the verb and its object from that sentence, verb first:
  `[verb][Object]`.
- **Read the name back before keeping it.** `[verb][Object]` claims "it
  [verb]s the [object]". Check both halves against the body: the verb is the
  main thing the body does, and the object is what it does it to. A bare
  `[verb]` whose object the parameters do not make plain fails, and so does a
  name whose words swap roles: `[verb][Noun]` for a function that [noun]s a
  [verb].
- **Plain technical words:** Name things with the standard technical English a
  reader already knows (`get`, `list`, `create`, `merge`, `parse`, `count`),
  never a synonym or an inventive word. A reader skimming the code, human or
  agent, should understand a name on the first pass.
- **Rename from the body again** when a name is rejected, in the same plain
  words: swapping one word, or reaching for a rarer synonym, keeps the fault.
- **Grep before naming** and match the established vocabulary (`create` vs
  `insert`, `log` vs `entry`).
