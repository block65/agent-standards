import type { EngineInterface } from "claude-code";

// gitleaks exits with 1 for a hit by default, and also when the scan itself fails
const HIT_EXIT_CODE = 3;

// gitleaks closes each hit with this line, which leaves out the value
const FINGERPRINT = /^Fingerprint: .*:([^:\n]+):(\d+)$/gm;

const SCAN_AGAIN = "Scan again";
const CLEAR_ANYWAY = "Clear anyway";
const KEEP_CONVERSATION = "Keep conversation";

export type SecretScan = {
	secrets: readonly string[];
	failure?: string;
	shouldAsk?: boolean;
};

function listHits(stdout: string, path: string) {
	const hits = [...stdout.matchAll(FINGERPRINT)].map(
		([, rule, line]) => `${path}:${line} (${rule})`,
	);

	return hits.length > 0 ? hits : [`${path} (line and rule not reported)`];
}

async function runGitleaks($: EngineInterface, path: string) {
	const { exitCode, stdout } = await $.process.run(
		[
			"gitleaks",
			"dir",
			path,
			"--redact=100",
			"--no-banner",
			"--no-color",
			"--verbose",
			`--exit-code=${HIT_EXIT_CODE}`,
		],
		// gitleaks obeys a .gitleaksignore in its working folder, and the project could hold one
		{ cwd: path.slice(0, path.lastIndexOf("/")) },
	);

	if (exitCode === HIT_EXIT_CODE) {
		return { secrets: listHits(stdout, path) };
	}

	// A scan that ran and broke proves nothing, so the user decides, as for a hit
	return exitCode === 0
		? { secrets: [] }
		: {
				secrets: [],
				failure: `gitleaks exited with ${exitCode}`,
				shouldAsk: true,
			};
}

export async function scanForSecrets($: EngineInterface, path: string) {
	try {
		return await runGitleaks($, path);
	} catch (err) {
		// NOTE: the plugin is shared, and gitleaks is not installed everywhere
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(`gitleaks did not run: ${reason}`, { to: "debug" });

		return {
			secrets: [],
			failure: "gitleaks is missing or did not finish",
		} satisfies SecretScan;
	}
}

// Clearing wipes what the command said, so this follows it
export function logScanFailure($: EngineInterface, scan: SecretScan) {
	if (scan.failure !== undefined) {
		$.ui.log(formatScan(scan));
	}
}

function requiresAnswer({ secrets, shouldAsk }: SecretScan) {
	return secrets.length > 0 || shouldAsk === true;
}

export function formatClearStatus(scan: SecretScan) {
	return requiresAnswer(scan)
		? "Nothing cleared yet."
		: "Clearing the conversation to it.";
}

export function formatDrop(scan: SecretScan) {
	return requiresAnswer(scan)
		? "/handover is waiting for your answer. Press ctrl+s to stash this message, then answer"
		: "/handover is clearing the conversation. Your message is back in the prompt box: send it once that is done";
}

export function formatScan({ secrets, failure }: SecretScan) {
	return [
		secrets.length > 0 && `Possible secrets: ${secrets.join(", ")}.`,
		failure !== undefined && `Not checked for secrets: ${failure}.`,
	]
		.filter((line) => line !== false)
		.join(" ");
}

async function askToClear($: EngineInterface, scan: SecretScan) {
	try {
		return await $.ui.ask(
			`${formatScan(scan)} If the handover holds a real secret, edit it first. Clear the conversation to this handover?`,
			[SCAN_AGAIN, CLEAR_ANYWAY, KEEP_CONVERSATION],
		);
	} catch (err) {
		// NOTE: a dismissed question rejects, and is no consent to clear
		const reason = err instanceof Error ? err.message : "unknown error";
		$.ui.log(`No answer on the possible secrets: ${reason}`, { to: "debug" });

		return KEEP_CONVERSATION;
	}
}

// A failed scan proves nothing, and leaves the known secrets standing
async function rescan($: EngineInterface, path: string, scan: SecretScan) {
	const next = await scanForSecrets($, path);

	return next.failure ? { ...scan, failure: next.failure } : next;
}

// Lets the user fix the file or accept a false positive. Returns the latest
// scan when the conversation may be cleared, and undefined when it is kept
export async function confirmClear(
	$: EngineInterface,
	path: string,
	scan: SecretScan,
): Promise<SecretScan | undefined> {
	if (!requiresAnswer(scan)) {
		return scan;
	}

	const answer = await askToClear($, scan);

	if (answer === SCAN_AGAIN) {
		const next = await rescan($, path, scan);

		return confirmClear($, path, next);
	}

	return answer === CLEAR_ANYWAY ? scan : undefined;
}
