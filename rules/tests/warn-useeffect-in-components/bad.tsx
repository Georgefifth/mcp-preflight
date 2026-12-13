import { useEffect, useState } from "react";

export function Summary({ count }: { count: number }) {
  const [label, setLabel] = useState("");
  useEffect(() => {
    setLabel(`Items: ${count}`);
  }, [count]);
  return <span>{label}</span>;
}
