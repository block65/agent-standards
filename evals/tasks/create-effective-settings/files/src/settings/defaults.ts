import type { Settings } from "./types.ts";

export const defaultSettings: Settings = {
	theme: "light",
	locale: "en-AU",
	notifications: {
		email: { orders: true, marketing: false },
		sms: { orders: false },
	},
	privacy: { showProfile: true, searchable: true },
};
