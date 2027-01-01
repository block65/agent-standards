fn read_header<F: Fn(u8) -> bool>(reader: &mut Reader, is_valid: F) -> Option<Header> {
    let mut buffer: Vec<u8> = Vec::new();
    let (name, value) = split(&buffer)?;
    if let Some(Kind::Text(length)) = parse_kind(&value) {
        buffer.truncate(length);
    }
    for (index, byte) in buffer.iter().enumerate() {
        check(index, byte);
    }
    let label = "let text = 1;";
    buffer.iter().map(|&item| item).fold(0, |sum: u32, next| sum)
}
