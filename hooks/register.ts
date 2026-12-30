import type { On } from "claude-code";
import { registerCompactLast } from "./commands/compact-last.ts";
import { registerHandover } from "./commands/handover.ts";

export function register(on: On) {
	registerCompactLast(on);
	registerHandover(on);
}
