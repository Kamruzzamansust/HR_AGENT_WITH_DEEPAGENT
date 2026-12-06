import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, isoDay } from "../format";
import type { MasterData, Me } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

type Dept = MasterData["departments"][number];
type Desig = MasterData["designations"][number];
type Shift = MasterData["shifts"][number];

/** A save that refreshes the lists and reports its own error. */
function useSave<T>(fn: (v: T) => Promise<unknown>, done: () => void) {
  const qc = useQueryClient();
  return useMutation({ mutationFn: fn, onSuccess: () => { qc.invalidateQueries({ queryKey: ["masterdata"] }); done(); } });
}

const TABS: Tab[] = [
  { id: "departments", label: "Departments" }, { id: "designations", label: "Designations" }, { id: "shifts", label: "Shifts" },
  { id: "holidays", label: "Holidays" }, { id: "skills", label: "Skills" },
];

export default function MasterDataPage({ user }: { user: Me }) {
  const manage = user.permissions.includes("masterdata.manage");
  const q = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const [tab, setTab] = useTab(TABS.map((t) => t.id));
  const [done, setDone] = useState("");
  const header = <PageHeader title="Master data" description="Departments, designations, shifts, holidays and skills used across the system." />;
  if (q.isPending) return <div className="page">{header}<Loading /></div>;
  if (q.isError) return <div className="page">{header}<p className="error" role="alert">{errorText(q.error)}</p></div>;
  const props = { manage, onDone: setDone };
  return (
    <div className="page">
      {header}
      {done && <p className="ui-callout info" role="status">{done}</p>}
      <Tabs tabs={TABS} active={tab} onChange={(id) => { setDone(""); setTab(id); }} label="Master data">
        {tab === "departments" && <Departments rows={q.data.departments} {...props} />}
        {tab === "designations" && <Designations rows={q.data.designations} departments={q.data.departments} {...props} />}
        {tab === "shifts" && <Shifts rows={q.data.shifts} {...props} />}
        {tab === "holidays" && <Holidays rows={q.data.holidays} {...props} />}
        {tab === "skills" && <Skills rows={q.data.skills} {...props} />}
      </Tabs>
    </div>
  );
}

interface SectionProps { manage: boolean; onDone: (msg: string) => void }

/** The section heading with its add button on the right (only for people who may change master data). */
function Head({ title, add, manage, onAdd }: { title: string; add: string; manage: boolean; onAdd: () => void }) {
  return (
    <div className="row-head">
      <h3>{title}</h3>
      {manage && <button className="primary" onClick={onAdd}>{add}</button>}
    </div>
  );
}

const ActionsHead = () => <th><span className="sr-only">Actions</span></th>;

function Departments({ rows, manage, onDone }: { rows: Dept[] } & SectionProps) {
  const blank = { id: null as number | null, code: "", name: "" };
  const [f, setF] = useState(blank);
  const [open, setOpen] = useState(false);
  const save = useSave(() => api.saveDepartment(f.id, { code: f.code, name: f.name }), () => {
    onDone(`Department ${f.name} ${f.id === null ? "added" : "saved"}.`); setOpen(false); setF(blank);
  });
  const edit = (v: typeof blank) => { save.reset(); onDone(""); setF(v); setOpen(true); };
  return (
    <section>
      <Head title="Departments" add="Add a department" manage={manage} onAdd={() => edit(blank)} />
      {rows.length === 0 ? <EmptyState title="No departments yet" /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Code</th><th>Name</th>{manage && <ActionsHead />}</tr></thead>
          <tbody>{rows.map((x) => (
            <tr key={x.id}><td>{x.code}</td><td>{x.name}</td>
              {manage && <td className="actions"><button aria-label={`Edit ${x.name}`} onClick={() => edit({ id: x.id, code: x.code, name: x.name })}>Edit</button></td>}</tr>
          ))}</tbody></table></div>
      )}
      <Drawer open={open} title={f.id === null ? "Add a department" : "Edit department"} onClose={() => setOpen(false)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
          <label>Code<input required minLength={2} maxLength={10} pattern="[A-Za-z0-9_\-]+" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></label>
          <label>Name<input required minLength={2} maxLength={80} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <FormButtons editing={f.id !== null} busy={save.isPending} what="department" onCancel={() => setOpen(false)} />
          {save.isError && <p className="error wide" role="alert">{errorText(save.error)}</p>}
        </form>
      </Drawer>
    </section>
  );
}

