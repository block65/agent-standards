export function errorMessage(err: unknown) {
	return err instanceof Error ? err.message : String(err);
}

export function isDefined<T>(value: T | undefined): value is T {
	return value !== undefined;
}

export function groupBy<T, K extends PropertyKey>(
	items: readonly T[],
	key: (item: T) => K,
) {
	const groups = new Map<K, T[]>();

	for (const item of items) {
		groups.set(key(item), [...(groups.get(key(item)) ?? []), item]);
	}

	return groups;
}
