import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";

const CATEGORIES = ["policy", "leave", "attendance", "payroll", "documents", "it_access", "other"];

export default function HelpdeskPage() {
  const qc = useQueryClient();
  const tickets = useQuery({ queryKey: ["tickets", "mine"], queryFn: api.myTickets });
  const [asking, setAsking] = useState(false);
  const [subject, setSubject] = useState("");
  const [details, setDetails] = useState("");
  const [category, setCategory] = useState("policy");
  const create = useMutation({
    mutationFn: () => api.createTicket(subject.trim(), details.trim(), category),
    onSuccess: () => { setSubject(""); setDetails(""); setAsking(false); qc.invalidateQueries({ queryKey: ["tickets"] }); },
  });
  const ask = () => { create.reset(); setAsking(true); };

  return (
    <div className="page">
      <PageHeader title="Help desk" description="Ask HR a question and follow your tickets."
        actions={<button className="primary" onClick={ask}>Ask HR</button>} />
      {create.isSuccess && <p className="ui-callout info" role="status">Sent. Ticket <span className="ui-num">#{create.data.ticket_id}</span>.</p>}
      <section aria-labelledby="tickets-title">
        <h3 id="tickets-title">My tickets</h3>
        {tickets.isPending ? <Loading /> : tickets.isError ? <p className="error" role="alert">{errorText(tickets.error)}</p>
          : tickets.data.length === 0 ? <EmptyState title="No tickets yet" action={<button onClick={ask}>Ask HR</button>}>Questions you send to HR appear here.</EmptyState> : (
          <div className="table-wrap"><table className="grid">
            <thead><tr><th className="num">Ticket</th><th>Subject</th><th>Topic</th><th>Status</th><th>Opened</th><th>Resolved</th></tr></thead>
            <tbody>{tickets.data.map((t) => (
              <tr key={t.ticket_id}><td className="num">#{t.ticket_id}</td><td><Link to={`/helpdesk/${t.ticket_id}`}>{t.subject}</Link></td><td>{humanize(t.category)}</td>
                <td><Status value={t.status} /></td><td className="ui-num">{t.opened}</td><td className="ui-num">{t.resolved ?? "—"}</td></tr>
            ))}</tbody>
          </table></div>
        )}
      </section>
      <Drawer open={asking} title="Ask HR" onClose={() => setAsking(false)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
          <label className="wide">Subject<input required minLength={3} maxLength={120} value={subject} onChange={(e) => setSubject(e.target.value)} /></label>
          <label>Topic<select value={category} onChange={(e) => setCategory(e.target.value)}>{CATEGORIES.map((c) => <option key={c} value={c}>{humanize(c)}</option>)}</select></label>
          <label className="wide">Details<textarea rows={6} maxLength={2000} value={details} onChange={(e) => setDetails(e.target.value)} /></label>
          <p className="ui-help wide">For a complaint about a person or conduct, use a grievance instead: it is handled privately.</p>
          <div className="buttons wide"><button className="primary" disabled={create.isPending || subject.trim().length < 3}>Send to HR</button></div>
          {create.isError && <p className="error wide" role="alert">{errorText(create.error)}</p>}
        </form>
      </Drawer>
    </div>
  );
}
