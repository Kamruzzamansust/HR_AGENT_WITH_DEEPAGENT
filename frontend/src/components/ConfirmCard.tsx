import type { ActionRequest } from "../types";

interface Props { actions: ActionRequest[]; busy: boolean; onDecide: (approve: boolean) => void }

/** The assistant has proposed an action and waits. Nothing runs until the person approves here. */
export default function ConfirmCard({ actions, busy, onDecide }: Props) {
  return (
    <section className="confirm" role="alertdialog" aria-label="Confirmation needed">
      <h3>Please confirm</h3>
      {actions.length === 0 && <p>The assistant is waiting for your confirmation, but the details are not available in this view. You can reject it and ask again.</p>}
      {actions.map((a, i) => (
        <div key={i} className="action">
          <strong>{a.name.replaceAll("_", " ")}</strong>
          {a.description && <p>{a.description}</p>}
          <pre>{JSON.stringify(a.args, null, 2)}</pre>
        </div>
      ))}
      <div className="buttons">
        {actions.length > 0 && <button className="primary" disabled={busy} onClick={() => onDecide(true)}>Approve</button>}
        <button disabled={busy} onClick={() => onDecide(false)}>Reject</button>
      </div>
    </section>
  );
}
