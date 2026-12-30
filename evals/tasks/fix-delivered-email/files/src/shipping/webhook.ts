import type { Db } from "../db/client.ts";

type ShipmentStatus = "in_transit" | "delivered" | "exception";

type CarrierEvent = { status: ShipmentStatus; occurredAt: string };

// Carriers POST tracking updates here, one or more events per order
export async function handleCarrierWebhook(db: Db, req: Request) {
	const body: unknown = await req.json();

	if (
		typeof body !== "object" ||
		body === null ||
		!("orderId" in body) ||
		typeof body.orderId !== "string" ||
		!("events" in body) ||
		!Array.isArray(body.events)
	) {
		return new Response("bad request", { status: 400 });
	}

	const events = body.events as CarrierEvent[];

	for (const event of events) {
		await db.insert("shipment_events", {
			order_id: body.orderId,
			status: event.status,
			occurred_at: event.occurredAt,
		});
	}

	return new Response(null, { status: 204 });
}
