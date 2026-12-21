export type Redemption = {
	code: string;
	orderId: string;
	amountCents: number;
};

export type GiftCardStore = {
	// undefined when no card has this code
	balanceCents: (code: string) => Promise<number | undefined>;
	redeem: (redemption: Redemption) => Promise<void>;
};
