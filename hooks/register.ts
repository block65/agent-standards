import type { On } from "claude-code";
import { registerCompactLast } from "./compact-last.ts";
import { registerHandover } from "./handover.ts";

export function register(on: On) {
	registerCompactLast(on);
	registerHandover(on);
}
