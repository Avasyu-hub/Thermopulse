import { useState } from "react";
import { runNow } from "../api";
import type { RunResponse } from "../types";

interface Props {
  homeId: string;
  onResult: (d: RunResponse) => void;
  onMessage?: (m: RunResponse["message"] | null) => void;
  onError?: (err: string | null) => void;
}

/** "Run now": asks the backend to run the engine immediately and notifies App of the alert preview. */
export default function RunNow({ homeId, onResult, onMessage, onError }: Props) {
  const [busy, setBusy] = useState(false);

  async function run() {
    setBusy(true);
    onError?.(null);
    try {
      const d = await runNow(homeId);
      onResult(d);
      onMessage?.(d.message ?? null);
    } catch (e) {
      onError?.((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <button className="btn btn-run" onClick={run} disabled={busy} title="Run the thermal engine now">
      <svg
        viewBox="0 0 24 24"
        width="14"
        height="14"
        aria-hidden
        className={busy ? "spin" : ""}
      >
        <path
          d="M20 12a8 8 0 1 1-2.34-5.66M20 4v5h-5"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span>{busy ? "Running…" : "Run now"}</span>
    </button>
  );
}
