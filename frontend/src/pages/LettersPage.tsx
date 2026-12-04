import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText } from "../format";
import type { Me } from "../types";

/** Employment-verification letters: your own, or (HR) anyone's. Shown as plain text; HR prints and signs it. */
export default function LettersPage({ user }: { user: Me }) {
  const hr = user.permissions.includes("letter.generate");
  const [code, setCode] = useState("");
  const make = useMutation({ mutationFn: () => api.verificationLetter(hr ? code.trim().toUpperCase() || undefined : undefined) });
  return (
    <div className="page">
      <h2>Letters</h2>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); make.mutate(); }}>
        {hr && <label>Employee code (empty: yourself)<input pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={code} onChange={(e) => setCode(e.target.value)} /></label>}
        <button className="primary" disabled={make.isPending}>Employment verification letter</button>
      </form>
      {make.isError && <p className="error">{errorText(make.error)}</p>}
      {make.data && (
        <section>
          <p className="muted">{make.data.status}. It never contains pay.</p>
          <pre className="letter">{make.data.letter}</pre>
          <div className="buttons"><button onClick={() => window.print()}>Print</button></div>
        </section>
      )}
    </div>
  );
}
