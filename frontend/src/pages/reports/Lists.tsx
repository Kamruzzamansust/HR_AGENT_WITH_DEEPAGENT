import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../../api";
import DataTable from "../../components/ui/DataTable";
import Drawer from "../../components/ui/Drawer";
import EmptyState from "../../components/ui/EmptyState";
import StatusBadge from "../../components/ui/StatusBadge";
import { errorText, when } from "../../format";
import { dayChoices, lastRunBadge, scheduleText, shareText } from "../../reports";
import type { ExportFormat, Frequency, LibraryReport, ReportSchedule, SavedReport } from "../../types";
import { Result, SaveDrawer, useExport, type Ran } from "./Runner";

const FORMATS: ExportFormat[] = ["csv", "xlsx", "pdf"];

/** Saved reports: your own (edit, delete, schedule) and those shared with your role (run and export only). */
export function SavedTab({ library }: { library: LibraryReport[] }) {
  const qc = useQueryClient();
  const saved = useQuery({ queryKey: ["reports", "saved"], queryFn: api.savedReports });
  const schedules = useQuery({ queryKey: ["reports", "schedules"], queryFn: api.reportSchedules });
  const [drawer, setDrawer] = useState<{ kind: "edit" | "export" | "schedule"; report: SavedReport } | null>(null);
  const [confirm, setConfirm] = useState<number | null>(null);
  const [running, setRunning] = useState<SavedReport | null>(null);
  const run = useMutation({ mutationFn: (r: SavedReport) => api.runReport(r.report_key, r.spec) });
  const remove = useMutation({
    mutationFn: (id: number) => api.deleteSavedReport(id),
    onSuccess: (_, id) => { setConfirm(null); if (running?.id === id) setRunning(null); qc.invalidateQueries({ queryKey: ["reports"] }); },
  });
  const titleOf = (key: string | null) => (key ? library.find((l) => l.key === key)?.title ?? key : "Custom (builder)");
  const close = () => setDrawer(null);

  if (saved.isError) return <p className="error" role="alert">{errorText(saved.error)}</p>;
  return (
    <>
      <DataTable
        rows={saved.data} loading={saved.isPending} rowKey={(r) => r.id} caption="Saved reports"
        empty={<EmptyState title="No saved reports yet">Run a library report or build one, then choose Save.</EmptyState>}
        columns={[
          { key: "name", header: "Name", wrap: true, cell: (r) => (
            <>{r.name}<br /><span className="ui-help">{r.mine ? shareText(r.shared_role) : `Shared by ${r.owner ?? "a colleague"}`}</span>
              {!r.runnable && <><br /><span className="ui-help">Your role can no longer run this report.</span></>}</>) },
          { key: "report", header: "Report", cell: (r) => titleOf(r.report_key) },
          { key: "updated", header: "Updated", numeric: true, cell: (r) => when(r.updated_at) },
          { key: "schedule", header: "Schedule", cell: (r) => {
            const s = schedules.data?.find((x) => x.id === r.schedule_id);
            return s ? <StatusBadge tone={s.active ? "good" : "warn"}>{s.active ? scheduleText(s.frequency, s.day) : "Paused"}</StatusBadge> : <span className="ui-help">None</span>;
          } },
          { key: "actions", header: "Actions", cell: (r) => confirm === r.id ? (
            <div className="ui-actions" role="group" aria-label={`Delete ${r.name}?`}>
              <span>Delete this report?</span>
              <button className="primary" disabled={remove.isPending} onClick={() => remove.mutate(r.id)}>Delete</button>
              <button onClick={() => setConfirm(null)}>Keep</button>
            </div>
          ) : (
            <div className="ui-actions">
              <button disabled={!r.runnable || run.isPending} onClick={() => { setRunning(r); run.mutate(r); }}>Run</button>
              <button disabled={!r.runnable} onClick={() => setDrawer({ kind: "export", report: r })}>Export</button>
              {r.mine && <button onClick={() => setDrawer({ kind: "edit", report: r })}>Edit</button>}
              {r.mine && <button disabled={!r.runnable && !r.schedule_id} onClick={() => setDrawer({ kind: "schedule", report: r })} aria-label={`Schedule ${r.name}`}>Schedule</button>}
              {r.mine && <button onClick={() => setConfirm(r.id)} aria-label={`Delete ${r.name}`}>Delete</button>}
            </div>
          ) },
        ]}
      />
      {remove.isError && <p className="error" role="alert">{errorText(remove.error)}</p>}
      {run.isError && <p className="error" role="alert">{errorText(run.error)}</p>}
      {run.isPending && <p className="ui-help" role="status">Running {running?.name}…</p>}
      {run.data && running && !run.isPending && <Result result={run.data} ran={{ reportKey: running.report_key, spec: running.spec }} canSave={false} />}

      {drawer?.kind === "edit" && (
        <SaveDrawer key={drawer.report.id} open onClose={close} ran={{ reportKey: drawer.report.report_key, spec: drawer.report.spec }}
          savedId={drawer.report.id} initial={{ name: drawer.report.name, shared_role: drawer.report.shared_role }} />
      )}
      {drawer?.kind === "export" && <ExportDrawer report={drawer.report} onClose={close} />}
      {drawer?.kind === "schedule" && (
        <ScheduleDrawer report={drawer.report} schedule={schedules.data?.find((s) => s.id === drawer.report.schedule_id)} onClose={close} />
      )}
    </>
  );
}

