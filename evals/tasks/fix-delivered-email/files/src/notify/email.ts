export async function sendDeliveredEmail(orderId: string) {
	await fetch(new URL("v1/email/delivered", "https://mail.example.com/"), {
		method: "POST",
		headers: { "content-type": "application/json" },
		body: JSON.stringify({ orderId }),
	});
}
