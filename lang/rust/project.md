# Rust Project & CI

## Dependencies

- Audit with `cargo audit` / `cargo deny`.
- Set `default-features = false` and enable only the features used.
- Centralize versions in `[workspace.dependencies]`.

## Build Cost

- **Limit debug info.** Full debug info makes linking slow and `target` many
  times larger. In the workspace `Cargo.toml`:

  ```toml
  [profile.dev]
  debug = "line-tables-only"

  [profile.dev.package."*"]
  debug = false
  ```

- **Share compiled dependencies** with `sccache`, set as `build.rustc-wrapper`
  in the user's Cargo config, not the project's. It caches neither linked
  programs nor incremental builds, so the number of programs still matters.
- **Keep build output reproducible.** A build script that embeds the time makes
  the cache miss for every crate that depends on it. Set its override variable
  under `[env]` in `.cargo/config.toml`.
- **Use one feature set** for `clippy`, `build` and `test` while developing.
  Each different set is compiled separately.
- **Run one `cargo` at a time.** `build.jobs` and the test thread count apply to
  each command, so parallel commands multiply the load. Never split a suite
  across several `cargo test` commands to save time.
- Read `compend get cargo-book build-performance` before you tune further.

## Testing

- **One integration test program per crate.** Cargo builds and links a separate
  program for every file directly in `tests/`. Put the tests in `tests/suite/`
  as modules of `tests/suite/main.rs`, with shared helpers in
  `tests/suite/support/`. Filter by module: `cargo test --test suite exec::`.
- A test that needs process-wide state to itself, such as a global `tracing`
  subscriber, runs `std::env::current_exe()` again with
  `--ignored --exact <name>`, not in a program of its own.
- Limit parallel tests that are heavy on CPU or memory with `RUST_TEST_THREADS`
  under `[env]` in `.cargo/config.toml`.
- Prefer `Result`-returning tests.
- Use `proptest` for algorithms and `insta` for snapshots.

## CI Checklist

```sh
cargo check -q --all-targets
cargo clippy -q --all-targets -- -D warnings
cargo test -q --all-targets
cargo audit
```
