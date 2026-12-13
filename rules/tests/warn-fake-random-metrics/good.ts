export function computeScore(passed: number, total: number): number {
  return total > 0 ? Math.round((passed / total) * 100) : 0;
}
