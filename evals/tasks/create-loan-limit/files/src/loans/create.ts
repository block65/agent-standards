import { assertMemberActive } from "./rules.ts";
import type { Copy, Loan, Member } from "./types.ts";

const LOAN_DAYS = 14;

export function createLoan(member: Member, copy: Copy, now: Date): Loan {
	assertMemberActive(member);

	return {
		id: crypto.randomUUID(),
		memberId: member.id,
		copyId: copy.id,
		dueTime: new Date(now.getTime() + LOAN_DAYS * 86_400_000),
		replacementCents: 2500,
	};
}
