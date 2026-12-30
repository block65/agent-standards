import { findSection, ORIGINAL_TASK } from "./handover-sections.ts";

const LINE_CHARS = 200;

function toLine(text: string) {
	const line = text
		.replaceAll(/^\s*(?:[-*>]|\d+\.)\s+/gm, "")
		.replaceAll(/\s+/g, " ")
		.trim();

	return line.length > LINE_CHARS
		? `${line.slice(0, LINE_CHARS).trimEnd()}…`
		: line;
}

function summarizeSection(handover: string, heading: string) {
	const section = findSection(handover, heading);

	return section ? toLine(section) : "";
}

function findTitle(handover: string) {
	const title = /^# (?:Handover: )?(.+)$/m.exec(handover)?.[1];

	return title ? `: ${toLine(title)}` : "";
}

// Shown to the user in the cleared conversation, which otherwise looks empty
export function formatRecap(handover: string, path: string) {
	const nextStep = summarizeSection(handover, "Next step");
	const task = summarizeSection(handover, ORIGINAL_TASK);
	const open = summarizeSection(handover, "Open with the user");

	return [
		`This session starts from a handover${findTitle(handover)}`,
		task && `Original task: ${task}`,
		nextStep && `Next step: ${nextStep}`,
		open && `Open with you: ${open}`,
		`Full text: ${path}`,
	].filter((line) => line !== "");
}
