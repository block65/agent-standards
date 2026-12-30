export const ORIGINAL_TASK = "Original task";
export const LATEST_MESSAGES = "Latest messages";
export const EARLIER_SESSION = "Earlier session";

// Only these start a section, since the user's own words can hold a markdown heading
const HEADINGS = [
	ORIGINAL_TASK,
	"What the user asked for",
	"Standing rules",
	"State of the work",
	"Findings and decisions",
	"Open with the user",
	"Not done",
	"Other agents and sessions",
	"What would trip a new session",
	"Next step",
	LATEST_MESSAGES,
	EARLIER_SESSION,
];

const SECTION_START = new RegExp(`^(?=## (?:${HEADINGS.join("|")}))`, "im");

function isSection(part: string, heading: string) {
	return part.toLowerCase().startsWith(`## ${heading.toLowerCase()}`);
}

function getBody(section: string) {
	return section.replace(/^.*\n?/, "").trim();
}

function findPart(handover: string, heading: string) {
	return handover
		.split(SECTION_START)
		.find((part) => isSection(part, heading) && getBody(part) !== "");
}

export function findSection(handover: string, heading: string) {
	const section = findPart(handover, heading);

	return section && getBody(section);
}

export function dropSections(handover: string, headings: readonly string[]) {
	return handover
		.split(SECTION_START)
		.filter((part) => !headings.some((heading) => isSection(part, heading)))
		.join("");
}

function insertBeforeSections(handover: string, section: string) {
	const start = handover.search(/^## /m);

	return start === -1
		? `${handover.trimEnd()}\n${section}`
		: `${handover.slice(0, start)}${section}${handover.slice(start)}`;
}

// Puts the task ahead of every other section. An earlier handover's wins. Each line is quoted,
// since a heading in it would otherwise end the section
export function carryOriginalTask(handover: string, previous = "") {
	const task =
		findPart(previous, ORIGINAL_TASK) ?? findPart(handover, ORIGINAL_TASK);

	if (task === undefined) {
		return handover;
	}

	const [heading] = task.split("\n", 1);
	const quoted = getBody(task).replaceAll(/^(?!>)/gm, "> ");

	return insertBeforeSections(
		dropSections(handover, [ORIGINAL_TASK]),
		`${heading}\n${quoted}\n\n`,
	);
}
