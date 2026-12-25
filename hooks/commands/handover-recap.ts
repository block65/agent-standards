const LINE_CHARS = 200;

function toLine(text: string) {
	const line = text
		.replaceAll(/^\s*(?:[-*]|\d+\.)\s+/gm, "")
		.replaceAll(/\s+/g, " ")
		.trim();

	return line.length > LINE_CHARS
		? `${line.slice(0, LINE_CHARS).trimEnd()}…`
		: line;
}

function findSection(handover: string, heading: string) {
	const section = handover
		.split(/^## /m)
		.find((part) => part.startsWith(`${heading}\n`));

	return section ? toLine(section.slice(heading.length)) : "";
}

function findTitle(handover: string) {
	const title = /^# (?:Handover: )?(.+)$/m.exec(handover)?.[1];

	return title ? `: ${toLine(title)}` : "";
}

// Shown to the user in the cleared conversation, which otherwise looks empty
export function formatRecap(handover: string, path: string) {
	const nextStep = findSection(handover, "Next step");
	const open = findSection(handover, "Open with the user");

	return [
		`This session starts from a handover${findTitle(handover)}`,
		nextStep && `Next step: ${nextStep}`,
		open && `Open with you: ${open}`,
		`Full text: ${path}`,
	].filter((line) => line !== "");
}
