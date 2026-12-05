import type { ReactNode } from "react";

export interface Column<T> { key: string; header: string; numeric?: boolean; wrap?: boolean; cell: (row: T) => ReactNode }

/** A table inside `.table-wrap` (scrolls sideways on small screens). Numbers right-aligned with tabular figures; skeleton rows while loading. */
export default function DataTable<T>({ columns, rows, rowKey, caption, loading, empty }:
  { columns: Column<T>[]; rows: T[] | undefined; rowKey: (row: T, i: number) => string | number; caption?: string; loading?: boolean; empty?: ReactNode }) {
  if (!loading && rows && rows.length === 0 && empty) return <>{empty}</>;
  return (
    <div className="table-wrap">
      <table className="ui-table" aria-busy={loading || undefined}>
        {caption && <caption>{caption}</caption>}
        <thead><tr>{columns.map((c) => <th key={c.key} scope="col" className={c.numeric ? "num" : undefined}>{c.header}</th>)}</tr></thead>
        <tbody>
          {loading || !rows
            ? [0, 1, 2].map((i) => <tr key={i}>{columns.map((c) => <td key={c.key}><span className="ui-skeleton" style={{ width: `${50 + ((i * 17 + c.key.length * 7) % 40)}%` }} /></td>)}</tr>)
            : rows.map((r, i) => (
              <tr key={rowKey(r, i)}>
                {columns.map((c) => <td key={c.key} className={[c.numeric && "num", c.wrap && "wrap"].filter(Boolean).join(" ") || undefined}>{c.cell(r)}</td>)}
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}
