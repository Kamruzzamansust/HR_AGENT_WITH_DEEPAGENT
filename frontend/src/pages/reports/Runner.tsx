import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import * as api from "../../api";
import DataTable from "../../components/ui/DataTable";
import Drawer from "../../components/ui/Drawer";
import EmptyState from "../../components/ui/EmptyState";
import { errorText, humanize } from "../../format";
import { emptyForm, formatCell, formFromSpec, MONTHS, numericColumns, paramSpec, PEOPLE_NOTE, SHARE_ROLES, shareText, specFromForm } from "../../reports";
import type { AnalyticsView, BuilderSpec, ExportFormat, ReportResult, ReportSpec, ShareRole } from "../../types";
import BuilderFields from "./BuilderFields";

/** What a result came from, so Export and Save use exactly what is on screen. */
export interface Ran { reportKey: string | null; spec: ReportSpec }

/**
 * A report's form, Run, the result and its actions. Aggregate reports edit a builder spec; person-level ones take year/month.
 * Results live only in this component's memory (a mutation), never in browser storage.
 */
export default function Runner({ reportKey, people, params, initialSpec, views, lockView }:
  { reportKey: string | null; people: boolean; params: string[]; initialSpec: BuilderSpec | null; views: AnalyticsView[]; lockView?: boolean }) {
  const today = new Date();
  const [form, setForm] = useState(() => {
    const v = views.find((x) => x.view === initialSpec?.view);
    return initialSpec ? formFromSpec(initialSpec, v) : emptyForm(undefined);
  });
  const [values, setValues] = useState({ year: String(today.getFullYear()), month: String(today.getMonth() + 1) });
  const [problem, setProblem] = useState<string | null>(null);
  const [ran, setRan] = useState<Ran | null>(null);
  const run = useMutation({ mutationFn: (r: Ran) => api.runReport(r.reportKey, r.spec), onSuccess: (_, r) => setRan(r) });
  const view = views.find((v) => v.view === form.view);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const out = people ? paramSpec(params, values) : specFromForm(form, view);
    if ("error" in out) { setProblem(out.error); return; }
    setProblem(null);
    run.mutate({ reportKey, spec: out.spec });
  };

  return (
    <>
      <form className="ui-card" onSubmit={submit} aria-label="Report options">
        {people ? (
          params.length ? (
            <div className="ui-row">
              {params.includes("year") && (
                <label className="ui-field-sm">Year
                  <input type="number" inputMode="numeric" min={2000} max={today.getFullYear() + 1} className="ui-num" value={values.year}
                    onChange={(e) => setValues({ ...values, year: e.target.value })} />
                </label>
              )}
              {params.includes("month") && (
                <label className="ui-field-sm">Month
                  <select value={values.month} onChange={(e) => setValues({ ...values, month: e.target.value })}>
                    {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
                  </select>
                </label>
              )}
            </div>
          ) : <p className="ui-help">This report has no options.</p>
        ) : (
          <>
            {!lockView && (
              <label>View
                <select value={form.view} onChange={(e) => setForm(emptyForm(views.find((v) => v.view === e.target.value)))}>
                  <option value="">Choose a view</option>
                  {views.map((v) => <option key={v.view} value={v.view}>{humanize(v.view.replace(/^v_/, ""))}</option>)}
                </select>
              </label>
            )}
            {view && <p className="ui-help">{view.description}</p>}
            {view && <BuilderFields view={view} form={form} onChange={setForm} />}
          </>
        )}
        {people && <p className="ui-help">{PEOPLE_NOTE}</p>}
        {(problem || run.isError) && <p className="error" role="alert">{problem ?? errorText(run.error)}</p>}
        <div className="ui-actions">
          <button className="primary" disabled={run.isPending || (!people && !view)}>{run.isPending ? "Running…" : "Run"}</button>
        </div>
      </form>
      {run.data && ran && <Result result={run.data} ran={ran} />}
    </>
  );
}

