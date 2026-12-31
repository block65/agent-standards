import { defineConfig } from "@block65/shared-config/oxfmt";

export default defineConfig({
	// Tests check fixtures by line number
	ignorePatterns: ["skills/*/tests/fixtures/**"],
});
