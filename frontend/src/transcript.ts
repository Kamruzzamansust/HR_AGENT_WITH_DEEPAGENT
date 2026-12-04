import type { TextStreamReader } from "livekit-client";

export interface Line<W extends string> { id: string; who: W; text: string }

/** Same segment id: replace the line (its text grew, or a newer version arrived); new id: add it. */
export function upsert<W extends string>(lines: Line<W>[], line: Line<W>): Line<W>[] {
  return lines.some((x) => x.id === line.id) ? lines.map((x) => (x.id === line.id ? line : x)) : [...lines, line];
}

/** Show a transcript stream while it arrives: the interviewer's words come in step with its voice, so the line grows chunk by chunk instead of appearing at the end. */
export async function follow<W extends string>(reader: TextStreamReader, who: W, put: (line: Line<W>) => void): Promise<void> {
  const id = reader.info.attributes?.["lk.segment_id"] ?? reader.info.id;
  let text = "";
  for await (const chunk of reader) {
    text += chunk;
    if (text.trim()) put({ id, who, text: text.trim() });
  }
}
