// Wraps text in a tag the text itself cannot close
export function fence(tag: string, text: string) {
	const inner = text.replaceAll(new RegExp(`</?${tag}\\b[^>]*>`, "gi"), "");

	return `<${tag}>\n${inner}\n</${tag}>`;
}
