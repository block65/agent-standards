export type Coupon = {
	id: string;
	code: string;
	percentOff: number;
	expiresAt: Date;
};

export type CouponStore = {
	create: (coupon: Omit<Coupon, "id">) => Promise<Coupon>;
	// undefined when no coupon has this id
	update: (
		id: string,
		changes: Partial<Pick<Coupon, "percentOff" | "expiresAt">>,
	) => Promise<Coupon | undefined>;
};
