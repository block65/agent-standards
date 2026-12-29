# Rust Engineering Standards

Follow all modules below.

- **[Core & Style](rust/core.md)**: Verify cycles, lints, and safety.
- **[Error Handling](rust/errors.md)**: `anyhow` vs `thiserror`.
- **[Async & Concurrency](rust/concurrency.md)**: `tokio`, channels, and
  threading.
- **[Project & CI](rust/project.md)**: Dependencies, workspace, and testing.
- **[Observability](rust/observability.md)**: `tracing` and output discipline.

## The Rust and Cargo Books via compend

Before writing Rust, or changing a manifest, profile, test layout or Cargo
config, read the distilled book for each topic the change touches:

```sh
compend get rust-book <topic>    # e.g. error-handling, ownership, iterators, traits
compend get cargo-book <topic>   # e.g. build-performance, profiles, cargo-targets, config
```

Always pass a topic; the bare command dumps the whole book. Without `compend` on
PATH, proceed on these standards alone, and do not fetch the books from the web.
Where a book conflicts with these standards, these win: the Rust book's
`Result<Config, &'static str>` constructors become `thiserror` / `anyhow` per
[Error Handling](rust/errors.md).
