export function mountCheckoutFrame(
	container: HTMLElement,
	checkoutOrigin: string,
) {
	const frame = document.createElement("iframe");

	frame.src = new URL("/checkout", checkoutOrigin).href;
	frame.style.border = "0";
	frame.style.width = "100%";
	container.append(frame);

	return frame;
}
