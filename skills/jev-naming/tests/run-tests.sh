#!/usr/bin/env bash
set -uo pipefail

# Eval suite for jev_naming.py. Each case writes a source file into a fresh repo
# and asserts on the functions the script would send, or on what it makes of
# made-up scores. Nothing reaches Jev.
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

# Runs Python with the script imported as `jev`
run_python() {
  PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH="$SCRIPT_DIR/scripts" python3 -c "import jev_naming as jev
$(cat)"
}

eval_objection_rules() {
  run_python <<'EOF'
def objections(name, **scores):
    return jev.list_objections(name, {check: 0 for check in jev.CHECKS} | scores)

for check, (cut, _) in jev.CHECKS.items():
    assert objections("footer", **{check: cut}) == [check], check
    assert objections("footer", **{check: cut - 0.01}) == [], check
for name in ("getFooter", "to_footer", "isStored", "has_footer", "dangerousCreateFooter", "maybe_fetch_footer", "_build_footer"):
    assert objections(name, noun=0.9) == [], name
for name in ("storedFooter", "maybeFooter", "tokenFooter", "issueFooter"):
    assert objections(name, noun=0.9) == ["noun"], name
assert objections("isProcessed", tense=0.9) == []
assert objections("readCreatedPrincipal", tense=0.9) == ["tense"]
assert objections("getFooter", untrue=0.9, ambiguous=0.9) == ["untrue", "ambiguous"]
EOF
}

eval_requests() {
  echo 'function getName() { return 1; }' > a.ts
  run_python <<'EOF'
function = jev.collect_functions("a.ts")[0]
requests = jev.build_requests(function, jev.list_conventions())
assert [list(questions) for _, questions in requests] == [["ambiguous"], ["noun", "untrue"], ["tense", "number"]]
assert ["conventions" in state for state, _ in requests] == [False, True, False]
assert {row["verbs"] for row in jev.list_conventions()} >= {"get", "build", "parse, serialize"}
assert all(state["function"]["name"] == "getName" and state["function"]["language"] == "TypeScript" for state, _ in requests)
EOF
}

eval_printed_objection() {
  printf 'function footer() {}\nfunction getHere() {}\n' > a.ts
  printf 'function getThere() {}\nfunction header() {}\n' > b.ts
  local out
  out=$(TYPESAFE_API_KEY=unused run_python 2>&1 <<'EOF'
import sys

def answer(state, questions):
    is_noun = state["function"]["name"] in ("footer", "header")
    return {"model": "jev-test", "answers": {check: {"noul": 0.9 if check == "noun" and is_noun else 0.1} for check in questions}}

jev.ask_jev = answer
sys.argv = ["jev_naming.py", "a.ts", "b.ts"]
jev.main()
EOF
  ) || return 1
  [[ $out == "a.ts:1 — footer — JUDGE noun — start with a verb for what the body does, not a noun for its result
  names no check objected to: getHere, getThere
b.ts:2 — header — JUDGE noun — start with a verb for what the body does, not a noun for its result
  names no check objected to: getThere, getHere
2 of 4 functions raised by jev-test." ]]
}

run_test "each check objects from its cut-off, and verbs and predicates are exempt" eval_objection_rules
run_test "three requests go out, conventions only with noun and untrue" eval_requests
run_test "an objection prints its rule, clean names nearest first, and the model" eval_printed_objection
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