/** A report result with its export and save actions. */
export function Result({ result, ran, canSave = true }: { result: ReportResult; ran: Ran; canSave?: boolean }) {
  const id = useId();
  return (
    <section className="ui-card" aria-labelledby={id}>
      <div className="ui-header">
        <div>
          <h3 id={id}>{result.title}</h3>
          <p className="ui-help ui-num" role="status">{result.rows.length} row{result.rows.length === 1 ? "" : "s"}
            {result.truncated && ` shown; there are more. ${result.people ? "Narrow the options" : "Add filters or a limit"} to see the rest.`}</p>
        </div>
        <ResultActions ran={ran} canSave={canSave} />
      </div>
      {result.people && <p className="ui-help">{PEOPLE_NOTE}</p>}
      <ResultTable result={result} />
    </section>
  );
}

export function ResultTable({ result }: { result: ReportResult }) {
  const numeric = numericColumns(result.columns, result.rows);
  return (
    <DataTable
      rows={result.rows} rowKey={(_, i) => i}
      columns={result.columns.map((c, j) => ({
        key: `${j}`, header: humanize(c), numeric: numeric[j],
        cell: (r: unknown[]) => { const f = formatCell(r[j], result.people); return f.muted ? <span className="muted">{f.text}</span> : f.text; },
      }))}
      empty={<EmptyState title="No rows">Nothing matches these options.</EmptyState>}
    />
  );
}

/** Export (creates the file, then downloads it) and Save. */
export function ResultActions({ ran, canSave = true }: { ran: Ran; canSave?: boolean }) {
  const [saving, setSaving] = useState(false);
  const exp = useExport();
  return (
    <div className="ui-actions" role="group" aria-label="Result actions">
      {(["csv", "xlsx", "pdf"] as ExportFormat[]).map((f) => (
        <button key={f} type="button" disabled={exp.isPending} onClick={() => exp.mutate({ ...ran, format: f })}>Export {f.toUpperCase()}</button>
      ))}
      {canSave && <button type="button" onClick={() => setSaving(true)}>Save</button>}
      {exp.isError && <span className="error" role="alert">{errorText(exp.error)}</span>}
      {exp.isSuccess && <span className="ui-help" role="status">Downloaded; also in My files.</span>}
      <SaveDrawer open={saving} onClose={() => setSaving(false)} ran={ran} />
    </div>
  );
}

/** Create an export, then download it; refreshes My files. */
export function useExport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ reportKey, spec, format }: Ran & { format: ExportFormat }) => {
      const e = await api.createExport(reportKey, spec, format);
      await api.downloadExport(e);
      return e;
    },
    onSettled: () => qc.invalidateQueries({ queryKey: ["reports", "exports"] }),
  });
}

/** Save as a new report, or (with `savedId`) rename or re-share one of your own. */
export function SaveDrawer({ open, onClose, ran, savedId, initial }:
  { open: boolean; onClose: () => void; ran: Ran; savedId?: number; initial?: { name: string; shared_role: ShareRole | null } }) {
  const qc = useQueryClient();
  const [name, setName] = useState(initial?.name ?? "");
  const [role, setRole] = useState<ShareRole | "">(initial?.shared_role ?? "");
  const save = useMutation({
    mutationFn: () => api.saveReport({ name: name.trim(), report_key: ran.reportKey, spec: ran.spec, shared_role: role || null }, savedId),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["reports", "saved"] }); onClose(); },
  });
  return (
    <Drawer open={open} onClose={onClose} title={savedId ? "Edit saved report" : "Save report"}>
      <form className="ui-tabpanel" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <label>Name<input required minLength={2} maxLength={120} value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label>Share with
          <select value={role} onChange={(e) => setRole(e.target.value as ShareRole | "")}>
            <option value="">Nobody (private)</option>
            {SHARE_ROLES.map((r) => <option key={r} value={r}>{shareText(r).replace("Shared with ", "Everyone with the role ")}</option>)}
          </select>
        </label>
        <p className="ui-help">People you share with can run and export it but cannot change it. A role that may not run the report cannot be chosen.</p>
        {save.isError && <p className="error" role="alert">{errorText(save.error)}</p>}
        <div className="ui-actions">
          <button className="primary" disabled={save.isPending || name.trim().length < 2}>{save.isPending ? "Saving…" : "Save"}</button>
          <button type="button" onClick={onClose}>Cancel</button>
        </div>
      </form>
    </Drawer>
  );
}
