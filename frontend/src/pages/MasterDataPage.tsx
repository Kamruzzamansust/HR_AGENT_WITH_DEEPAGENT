import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, isoDay } from "../format";
import type { MasterData, Me } from "../types";

type Dept = MasterData["departments"][number];
type Desig = MasterData["designations"][number];
type Shift = MasterData["shifts"][number];

/** A save that refreshes the lists and reports its own error. */
function useSave<T>(fn: (v: T) => Promise<unknown>, done: () => void) {
  const qc = useQueryClient();
  return useMutation({ mutationFn: fn, onSuccess: () => { qc.invalidateQueries({ queryKey: ["masterdata"] }); done(); } });
}

export default function MasterDataPage({ user }: { user: Me }) {
  const manage = user.permissions.includes("masterdata.manage");
  const q = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  if (q.isPending) return <div className="page"><p className="muted">Loading…</p></div>;
  if (q.isError) return <div className="page"><p className="error">{errorText(q.error)}</p></div>;
  return (
    <div className="page">
      <h2>Master data</h2>
      <Departments rows={q.data.departments} manage={manage} />
      <Designations rows={q.data.designations} departments={q.data.departments} manage={manage} />
      <Shifts rows={q.data.shifts} manage={manage} />
      <Holidays rows={q.data.holidays} manage={manage} />
      <Skills rows={q.data.skills} manage={manage} />
    </div>
  );
}

function Departments({ rows, manage }: { rows: Dept[]; manage: boolean }) {
  const blank = { id: null as number | null, code: "", name: "" };
  const [f, setF] = useState(blank);
  const save = useSave(() => api.saveDepartment(f.id, { code: f.code, name: f.name }), () => setF(blank));
  return (
    <section>
      <h3>Departments</h3>
      <table className="grid"><thead><tr><th>Code</th><th>Name</th>{manage && <th></th>}</tr></thead>
        <tbody>{rows.map((x) => (
          <tr key={x.id}><td>{x.code}</td><td>{x.name}</td>{manage && <td><button onClick={() => setF({ id: x.id, code: x.code, name: x.name })}>Edit</button></td>}</tr>
        ))}</tbody></table>
      {manage && (
        <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
          <label>Code<input required minLength={2} maxLength={10} pattern="[A-Za-z0-9_\-]+" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></label>
          <label>Name<input required minLength={2} maxLength={80} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <FormButtons editing={f.id !== null} busy={save.isPending} what="department" onCancel={() => setF(blank)} />
          {save.isError && <p className="error wide">{errorText(save.error)}</p>}
        </form>
      )}
    </section>
  );
}

function Designations({ rows, departments, manage }: { rows: Desig[]; departments: Dept[]; manage: boolean }) {
  const blank = { id: null as number | null, title: "", department_code: "", level: 1, gross_min: 0, gross_max: 0 };
  const [f, setF] = useState(blank);
  const save = useSave(() => api.saveDesignation(f.id, { title: f.title, department_code: f.department_code || null, level: f.level, gross_min: f.gross_min, gross_max: f.gross_max }), () => setF(blank));
  const num = (v: string) => Number(v) || 0;
  return (
    <section>
      <h3>Designations</h3>
      <table className="grid"><thead><tr><th>Title</th><th>Department</th><th>Level</th>{manage && <><th>Pay band (gross)</th><th></th></>}</tr></thead>
        <tbody>{rows.map((x) => (
          <tr key={x.id}><td>{x.title}</td><td>{x.department_code ?? "All"}</td><td>{x.level}</td>
            {manage && <><td>{x.gross_min?.toLocaleString()} – {x.gross_max?.toLocaleString()}</td>
              <td><button onClick={() => setF({ id: x.id, title: x.title, department_code: x.department_code ?? "", level: x.level, gross_min: x.gross_min ?? 0, gross_max: x.gross_max ?? 0 })}>Edit</button></td></>}</tr>
        ))}</tbody></table>
      {manage && (
        <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
          <label>Title<input required minLength={2} maxLength={80} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></label>
          <label>Department
            <select value={f.department_code} onChange={(e) => setF({ ...f, department_code: e.target.value })}>
              <option value="">All departments</option>{departments.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}
            </select>
          </label>
          <label>Level (1 staff to 5 CEO)<input required type="number" min={1} max={5} value={f.level} onChange={(e) => setF({ ...f, level: num(e.target.value) })} /></label>
          <label>Minimum gross<input required type="number" min={0} value={f.gross_min} onChange={(e) => setF({ ...f, gross_min: num(e.target.value) })} /></label>
          <label>Maximum gross<input required type="number" min={f.gross_min} value={f.gross_max} onChange={(e) => setF({ ...f, gross_max: num(e.target.value) })} /></label>
          <FormButtons editing={f.id !== null} busy={save.isPending} what="designation" onCancel={() => setF(blank)} />
          {save.isError && <p className="error wide">{errorText(save.error)}</p>}
        </form>
      )}
    </section>
  );
}

