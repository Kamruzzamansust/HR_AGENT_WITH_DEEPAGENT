import type { ReactNode } from "react";

/** What to show instead of an empty table or chart: what is missing, why, and what to do. */
export default function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="ui-empty" role="status">
      <strong>{title}</strong>
      {children && <span>{children}</span>}
      {action}
    </div>
  );
}
