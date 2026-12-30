# House verbs

What each leading verb promises in block65 code. The script sends this table to
Jev as `conventions` with the `untrue` question, so edit it to change what Jev
checks against. A verb that is not listed has no convention beyond its plain
meaning. Changing the wording moves the scores: check the cut-off again after.

| verb             | convention                                                                             |
| :--------------- | :------------------------------------------------------------------------------------- |
| write            | Writes to disk or another stream. Not for writing to a database or producing a string. |
| get              | Reserved for a simple read, usually from the database.                                 |
| update           | Updates a record in the database.                                                      |
| fetch            | Implies I/O.                                                                           |
| build            | Builds and returns an object, such as a schema.                                        |
| resolve          | Needs computation or I/O. Not for a lookup.                                            |
| parse, serialize | For custom or unknown shapes.                                                          |
| encode, decode   | For bytes, and encodings such as hex and base64.                                       |
| create           | Normally does I/O, such as storing what it makes.                                      |
| format           | Nearly always returns a string or a number.                                            |
| to               | Normally converts to a primitive.                                                      |
| find             | Not used as a prefix for internal functions.                                           |
| read             | Not a conventional prefix.                                                             |
| insert           | Not used as a prefix.                                                                  |
