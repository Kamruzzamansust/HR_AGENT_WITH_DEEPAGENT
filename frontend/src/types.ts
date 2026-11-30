export type Role = "employee" | "manager" | "hr_executive" | "hr_manager" | "payroll_officer" | "sysadmin";
export interface Me { user_id: string; employee_id: number; role: Role; email: string }
export interface ThreadItem { thread_id: string; title: string; created_at: string }
export interface ChatMessage { role: "user" | "assistant"; content: string }
export interface ThreadState { messages: { role: "human" | "ai" | string; content: string }[]; pending_confirmation: boolean }
export interface VoiceToken { url: string; token: string; room: string; expires_in: number }
export interface Notice { id: number; kind: string; title: string; body: string; ref: string | null; created_at: string; read: boolean }

/** What the human must confirm before the assistant acts (LangChain human-in-the-loop interrupt). */
export interface ActionRequest { name: string; args: Record<string, unknown>; description?: string }

export type StreamEvent =
  | { event: "token"; data: { text: string } }
  | { event: "status"; data: { agent: string; step: string[] } }
  | { event: "confirm_required"; data: { interrupts: unknown[] } }
  | { event: "error"; data: { message: string; type?: string } }
  | { event: "done"; data: Record<string, never> };
