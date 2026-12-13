export function exportItems(items: string[]): string[] {
  if (items.length === 0) {
    throw new Error("Select at least one item before exporting.");
  }
  return items.slice();
}