function ExportDrawer({ report, onClose }: { report: SavedReport; onClose: () => void }) {
  const [format, setFormat] = useState<ExportFormat>("xlsx");
  const exp = useExport();
  const ran: Ran = { reportKey: report.report_key, spec: report.spec };
  return (
    <Drawer open onClose={onClose} title={`Export ${report.name}`}>
      <form className="ui-tabpanel" onSubmit={(e) => { e.preventDefault(); exp.mutate({ ...ran, format }, { onSuccess: onClose }); }}>
        <FormatSelect value={format} onChange={setFormat} />
        <p className="ui-help">The file downloads now and stays in My files for 30 days.</p>
        {exp.isError && <p className="error" role="alert">{errorText(exp.error)}</p>}
        <div className="ui-actions">
          <button className="primary" disabled={exp.isPending}>{exp.isPending ? "Exporting…" : "Export"}</button>
          <button type="button" onClick={onClose}>Cancel</button>
        </div>
      </form>
    </Drawer>
  );
}

function FormatSelect({ value, onChange }: { value: ExportFormat; onChange: (f: ExportFormat) => void }) {
  return (
    <label>Format
      <select value={value} onChange={(e) => onChange(e.target.value as ExportFormat)}>
        {FORMATS.map((f) => <option key={f} value={f}>{f.toUpperCase()}</option>)}
      </select>
    </label>
  );
}

/** One schedule per saved report: shows it when it exists, otherwise a form to add it. */
function ScheduleDrawer({ report, schedule, onClose }: { report: SavedReport; schedule?: ReportSchedule; onClose: () => void }) {
  const qc = useQueryClient();
  const [frequency, setFrequency] = useState<Frequency>("monthly");
  const [day, setDay] = useState(1);
  const [format, setFormat] = useState<ExportFormat>("xlsx");
  const add = useMutation({
    mutationFn: () => api.scheduleReport({ saved_report_id: report.id, frequency, day, format }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["reports"] }); onClose(); },
  });
  return (
    <Drawer open onClose={onClose} title={`Schedule ${report.name}`}>
      {report.schedule_id ? (
        schedule ? (
          <div className="ui-tabpanel">
            <p><StatusBadge tone={schedule.active ? "good" : "warn"}>{schedule.active ? "Active" : "Paused"}</StatusBadge></p>
            <dl className="facts">
              <div><dt>When</dt><dd>{scheduleText(schedule.frequency, schedule.day)}</dd></div>
              <div><dt>Format</dt><dd>{schedule.format.toUpperCase()}</dd></div>
              <div><dt>Next run</dt><dd className="ui-num">{schedule.active ? schedule.next_run_on : "Paused"}</dd></div>
              <div><dt>Last run</dt><dd className="ui-num">{schedule.last_run_at ? when(schedule.last_run_at) : "Not yet"}</dd></div>
            </dl>
            <ScheduleButtons schedule={schedule} />
            <p className="ui-help">A report has one schedule. Remove it to set a different one.</p>
          </div>
        ) : <p className="ui-help">This report has a schedule; see the Schedules tab.</p>
      ) : (
        <form className="ui-tabpanel" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
          <label>Frequency
            <select value={frequency} onChange={(e) => { const f = e.target.value as Frequency; setFrequency(f); setDay(f === "weekly" ? 0 : 1); }}>
              <option value="weekly">Weekly</option><option value="monthly">Monthly</option>
            </select>
          </label>
          <label>{frequency === "weekly" ? "Day of the week" : "Day of the month"}
            <select value={day} onChange={(e) => setDay(Number(e.target.value))}>
              {dayChoices(frequency).map(([v, t]) => <option key={v} value={v}>{t}</option>)}
            </select>
          </label>
          <FormatSelect value={format} onChange={setFormat} />
          <p className="ui-help">The file is made on that day and appears in My files (only for you).</p>
          {add.isError && <p className="error" role="alert">{errorText(add.error)}</p>}
          <div className="ui-actions">
            <button className="primary" disabled={add.isPending}>{add.isPending ? "Saving…" : "Add schedule"}</button>
            <button type="button" onClick={onClose}>Cancel</button>
          </div>
        </form>
      )}
    </Drawer>
  );
}

