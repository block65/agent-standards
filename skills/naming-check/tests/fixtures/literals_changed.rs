fn first<'a>(s: &'a str) -> &'a str {
	let _ = ('{', '\'', '\u{7b}', b'{', "\"{", r#"}"{"#);
	/* { /* { */ fn fake() {} */
	s // {
}
fn second() { let _ = 1; }
