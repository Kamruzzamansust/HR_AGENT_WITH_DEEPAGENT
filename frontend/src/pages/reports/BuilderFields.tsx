import type { AnalyticsView, FilterOp } from "../../types";
import { MAX_FILTERS, MAX_LIMIT, MAX_SORT, needsValue, OP_LABEL, opsFor, type BuilderForm, type FilterRow } from "../../reports";
import { humanize } from "../../format";

/** The builder's columns, filters, sort and limit for one view. Values stay text here; `specFromForm` types them. */
export default function BuilderFields({ view, form, onChange }: { view: AnalyticsView; form: BuilderForm; onChange: (f: BuilderForm) => void }) {
  const typeOf = (c: string) => view.columns.find((x) => x.name === c)?.type ?? "text";
  const setFilter = (i: number, f: FilterRow) => onChange({ ...form, filters: form.filters.map((x, j) => (j === i ? f : x)) });
  const chosen = view.columns.filter((c) => form.columns.includes(c.name));
  return (
    <>
      <fieldset className="ui-fieldset">
        <legend>Columns</legend>
        <div className="ui-actions">
          <button type="button" onClick={() => onChange({ ...form, columns: view.columns.map((c) => c.name) })}>All</button>
          <button type="button" onClick={() => onChange({ ...form, columns: [], sort: [] })}>None</button>
        </div>
        <div className="ui-checks">
          {view.columns.map((c) => (
            <label key={c.name} className="ui-check" title={c.meaning}>
              <input type="checkbox" checked={form.columns.includes(c.name)}
                onChange={(e) => onChange({ ...form, columns: e.target.checked ? [...form.columns, c.name] : form.columns.filter((x) => x !== c.name),
                  sort: e.target.checked ? form.sort : form.sort.filter((s) => s.column !== c.name) })} />
              {humanize(c.name)}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="ui-fieldset">
        <legend>Filters</legend>
        {form.filters.length === 0 && <p className="ui-help">No filters: every row of the view.</p>}
        {form.filters.map((f, i) => {
          const type = typeOf(f.column);
          return (
            <div key={i} className="ui-row">
              <label>Column
                <select value={f.column} onChange={(e) => setFilter(i, { column: e.target.value, op: opsFor(typeOf(e.target.value))[0], value: "" })}>
                  {view.columns.map((c) => <option key={c.name} value={c.name}>{humanize(c.name)}</option>)}
                </select>
              </label>
              <label>Condition
                <select value={f.op} onChange={(e) => setFilter(i, { ...f, op: e.target.value as FilterOp })}>
                  {opsFor(type).map((op) => <option key={op} value={op}>{OP_LABEL[op]}</option>)}
                </select>
              </label>
              {needsValue(f.op) && <ValueInput type={type} op={f.op} value={f.value} onChange={(value) => setFilter(i, { ...f, value })} />}
              <button type="button" aria-label={`Remove filter ${i + 1}`} onClick={() => onChange({ ...form, filters: form.filters.filter((_, j) => j !== i) })}>Remove</button>
            </div>
          );
        })}
        <div>
          <button type="button" disabled={form.filters.length >= MAX_FILTERS || !view.columns.length}
            onClick={() => { const c = view.columns[0]; onChange({ ...form, filters: [...form.filters, { column: c.name, op: opsFor(c.type)[0], value: "" }] }); }}>
            Add filter
          </button>
        </div>
      </fieldset>

      <fieldset className="ui-fieldset">
        <legend>Sort and limit</legend>
        {form.sort.map((s, i) => (
          <div key={i} className="ui-row">
            <label>Sort {i + 1} by
              <select value={s.column} onChange={(e) => onChange({ ...form, sort: form.sort.map((x, j) => (j === i ? { ...x, column: e.target.value } : x)) })}>
                {chosen.map((c) => <option key={c.name} value={c.name}>{humanize(c.name)}</option>)}
              </select>
            </label>
            <label>Order
              <select value={s.desc ? "desc" : "asc"} onChange={(e) => onChange({ ...form, sort: form.sort.map((x, j) => (j === i ? { ...x, desc: e.target.value === "desc" } : x)) })}>
                <option value="asc">Ascending</option><option value="desc">Descending</option>
              </select>
            </label>
            <button type="button" aria-label={`Remove sort ${i + 1}`} onClick={() => onChange({ ...form, sort: form.sort.filter((_, j) => j !== i) })}>Remove</button>
          </div>
        ))}
        <div className="ui-row">
          <button type="button" disabled={form.sort.length >= MAX_SORT || !chosen.length}
            onClick={() => onChange({ ...form, sort: [...form.sort, { column: chosen[0].name, desc: false }] })}>Add sort</button>
          <label className="ui-field-sm">Row limit
            <input type="number" inputMode="numeric" min={1} max={MAX_LIMIT} placeholder={`Up to ${MAX_LIMIT}`} className="ui-num" value={form.limit}
              onChange={(e) => onChange({ ...form, limit: e.target.value })} />
          </label>
        </div>
      </fieldset>
    </>
  );
}

/** A value input typed by the column: number, date, true/false, or text. "One of" takes a comma-separated list. */
function ValueInput({ type, op, value, onChange }: { type: string; op: FilterOp; value: string; onChange: (v: string) => void }) {
  if (op === "in") {
    return <label>Values (comma-separated)<input value={value} onChange={(e) => onChange(e.target.value)} placeholder={type === "date" ? "2026-01-01, 2026-02-01" : "a, b"} /></label>;
  }
  if (type === "bool") {
    return (
      <label>Value
        <select value={value} onChange={(e) => onChange(e.target.value)}>
          <option value="">Choose</option><option value="true">True</option><option value="false">False</option>
        </select>
      </label>
    );
  }
  const numeric = type === "int" || type === "numeric";
  return (
    <label>Value
      <input type={numeric ? "number" : type === "date" ? "date" : "text"} step={type === "int" ? 1 : "any"} className={numeric || type === "date" ? "ui-num" : undefined}
        value={value} onChange={(e) => onChange(e.target.value)} />
    </label>
  );
}
