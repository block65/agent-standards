# Narrowing

Narrowing turns a richer value into a poorer one: an instance into its status, a
`Temporal` into a string, an object into one field. It is lossy and one-way, and
the frame that narrows decides for every frame after it what they can have.

Only the frame that consumes the narrow form produces it; everything upstream
passes the value at its richest. The exception is a host boundary, whose
adapter converts host objects into the core's own types.

Absence runs the other way. The caller knows what a missing value means, so it
resolves `null` and `undefined` before the call, and the callee's parameter
admits only what it needs; see
[Nullability](../lang/javascript.md#nullability). Both rules put a decision in
the one frame that holds the knowledge for it.

## The test

At each frame a value passes through, ask whether the frame uses the narrow form
or narrows only to pass the result on. A frame that stringifies, slices or
derives a status to pass it on holds a narrowing that belongs to its consumer.
Move it down to that consumer.

## What it catches

- **Create-then-lower.** Building a `Temporal.ZonedDateTime` and calling
  `.toString()` at once because a frame further down takes a string. Every frame
  between holds a string it cannot compare, offset or reformat. Carry the
  `Temporal`; stringify where it is written out. A parse back to a date further
  down proves the string was never needed.
- **Read-and-thread.** Reading a derived value off a handle and threading that
  value down. No frame below can reach another field. Pass the handle; let each
  consumer read what it needs.
- **Caller-side narrowing.** `[adapt]([instance].[part]())`, where `[adapt]`
  always needs `[part]`. Every caller repeats the selection and can pick the
  wrong part. `[adapt]` takes `[instance]` and calls `[part]` itself.
- **Re-lookup.** A function takes an id, key or path and fetches or re-reads
  what its caller already holds. Pass the value the caller has.

## Where narrowing belongs

At the exits that consume the narrow form: the serialization edge, the wire, a
cache key, a log line. That is usually further down than the first convenient
place.

A host or vendor boundary is the one entry that narrows. The adapter converts
the host's objects (a request event, an execution context, an SDK client) into
the core's own types, so every host passes the core the same shape and the core
names no platform type.

## Generic functions

Narrowing is about losing information, not about parameter types. A function
whose logic does not depend on what the value means (slugify a string, merge
two objects, group a list) takes the most general type it works on, a generic
`T` where it returns the value, and lives in the shared toolkit. Its caller
passes the field or the whole value directly. That is not caller-side
narrowing: the callee has no domain from which to choose a field.

BAD: a domain wrapper whose only work is to pick a field for a generic.

```ts
function slugify[Record]Name(value: { name: string }): string {
	return slugify(value.name);
}
```

GOOD: the caller picks the field it means.

```ts
const slug = slugify([record].name);
```

A domain-typed rewrite of generic logic is the same mistake: a field-by-field
`merge[Record]` that does what `deepMerge<T>` does. Reuse the toolkit's, or add
the generic form there.
