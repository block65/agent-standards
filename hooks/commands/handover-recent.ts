import type { EngineInterface, SessionMessage } from "claude-code";
import { listMessages } from "./handover-messages.ts";
import { keepStart } from "./handover-transcript.ts";

const RECENT_TURNS = 5;
const TURN_CHARS = 4000;

// A longer text makes $.session.redact reject
const REDACT_CHARS = 100_000;

// Filed under the user, though nobody typed them
const INJECTED = new RegExp(
	`^\\s*(?:${[
		"<(?:task-notification|system-reminder|command-|local-command|bash-|artifact-content)",
		"Another Claude session sent a message",
		"This session is being continued from a previous conversation",
		"Base directory for this skill:",
		String.raw`\[Cross-session `,
		String.raw`\[Request interrupted`,
	].join("|")})`,
);

function hasText(message: SessionMessage, role: SessionMessage["role"]) {
	return message.role === role && message.text.trim() !== "";
}

function listRecentTurns(messages: readonly SessionMessage[]) {
	const asks = messages.filter(
		(message) => hasText(message, "user") && !INJECTED.test(message.text),
	);

	return asks.slice(-RECENT_TURNS).map((ask) => {
		const next = asks[asks.indexOf(ask) + 1];
		const end = next ? messages.indexOf(next) : messages.length;
		const reply = messages
			.slice(messages.indexOf(ask), end)
			.findLast((message) => hasText(message, "assistant"));

		return { ask, reply };
	});
}

async function quote($: EngineInterface, text: string) {
	const masked = await $.session.redact(text.slice(0, REDACT_CHARS));

	return keepStart(masked.trim(), TURN_CHARS).replaceAll(/^/gm, "> ");
}

async function formatRecentTurns($: EngineInterface) {
	const messages = await listMessages($);

	const turns = await Promise.all(
		listRecentTurns(messages).map(async ({ ask, reply }) => {
			const user = `User:\n${await quote($, ask.text)}`;

			return reply ? `${user}\n\nReply:\n${await quote($, reply.text)}` : user;
		}),
	);

	return turns.join("\n\n");
}

// Word for word, since a summary loses what the user said last
export async function readRecentTurns($: EngineInterface) {
	try {
		return await formatRecentTurns($);
	} catch (err) {
		// NOTE: text that cannot be masked is left out, and the rest of the handover still holds
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(`Latest messages left out of the handover: ${reason}`);

		return "";
	}
}
