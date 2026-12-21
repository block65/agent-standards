type RateQuote = { service: string; amountCents: number; days: number };

export async function quoteRates(postcode: string) {
	const res = await fetch(
		new URL(
			`v2/rates?postcode=${encodeURIComponent(postcode)}`,
			"https://carrier.example.com/",
		),
	);

	if (!res.ok) {
		throw new Error(`Rate quote failed with ${res.status}`);
	}

	const quotes = (await res.json()) as RateQuote[];

	return quotes.filter((quote) => quote.amountCents > 0);
}
