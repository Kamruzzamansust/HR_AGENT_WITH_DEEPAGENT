import type { ReactNode } from "react";
import { humanize } from "../../format";
import { statusTone } from "./status";

export type Tone = "good" | "warn" | "bad" | "neutral";

/** A status as a pill with text; the colour only supports the words, never replaces them. */
export default function StatusBadge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`ui-badge ${tone}`}>{children}</span>;
}

/** A workflow status value ("in_progress") as a badge with its words ("In progress") and a matching tone. */
export function Status({ value, tone }: { value: string | null | undefined; tone?: Tone }) {
  if (!value) return null;
  return <StatusBadge tone={tone ?? statusTone(value)}>{humanize(value)}</StatusBadge>;
}
