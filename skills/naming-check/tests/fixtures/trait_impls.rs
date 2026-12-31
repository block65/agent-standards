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
