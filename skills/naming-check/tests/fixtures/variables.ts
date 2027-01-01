export async function sendInvoice({ customer }: Invoice, retryLimit = 3): Promise<void> {
  const recipient = customer.email; // const comment
  const lines = rows.filter((row, i) => row.isBillable).map((cell) => "let text");
  for (const line of lines) {
    let total = line.price;
  }
  function formatLine(price: number): string {
    const amount = price / 100;
    return `${amount}`;
  }
}
