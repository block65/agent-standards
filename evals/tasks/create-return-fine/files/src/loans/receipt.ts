import type { Loan } from "./types.ts";

function formatCents(cents: number) {
	return `$${(cents / 100).toFixed(2)}`;
}

export function buildReturnReceipt(loan: Loan, returnTime: Date) {
	return [
		`Loan ${loan.id}`,
		`Returned ${returnTime.toISOString().slice(0, 10)}`,
		`Replacement cost ${formatCents(loan.replacementCents)}`,
	].join("\n");
}
