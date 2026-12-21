import type { Copy, Member } from "./types.ts";

export class LoanRuleError extends Error {}

export function assertMemberActive(member: Member) {
	if (!member.active) {
		throw new LoanRuleError(`Member ${member.id} is not active`);
	}
}

export function assertCopyAvailable(copy: Copy) {
	if (copy.reserved) {
		throw new LoanRuleError(`Copy ${copy.id} is reserved`);
	}
}
