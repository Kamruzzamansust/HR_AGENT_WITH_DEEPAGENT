import type { ReactNode } from "react";

/** One headline figure with its label (proportional figures at display size). */
export default function StatCard({ label, value, hint }: { label: string; value: ReactNode; hint?: ReactNode }) {
  return (
    <div className="ui-stat">
      <span className="ui-stat-label">{label}</span>
      <span className="ui-stat-value">{value}</span>
      {hint && <span className="ui-help">{hint}</span>}
    </div>
  );
}
