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
