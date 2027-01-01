import type { EngineInterface, On, PromptSubmitInput } from "claude-code";

// A message queued behind /handover starts a turn as soon as the command returns. That turn
// re-reads the whole old conversation, and the engine refuses to clear while it runs

type Delivery = Pick<PromptSubmitInput, "text" | "origin" | "attachments">;

export type PromptHold = ReturnType<typeof createPromptHold>;

export function createPromptHold() {
	let isHolding = false;
	let deliveries: Delivery[] = [];

	return {
		isHolding: () => isHolding,
		add: (delivery: Delivery) => {
			deliveries.push(delivery);
		},
		start: () => {
			isHolding = true;
		},
		stop: () => {
			const held = deliveries;
			isHolding = false;
			deliveries = [];

			return held;
		},
	};
}

export function registerPromptHold(on: On, hold: PromptHold) {
	on("prompt.submit", (_, e, next) => {
		if (!hold.isHolding()) {
			return next(e);
		}

		// Claude Code puts a refused prompt back in the prompt box when it was typed there
		if (e.origin.kind === "composer") {
			return {
				drop: "/handover is clearing the conversation. Your message is back in the prompt box: send it once that is done",
			};
		}

		hold.add(e);

		return { drop: "Held until /handover has cleared the conversation" };
	});
}

function logLostMessage($: EngineInterface, text: string, reason: string) {
	$.ui.log(`A message held during /handover was lost: ${reason}: ${text}`);
}

// A plugin can submit only text
function logLostAttachments(
	$: EngineInterface,
	{ text, attachments = [] }: Delivery,
) {
	if (attachments.length > 0) {
		$.ui.log(
			`Attachments lost from a message held during /handover (${attachments.length}): ${text}`,
		);
	}
}

// Only a Remote Control message is the user's own words
function submitText($: EngineInterface, { text, origin }: Delivery) {
	return origin.kind === "bridge"
		? $.prompt.submit({ text, asUser: true })
		: $.prompt.submit({ text });
}

async function submitDelivery($: EngineInterface, delivery: Delivery) {
	const { text } = delivery;

	try {
		const { drop } = await submitText($, delivery);

		if (drop !== undefined) {
			logLostMessage($, text, drop);
		}
	} catch (err) {
		// NOTE: caught here so that the other held messages still go out
		const reason = err instanceof Error ? err.message : "unknown error";
		logLostMessage($, text, reason);
	}
}

export async function submitDeliveries(
	$: EngineInterface,
	deliveries: readonly Delivery[],
) {
	deliveries.forEach((delivery) => {
		logLostAttachments($, delivery);
	});
	await Promise.all(deliveries.map((delivery) => submitDelivery($, delivery)));
}
