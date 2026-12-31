import { defineConfig } from "@block65/shared-config/oxlint";

export default defineConfig({
	// Fixtures hold banned patterns on purpose
	ignorePatterns: [
		"evals/fixture/**",
		"evals/tasks/**",
		"skills/*/tests/fixtures/**",
	],
});
