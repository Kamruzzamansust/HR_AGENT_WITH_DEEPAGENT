import { useEffect, useState } from "react";
import * as api from "../api";
import type { CareersVacancy } from "../types";
import Loading from "./ui/Loading";

const MAX_CV = 5 * 1024 * 1024;
const friendly = (e: unknown) =>
  e instanceof api.ApiError && e.status === 429 ? "Too many attempts from this connection. Please try again later."
  : e instanceof api.ApiError && (e.status === 422 || e.status === 404 || e.status === 503) ? e.message
  : "Something went wrong. Please try again.";

const asBase64 = (file: File) => new Promise<string>((resolve, reject) => {
  const r = new FileReader();
  r.onload = () => resolve(String(r.result).split(",", 2)[1] ?? "");
  r.onerror = () => reject(r.error);
  r.readAsDataURL(file);
});

/** The public careers page: open vacancies and the application form. No sign-in; the application reaches HR after the email is confirmed. */
export default function CareersPage() {
  const [list, setList] = useState<CareersVacancy[] | null>(null);
  const [error, setError] = useState("");
  const [chosen, setChosen] = useState<CareersVacancy | null>(null);
  useEffect(() => { api.careersVacancies().then(setList).catch((e) => setError(friendly(e))); }, []);
  return (
    <main className="interview">
      <h1>Careers at Meghna Digital Ltd.</h1>
      {error && <p role="alert" className="error">{error}</p>}
      {!list && !error && <Loading />}
      {list && !chosen && (list.length === 0 ? <p>There are no open positions right now.</p> : (
        <ul className="careers">
          {list.map((v) => (
            <li key={v.code} className="card">
              <h2>{v.title}</h2>
              <p className="muted">{v.department} · {v.openings} opening(s) · from {v.min_experience_years} year(s) of experience</p>
              {v.required_skills.length > 0 && <p>Skills: {v.required_skills.join(", ")}</p>}
              <button className="primary" onClick={() => setChosen(v)}>Apply</button>
            </li>
          ))}
        </ul>
      ))}
      {chosen && <Apply vacancy={chosen} onBack={() => setChosen(null)} />}
    </main>
  );
}

function Apply({ vacancy, onBack }: { vacancy: CareersVacancy; onBack: () => void }) {
  const [f, setF] = useState({ full_name: "", email: "", phone: "", website: "" });
  const [cv, setCv] = useState<File | null>(null);
  const [agree, setAgree] = useState(false);
  const [state, setState] = useState<"idle" | "sending" | "done">("idle");
  const [msg, setMsg] = useState("");
  const set = (k: keyof typeof f, v: string) => setF((x) => ({ ...x, [k]: v }));
  const send = async () => {
    if (!cv) return;
    if (cv.size > MAX_CV) { setMsg("The CV must be 5 MB or smaller."); return; }
    setState("sending"); setMsg("");
    try {
      const out = await api.careersApply({ vacancy_code: vacancy.code, ...f, consent: agree, cv: await asBase64(cv) });
      setMsg(out.message); setState("done");
    } catch (e) { setMsg(friendly(e)); setState("idle"); }
  };
  if (state === "done") return <section><p role="status">{msg}</p><button onClick={onBack}>Back to the positions</button></section>;
  return (
    <section aria-label={`Apply for ${vacancy.title}`}>
      <p><button className="link" onClick={onBack}>← All positions</button></p>
      <h2>Apply: {vacancy.title}</h2>
      <form className="form" onSubmit={(e) => { e.preventDefault(); void send(); }}>
        <label>Full name<input required minLength={2} maxLength={100} autoComplete="name" value={f.full_name} onChange={(e) => set("full_name", e.target.value)} /></label>
        <label>Email<input required type="email" maxLength={120} autoComplete="email" value={f.email} onChange={(e) => set("email", e.target.value)} /></label>
        <label>Phone<input required minLength={7} maxLength={30} autoComplete="tel" value={f.phone} onChange={(e) => set("phone", e.target.value)} /></label>
        <label>CV (PDF or Word, up to 5 MB)<input required type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          onChange={(e) => setCv(e.target.files?.[0] ?? null)} /></label>
        {/* people never see or fill this; form-filling bots do, and their application is dropped */}
        <label className="hp" aria-hidden="true">Website<input tabIndex={-1} autoComplete="off" value={f.website} onChange={(e) => set("website", e.target.value)} /></label>
        <section className="wide" aria-label="Privacy notice">
          <h3>How we use your application</h3>
          <ul>
            <li>We use your name, contact details and CV only to consider you for this position and to contact you about it.</li>
            <li>Your CV is stored encrypted. Our HR team and the hiring manager can see it. Software helps HR sort applications, but people make every decision.</li>
            <li>We keep the application for the recruitment process and delete it afterwards, as our retention policy sets out. You can ask us to delete it at any time by replying to our emails.</li>
            <li>We first email you a link to confirm your application. If you do not confirm it within 48 hours, it is deleted.</li>
          </ul>
          <label className="check"><input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} /> I have read this notice and agree to my application being used this way.</label>
        </section>
        <div className="buttons wide"><button className="primary" disabled={!agree || !cv || state === "sending"}>{state === "sending" ? "Sending…" : "Send application"}</button></div>
        {msg && <p role="alert" className="error wide">{msg}</p>}
      </form>
    </section>
  );
}

/** The link from the confirmation email. */
export function CareersConfirm({ code }: { code: string }) {
  const [state, setState] = useState<{ ok: boolean; text: string } | null>(null);
  useEffect(() => {
    window.history.replaceState(null, "", "/careers"); // the code stays in memory only
    api.careersConfirm(code)
      .then((r) => setState({ ok: true, text: `Thank you. Your application for ${r.vacancy_title} is confirmed. Our HR team will contact you about the next steps.` }))
      .catch((e) => setState({ ok: false, text: e instanceof api.ApiError && [404, 409].includes(e.status) ? e.message : "Something went wrong. Please try the link again later." }));
  }, [code]);
  return (
    <main className="interview">
      <h1>Your application</h1>
      {!state ? <p className="muted">Confirming…</p> : <p role={state.ok ? "status" : "alert"} className={state.ok ? "" : "error"}>{state.text}</p>}
    </main>
  );
}
