import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";

const CATEGORIES = ["policy", "leave", "attendance", "payroll", "documents", "it_access", "other"];

export default function HelpdeskPage() {
  const qc = useQueryClient();
  const tickets = useQuery({ queryKey: ["tickets", "mine"], queryFn: api.myTickets });
  const [subject, setSubject] = useState("");
  const [details, setDetails] = useState("");
  const [category, setCategory] = useState("policy");
  const create = useMutation({
    mutationFn: () => api.createTicket(subject.trim(), details.trim(), category),
    onSuccess: () => { setSubject(""); setDetails(""); qc.invalidateQueries({ queryKey: ["tickets"] }); },
  });

  return (
    <div className="page">
      <h2>Help desk</h2>
      <section>
        <h3>Ask HR</h3>
        <form className="form" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
          <label className="wide">Subject<input required minLength={3} maxLength={120} value={subject} onChange={(e) => setSubject(e.target.value)} /></label>
          <label>Topic<select value={category} onChange={(e) => setCategory(e.target.value)}>{CATEGORIES.map((c) => <option key={c} value={c}>{humanize(c)}</option>)}</select></label>
          <label className="wide">Details<textarea rows={4} maxLength={2000} value={details} onChange={(e) => setDetails(e.target.value)} /></label>
          <p className="muted wide">For a complaint about a person or conduct, use a grievance instead: it is handled privately.</p>
          <div className="buttons wide"><button className="primary" disabled={create.isPending || subject.trim().length < 3}>Send</button></div>
        </form>
        {create.isError && <p className="error">{errorText(create.error)}</p>}
        {create.isSuccess && <p role="status">Sent. Ticket #{create.data.ticket_id}.</p>}
      </section>
      <section>
        <h3>My tickets</h3>
        {tickets.isPending ? <p className="muted">Loading…</p> : tickets.isError ? <p className="error">{errorText(tickets.error)}</p> : tickets.data.length === 0 ? <p className="muted">No tickets yet.</p> : (
          <table className="grid">
            <thead><tr><th>#</th><th>Subject</th><th>Topic</th><th>Status</th><th>Opened</th><th>Resolved</th></tr></thead>
            <tbody>{tickets.data.map((t) => (
              <tr key={t.ticket_id}><td>{t.ticket_id}</td><td><Link to={`/helpdesk/${t.ticket_id}`}>{t.subject}</Link></td><td>{humanize(t.category)}</td>
                <td>{humanize(t.status)}</td><td>{t.opened}</td><td>{t.resolved ?? ""}</td></tr>
            ))}</tbody>
          </table>
        )}
      </section>
    </div>
  );
}
