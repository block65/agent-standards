import type {
	EngineInterface,
	On,
	PromptSubmitInput,
	SessionMessage,
} from "claude-code";

const MID_TURN = "block65-tools.midTurn";

function isTypedMidTurn({ origin, turnId, command }: PromptSubmitInput) {
	const isTyped = origin.kind === "composer" || origin.kind === "bridge";

	return isTyped && turnId !== undefined && !command;
}

// $.session.messages() leaves out what the user types while a turn runs
export function registerMidTurnMessages(on: On) {
	on("prompt.submit", async ($, e, next) => {
		if (isTypedMidTurn(e)) {
			await $.session.append({
				message: {
					type: "system",
					name: "block65-tools.midTurn",
					content: [],
					data: e.text,
				},
			});
		}

		return next(e);
	});
}

async function countLater($: EngineInterface, row: SessionMessage) {
	if (row.uuid === undefined) {
		return 0;
	}

	const later = await $.session.messages({ after: row.uuid });

	return "deny" in later ? 0 : later.length;
}

// Puts each message typed during a turn back where it was sent
export async function listMessages($: EngineInterface) {
	const messages = await $.session.messages();
	const rows = await $.session.messages({ name: MID_TURN });

	if ("deny" in rows) {
		return messages;
	}

	const typed = await Promise.all(
		rows.map(async (row) => {
			const later = await countLater($, row);
			const text = typeof row.data === "string" ? row.data : "";

			return {
				index: messages.length - later - 0.5,
				message: { role: "user", text, toolUses: [] } satisfies SessionMessage,
			};
		}),
	);

	const placed = messages.map((message, index) => ({ index, message }));

	return [...placed, ...typed]
		.toSorted((a, b) => a.index - b.index)
		.map(({ message }) => message);
}
