import type { ChatMessage, ThreadState } from "./types";

/** The API names roles the LangChain way ("human", "ai"); the screen uses "user" and "assistant". Anything else is not shown. */
export function toChatMessages(messages: ThreadState["messages"]): ChatMessage[] {
  const out: ChatMessage[] = [];
  for (const m of messages) {
    if (m.role === "human") out.push({ role: "user", content: m.content });
    else if (m.role === "ai") out.push({ role: "assistant", content: m.content });
  }
  return out;
}
