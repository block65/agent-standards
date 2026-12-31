#[rstest]
fn parametrised() {}

#[test_case(1)]
#[test_case(2)]

fn cases(value: u8) {}

#[tokio::test(flavor = "current_thread")]
async fn runtime() {}

#[inline]
fn kept() {}
