#!/usr/bin/env bash
# Runs one pommel command where the user can enter a passphrase or a secret
# outside the transcript: in a terminal window of its own, or in a tmux popup
# when there is no desktop.
#
# Prints what the command wrote, and exits with its exit code.
set -euo pipefail

usage() {
	echo "Usage: ask.sh <exec|set|unset|describe|list|search|...> [arguments of pommel]" >&2
	exit 2
}

# In the window or popup. `$state` tells the script that opened it how far this
# got, since not every terminal passes on an exit code.
if [ "${1-}" = --inside ]; then
	pommel=$2 state=$3 directory=$4
	shift 4
	cd "$directory"
	trap 'echo "$?" >"$state/code"' EXIT
	trap 'exit 130' INT HUP TERM
	: >"$state/started"

	# %q also escapes control characters, which could redraw what is shown.
	printf 'An agent in %q asks to run this command:\n\n  pommel' "$PWD"
	printf ' %q' "$@"
	# Without a pause, what the user is typing elsewhere would be the answer.
	printf '\n\nPress Enter to continue, or Ctrl-C to refuse. '
	read -rs _
	printf '\n\n'

	arguments=("$@")
	if [ "$1" = exec ]; then
		# pommel needs its own stderr on the terminal to ask for the passphrase,
		# so only the command after `--` gets its stderr captured.
		for i in "${!arguments[@]}"; do
			if [ "${arguments[i]}" = -- ]; then
				# shellcheck disable=SC2016
				arguments=("${arguments[@]:0:i+1}" sh -c 'exec "$@" 2>&1' sh
					"${arguments[@]:i+1}")
				break
			fi
		done
	fi
	code=0
	"$pommel" "${arguments[@]}" >"$state/out" || code=$?
	if [ "$code" != 0 ] && [ ! -s "$state/out" ]; then
		printf '\nThe command did not run. Press Enter to close. '
		read -rs -t 30 _ || true
	fi
	exit "$code"
fi

case "${1-}" in
'' | -*) usage ;;
get | dump)
	echo "'pommel $1' prints secrets into the transcript. Use exec." >&2
	exit 2
	;;
unlock)
	echo "'pommel unlock' opens the profile to every program. Use exec." >&2
	exit 2
	;;
esac

pommel=$(command -v pommel) || {
	echo "pommel is not installed." >&2
	exit 127
}

state=$(mktemp -d)
trap 'rm -rf "$state"' EXIT
: >"$state/out"
inside=(bash "$(realpath "$0")" --inside "$pommel" "$state" "$PWD" "$@")

finish() {
	cat "$state/out"
	exit "$(cat "$state/code")"
}

open_window() {
	if command -v foot >/dev/null && [ -n "${WAYLAND_DISPLAY-}" ]; then
		foot --app-id=pommel --title=pommel --window-size-chars=100x20 "${inside[@]}"
	elif command -v xdg-terminal-exec >/dev/null; then
		xdg-terminal-exec "${inside[@]}"
	else
		return 1
	fi
}

if [ -z "${SSH_CONNECTION-}" ] && [ -n "${WAYLAND_DISPLAY-}${DISPLAY-}" ]; then
	open_window >/dev/null 2>&1 || true
	# Some terminals hand the window to a server and return at once.
	for _ in {1..20}; do
		[ -e "$state/started" ] && break
		sleep 0.1
	done
	if [ -e "$state/started" ]; then
		until [ -s "$state/code" ]; do sleep 0.2; done
		finish
	fi
fi

if [ -n "${TMUX-}" ] && [ -n "${TMUX_PANE-}" ]; then
	# A bell inside a popup does not leave tmux, so it goes to the pane below.
	printf '\a' >"$(tmux display-message -p -t "$TMUX_PANE" '#{pane_tty}')" || true
	tmux display-popup -E -t "$TMUX_PANE" -w 85% -h 60% -T ' pommel ' \
		-e "PATH=$PATH" "${inside[@]}" || true
	[ -s "$state/code" ] && finish
fi

printf 'No window could be opened. Ask the user to run this in a terminal:\n\n  pommel' >&2
printf ' %q' "$@" >&2
echo >&2
exit 3
