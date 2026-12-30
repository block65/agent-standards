export const ORIGINAL_TASK = "Original task";

function splitSections(handover: string) {
	return handover.split(/^(?=## )/m);
}

function isSection(part: string, heading: string) {
	return part.startsWith(`## ${heading}\n`);
}

export function findSection(handover: string, heading: string) {
	const section = splitSections(handover).find((part) =>
		isSection(part, heading),
	);

	return section?.slice(`## ${heading}`.length).trim();
}

// Puts the task ahead of every other section, in place of any the handover has
export function setOriginalTask(handover: string, task: string) {
	const others = splitSections(handover)
		.filter((part) => !isSection(part, ORIGINAL_TASK))
		.join("");
	const section = `## ${ORIGINAL_TASK}\n${task}\n\n`;
	const start = others.search(/^## /m);

	return start === -1
		? `${others.trimEnd()}\n${section}`
		: `${others.slice(0, start)}${section}${others.slice(start)}`;
}