/** Pause or resume, and remove (asks first). */
function ScheduleButtons({ schedule }: { schedule: ReportSchedule }) {
  const qc = useQueryClient();
  const [confirm, setConfirm] = useState(false);
  const change = useMutation({
    mutationFn: (c: { active?: boolean; remove?: boolean }) => api.changeSchedule(schedule.id, c),
    onSuccess: () => { setConfirm(false); qc.invalidateQueries({ queryKey: ["reports"] }); },
  });
  return (
    <div className="ui-actions">
      {confirm ? (
        <>
          <span>Remove this schedule?</span>
          <button className="primary" disabled={change.isPending} onClick={() => change.mutate({ remove: true })}>Remove</button>
          <button onClick={() => setConfirm(false)}>Keep</button>
        </>
      ) : (
        <>
          <button disabled={change.isPending} aria-pressed={!schedule.active} onClick={() => change.mutate({ active: !schedule.active })}>
            {schedule.active ? "Pause" : "Resume"}
          </button>
          <button disabled={change.isPending} onClick={() => setConfirm(true)} aria-label={`Remove schedule for ${schedule.name}`}>Remove</button>
        </>
      )}
      {change.isError && <span className="error" role="alert">{errorText(change.error)}</span>}
    </div>
  );
}

/** Your exports (on demand and scheduled). Files are yours alone and removed after 30 days. */
export function FilesTab() {
  const files = useQuery({ queryKey: ["reports", "exports"], queryFn: api.myExports });
  const download = useMutation({ mutationFn: api.downloadExport });
  return (
    <>
      <p className="ui-help">Only you can download these files. They are removed after 30 days.</p>
      {files.isError ? <p className="error" role="alert">{errorText(files.error)}</p> : (
        <DataTable
          rows={files.data} loading={files.isPending} rowKey={(f) => f.id} caption="My files"
          empty={<EmptyState title="No files yet">Exports you make, and files from your schedules, appear here.</EmptyState>}
          columns={[
            { key: "title", header: "Report", wrap: true, cell: (f) => <>{f.title}<br /><span className="ui-help">{f.file_name}</span></> },
            { key: "format", header: "Format", cell: (f) => f.format.toUpperCase() },
            { key: "rows", header: "Rows", numeric: true, cell: (f) => f.rows.toLocaleString("en-BD") },
            { key: "created", header: "Created", numeric: true, cell: (f) => when(f.created_at) },
            { key: "source", header: "Source", cell: (f) => <StatusBadge>{f.scheduled ? "Scheduled" : "On demand"}</StatusBadge> },
            { key: "dl", header: "Actions", cell: (f) => (
              <div className="ui-actions"><button disabled={download.isPending} onClick={() => download.mutate(f)} aria-label={`Download ${f.file_name}`}>Download</button></div>) },
          ]}
        />
      )}
      {download.isError && <p className="error" role="alert">{errorText(download.error)}</p>}
    </>
  );
}

export function SchedulesTab() {
  const schedules = useQuery({ queryKey: ["reports", "schedules"], queryFn: api.reportSchedules });
  if (schedules.isError) return <p className="error" role="alert">{errorText(schedules.error)}</p>;
  return (
    <DataTable
      rows={schedules.data} loading={schedules.isPending} rowKey={(s) => s.id} caption="Scheduled reports"
      empty={<EmptyState title="No schedules">Open a saved report and choose Schedule.</EmptyState>}
      columns={[
        { key: "name", header: "Report", wrap: true, cell: (s) => s.name },
        { key: "when", header: "When", cell: (s) => <>{scheduleText(s.frequency, s.day)} <span className="ui-help">({s.format.toUpperCase()})</span></> },
        { key: "next", header: "Next run", numeric: true, cell: (s) => (s.active ? s.next_run_on : "—") },
        { key: "last", header: "Last run", wrap: true, cell: (s) => {
          const b = lastRunBadge(s.last_status);
          return <>{s.last_run_at && <span className="ui-num">{when(s.last_run_at)} </span>}<StatusBadge tone={b.tone}>{b.text}</StatusBadge></>;
        } },
        { key: "status", header: "Status", cell: (s) => <StatusBadge tone={s.active ? "good" : "warn"}>{s.active ? "Active" : "Paused"}</StatusBadge> },
        { key: "actions", header: "Actions", cell: (s) => <ScheduleButtons schedule={s} /> },
      ]}
    />
  );
}
