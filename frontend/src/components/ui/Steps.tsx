/** Where something is in a fixed sequence of steps: done, current, to come. Text carries the state, not colour alone. */
export default function Steps({ steps, current, label }: { steps: string[]; current: number; label: string }) {
  return (
    <ol className="ui-steps" aria-label={label}>
      {steps.map((s, i) => {
        const state = i < current ? "done" : i === current ? "current" : "todo";
        return (
          <li key={s} className={state} aria-current={state === "current" ? "step" : undefined}>
            <span className="ui-step-dot" aria-hidden="true">{state === "done" ? "✓" : i + 1}</span>
            <span>{s}<span className="sr-only">{state === "done" ? " (done)" : state === "current" ? " (current step)" : ""}</span></span>
          </li>
        );
      })}
    </ol>
  );
}
