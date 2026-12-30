import type {
	EngineInterface,
	On,
	SessionAppendInput,
	SessionAppendMessage,
	SessionMessage,
} from "claude-code";

export const MID_TURN_MESSAGE = "block65-tools.midTurn";

// Claude Code's note around the message. Should its wording change, the note is kept too
const NOTE =
	/^<system-reminder>\n[^\n]*:\n([^]*)\n\nThis is how Claude Code [^]*$/;

function parseDelivery({ content }: SessionAppendMessage) {
	return content
		.map(({ text }) => (typeof text === "string" ? text : ""))
		.join("\n")
		.trim()
		.replace(NOTE, "$1");
}

async function saveMidTurnMessage(
	$: EngineInterface,
	message: SessionAppendMessage,
) {
	try {
		const kept = await $.session.append({
			message: {
				type: "system",
				name: "block65-tools.midTurn",
				content: [],
				data: parseDelivery(message),
			},
		});

		if (kept.deny !== undefined) {
			$.ui.log(
				`A message will be missing from the next handover: ${kept.deny}`,
			);
		}
	} catch (err) {
		// NOTE: only a later handover needs the copy, and the message itself was delivered
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(`A message will be missing from the next handover: ${reason}`);
	}
}

function isTypedMidTurnMessage({
	message,
	origin,
	agentId,
}: SessionAppendInput) {
	const isTyped = origin.kind === "composer" || origin.kind === "bridge";

	return isTyped && message.name === "queued_command" && agentId === undefined;
}

// $.session.messages() leaves out what the user types while a turn runs. Kept on delivery, since
// a queued message can be withdrawn, or start another turn
export function registerMidTurnMessages(on: On) {
	on("session.append", { door: "delivery" }, async ($, e, next) => {
		const kept = await next(e);

		if (isTypedMidTurnMessage(e) && kept.message) {
			await saveMidTurnMessage($, kept.message);
		}

		return kept;
	});
}

// Undefined once a compaction or a rewind has left the row behind
async function findInsertIndex(
	$: EngineInterface,
	uuid: string | undefined,
	total: number,
) {
	const later = uuid && (await $.session.messages({ after: uuid }));

	return Array.isArray(later) ? total - later.length : undefined;
}

async function insertMidTurnMessages(
	$: EngineInterface,
	messages: readonly SessionMessage[],
) {
	const rows = await $.session.messages({ name: MID_TURN_MESSAGE });

	if ("deny" in rows) {
		return messages;
	}

	const typed = await Promise.all(
		rows.map(async ({ uuid, data }) => ({
			index: await findInsertIndex($, uuid, messages.length),
			text: typeof data === "string" ? data : "",
		})),
	);
	const listMidTurnMessages = (index: number) =>
		typed
			.filter((message) => message.index === index)
			.map(({ text }): SessionMessage => ({
				role: "user",
				text,
				toolUses: [],
				name: MID_TURN_MESSAGE,
			}));

	return [
		...messages.flatMap((message, index) => [
			...listMidTurnMessages(index),
			message,
		]),
		...listMidTurnMessages(messages.length),
	];
}

// Includes each message typed during a turn, back where it was sent
export async function listMessages(
	$: EngineInterface,
): Promise<readonly SessionMessage[]> {
	let messages: readonly SessionMessage[] = [];

	try {
		messages = await $.session.messages();

		return await insertMidTurnMessages($, messages);
	} catch (err) {
		// NOTE: a handover from what could be read is worth more than none
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(`Some messages could not be read for the handover: ${reason}`);

		return messages;
	}
}
