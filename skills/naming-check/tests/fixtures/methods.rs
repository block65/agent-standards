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
