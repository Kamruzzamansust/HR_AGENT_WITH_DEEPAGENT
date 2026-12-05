import type { ReactNode } from "react";

export type Tone = "good" | "warn" | "bad" | "neutral";

/** A status as a pill with text; the colour only supports the words, never replaces them. */
export default function StatusBadge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`ui-badge ${tone}`}>{children}</span>;
}
