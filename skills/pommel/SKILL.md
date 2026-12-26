---
name: pommel
description: "Gets a command the secrets it needs from pommel, the secrets CLI, without the agent seeing them and without unlocking a profile. Use whenever a command needs an API key, token or password that is not in the environment, when the user says a key is 'in pommel', or when pommel reports a locked profile (exit code 5). Also use to store, remove or find a secret mid-session. Common phrases: 'the key is in pommel', 'use my personal profile', 'run it with the API key', 'save this token', 'which profile has the X key', 'how do I give you the key'."
allowed-tools: Bash(*/skills/pommel/scripts/ask.sh *)
---

A locked profile is the normal state. Run the one command that needs a secret
through the script below, which opens a popup where the user types the
passphrase. The profile stays locked afterwards.

```
${CLAUDE_PLUGIN_ROOT}/skills/pommel/scripts/ask.sh exec [profile] --include [KEY] -- [command]
```

1. Say in one line what is about to open and which keys it uses.
2. Run the script with a Bash timeout of 600000: it waits for the user.
3. Read the output and exit code, which are those of the command.

Each popup costs the user a passphrase, so put everything that needs the secret
into one command, and test that command first with a made-up value.

## Finding the key

`ask.sh search [text]` lists matching profiles and keys, never values. An empty
text (`''`) lists all of them. Do not guess a profile or key name.

## Handing it over

Name each key the command needs and no others. Take the first option that the
program supports:

| Option            | The program gets                                               |
| ----------------- | -------------------------------------------------------------- |
| `--once [KEY]`    | the path of a pipe in `[KEY]_FILE`, readable once              |
| `--file [KEY]`    | the path of an in-memory file in `[KEY]_FILE`                  |
| `--include [KEY]` | the secret in the variable `[KEY]`, which its children inherit |

`--once` and `--file` take another variable name as `[VARIABLE]=[KEY]`.
`--include` does not, so rename inside the command:

```
ask.sh exec [profile] --include [KEY] -- sh -c '[VARIABLE]="$[KEY]" exec [command]'
```

## Storing and removing

`ask.sh set [profile] [KEY]` asks the user for the secret in the popup, then for
the passphrase. Never ask for a secret in the chat. `ask.sh unset [profile] [KEY]
--force` removes one, and needs the user's yes for that key first.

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

## When it does not run

A failure with no output means that the user pressed Ctrl-C or pommel refused.
Ask which before opening another popup. For exit code 2, run the same `pommel`
command without the script: it reports wrong usage before it asks for anything.

Exit code 3 from the script means there is no tmux. Give the user the printed
command to run in a terminal.

## In code and scheduled jobs

Programs read secrets from a variable or a file, and whatever starts them
supplies the value. Do not call pommel from a program or a build script. A job
that runs unattended cannot use pommel, since nobody is there to type the
passphrase.
