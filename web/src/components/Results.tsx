import type { ReactNode } from "react";
import { POINT_NAMES, POINTS, VAL_MICRO_PRECISION } from "../constants";
import { useActions, useReviewState } from "../store";
import { belowTarget, clip, flagIndex, fmt, indices, modelName, pageOf, reflow, segText, typeCounts } from "../text";
import type { ClassifyResult, Segment } from "../types";
import { ErrorBox } from "./ErrorBox";
import { Icon } from "./Icon";

const tagClass = (c: number) => (c >= 0.8 ? "tag t-hi" : c >= 0.5 ? "tag t-mid" : "tag t-lo");
const byConfidence = (s: Segment) => [...s.labels].sort((a, b) => b.confidence - a.confidence);

function Dots({ precision }: { precision: number }) {
  const per = 1 / precision;
  const [n, filled] = per < 2 ? [3, Math.round(3 * precision)] : [Math.min(Math.round(per), 30), 1];
  return (
    <span className="dots" aria-hidden="true">
      {Array.from({ length: n }, (_, i) => <span key={i} className={i < filled ? "on" : undefined} />)}
    </span>
  );
}

function Left({ res }: { res: ClassifyResult }) {
  const s = useReviewState();
  const a = useActions();
  const flags = flagIndex(res);
  const nc = indices(res.segments, (x) => !x.scored);
  const types = typeCounts(res);
  const found = new Set(types.map(([t]) => t));
  const notFound = s.clauses.label_order.filter((l) => !found.has(l));
  const ic = res.input_check;
  const ex = s.extraction;
  const col = (gap: number) => ({ display: "flex", flexDirection: "column", gap }) as const;
  return (
    <nav className="left" aria-label="Flags">
      <section style={col(8)}>
        <p className="label">{`${modelName(res.model)}, ${POINT_NAMES[res.operating_point].toLowerCase()}`}</p>
        <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
          <span className="stat num">{flags.length}</span>
          <span className="muted">flagged of <span className="num">{res.segments_total}</span> segments</span>
        </div>
        <div style={col(6)}>
          <div className="strip" role="img" aria-label="Where flags sit in the document">
            {res.segments.map((x, i) => (
              <span key={i} className={!x.scored ? "nc" : x.labels.length ? `f${i === s.active ? " on" : ""}` : undefined} />
            ))}
          </div>
          <div className="faint" style={{ display: "flex", justifyContent: "space-between", fontSize: 11 }}>
            <span>Start</span><span>Where flags sit</span><span>End</span>
          </div>
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
          <span className={`pill ${nc.length ? "bad" : "ok"}`}>{!nc.length && <Icon name="check" />}<span className="num">{nc.length}</span> not classified</span>
          <span className="pill"><span className="num">{types.length}</span> clause types</span>
          {ex && ex.ocr_pages.length > 0 && <span className="pill warn"><span className="num">{ex.ocr_pages.length}</span> pages OCR</span>}
        </div>
        <p className="faint" style={{ fontSize: 12.5, lineHeight: 1.5 }}>{s.info?.operating_points[res.operating_point]}</p>
      </section>
      {nc.length > 0 && (
        <section style={col(4)}>
          <p className="label" style={{ padding: "0 10px 6px", color: "var(--bad-ink)" }}>Must read</p>
          {nc.map((i) => (
            <button key={i} type="button" className={`ct${i === s.active ? " on" : ""}`} onClick={() => a.select(i)}>
              <span>{`Not classified, segment ${i + 1}`}</span>
            </button>
          ))}
        </section>
      )}
      <section style={col(4)}>
        <p className="label" style={{ padding: "0 10px 6px" }}>Found <span className="num">{types.length}</span></p>
        {types.length ? (
          <div className="found-list" style={col(4)}>
            {types.map(([t, n]) => {
              const on = !!res.segments[s.active]?.labels.some((l) => l.label === t) && s.pickedType === t;
              return (
                <button key={t} type="button" className={`ct${on ? " on" : ""}`} aria-pressed={on} title={s.clauses.definitions[t] ?? ""}
                  onClick={() => a.jumpToType(t)}>
                  <span>{t}</span><span className="cnt">{n}</span>
                </button>
              );
            })}
          </div>
        ) : (
          <p className="faint" style={{ padding: "0 10px", fontSize: 13 }}>No clause types flagged at this operating point.</p>
        )}
      </section>
      {s.clauses.label_order.length > 0 && (
        <section className="nf-sec" style={col(4)}>
          <button type="button" className="ct" aria-expanded={s.nfOpen} onClick={a.toggleNotFound}>
            <span className="label">Not found <span className="num">{notFound.length}</span></span>
            <span className="faint" style={{ fontSize: 12 }}>{s.nfOpen ? "Hide" : "Show"}</span>
          </button>
          {s.nfOpen && (
            <>
              <ul className="nf">{notFound.map((l) => <li key={l} title={s.clauses.definitions[l] ?? ""}>{l}</li>)}</ul>
              <p style={{ padding: "8px 10px 0", fontSize: 12.5, color: "var(--warn)", lineHeight: 1.45 }}>Not found is not the same as absent. Read the contract.</p>
            </>
          )}
        </section>
      )}
      <section className="about" style={{ ...col(12), marginTop: "auto" }}>
        <p className="label">About this document</p>
        {ic && (
          <div style={col(6)}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 8, fontSize: 13 }}>
              <span className="muted">Unknown words</span><span className="num">{`${fmt(100 * ic.oov_rate, 1)}%`}</span>
            </div>
            <div className="meter" aria-hidden="true">
              <div className="fill" style={{ width: `${ic.validation_percentile}%` }} />
              <div className="mark" style={{ left: `calc(${ic.validation_percentile}% - 1px)` }} />
            </div>
            <p className="faint" style={{ fontSize: 12, lineHeight: 1.45 }}>
              Percentile <span className="num">{fmt(ic.validation_percentile, 0)}</span> of validation contracts. Descriptive only: the calibrated drift monitor works on batches of 5 contracts.
            </p>
          </div>
        )}
        {ex && (
          <div className="kv">
            <span className="muted">PDF pages</span><span className="num">{ex.pages}</span>
            <span className="muted">Read with OCR</span><span className="num">{ex.ocr_pages.length}</span>
            <span className="muted">Warnings</span><span className="num">{ex.warnings.length}</span>
          </div>
        )}
        {ex && ex.warnings.length > 0 && (
          <ul className="nf" style={{ padding: 0, color: "var(--warn)" }}>{ex.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
        )}
      </section>
    </nav>
  );
}

