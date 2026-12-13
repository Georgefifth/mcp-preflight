export function loadSaved(raw: string): unknown {
  try {
    return JSON.parse(raw);
  } catch (err) {}
  return null;
}
