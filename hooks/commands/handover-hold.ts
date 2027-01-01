import type { EngineInterface, On, PromptSubmitInput } from "claude-code";

// A message queued behind /handover starts a turn as soon as the command returns. That turn
// re-reads the whole old conversation, and the engine refuses to clear while it runs

type Delivery = Pick<PromptSubmitInput, "text" | "origin">;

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

		hold.add({ text: e.text, origin: e.origin });

		return { drop: "Held until /handover has cleared the conversation" };
	});
}

async function submitDelivery($: EngineInterface, { text, origin }: Delivery) {
	try {
		await (origin.kind === "bridge"
			? $.prompt.submit({ text, asUser: true })
			: $.prompt.submit({ text }));
	} catch (err) {
		// NOTE: caught here so that the other held messages still go out
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(`A message held during /handover was lost: ${reason}: ${text}`);
	}
}

export async function submitDeliveries(
	$: EngineInterface,
	deliveries: readonly Delivery[],
) {
	await Promise.all(deliveries.map((delivery) => submitDelivery($, delivery)));
}
