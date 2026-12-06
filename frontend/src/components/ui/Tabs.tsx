import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";

export interface Tab { id: string; label: string }

/** WAI-ARIA tabs: the active tab is in the tab order, arrow keys, Home and End move between tabs. The caller renders the panel. */
export default function Tabs({ tabs, active, onChange, label, children }:
  { tabs: Tab[]; active: string; onChange: (id: string) => void; label: string; children: ReactNode }) {
  const base = useId();
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const move = (e: KeyboardEvent, i: number) => {
    const next = e.key === "ArrowRight" ? (i + 1) % tabs.length : e.key === "ArrowLeft" ? (i - 1 + tabs.length) % tabs.length
      : e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : -1;
    if (next < 0) return;
    e.preventDefault();
    onChange(tabs[next].id);
    refs.current[next]?.focus();
  };
  if (tabs.length === 1) return <div className="ui-tabpanel">{children}</div>; // one section needs no tab bar
  return (
    <>
      <div className="ui-tabs" role="tablist" aria-label={label}>
        {tabs.map((t, i) => (
          <button key={t.id} ref={(el) => { refs.current[i] = el; }} role="tab" type="button" id={`${base}-${t.id}`} aria-controls={`${base}-panel`}
            aria-selected={t.id === active} tabIndex={t.id === active ? 0 : -1} onClick={() => onChange(t.id)} onKeyDown={(e) => move(e, i)}>
            {t.label}
          </button>
        ))}
      </div>
      <div className="ui-tabpanel" role="tabpanel" id={`${base}-panel`} aria-labelledby={`${base}-${active}`} tabIndex={0}>{children}</div>
    </>
  );
}