function Shifts({ rows, manage }: { rows: Shift[]; manage: boolean }) {
  const blank = { id: null as number | null, name: "", start_time: "09:00", end_time: "18:00" };
  const [f, setF] = useState(blank);
  const save = useSave(() => api.saveShift(f.id, { name: f.name, start_time: f.start_time, end_time: f.end_time }), () => setF(blank));
  return (
    <section>
      <h3>Shifts</h3>
      <table className="grid"><thead><tr><th>Name</th><th>Start</th><th>End</th>{manage && <th></th>}</tr></thead>
        <tbody>{rows.map((x) => (
          <tr key={x.id}><td>{x.name}</td><td>{x.start_time}</td><td>{x.end_time}</td>
            {manage && <td><button onClick={() => setF({ id: x.id, name: x.name, start_time: x.start_time, end_time: x.end_time })}>Edit</button></td>}</tr>
        ))}</tbody></table>
      {manage && (
        <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
          <label>Name<input required minLength={2} maxLength={40} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <label>Start<input required type="time" value={f.start_time} onChange={(e) => setF({ ...f, start_time: e.target.value })} /></label>
          <label>End<input required type="time" value={f.end_time} onChange={(e) => setF({ ...f, end_time: e.target.value })} /></label>
          <FormButtons editing={f.id !== null} busy={save.isPending} what="shift" onCancel={() => setF(blank)} />
          {save.isError && <p className="error wide">{errorText(save.error)}</p>}
        </form>
      )}
    </section>
  );
}

function Holidays({ rows, manage }: { rows: MasterData["holidays"]; manage: boolean }) {
  const [f, setF] = useState({ day: "", name: "" });
  const add = useSave(() => api.addHoliday(f.day, f.name), () => setF({ day: "", name: "" }));
  const remove = useSave(api.removeHoliday, () => {});
  const today = isoDay(new Date());
  return (
    <section>
      <h3>Holidays this year and later</h3>
      <table className="grid"><thead><tr><th>Date</th><th>Name</th>{manage && <th></th>}</tr></thead>
        <tbody>{rows.map((x) => (
          <tr key={x.date}><td>{x.date}</td><td>{x.name}</td>
            {manage && <td>{x.date > today && <button disabled={remove.isPending} onClick={() => remove.mutate(x.date)}>Remove</button>}</td>}</tr>
        ))}</tbody></table>
      {remove.isError && <p className="error">{errorText(remove.error)}</p>}
      {manage && (
        <form className="form" onSubmit={(e) => { e.preventDefault(); add.mutate(undefined); }}>
          <label>Date<input required type="date" min={today} value={f.day} onChange={(e) => setF({ ...f, day: e.target.value })} /></label>
          <label>Name<input required minLength={2} maxLength={80} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <div className="buttons"><button disabled={add.isPending}>Add holiday</button></div>
          {add.isError && <p className="error wide">{errorText(add.error)}</p>}
        </form>
      )}
    </section>
  );
}

/** Vacancies may require only these skills: CV screening matches their exact names. Skills are never removed. */
function Skills({ rows, manage }: { rows: MasterData["skills"]; manage: boolean }) {
  const [f, setF] = useState({ name: "", category: "tech" });
  const add = useSave(() => api.addSkill(f.name.trim(), f.category.trim()), () => setF({ ...f, name: "" }));
  const categories = [...new Set(rows.map((x) => x.category))];
  return (
    <section>
      <h3>Skills</h3>
      <dl className="facts">{categories.map((c) => (
        <div key={c}><dt>{c}</dt><dd>{rows.filter((x) => x.category === c).map((x) => x.name).join(", ")}</dd></div>
      ))}</dl>
      {manage && (
        <form className="form" onSubmit={(e) => { e.preventDefault(); add.mutate(undefined); }}>
          <label>Skill<input required maxLength={60} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <label>Category<input required minLength={2} maxLength={30} list="skill-categories" value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })} /></label>
          <datalist id="skill-categories">{categories.map((c) => <option key={c} value={c} />)}</datalist>
          <div className="buttons"><button disabled={add.isPending}>Add skill</button></div>
          {add.isError && <p className="error wide">{errorText(add.error)}</p>}
        </form>
      )}
    </section>
  );
}

function FormButtons({ editing, busy, what, onCancel }: { editing: boolean; busy: boolean; what: string; onCancel: () => void }) {
  return (
    <div className="buttons">
      <button className="primary" disabled={busy}>{editing ? `Save ${what}` : `Add ${what}`}</button>
      {editing && <button type="button" onClick={onCancel}>Cancel</button>}
    </div>
  );
}
