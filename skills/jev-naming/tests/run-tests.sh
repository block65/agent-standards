#!/usr/bin/env bash
set -uo pipefail

# Eval suite for jev_naming.py. Each case writes a source file into a fresh repo
# and asserts on the functions the script would send. Nothing reaches Jev.
# Usage: run-tests.sh

SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
CHECK="$SCRIPT_DIR/scripts/jev_naming.py"
PASS=0
FAIL=0

run_test() {
  local name="$1"
  local dir
  dir=$(mktemp -d)
  shift

  git -C "$dir" init -q
  cd "$dir" || return 1

  if "$@"; then
    echo "PASS: $name"
    PASS=$((PASS + 1))
  else
    echo "FAIL: $name"
    FAIL=$((FAIL + 1))
  fi

  cd / && rm -rf "$dir"
}

list_names() {
  "$CHECK" --dry-run "$@" | sed 's/.* — //' | paste -sd' '
}

eval_rust_owner() {
  cat > a.rs <<'EOF'
impl<T: Into<Vec<u8>>> Cache<T>
where
	T: Clone,
{
	pub(crate) async fn load(&self) -> [u8; 4] {
		fn helper() {}
		todo!()
	}
}
fn free() {}
EOF
  [[ $(list_names a.rs) == "Cache::load helper free" ]]
}

eval_rust_fixed_names() {
  cat > a.rs <<'EOF'
impl<'a> From<&'a str> for Name {
	fn from(value: &'a str) -> Self { Self }
}
impl Name {
	pub fn new() -> Self { Self }
	fn apply(f: impl for<'a> Fn(&'a str)) {}
}
trait Store {
	fn declared(&self);
	fn provided(&self) {}
}
fn main() {}
EOF
  [[ $(list_names a.rs) == "Name::apply Store::provided" ]]
}

eval_rust_tests() {
  cat > a.rs <<'EOF'
#[tokio::test(flavor = "multi_thread")]
#[ignore]
async fn a_request_times_out() {}

#[inline]
fn kept() {}
EOF
  [[ $(list_names a.rs) == "kept" ]]
}

# Braces inside each of these would end a function early or late
eval_rust_literals() {
  cat > a.rs <<'EOF'
fn first<'a>(s: &'a str) -> &'a str {
	let _ = ('{', '\'', '\u{7b}', b'{', "\"{", r#"}"{"#);
	/* { /* { */ fn fake() {} */
	s // {
}
fn second() {}
EOF
  [[ $(list_names a.rs) == "first second" ]] || return 1
  git add a.rs && git -c user.name=t -c user.email=t@example.com commit -qm x
  sed -i 's/^fn second() {}/fn second() { let _ = 1; }/' a.rs
  [[ $(list_names) == "second" ]]
}

eval_rust_conversions() {
  cat > a.rs <<'EOF'
enum Side { Left, Right }
enum WireSide { Left, Right }
struct Flow { id: u32 }
struct View { id: u32 }
struct FlowError { id: u32 }
const fn side(wire: WireSide) -> Side {
	match wire { WireSide::Left => Side::Left, WireSide::Right => Side::Right }
}
fn view(flow: &Flow) -> View { View { id: flow.id } }
fn checked(flow: Flow) -> Result<View, FlowError> {
	match flow { Flow { id: 0 } => Err(FlowError { id: 0 }), Flow { id } => Ok(View { id }) }
}
fn from_text(text: &str) -> View { View { id: 1 } }
fn failed(flow: Flow) -> FlowError { FlowError { id: flow.id } }
fn load(flow: &Flow) -> Result<View, FlowError> { let id = read(flow)?; Ok(View { id }) }
fn paired(side: Side, flow: Flow) -> View { View { id: flow.id } }
fn only_left(wire: WireSide) -> Side {
	match wire { WireSide::Left => Side::Left, WireSide::Right => panic!("right") }
}
async fn fetch(flow: Flow) -> View { View { id: flow.id } }
#[cfg(test)]
mod tests {
	fn fixture(flow: Flow) -> View { View { id: 1 } }
}
EOF
  git add a.rs
  [[ $("$CHECK" --conversions a.rs 2> /dev/null | grep -o 'impl [^`]*' | paste -sd'|') == \
    "impl From<WireSide> for Side|impl From<&Flow> for View|impl TryFrom<Flow> for View" ]]
}

eval_script_functions() {
  cat > a.ts <<'EOF'
export function getName() { return "}"; }
const toId = (value: string) => value;
EOF
  [[ $(list_names a.ts) == "getName toId" ]]
}

eval_paths_from_subdirectory() {
  mkdir -p crate/src && echo 'fn inner() {}' > crate/src/a.rs
  cd crate || return 1
  [[ $(list_names src/a.rs) == "inner" ]] || return 1
  ! "$CHECK" --dry-run src/missing.rs 2> /dev/null
}

# A range is a revision, never an option: `--output` would have git write a file.
eval_range_is_not_an_option() {
  echo 'function getName() { return 1; }' > a.ts
  git add a.ts && git -c user.name=t -c user.email=t@example.com commit -qm x
  echo 'function getName() { return 2; }' > a.ts
  "$CHECK" --dry-run --range=--output=written.txt > /dev/null 2>&1
  [[ ! -e written.txt ]]
}

run_test "file paths resolve from a subdirectory, and a missing one fails" eval_paths_from_subdirectory
run_test "--range is not read as a git option" eval_range_is_not_an_option
run_test "a Rust method carries its type, a nested helper does not" eval_rust_owner
run_test "Rust trait impls, new and main are left out" eval_rust_fixed_names
run_test "Rust tests are left out" eval_rust_tests
run_test "Rust literals and comments do not move a function's end" eval_rust_literals
run_test "only plain Rust conversions between own types are raised, without a key" eval_rust_conversions
run_test "TypeScript functions are still listed" eval_script_functions

echo
echo "$PASS passed, $FAIL failed"
[[ $FAIL == 0 ]]
