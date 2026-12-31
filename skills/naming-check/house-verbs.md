# House verbs

What each leading verb promises in block65 code. The script sends these rows to
the model as `conventions` with the `noun` and `untrue` questions, so edit them
to change what it checks against. `noun` leaves a name that starts with one
alone. A verb that is not listed has no convention beyond its plain meaning.
Changing the wording moves the scores: check the cut-offs again after.

## Allowed

### Database

| verb   | convention                                             |
| :----- | :----------------------------------------------------- |
| get    | Reserved for a simple read, usually from the database. |
| search | Searches records in the database.                      |
| update | Updates a record in the database.                      |
| create | Normally does I/O, such as storing what it makes.      |

### File and network I/O

| verb  | convention                                                                             |
| :---- | :------------------------------------------------------------------------------------- |
| fetch | Implies I/O.                                                                           |
| read  | Reads a file.                                                                          |
| write | Writes to disk or another stream. Not for writing to a database or producing a string. |

### Computing

| verb    | convention                                  |
| :------ | :------------------------------------------ |
| resolve | Needs computation or I/O. Not for a lookup. |

### Making a value

| verb   | convention                                           |
| :----- | :--------------------------------------------------- |
| build  | Puts together and returns a value, such as a schema. |
| format | Nearly always returns a string or a number.          |

### Converting a value

| verb             | convention                                       |
| :--------------- | :----------------------------------------------- |
| to               | Normally converts to a primitive.                |
| parse, serialize | For custom or unknown shapes.                    |
| encode, decode   | For bytes, and encodings such as hex and base64. |

## Not commonly used as prefixes

| verb   | convention                                            |
| :----- | :---------------------------------------------------- |
| find   | Not commonly used as a prefix for internal functions. |
| insert | Not commonly used as a prefix.                        |
