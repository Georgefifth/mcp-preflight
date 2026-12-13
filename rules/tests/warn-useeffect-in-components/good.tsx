export function Summary({ count }: { count: number }) {
  const label = `Items: ${count}`;
  return <span>{label}</span>;
}
