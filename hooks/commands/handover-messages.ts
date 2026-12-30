import type {
	EngineInterface,
	On,
	SessionAppendInput,
	SessionAppendMessage,
	SessionMessage,
} from "claude-code";

export const MID_TURN_MESSAGE = "block65-tools.midTurn";
const TYPED_PROMPT = "block65-tools.typedPrompt";

// A read that names a count gives each row its UUID, and this is the highest count it takes
const MAX_ROWS = 4096;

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

async function logUnlessKept(
	$: EngineInterface,
	appending: ReturnType<EngineInterface["session"]["append"]>,
) {
	try {
		const kept = await appending;

		if (kept.deny !== undefined) {
			$.ui.log(
				`A message will be missing from the next handover: ${kept.deny}`,
			);
		}
	} catch (err) {
		// NOTE: only a later handover needs the row, and the message itself reached the session
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(`A message will be missing from the next handover: ${reason}`);
	}
}

// Each append spells out its row's name, since the engine refuses a name passed in as a value
async function saveMidTurnMessage(
	$: EngineInterface,
	message: SessionAppendMessage,
) {
	await logUnlessKept(
		$,
		$.session.append({
			message: {
				type: "system",
				name: "block65-tools.midTurn",
				content: [],
				data: parseDelivery(message),
			},
		}),
	);
}

async function saveTypedPromptId($: EngineInterface, uuid: string) {
	await logUnlessKept(
		$,
		$.session.append({
			message: {
				type: "system",
				name: "block65-tools.typedPrompt",
				content: [],
				data: uuid,
			},
		}),
	);
}

// Reads the sender that the engine stamped, since any sender can write text that looks typed
function isSentByUser({ origin, agentId }: SessionAppendInput) {
	const isTyped = origin.kind === "composer" || origin.kind === "bridge";

	return isTyped && agentId === undefined;
}

function isTypedPrompt(e: SessionAppendInput) {
	return (
		isSentByUser(e) && e.message.type === "user" && e.message.isMeta !== true
	);
}

// $.session.messages() leaves out what the user types while a turn runs. Kept on delivery, since
// a queued message can be withdrawn, or start another turn
export function registerMidTurnMessages(on: On) {
	on("session.append", { door: "delivery" }, async ($, e, next) => {
		const kept = await next(e);

		const isQueued = e.message.name === "queued_command";

		if (isSentByUser(e) && isQueued && kept.message) {
			await saveMidTurnMessage($, kept.message);
		}

		return kept;
	});
}

// A prompt that starts a turn is in $.session.messages(), yet without its sender. Its row is
// named here by UUID, so that a handover can tell it from a relayed or scheduled prompt
export function registerTypedPrompts(on: On) {
	on("session.append", { door: "prompt" }, async ($, e, next) => {
		const kept = await next(e);

		if (isTypedPrompt(e) && kept.uuid !== undefined) {
			await saveTypedPromptId($, kept.uuid);
		}

		return kept;
	});
}

async function readTypedPromptIds($: EngineInterface) {
	const rows = await $.session.messages({ name: TYPED_PROMPT });

	if ("deny" in rows) {
		throw new Error(rows.deny);
	}

	const ids = rows
		.map(({ data }) => data)
		.filter((data) => typeof data === "string");

	return ids.length > 0 ? new Set(ids) : undefined;
}

// Undefined for a session with none on record, such as an older one. Empty after a failed read,
// which leaves every prompt unquoted
export async function listTypedPromptIds($: EngineInterface) {
	try {
		return await readTypedPromptIds($);
	} catch (err) {
		// NOTE: a handover without the latest messages is worth more than none
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(
			`The latest messages are left out of the handover, since who sent them could not be read: ${reason}`,
		);

		return new Set<string>();
	}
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

async function readMessages($: EngineInterface) {
	const rows = await $.session.messages({ last: MAX_ROWS });

	if ("deny" in rows) {
		throw new Error(rows.deny);
	}

	return rows;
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
		messages = await readMessages($);

		return await insertMidTurnMessages($, messages);
	} catch (err) {
		// NOTE: a handover from what could be read is worth more than none
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(`Some messages could not be read for the handover: ${reason}`);

		return messages;
	}
}
