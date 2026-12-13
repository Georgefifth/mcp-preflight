export function runExpr(input: string) {
  return eval(input);
}

export function buildFn(body: string) {
  return new Function("x", body);
}
