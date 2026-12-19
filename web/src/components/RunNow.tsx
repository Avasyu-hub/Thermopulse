import { useState } from "react";
import { runNow } from "../api";
import type { RunResponse } from "../types";

interface Props {
  homeId: string;
  onResult: (d: RunResponse) => void;
}

/** "Run now": asks the backend to run the engine immediately and shows the alert text it would send. */
export default function RunNow({ homeId, onResult }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<RunResponse["message"] | null>(null);

  async function run() {
    setBusy(true);
    setError(null);
    try {
      const d = await runNow(homeId);
      onResult(d);
      setMessage(d.message ?? null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="runnow">
      <button className="btn" onClick={run} disabled={busy}>
        {busy ? "Running…" : "Run now"}
      </button>
      {error && <p className="error small">Run failed: {error}</p>}
      {message && (
        <div className="preview">
          <div className="preview-head">
            <strong>Alert preview</strong>
            {message.generated_by && <span className="tag tag-estimate">{message.generated_by}</span>}
            <button className="close" onClick={() => setMessage(null)} aria-label="Close">×</button>
          </div>
          <p className="preview-subject">{message.subject}</p>
          <p className="preview-body">{message.body}</p>
        </div>
      )}
    </div>
  );
}
