export type Member = { id: string; active: boolean; overdueLoanCount: number };

export type Copy = { id: string; bookId: string; reserved: boolean };

export type Loan = {
	id: string;
	memberId: string;
	copyId: string;
	dueTime: Date;
	returnTime?: Date;
	replacementCents: number;
};
