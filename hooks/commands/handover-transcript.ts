import type { SessionMessage } from "claude-code";

// Test and build output says how it ended in its last lines
const OLD_RESULT_CHARS = 300;
const ERROR_CHARS = 2000;
const INPUT_CHARS = 2000;

const RECENT_MESSAGES = 20;
const RECENT_RESULT_CHARS = 10_000;

type ToolUse = SessionMessage["toolUses"][number];

export function keepStart(text: string, chars: number) {
	return text.length > chars
		? `${text.slice(0, chars)}\n[${text.length - chars} characters cut]`
		: text;
}

function keepEnd(text: string, chars: number) {
	return text.length > chars
		? `[${text.length - chars} characters cut]\n${text.slice(-chars)}`
		: text;
}

function formatResult(use: ToolUse, isRecent: boolean) {
	if (use.text === undefined) {
		return "[no result yet]";
	}

	const oldChars = use.isError ? ERROR_CHARS : OLD_RESULT_CHARS;
	const result = keepEnd(use.text, isRecent ? RECENT_RESULT_CHARS : oldChars);

	return `Result:\n${result}`;
}

function formatToolUse(use: ToolUse, isRecent: boolean) {
	const heading = `### ${use.tool}${use.isError ? " (failed)" : ""}`;
	const input = keepStart(JSON.stringify(use.input), INPUT_CHARS);

	return `${heading}\n${input}\n${formatResult(use, isRecent)}`;
}

// Keeps every message whole and cuts tool input and results
export function formatShortTranscript(messages: readonly SessionMessage[]) {
	return messages
		.map((message, i) => {
			const isRecent = i >= messages.length - RECENT_MESSAGES;
			const uses = message.toolUses.map((use) => formatToolUse(use, isRecent));

			return { role: message.role, parts: [message.text, ...uses] };
		})
		.map(({ role, parts }) => ({ role, body: parts.filter(Boolean) }))
		.filter(({ body }) => body.length > 0)
		.map(({ role, body }) => `## ${role}\n${body.join("\n\n")}`)
		.join("\n\n");
}