function Designations({ rows, departments, manage, onDone }: { rows: Desig[]; departments: Dept[] } & SectionProps) {
  const blank = { id: null as number | null, title: "", department_code: "", level: 1, gross_min: 0, gross_max: 0 };
  const [f, setF] = useState(blank);
  const [open, setOpen] = useState(false);
  const save = useSave(() => api.saveDesignation(f.id, { title: f.title, department_code: f.department_code || null, level: f.level, gross_min: f.gross_min, gross_max: f.gross_max }), () => {
    onDone(`Designation ${f.title} ${f.id === null ? "added" : "saved"}.`); setOpen(false); setF(blank);
  });
  const edit = (v: typeof blank) => { save.reset(); onDone(""); setF(v); setOpen(true); };
  const num = (v: string) => Number(v) || 0;
  return (
    <section>
      <Head title="Designations" add="Add a designation" manage={manage} onAdd={() => edit(blank)} />
      {rows.length === 0 ? <EmptyState title="No designations yet" /> : (
        <div className="table-wrap"><table className="grid">
          <thead><tr><th>Title</th><th>Department</th><th className="num">Level</th>{manage && <><th className="num">Minimum gross</th><th className="num">Maximum gross</th><ActionsHead /></>}</tr></thead>
          <tbody>{rows.map((x) => (
            <tr key={x.id}><td>{x.title}</td><td>{x.department_code ?? "All"}</td><td className="num">{x.level}</td>
              {manage && <><td className="num">{x.gross_min?.toLocaleString()}</td><td className="num">{x.gross_max?.toLocaleString()}</td>
                <td className="actions"><button aria-label={`Edit ${x.title}`} onClick={() => edit({ id: x.id, title: x.title, department_code: x.department_code ?? "", level: x.level, gross_min: x.gross_min ?? 0, gross_max: x.gross_max ?? 0 })}>Edit</button></td></>}</tr>
          ))}</tbody></table></div>
      )}
      <Drawer open={open} title={f.id === null ? "Add a designation" : "Edit designation"} onClose={() => setOpen(false)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
          <label>Title<input required minLength={2} maxLength={80} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></label>
          <label>Department
            <select value={f.department_code} onChange={(e) => setF({ ...f, department_code: e.target.value })}>
              <option value="">All departments</option>{departments.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}
            </select>
          </label>
          <label>Level (1 staff to 5 CEO)<input required type="number" min={1} max={5} value={f.level} onChange={(e) => setF({ ...f, level: num(e.target.value) })} /></label>
          <label>Minimum gross (BDT)<input required type="number" min={0} value={f.gross_min} onChange={(e) => setF({ ...f, gross_min: num(e.target.value) })} /></label>
          <label>Maximum gross (BDT)<input required type="number" min={f.gross_min} value={f.gross_max} onChange={(e) => setF({ ...f, gross_max: num(e.target.value) })} /></label>
          <FormButtons editing={f.id !== null} busy={save.isPending} what="designation" onCancel={() => setOpen(false)} />
          {save.isError && <p className="error wide" role="alert">{errorText(save.error)}</p>}
        </form>
      </Drawer>
    </section>
  );
}

function Shifts({ rows, manage, onDone }: { rows: Shift[] } & SectionProps) {
  const blank = { id: null as number | null, name: "", start_time: "09:00", end_time: "18:00" };
  const [f, setF] = useState(blank);
  const [open, setOpen] = useState(false);
  const save = useSave(() => api.saveShift(f.id, { name: f.name, start_time: f.start_time, end_time: f.end_time }), () => {
    onDone(`Shift ${f.name} ${f.id === null ? "added" : "saved"}.`); setOpen(false); setF(blank);
  });
  const edit = (v: typeof blank) => { save.reset(); onDone(""); setF(v); setOpen(true); };
  return (
    <section>
      <Head title="Shifts" add="Add a shift" manage={manage} onAdd={() => edit(blank)} />
      {rows.length === 0 ? <EmptyState title="No shifts yet" /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Name</th><th>Start</th><th>End</th>{manage && <ActionsHead />}</tr></thead>
          <tbody>{rows.map((x) => (
            <tr key={x.id}><td>{x.name}</td><td className="ui-num">{x.start_time}</td><td className="ui-num">{x.end_time}</td>
              {manage && <td className="actions"><button aria-label={`Edit ${x.name}`} onClick={() => edit({ id: x.id, name: x.name, start_time: x.start_time, end_time: x.end_time })}>Edit</button></td>}</tr>
          ))}</tbody></table></div>
      )}
      <Drawer open={open} title={f.id === null ? "Add a shift" : "Edit shift"} onClose={() => setOpen(false)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
          <label>Name<input required minLength={2} maxLength={40} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <label>Start<input required type="time" value={f.start_time} onChange={(e) => setF({ ...f, start_time: e.target.value })} /></label>
          <label>End<input required type="time" value={f.end_time} onChange={(e) => setF({ ...f, end_time: e.target.value })} /></label>
          <FormButtons editing={f.id !== null} busy={save.isPending} what="shift" onCancel={() => setOpen(false)} />
          {save.isError && <p className="error wide" role="alert">{errorText(save.error)}</p>}
        </form>
      </Drawer>
    </section>
  );
}

function Holidays({ rows, manage, onDone }: { rows: MasterData["holidays"] } & SectionProps) {
  const [f, setF] = useState({ day: "", name: "" });
  const [open, setOpen] = useState(false);
  const add = useSave(() => api.addHoliday(f.day, f.name), () => { onDone(`Holiday ${f.name} on ${f.day} added.`); setOpen(false); setF({ day: "", name: "" }); });
  const remove = useSave(api.removeHoliday, () => {});
  const today = isoDay(new Date());
  return (
    <section>
      <Head title="Holidays this year and later" add="Add a holiday" manage={manage} onAdd={() => { add.reset(); onDone(""); setOpen(true); }} />
      {remove.isError && <p className="error" role="alert">{errorText(remove.error)}</p>}
      {rows.length === 0 ? <EmptyState title="No holidays set" /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Date</th><th>Name</th>{manage && <ActionsHead />}</tr></thead>
          <tbody>{rows.map((x) => (
            <tr key={x.date}><td className="ui-num">{x.date}</td><td>{x.name}</td>
              {manage && <td className="actions">{x.date > today && <button disabled={remove.isPending} aria-label={`Remove ${x.name}`} onClick={() => remove.mutate(x.date)}>Remove</button>}</td>}</tr>
          ))}</tbody></table></div>
      )}
      <Drawer open={open} title="Add a holiday" onClose={() => setOpen(false)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); add.mutate(undefined); }}>
          <label>Date<input required type="date" min={today} value={f.day} onChange={(e) => setF({ ...f, day: e.target.value })} /></label>
          <label>Name<input required minLength={2} maxLength={80} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <div className="buttons"><button className="primary" disabled={add.isPending}>Add holiday</button><button type="button" onClick={() => setOpen(false)}>Cancel</button></div>
          {add.isError && <p className="error wide" role="alert">{errorText(add.error)}</p>}
        </form>
      </Drawer>
    </section>
  );
}

