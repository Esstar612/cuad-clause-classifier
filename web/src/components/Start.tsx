import { useRef, useState } from "react";
import { FEATURED_TYPES, MODELS, POINT_DESC, POINT_NAMES, POINTS, WAKE_TEXT } from "../constants";
import { useActions, useReviewState } from "../store";
import { fmt, heldOutF1, modelName, pointsFor, servedModels } from "../text";
import type { Mode } from "../types";
import { ErrorBox } from "./ErrorBox";
import { Icon } from "./Icon";

const TABS: [Mode, string][] = [["pdf", "Upload PDF"], ["paste", "Paste text"]];
const column = { display: "flex", flexDirection: "column", gap: 10 } as const;

export function Start() {
  const s = useReviewState();
  const a = useActions();
  const fileInput = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const isReady = a.ready();
  const maxMb = a.limits().max_upload_mb;
  const inputErr = s.error?.where === "input" ? s.error : null;
  const globalErr = s.error && s.error.where !== "input" ? s.error : null;
  const models = servedModels(s.info);
  const points = pointsFor(s.info, s.model);
  const labels = s.clauses.label_order;
  const featured = FEATURED_TYPES.filter((l) => labels.includes(l));
  const browse = () => fileInput.current?.click();

  return (
    <div className="start">
      <section className="hero">
        <h1>Find the clauses worth <span className="grad">a second look.</span></h1>
        <p>{`Add a commercial contract and Clause Review highlights where ${labels.length || 33} clause types from CUAD may appear, so a lawyer knows where to read first. CUAD is 510 contracts labeled by lawyers; the models were trained on its training split and scored once on held-out contracts.`}</p>
      </section>
      <section style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <p className="label">Contract</p>
        <div className="tabs" role="tablist">
          {TABS.map(([m, label]) => (
            <button key={m} type="button" role="tab" aria-selected={s.mode === m} onClick={() => a.setMode(m)}>{label}</button>
          ))}
        </div>
        {s.mode === "pdf" ? (
          <>
            <div className={`drop${s.file ? " has" : ""}${over ? " over" : ""}`} role="button" tabIndex={0} aria-label="Choose a PDF"
              onClick={browse}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); browse(); } }}
              onDragOver={(e) => { e.preventDefault(); setOver(true); }}
              onDragLeave={() => setOver(false)}
              onDrop={(e) => { e.preventDefault(); setOver(false); a.chooseFile(e.dataTransfer.files[0] ?? null); }}>
              <span className="big"><Icon name="upload" /></span>
              {s.file ? (
                <>
                  <strong>{s.file.name}</strong>
                  <span>{`${(s.file.size / 1e6).toFixed(1)} MB. Click to choose another file.`}</span>
                </>
              ) : (
                <>
                  <strong>Drop a PDF here</strong>
                  <span>or browse your files</span>
                  <span className="faint" style={{ fontSize: 12.5 }}>{`PDF up to ${maxMb} MB. Scanned pages are read with OCR.`}</span>
                </>
              )}
            </div>
            <input ref={fileInput} type="file" accept="application/pdf" id="file" className="sr" data-testid="file-input"
              onChange={(e) => a.chooseFile(e.target.files?.[0] ?? null)} />
          </>
        ) : (
          <textarea className="paste" placeholder="Paste the contract text" aria-label="Contract text" value={s.text}
            onChange={(e) => a.setText(e.target.value)} />
        )}
        {inputErr && <ErrorBox title={inputErr.title} body={inputErr.body}
          actions={<button className="btn" type="button" onClick={a.dismissError}>Dismiss</button>} />}
        {globalErr && <ErrorBox title={globalErr.title} body={globalErr.body}
          actions={<button className="btn" type="button" onClick={a.startReview}>Try again</button>} />}
        {s.loadError && <ErrorBox title="We could not reach the model server" body={s.loadError}
          actions={<button className="btn" type="button" onClick={() => void a.init()}>Try again</button>} />}
      </section>
      <aside className="side">
        <section style={column}>
          <p className="label">Model</p>
          {models.length ? models.map((m) => {
            const f1 = heldOutF1(s.info, m);
            return (
              <label key={m} className={`opt${s.model === m ? " on" : ""}`}>
                <input type="radio" name="model" checked={s.model === m} onChange={() => a.setModel(m)} />
                <div>
                  <div className="t">
                    {modelName(m)}
                    {f1 !== null && <span className="pill">Test macro-F1 <span className="num">{fmt(f1, 4)}</span></span>}
                  </div>
                  <div className="d">{MODELS[m]?.desc ?? ""}</div>
                  {s.info?.served[m].caveat && <div className="d" style={{ color: "var(--warn)" }}>{s.info.served[m].caveat}</div>}
                </div>
              </label>
            );
          }) : s.waking ? (
            <div className="card" style={{ flexDirection: "row", gap: 12, alignItems: "center" }}>
              <div className="spinner" aria-hidden="true" style={{ width: 24, height: 24, flex: "none" }} />
              <p className="muted" style={{ fontSize: 13, lineHeight: 1.45 }}>{`Starting the model server. ${WAKE_TEXT}`}</p>
            </div>
          ) : (
            <p className="faint">{s.loadError ? "Models unavailable." : "Loading models..."}</p>
          )}
        </section>
        <section style={column}>
          <p className="label">Sensitivity</p>
          {POINTS.map((p) => {
            const allowed = points.includes(p);
            return (
              <label key={p} className={`opt${s.point === p ? " on" : ""}${p === "high_recall" ? " warnopt" : ""}`}
                style={allowed ? undefined : { opacity: 0.5, cursor: "not-allowed" }}>
                <input type="radio" name="point" checked={s.point === p} disabled={!allowed} onChange={() => a.setPoint(p)} />
                <div>
                  <div className="t">{POINT_NAMES[p]}{p === "high_recall" && <span className="pill warn">Noisy</span>}</div>
                  <div className="d">{POINT_DESC[p]}</div>
                </div>
              </label>
            );
          })}
        </section>
        <button className="btn btn-p lg" type="button" id="review" disabled={!isReady} onClick={a.startReview}>
          {isReady ? "Review contract" : s.info && !s.model ? "No model available" : "Add a contract to start"}
        </button>
        <section style={column}>
          <p className="label">What it looks for</p>
          <div className="chips">
            {featured.map((l) => <span key={l} title={s.clauses.definitions[l] ?? ""}>{l}</span>)}
            {labels.length > featured.length && <span className="faint">{`+ ${labels.length - featured.length} more`}</span>}
          </div>
        </section>
      </aside>
    </div>
  );
}
