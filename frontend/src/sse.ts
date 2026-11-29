import type { ActionRequest, StreamEvent } from "./types";

/** Split a growing SSE text buffer into complete events. Returns what is left over (an unfinished event). */
export function parseSSE(buffer: string): { events: StreamEvent[]; rest: string } {
  const parts = buffer.replace(/\r\n/g, "\n").split("\n\n");
  const rest = parts.pop() ?? "";
  const events: StreamEvent[] = [];
  for (const block of parts) {
    let name = "";
    const data: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) name = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
    }
    if (!name) continue;
    try {
      events.push({ event: name, data: data.length ? JSON.parse(data.join("\n")) : {} } as StreamEvent);
    } catch {
      /* a malformed event is skipped; the stream goes on */
    }
  }
  return { events, rest };
}

/** Pull the actions to confirm out of the interrupt payloads, whatever their exact shape. */
export function actionRequests(interrupts: unknown[]): ActionRequest[] {
  const out: ActionRequest[] = [];
  for (const item of interrupts) {
    const reqs = (item as { action_requests?: unknown[] } | null)?.action_requests;
    if (!Array.isArray(reqs)) continue;
    for (const r of reqs) {
      const a = r as Partial<ActionRequest>;
      if (typeof a.name === "string") out.push({ name: a.name, args: a.args ?? {}, description: a.description });
    }
  }
  return out;
}
