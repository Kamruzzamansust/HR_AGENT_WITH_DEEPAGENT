import type { ReactNode } from "react";

/** The page title (the page's h2 under the app's h1), an optional muted line, and header actions on the right. */
export default function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="ui-header">
      <div>
        <h2>{title}</h2>
        {description && <p className="ui-help">{description}</p>}
      </div>
      {actions && <div className="ui-actions">{actions}</div>}
    </header>
  );
}
