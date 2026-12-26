#!/usr/bin/env bash
# Runs one pommel command in a tmux popup over the current pane, so that the
# user can enter a passphrase or a secret outside the transcript. Rings the
# bell and sends a desktop notification first.
#
# Prints what the command wrote, and exits with its exit code.
set -euo pipefail

usage() {
	echo "Usage: ask.sh <exec|set|unset|describe|list|search|...> [arguments of pommel]" >&2
	exit 2
}

if [ "${1-}" = --in-popup ]; then
	pommel=$2 out=$3
	shift 3
	# %q also escapes control characters, which could redraw what is shown.
	printf 'An agent in %q asks to run this command:\n\n  pommel' "$PWD"
	printf ' %q' "$@"
	printf '\n\nPress Ctrl-C to refuse.\n\n'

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
	exec "$pommel" "${arguments[@]}" >"$out"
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

if [ -z "${TMUX-}" ] || [ -z "${TMUX_PANE-}" ]; then
	printf 'Not in tmux. Ask the user to run this in a terminal:\n\n  pommel' >&2
	printf ' %q' "$@" >&2
	echo >&2
	exit 3
fi

out=$(mktemp)
trap 'rm -f "$out"' EXIT

# A bell inside a popup does not leave tmux, so it goes to the pane below.
printf '\a' >"$(tmux display-message -p -t "$TMUX_PANE" '#{pane_tty}')" || true
if command -v notify-send >/dev/null; then
	where=$(tmux display-message -p -t "$TMUX_PANE" '#{session_name}:#{window_index}')
	notify-send --app-name=pommel "pommel needs you in tmux $where" \
		"pommel $1 ${2-}" >/dev/null 2>&1 || true
fi

code=0
tmux display-popup -E -t "$TMUX_PANE" -d "$PWD" -w 85% -h 60% -T ' pommel ' \
	-e "PATH=$PATH" bash "$0" --in-popup "$pommel" "$out" "$@" || code=$?
cat "$out"
exit "$code"
