---
name: pommel
description: "Runs a command with the secrets it needs from pommel, the Block65 secrets CLI, without printing them or unlocking the profile. Use whenever a command needs an API key, token or password that is not in the environment, when the user says a key is 'in pommel', or when pommel reports a locked profile (exit code 5). Also use to store, remove or find a secret mid-session. Common phrases: 'the key is in pommel', 'use my personal profile', 'run it with the API key', 'save this token', 'which profile has the X key', 'how do I give you the key'."
allowed-tools: Bash(pommel list *) Bash(pommel search *)
---

pommel keeps secrets in encrypted profiles, which are normally locked. Run the
command that needs a secret through `pommel exec`. The user sees what it asks
for and enters the passphrase in a dialog, outside the transcript. The profile
stays locked afterwards.

```
pommel exec [profile] --include [KEY] -- [command]
```

1. Tell the user in one line which command will run and which keys it gets.
2. Run it with a Bash timeout of 600000: it waits for the user.
3. Read the output and exit code, which are those of the command.

The dialog comes from the program that `POMMEL_ASKPASS` names. If the variable
is not set, pommel fails with exit code 5: give the user the command to run in a
terminal.

The user enters the passphrase every time. Combine the steps that need the
secret into one command, and test that command with a placeholder value first.
Put several steps in a script file and run that: the dialog names only the
program, and `sh` tells the user nothing.

## Finding the key

`pommel list --all` lists every profile with its keys, and
`pommel search [text]` lists those that match. Neither shows a value. Do not
guess a profile or key name.

## Passing it to the command

Name each key the command needs and no others. Take the first option that the
program supports:

| Option            | The program gets                                               |
| ----------------- | -------------------------------------------------------------- |
| `--once [KEY]`    | the path of a pipe in `[KEY]_FILE`, readable once              |
| `--file [KEY]`    | the path of an in-memory file in `[KEY]_FILE`                  |
| `--include [KEY]` | the secret in the variable `[KEY]`, which its children inherit |

`--once` and `--file` take another variable name as `[VARIABLE]=[KEY]`.
`--include` does not, so rename it in a script and run that:

```
[VARIABLE]="$[KEY]" exec [command]
```

## Storing and removing

- `pommel set [profile] [KEY]` asks the user for the secret and the passphrase
  in the dialog. Do not ask for a secret in the chat. This works for a new key
  only: to replace a secret, the user runs the command in a terminal.
- `pommel unset [profile] [KEY] --force` removes a secret. Ask the user to
  confirm the key first.

## Keeping values out of the transcript

- Do not run `pommel get` or `pommel dump`, print the environment, or trace a
  shell (`set -x`) that holds a secret. Check a value by its effect or length.
- Do not write a secret to a file or pass it as an argument, where other
  programs can read it.
- Do not ask for `pommel unlock`: every program in the login session can then
  read the whole profile.

If many commands need the same key, ask the user to run
`pommel session [profile] --key [KEY] --for 15m` and to start the agent with the
printed value in `POMMEL_SESSION`. Suggest `pommel session end` when done.

## When the command does not run

- "Cancelled", with exit code 1: the user refused, or did not answer in time. Do
  not ask again without checking with them.
- Exit code 5: the profile is locked and pommel cannot ask. Give the user the
  command to run in a terminal.
- "The passphrase is wrong", with exit code 4: tell the user, since the dialog
  does not.

## In code and scheduled jobs

Programs read secrets from a variable or a file, and whatever starts them
supplies the value. Do not call pommel from a program or a build script. A
scheduled job needs another source of secrets, because pommel requires a person
to enter the passphrase.
