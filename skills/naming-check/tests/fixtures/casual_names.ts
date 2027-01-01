export function grabHost(url: string): string {
  const stuff = url.split("/");
  return stuff[2];
}
