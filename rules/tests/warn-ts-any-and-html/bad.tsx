export function DebugCard({ item, html }: { item: any; html: string }) {
  console.log("debug", item as any);
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
