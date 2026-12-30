import type { EngineInterface, SessionMessage } from "claude-code";
import { listTypedPromptIds, MID_TURN_MESSAGE } from "./handover-messages.ts";
import { findSection, LATEST_MESSAGES } from "./handover-sections.ts";
import { keepStart } from "./handover-transcript.ts";
import { isInjected } from "./injected.ts";

const RECENT_TURNS = 5;
const TURN_CHARS = 4000;

// A longer text makes $.session.redact reject
const REDACT_CHARS = 100_000;

function hasRoleAndText(message: SessionMessage, role: SessionMessage["role"]) {
	return message.role === role && message.text.trim() !== "";
}

// Once prompts are on record, an unrecorded row may be a relayed message, and is left unquoted
function isRecordedAsTyped(
	{ uuid }: SessionMessage,
	typedIds: ReadonlySet<string> | undefined,
) {
	return typedIds === undefined || (uuid !== undefined && typedIds.has(uuid));
}

// A message kept during a turn is known to be typed, even if it opens like an injected one
function isTypedByUser(
	message: SessionMessage,
	typedIds: ReadonlySet<string> | undefined,
) {
	if (!hasRoleAndText(message, "user")) {
		return false;
	}

	// A slash command's rows may name the user as sender, so a recorded prompt is tested as well
	return (
		message.name === MID_TURN_MESSAGE ||
		(isRecordedAsTyped(message, typedIds) && !isInjected(message.text))
	);
}

function listRecentTurns(
	messages: readonly SessionMessage[],
	typedIds: ReadonlySet<string> | undefined,
) {
	const asks = messages.filter((message) => isTypedByUser(message, typedIds));

	return asks.slice(-RECENT_TURNS).map((ask) => {
		const next = asks[asks.indexOf(ask) + 1];
		const end = next ? messages.indexOf(next) : messages.length;
		const reply = messages
			.slice(messages.indexOf(ask), end)
			.findLast((message) => hasRoleAndText(message, "assistant"));

		return { ask, reply };
	});
}

async function maskAndQuote($: EngineInterface, speaker: string, text: string) {
	try {
		const masked = await $.session.redact(text.slice(0, REDACT_CHARS));
		const kept = keepStart(masked.trim(), TURN_CHARS);

		return `${speaker}:\n${kept.replaceAll(/^/gm, "> ")}`;
	} catch (err) {
		// NOTE: text that cannot be masked is left out, and the rest of the handover still holds
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(`A message was left out of the handover: ${reason}`);

		return undefined;
	}
}

// Every quoted line starts with ">", so a bare "User:" can only open a turn
function listEarlierTurns(previous: string) {
	const section = findSection(previous, LATEST_MESSAGES);

	return section
		? section.split(/^(?=User:$)/m).map((turn) => turn.trim())
		: [];
}

// Word for word, since a summary loses what the user said last. A short session leaves room for
// the latest turns of the handover it started from
export async function formatRecentTurns(
	$: EngineInterface,
	messages: readonly SessionMessage[],
	previous: string | undefined,
) {
	const typedIds = await listTypedPromptIds($);
	const quoted = await Promise.all(
		listRecentTurns(messages, typedIds).map(async ({ ask, reply }) => {
			const user = await maskAndQuote($, "User", ask.text);
			const answer = reply && (await maskAndQuote($, "Reply", reply.text));

			return user && answer ? `${user}\n\n${answer}` : user;
		}),
	);
	const turns = quoted.filter((turn) => turn !== undefined);
	const earlier = previous ? listEarlierTurns(previous) : [];

	return [...earlier, ...turns].slice(-RECENT_TURNS).join("\n\n");
}
