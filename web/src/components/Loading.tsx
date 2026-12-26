import { useEffect, useState } from "react";
import { POINT_NAMES, WAKE_TEXT } from "../constants";
import { useActions, useReviewState } from "../store";
import { elapsed, modelName } from "../text";
import { Icon } from "./Icon";

const TICK_MS = 500;

export function Loading() {
  const s = useReviewState();
  const a = useActions();
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), TICK_MS);
    return () => clearInterval(t);
  }, []);
  const model = s.loadingFor?.model ?? s.model ?? "";
  const point = s.loadingFor?.point ?? s.point;
  const started = s.loadingFor?.started ?? now;
  const first = !Object.keys(s.results).length;
  const sendingPdf = s.mode === "pdf" && !s.extraction;
  return (
    <div className="loading">
      <div className="card">
        <div style={{ display: "flex", gap: 16, alignItems: "center" }}>
          <div className="spinner" aria-hidden="true" />
          <div>
            <h2 style={{ fontSize: 20, letterSpacing: "-.01em" }}>{first ? "Reviewing your contract" : `Running ${modelName(model)}`}</h2>
            <p className="muted" style={{ marginTop: 4, lineHeight: 1.5 }}>{`${WAKE_TEXT} After that, reviews take seconds.`}</p>
          </div>
        </div>
        <ol className="steps">
          <li>
            <span className="dot done"><Icon name="check" /></span>
            <div><div>{sendingPdf ? "PDF sent" : "Text sent"}</div><div className="faint">{s.docName}</div></div>
          </li>
          <li>
            <span className="dot now" aria-hidden="true" />
            <div>
              <div>{`${modelName(model)}, ${POINT_NAMES[point].toLowerCase()}`}</div>
              <div className="faint">{sendingPdf ? "Reading the PDF, then classifying each segment" : "Classifying each segment"}</div>
            </div>
          </li>
        </ol>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
          <div><span className="elapsed num" aria-live="off">{elapsed(now - started)}</span><span className="faint"> so far</span></div>
          <button className="btn" type="button" onClick={a.cancel}>Cancel</button>
        </div>
        <p className="faint" style={{ fontSize: 12.5 }}>Your document stays in this tab; it is sent only to the review server.</p>
      </div>
    </div>
  );
}
