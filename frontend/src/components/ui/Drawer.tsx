import { useEffect, useId, useRef, type ReactNode } from "react";

/**
 * A side sheet for a create or edit form. Escape or the backdrop closes it; focus moves into it on open and back to
 * what had it on close; Tab stays inside while open.
 */
export default function Drawer({ open, title, onClose, children }: { open: boolean; title: string; onClose: () => void; children: ReactNode }) {
  const id = useId();
  const box = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  close.current = onClose; // the latest handler, so a new function each render does not re-run the effect (and steal focus)
  useEffect(() => {
    if (!open) return;
    const before = document.activeElement as HTMLElement | null;
    const first = box.current?.querySelector<HTMLElement>("input, select, textarea, button:not([data-close])") ?? box.current;
    first?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.stopPropagation(); close.current(); return; }
      if (e.key !== "Tab" || !box.current) return;
      const items = [...box.current.querySelectorAll<HTMLElement>("a[href], button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex='0']")];
      if (!items.length) return;
      const [a, z] = [items[0], items[items.length - 1]];
      if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
      else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
    };
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("keydown", onKey); before?.focus?.(); };
  }, [open]);
  if (!open) return null;
  return (
    <>
      <div className="ui-drawer-backdrop" onClick={onClose} aria-hidden="true" />
      <div className="ui-drawer" role="dialog" aria-modal="true" aria-labelledby={id} ref={box} tabIndex={-1}>
        <div className="ui-drawer-head">
          <h2 id={id}>{title}</h2>
          <button type="button" data-close onClick={onClose} aria-label="Close">Close</button>
        </div>
        <div className="ui-drawer-body">{children}</div>
      </div>
    </>
  );
}
