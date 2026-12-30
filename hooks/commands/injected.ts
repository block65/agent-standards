export const HANDOVER_OPENING =
	"The conversation before this was cleared with /handover.";
export const COMPACT_LAST_OPENING = "/compact last trimmed this conversation.";

// User text the harness injected, as opposed to anything the person typed or pasted
export const HARNESS_TAG =
	/^\s*<(system-reminder|command-(name|message|args)|local-command-[\w-]+|task-notification|agent-message)\b/;

const OPENINGS = [
	HANDOVER_OPENING,
	COMPACT_LAST_OPENING,
	"<bash-",
	"<artifact-content",
	"Another Claude session sent a message",
	"This session is being continued from a previous conversation",
	"Base directory for this skill:",
	"[Cross-session ",
	"[Request interrupted",
];

// Wider than the tags, for text about to be quoted as the user's
export function isInjected(text: string) {
	const start = text.trimStart();

	return (
		HARNESS_TAG.test(start) ||
		OPENINGS.some((opening) => start.startsWith(opening))
	);
}
