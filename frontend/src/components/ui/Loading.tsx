/** Skeleton lines while something loads, announced once to screen readers. */
export default function Loading({ lines = 3, label = "Loading…" }: { lines?: number; label?: string }) {
  return (
    <div className="ui-loading" role="status" aria-busy="true">
      <span className="sr-only">{label}</span>
      {Array.from({ length: lines }, (_, i) => <span key={i} className="ui-skeleton" style={{ width: `${[92, 76, 84, 60][i % 4]}%` }} aria-hidden="true" />)}
    </div>
  );
}
