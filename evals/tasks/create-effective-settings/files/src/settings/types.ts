export type Settings = {
	theme: "light" | "dark";
	locale: string;
	notifications: {
		email: { orders: boolean; marketing: boolean };
		sms: { orders: boolean };
	};
	privacy: { showProfile: boolean; searchable: boolean };
};

export type SavedSettings = {
	theme?: "light" | "dark";
	locale?: string;
	notifications?: {
		email?: { orders?: boolean; marketing?: boolean };
		sms?: { orders?: boolean };
	};
	privacy?: { showProfile?: boolean; searchable?: boolean };
};
