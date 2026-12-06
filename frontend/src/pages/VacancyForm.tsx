import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText } from "../format";
import type { VacancyDetail, VacancyIn } from "../types";

/** Open a vacancy, or change one. Skills must be on the skills list (screening matches those names). Sits in a drawer; onSaved (optional) gets the vacancy code. */
export default function VacancyForm({ existing, onDone, onSaved }: { existing?: VacancyDetail; onDone: () => void; onSaved?: (code: string) => void }) {
  const qc = useQueryClient();
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const [f, setF] = useState<VacancyIn & { skills: string }>({
    title: existing?.title ?? "", department_code: existing?.department_code ?? "", hiring_manager_code: existing?.hiring_manager_code ?? "",
    openings: existing?.openings ?? 1, status: existing?.status ?? "open", required_skills: [], skills: existing?.required_skills.join(", ") ?? "",
    min_experience_years: existing?.min_experience_years ?? 0, salary_min: existing?.salary_min ?? 0, salary_max: existing?.salary_max ?? 0,
  });
  const save = useMutation({
    mutationFn: () => api.saveVacancy({ ...f, required_skills: f.skills.split(",").map((s) => s.trim()).filter(Boolean) }, existing?.code),
    onSuccess: (r) => { qc.invalidateQueries({ queryKey: ["vacancies"] }); qc.invalidateQueries({ queryKey: ["vacancy"] }); onSaved?.(r.code); onDone(); },
  });
  const num = (v: string) => Number(v) || 0;
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <label>Title<input required minLength={2} maxLength={80} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></label>
      <label>Department<select required value={f.department_code} onChange={(e) => setF({ ...f, department_code: e.target.value })}>
        <option value="">Choose…</option>{lists.data?.departments.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}</select></label>
      <label>Hiring manager's code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={f.hiring_manager_code} onChange={(e) => setF({ ...f, hiring_manager_code: e.target.value.trim().toUpperCase() })} /></label>
      <label>Openings<input required type="number" min={1} max={100} value={f.openings} onChange={(e) => setF({ ...f, openings: num(e.target.value) })} /></label>
      <label>Status<select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}><option value="open">Open</option><option value="on_hold">On hold</option><option value="closed">Closed</option></select></label>
      <label className="wide">Required skills, comma separated (from the skills list in Master data)<input required value={f.skills} placeholder="Python, FastAPI, PostgreSQL" onChange={(e) => setF({ ...f, skills: e.target.value })} /></label>
      {lists.data && <p className="ui-help wide">Known skills: {lists.data.skills.map((s) => s.name).join(", ")}</p>}
      <label>Minimum years of experience<input required type="number" min={0} max={40} value={f.min_experience_years} onChange={(e) => setF({ ...f, min_experience_years: num(e.target.value) })} /></label>
      <label>Salary from (gross)<input required type="number" min={0} value={f.salary_min} onChange={(e) => setF({ ...f, salary_min: num(e.target.value) })} /></label>
      <label>Salary to (gross)<input required type="number" min={f.salary_min} value={f.salary_max} onChange={(e) => setF({ ...f, salary_max: num(e.target.value) })} /></label>
      <div className="buttons"><button className="primary" disabled={save.isPending}>{existing ? "Save changes" : "Open the vacancy"}</button><button type="button" onClick={onDone}>Cancel</button></div>
      {save.isError && <p className="error wide" role="alert">{errorText(save.error)}</p>}
    </form>
  );
}