function Paper({ res }: { res: ClassifyResult }) {
  const s = useReviewState();
  const a = useActions();
  const flags = flagIndex(res);
  const ordinal = new Map(flags.map((i, n) => [i, n + 1]));
  const ex = s.extraction;
  const out: ReactNode[] = [];
  let lastPage = 0;
  const pageMark = (seg: Segment) => {
    if (!ex?.page_starts) return;
    const p = pageOf(ex, seg.start);
    if (p !== lastPage) {
      if (lastPage) out.push(<div key={`page-${p}`} className="pgbreak">{`Page ${p}${ex.ocr_pages.includes(p) ? ", read with OCR" : ""}`}</div>);
      lastPage = p;
    }
  };
  const segEl = (seg: Segment, i: number) => {
    pageMark(seg);
    const text = <p className="doc">{reflow(segText(s.chars, seg))}</p>;
    const on = i === s.active ? " on" : "";
    if (!seg.scored) {
      return (
        <div key={i} id={`seg-${i}`} className={`seg nc${on}`} onClick={() => a.select(i, false)}>
          <div className="tags"><span className="sn">{`Seg ${i + 1}`}</span><span className="tag t-nc">Not classified: read this</span></div>
          {text}
        </div>
      );
    }
    if (seg.labels.length) {
      return (
        <div key={i} id={`seg-${i}`} className={`seg f${on}`} onClick={() => a.select(i, false)}>
          <div className="tags">
            <span className="mk">{ordinal.get(i)}</span><span className="sn">{`Seg ${i + 1}`}</span>
            {byConfidence(seg).map((l) => <span key={l.label} className={tagClass(l.confidence)}>{l.label} <span className="num">{fmt(l.confidence)}</span></span>)}
          </div>
          {text}
        </div>
      );
    }
    return <div key={i} id={`seg-${i}`} className="seg dim">{text}</div>;
  };
  const segs = res.segments;
  let i = 0;
  while (i < segs.length) {
    const seg = segs[i];
    if (seg.labels.length || !seg.scored) { out.push(segEl(seg, i)); i++; continue; }
    let j = i;
    while (j < segs.length && segs[j].scored && !segs[j].labels.length) j++;
    const runId = `${i}-${j}`;
    if (s.showAll || s.expanded.has(runId)) {
      for (let k = i; k < j; k++) out.push(segEl(segs[k], k));
      if (!s.showAll) {
        out.push(<button key={`gap-${runId}`} type="button" className="gap" onClick={() => a.toggleRun(runId)}><b>Hide</b><span>{`segments ${i + 1} to ${j}`}</span></button>);
      }
    } else {
      pageMark(segs[i]);
      const n = j - i;
      out.push(
        <button key={`gap-${runId}`} type="button" className="gap" onClick={() => a.toggleRun(runId)}>
          <span>{`${n} segment${n > 1 ? "s" : ""} without flags (${n > 1 ? `${i + 1} to ${j}` : i + 1})`}</span><b>Show</b>
        </button>,
      );
    }
    i = j;
  }
  const below = belowTarget(res.operating_point_note);
  const prec = VAL_MICRO_PRECISION[res.model];
  const lead = prec ? ` On validation data, ${modelName(res.model)}'s precision drops ${prec.high_recall < prec.balanced / 2 ? "sharply" : ""}:`.replace(" :", ":") : "";
  return (
    <main className="center">
      {res.operating_point === "high_recall" && (
        <div className="banner warn" role="note">
          <div style={{ display: "flex", gap: 12, alignItems: "flex-start" }}>
            <Icon name="alert" className="warn-ic" />
            <div style={{ display: "flex", flexDirection: "column", gap: 10, minWidth: 0 }}>
              <h3>A wide net: many more flags, each less likely to be right</h3>
              <p style={{ lineHeight: 1.5 }}>{`Use this pass to make sure nothing slipped through, then read each flag with care.${lead}`}</p>
              {prec && (
                <div className="prec">
                  {POINTS.map((p) => [
                    <span key={`${p}-name`}>{POINT_NAMES[p]}</span>,
                    <span key={`${p}-row`} className="precrow"><Dots precision={prec[p]} /><span>{`about 1 in ${fmt(1 / prec[p], 1).replace(/\.0$/, "")} flags correct`}</span></span>,
                  ])}
                </div>
              )}
              {below.length > 0 && (
                <div className="below">
                  <b>Still below the 90% recall target:</b>
                  {below.map((l) => <span key={l} className="pill warn" title={s.clauses.definitions[l] ?? ""}>{l}</span>)}
                  <span>Read for these yourself.</span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
      {s.error?.where === "global" && (
        <div className="banner">
          <ErrorBox title={s.error.title} body={s.error.body} actions={<button className="btn" type="button" onClick={a.dismissError}>Dismiss</button>} />
        </div>
      )}
      <article className="paper" aria-label="Contract">
        <p className="dtitle">{s.docName}</p>
        <p className="dsub">{`${modelName(res.model)}, ${POINT_NAMES[res.operating_point].toLowerCase()} · model ${res.model_version}`}</p>
        <div style={{ display: "flex", justifyContent: "center", margin: "-6px 0 8px" }}>
          <button type="button" className="btn btn-g" onClick={a.toggleShowAll}>
            {s.showAll ? "Collapse text without flags" : "Show all text"} <span className="kbd">U</span>
          </button>
        </div>
        {out}
        <p className="end">End of document</p>
      </article>
    </main>
  );
}

function Keys() {
  return (
    <div className="keys">
      <span><span className="kbd">J</span> <span className="kbd">K</span></span><span className="muted">Next and previous flag</span>
      <span><span className="kbd">U</span></span><span className="muted">Show text without flags</span>
      <span><span className="kbd">C</span></span><span className="muted">Copy this clause</span>
    </div>
  );
}

function Right({ res }: { res: ClassifyResult }) {
  const s = useReviewState();
  const a = useActions();
  const flags = flagIndex(res);
  const seg = res.segments[s.active];
  if (seg && !seg.scored) {
    return (
      <aside className="right" aria-label="Selected segment">
        <p className="label">{`Segment ${s.active + 1}${s.extraction?.page_starts ? `, page ${pageOf(s.extraction, seg.start)}` : ""}`}</p>
        <h2 style={{ fontSize: 24, letterSpacing: "-.02em", color: "var(--bad-ink)" }}>Not classified</h2>
        <p className="muted" style={{ lineHeight: 1.5 }}>The model did not score this segment, so it cannot say whether a clause is here. Read it in full.</p>
        <div className="card excerpt-card"><span className="label">Text</span><p className="excerpt">{reflow(segText(s.chars, seg))}</p></div>
        <Keys />
      </aside>
    );
  }
  if (!flags.length || !seg || !seg.labels.length) {
    return (
      <aside className="right" aria-label="Selected flag">
        <p className="label">No flag selected</p>
        <p className="muted" style={{ lineHeight: 1.5 }}>
          {flags.length
            ? "Pick a flag in the document or the list, or press J."
            : "No clause flagged at this operating point. Unflagged text is not cleared: read the contract, or try high recall."}
        </p>
        <Keys />
      </aside>
    );
  }
  const labels = byConfidence(seg);
  const pick = labels.find((l) => l.label === s.pickedType) ?? labels[0];
  const others = labels.filter((l) => l !== pick);
  const pct = Math.round(100 * pick.confidence);
  return (
    <aside className="right" aria-label="Selected flag">
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
        <p className="label">
          Flag <span className="num">{flags.indexOf(s.active) + 1}</span> of <span className="num">{flags.length}</span>, segment <span className="num">{s.active + 1}</span>
        </p>
        <div style={{ display: "flex", gap: 6 }}>
          <button className="btn icon" type="button" aria-label="Previous flag" onClick={() => a.step(-1)}><Icon name="up" /></button>
          <button className="btn icon" type="button" aria-label="Next flag" onClick={() => a.step(1)}><Icon name="down" /></button>
        </div>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <h2 style={{ fontSize: 24, fontWeight: 600, letterSpacing: "-.02em", lineHeight: 1.15 }}>{pick.label}</h2>
        <p className="muted" style={{ fontSize: 13.5, lineHeight: 1.5 }}>{s.clauses.definitions[pick.label] ?? ""}</p>
        {s.clauses.source && <p className="faint" style={{ fontSize: 11.5 }}>{`Definition: ${s.clauses.source}`}</p>}
      </div>
      <div className="card" style={{ flexDirection: "row", alignItems: "center", gap: 16 }}>
        <div className="ring" style={{ background: `conic-gradient(var(--accent) 0 ${pct}%, #E6E8EE ${pct}% 100%)` }}>
          <div className="ring-in"><span className="num">{fmt(pick.confidence)}</span></div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 3, minWidth: 0 }}>
          <span className="label">Model score</span>
          <span className="faint" style={{ fontSize: 12.5, lineHeight: 1.45 }}>How sure the model is, not the chance it is right.</span>
        </div>
      </div>
      {others.length > 0 && (
        <div className="card also-wrap">
          <span className="label">Also flagged in this segment</span>
          <div className="also">
            {others.map((l) => (
              <div key={l.label}>
                <div className="row">
                  <button type="button" className="btn btn-g" style={{ height: "auto", padding: 0, fontWeight: 500, color: "var(--ink)" }}
                    onClick={() => a.pickType(l.label)}>{l.label}</button>
                  <span className="num">{fmt(l.confidence)}</span>
                </div>
                <div className="bar"><div style={{ width: `${Math.round(100 * l.confidence)}%` }} /></div>
              </div>
            ))}
          </div>
        </div>
      )}
      <div className="card excerpt-card"><span className="label">Excerpt</span><p className="excerpt">{clip(reflow(segText(s.chars, seg)), 420)}</p></div>
      <div className="copy-row" style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
        <button className="btn" type="button" onClick={a.copyClause}><Icon name="copy" />Copy clause</button>
        <button className="btn" type="button" onClick={a.copyAll}><Icon name="copy" />{`Copy all ${flags.length}`}</button>
      </div>
      <Keys />
    </aside>
  );
}

export function Results({ res }: { res: ClassifyResult }) {
  return (
    <div className="shell">
      <Left res={res} />
      <Paper res={res} />
      <Right res={res} />
    </div>
  );
}
