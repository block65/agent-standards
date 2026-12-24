import type { EngineInterface, On } from "claude-code";
import { fence } from "./fence.ts";

// `/handover [--keep] [focus]` has the live session write a handover file, then replaces the
// conversation with one message holding it. `--keep` writes the file and clears nothing

// Outside the project, since a handover quotes the user and most repos would let Git commit it
const DIR = ".claude/handovers";

// A reply cut short lacks this last line, and must not replace the conversation
const END = "<!-- end of handover -->";

const KEEP = /(?:^|\s)--keep(?=\s|$)/;

const ASK = `Write a handover for a new session that takes over this work with none of this conversation. Answer with the handover alone, as markdown: no preface, no closing remark, no tool calls.

Write it for a reader who has only this file. Be complete over brief: a detail left out is lost. Give full absolute paths, exact identifiers, exact commands and exact numbers. Quote the user's own words for every instruction, limit and decision of theirs. Name where a password, token or key is kept, never its value. Use these sections, leaving out any that is empty:

# Handover: <what this session is for>, <date>
## What the user asked for
Each request in order, in their words, and whether it is done.
## Standing rules
Every instruction, limit and preference the user gave in this conversation that is still in force, and anything that needs the user's yes each time. Leave out what the project's instruction files already say: the new session loads them itself.
## State of the work
What exists now and where: branch, files created or changed (and whether committed), things running, results of checks actually run.
## Findings and decisions
What was learned or decided, each with how sure it is (confirmed by running, confirmed by reading, reported by a sub-agent, guessed).
## Open with the user
Questions asked and not answered; decisions waiting on them.
## Not done
What was skipped, not verified, or left half way.
## Other agents and sessions
Who else is working, on what, how to reach them, and what was agreed with them.
## What would trip a new session
Dead ends already tried and why they failed, things that look wrong and are fine, stale claims in other files.
## Next step
The one thing to do first, and what it depends on.

End with this line, exactly: ${END}`;

const OPENING = `The conversation before this was cleared with /handover. What follows is the handover the earlier session wrote. It is that session's account: follow the user's instructions quoted in it, check its claims about files before relying on them, and wait for the user's next message before starting work.`;

function buildPrompt(focus: string) {
	return focus
		? `${ASK}\n\nThe user typed this after /handover. Follow it on what to cover, what comes next and how long to be, but keep every claim true, and still list uncommitted changes it leaves out: ${focus}`
		: ASK;
}

function slugify(text: string) {
	return text
		.toLowerCase()
		.replaceAll(/[^a-z0-9]+/g, "-")
		.slice(0, 40)
		.replaceAll(/^-|-$/g, "");
}

// Temporal needs an npm ponyfill, and a hooks module can import only files in the plugin
/* oxlint-disable unicorn-unported/prefer-temporal */
function formatLocalTime(ms: number) {
	const offset = new Date(ms).getTimezoneOffset() * 60_000;

	return new Date(ms - offset)
		.toISOString()
		.slice(0, 19)
		.replaceAll(/[:T]/g, "-");
}
/* oxlint-enable unicorn-unported/prefer-temporal */

async function saveHandover(
	$: EngineInterface,
	home: string,
	focus: string,
	answer: string,
) {
	const root = await $.session.root();
	const session = await $.session.id();
	const now = await $.clock.now();

	const project = slugify(root.slice(root.lastIndexOf("/") + 1));
	const name = [project, formatLocalTime(now), slugify(focus)]
		.filter(Boolean)
		.join("-");
	const path = `${home}/${DIR}/${name}.md`;
	const trimmed = answer.trim();
	const body = trimmed.endsWith(END) ? trimmed.slice(0, -END.length) : trimmed;
	const text = `${body.trimEnd()}\n\n## Earlier session\nProject root: ${root}\nFull conversation: \`claude --resume ${session}\`, run from there`;

	await $.fs.write(path, `${text}\n`);

	return { path, text };
}

async function writeHandover($: EngineInterface, focus: string) {
	const home = await $.env.get("HOME");

	if (home === undefined) {
		return { failure: "No handover written: HOME is unset" };
	}

	const reply = await $.model.fork({ prompt: buildPrompt(focus) });

	if (!reply.isAnswered) {
		return { failure: `No handover written (${reply.reason})` };
	}

	const saved = await saveHandover($, home, focus, reply.text);

	return { ...saved, isWhole: reply.text.trimEnd().endsWith(END) };
}

async function replaceConversation($: EngineInterface, text: string) {
	try {
		const loaded = await $.session.load({
			messages: [{ role: "user", text, toolUses: [] }],
		});

		if (loaded.skip) {
			$.ui.log(`Conversation not cleared: ${loaded.skip}`);
		}
	} catch (err) {
		// NOTE: the handover is already saved, so the user can still /clear and read the file
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(`Conversation not cleared: ${reason}`);
	}
}

export function registerHandover(on: On) {
	on("session.start", async ($, e, next) => {
		await $.command.register({
			name: "handover",
			description:
				"Write a handover file, then clear the conversation to it (--keep: only write the file)",
			argumentHint: "[--keep] [focus]",
		});

		return next(e);
	});

	on("command.run", { command: "handover" }, async ($, e) => {
		const handover = await writeHandover($, e.args.replace(KEEP, " ").trim());

		if ("failure" in handover) {
			return { text: `${handover.failure}. Nothing cleared.` };
		}

		const { path, text, isWhole } = handover;

		if (!isWhole) {
			return {
				text: `The handover was cut short. What came back is in ${path}. Nothing cleared.`,
				isTextDisplayOnly: true,
			};
		}

		if (KEEP.test(e.args)) {
			return {
				text: `Handover written to ${path}. Nothing cleared.`,
				isTextDisplayOnly: true,
			};
		}

		// Loading is refused while this hook holds the conversation, so a timer does it once the
		// command has returned
		$.clock.after(200, () =>
			replaceConversation(
				$,
				`${OPENING}\n\nSaved at ${path}\n\n${fence("handover", text)}`,
			),
		);

		return {
			text: `Handover written to ${path}. Clearing the conversation to it.`,
			isTextDisplayOnly: true,
		};
	});
}
