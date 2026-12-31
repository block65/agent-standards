export function ItemList({ items }) {
  return <ul>{items.map((item) => <li>{item}</li>)}</ul>;
}

function Notice({ isOn }) {
  return <p title='}'>{isOn && <b>it's on</b>} don't (</p>;
}

const Nested = () => (
  <>
    <List<Item> items={[{ id: 1 }]} render={() => <br />} />
    {isOpen ? <b>{`}${"{"}`}</b> : <i>/ {"}"} //</i>}
    <a href="https://example.com">
      {/* { */} a
    </a>
  </>
);

const Short = () => <p>it's, short</p>;

function toPair(value) {
  return <T,>(other: T) => [value, other];
}

function isLess(a, b) {
  return a < b && b > a / 2;
}

function last() {
  return 1;
}
