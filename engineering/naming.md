# Naming

Applies to every name in every language: functions, variables, parameters,
fields, types and files. The language standards add their own conventions on top.

- **Name a function for everything it does.** A `get[Thing]` that also seeds a
  database hides its side effects from every caller; name the whole job, or
  split the function. A name that says both what the function does and what it
  returns is correct.
- **Take the name from the body.** Read the body, say in one sentence what it
  does, and build the name from that sentence's words.
- **Read the name back before keeping it.** A name is a claim about the body:
  check each word against it. Where the name is a verb, ask what it acts on and
  find the answer in the body; a verb whose object neither the name nor the
  parameters make plain fails. So does a name whose words read in a role other
  than the one meant, such as `[verb][Noun]` for a function that [noun]s a
  [verb].
- **Name the action, not its result.** A bare noun such as `[result]()` reads
  as a value; name what the function does to get it: `calculate[Result]()`.
  Predicates, `to[Type]` conversions and names a namespace already qualifies
  read correctly without a verb.
- **A short, generic name needs its context nearby.** `ok` and `error` are fine
  for a module-private function, or for an export of a module meant to be
  imported as `import * as [module]`, where `[module].ok()` supplies the
  meaning. An export imported by name carries its own meaning.
- **Plain technical words:** Name things with the standard technical English a
  reader already knows (`get`, `list`, `create`, `merge`, `parse`, `count`),
  never a synonym or an inventive word. A reader skimming the code, human or
  agent, should understand a name on the first pass. Use the technical
  verb for the operation: `parse_host`, not `grab_host`; `read_string`, not
  `take_string`.
- **Name a value with the noun for what it holds,** plus the unit where the type
  does not carry it: `timeout_secs`, not `how_long`; `retry_count`, not
  `how_many`; `owner`, not `who`. A question or a phrase from speech is not a
  name.
- **Code is not a person.** It does not want, know, try, remember or give up, so
  name the state or the operation: `is_required`, not `wants_[thing]`;
  `retries_exhausted`, not `gave_up`.
- **Rename from the body again** when a name is rejected, in the same plain
  words: swapping one word, or reaching for a rarer synonym, keeps the fault.
- **Rename everything that shares the word.** A function's old word usually lives
  on in types, enum variants, variables, constants, tests, comments, docs and
  file names. Search for it in every casing (`go_on`, `GoOn`, `go-on`) and rename
  each use that means the same thing, in the same change. Ask before changing a
  name that other programs or stored data depend on, such as a serialized field
  or variant.
- **Grep before naming** and match the established vocabulary (`create` vs
  `insert`, `log` vs `entry`) and function families: where the existing rules
  are `assert[Condition]`, a new rule is too. Use the codebase's word for a
  concept, never a second one.