/** Vacancies may require only these skills: CV screening matches their exact names. Skills are never removed. */
function Skills({ rows, manage, onDone }: { rows: MasterData["skills"] } & SectionProps) {
  const [f, setF] = useState({ name: "", category: "tech" });
  const [open, setOpen] = useState(false);
  const add = useSave(() => api.addSkill(f.name.trim(), f.category.trim()), () => { onDone(`Skill ${f.name.trim()} added.`); setOpen(false); setF({ ...f, name: "" }); });
  const categories = [...new Set(rows.map((x) => x.category))];
  return (
    <section>
      <Head title="Skills" add="Add a skill" manage={manage} onAdd={() => { add.reset(); onDone(""); setOpen(true); }} />
      <p className="ui-help">Vacancies may require only these skills; CV screening matches their exact names. Skills are never removed.</p>
      {rows.length === 0 ? <EmptyState title="No skills yet" /> : (
        <dl className="facts">{categories.map((c) => (
          <div key={c}><dt>{c}</dt><dd>{rows.filter((x) => x.category === c).map((x) => x.name).join(", ")}</dd></div>
        ))}</dl>
      )}
      <Drawer open={open} title="Add a skill" onClose={() => setOpen(false)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); add.mutate(undefined); }}>
          <label>Skill<input required maxLength={60} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <label>Category<input required minLength={2} maxLength={30} list="skill-categories" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })} /></label>
          <datalist id="skill-categories">{categories.map((c) => <option key={c} value={c} />)}</datalist>
          <div className="buttons"><button className="primary" disabled={add.isPending}>Add skill</button><button type="button" onClick={() => setOpen(false)}>Cancel</button></div>
          {add.isError && <p className="error wide" role="alert">{errorText(add.error)}</p>}
        </form>
      </Drawer>
    </section>
  );
}

function FormButtons({ editing, busy, what, onCancel }: { editing: boolean; busy: boolean; what: string; onCancel: () => void }) {
  return (
    <div className="buttons">
      <button className="primary" disabled={busy}>{editing ? `Save ${what}` : `Add ${what}`}</button>
      <button type="button" onClick={onCancel}>Cancel</button>
    </div>
  );
}
