import type { ReactNode } from "react";
import { Link } from "react-router-dom";

/** The page title (the page's h2 under the app's h1), an optional back link and muted line, and header actions on the right. */
export default function PageHeader({ title, description, actions, back, meta }:
  { title: ReactNode; description?: ReactNode; actions?: ReactNode; back?: { to: string; label: string }; meta?: ReactNode }) {
  return (
    <header className="ui-header">
      <div className="ui-header-text">
        {back && <Link className="ui-back" to={back.to}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m15 6-6 6 6 6" /></svg>
          {back.label}</Link>}
        <h2>{title}</h2>
        {meta && <div className="ui-meta">{meta}</div>}
        {description && <p className="ui-help">{description}</p>}
      </div>
      {actions && <div className="ui-actions">{actions}</div>}
    </header>
  );
}
