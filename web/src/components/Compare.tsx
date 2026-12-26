import { POINT_NAMES } from "../constants";
import type { CompareFilter } from "../review";
import { useActions, useReviewState } from "../store";
import { clip, compareRows, fmt, heldOutF1, modelName, reflow, resultKey, segText, type CompareEntry, type CompareKind } from "../text";

const KINDS: Record<CompareKind, string> = { both: "Agree", a: "Disagree", b: "Disagree", neither: "Neither" };
const sticky = { position: "sticky", top: 80 } as const;

function Cell({ entry }: { entry?: CompareEntry }) {
  if (!entry) return <span className="faint">Not flagged</span>;
  return <>{`Seg ${entry.segs.map((i) => i + 1).join(", ")}`} <span className="num faint">{fmt(entry.max)}</span></>;
}

export function Compare({ pair }: { pair: string[] }) {
  const s = useReviewState();
  const a = useActions();
  const [ma, mb] = pair;
  const all = compareRows(s.results[resultKey(ma, s.point)], s.results[resultKey(mb, s.point)], s.clauses.label_order);
  const count = (k: CompareKind) => all.filter((r) => r.kind === k).length;
  const rows = s.cmpFilter === "all" ? all : all.filter((r) => r.kind === s.cmpFilter);
  const disagree = count("a") + count("b");
  const pick = rows.find((r) => r.type === s.cmpPick) ?? rows[0];
  const head = (m: string) => {
    const f1 = heldOutF1(s.info, m);
    return <>{modelName(m)}{f1 !== null && <span className="num faint">{` ${fmt(f1, 4)}`}</span>}</>;
  };
  const groups: [CompareFilter, string, number][] = [
    ["all", "All clause types", all.length], ["both", "Both flag", count("both")], ["a", `${modelName(ma)} only`, count("a")],
    ["b", `${modelName(mb)} only`, count("b")], ["neither", "Neither", count("neither")],
  ];

  let detail;
  if (!pick) {
    detail = <aside className="card"><p className="muted">No clause types in this group.</p></aside>;
  } else if (pick.kind === "neither") {
    detail = (
      <aside className="card" style={sticky}>
        <span className="label">Neither model flags this</span>
        <h2 style={{ fontSize: 20, letterSpacing: "-.01em" }}>{pick.type}</h2>
        <p className="muted" style={{ fontSize: 13, lineHeight: 1.5 }}>{s.clauses.definitions[pick.type] ?? ""}</p>
        <p style={{ fontSize: 13, lineHeight: 1.5, color: "var(--warn)" }}>Not flagged is not the same as absent. Read the contract.</p>
      </aside>
    );
  } else {
    const flagger = pick.a ? ma : mb;
    const seg = (pick.a ?? pick.b)!.segs[0];
    const res = s.results[resultKey(flagger, s.point)];
    detail = (
      <aside className="card" style={sticky}>
        <span className="label">{pick.kind === "both" ? "Both flag" : "Disagreement"}, segment <span className="num">{seg + 1}</span></span>
        <h2 style={{ fontSize: 20, letterSpacing: "-.01em" }}>{pick.type}</h2>
        <p className="muted" style={{ fontSize: 13, lineHeight: 1.5 }}>{s.clauses.definitions[pick.type] ?? ""}</p>
        <div className="kv">
          <span>{modelName(ma)}</span><span className="num">{pick.a ? fmt(pick.a.max) : "No flag"}</span>
          <span>{modelName(mb)}</span><span className="num">{pick.b ? fmt(pick.b.max) : "No flag"}</span>
        </div>
        <p className="excerpt">{clip(reflow(segText(s.chars, res.segments[seg])), 500)}</p>
        <button className="btn" type="button" onClick={() => a.openInDocument(flagger, pick.type, seg)}>Open in document</button>
      </aside>
    );
  }

  return (
    <div className="compare">
      <div className="head">
        <div>
          <p className="label">{`Both models, ${POINT_NAMES[s.point].toLowerCase()}`}</p>
          <h1 style={{ fontSize: 30, letterSpacing: "-.02em", marginTop: 6 }}>{`${disagree} disagreement${disagree === 1 ? "" : "s"}`}</h1>
          <p className="muted" style={{ marginTop: 6 }}>Agreement does not prove either model right. Disagreements are a good place to start reading.</p>
        </div>
        <div className="counts" role="group" aria-label="Filter clause types">
          {groups.map(([k, label, n]) => (
            <button key={k} type="button" className={`card count${s.cmpFilter === k ? " on" : ""}`} aria-pressed={s.cmpFilter === k}
              onClick={() => a.setCmpFilter(k)}>
              <span className="faint" style={{ fontSize: 12 }}>{label}</span><span className="num">{n}</span>
            </button>
          ))}
        </div>
      </div>
      <div>
        <table className="cmp">
          <thead>
            <tr><th>Clause type</th><th>{head(ma)}</th><th>{head(mb)}</th><th>Result</th></tr>
          </thead>
          <tbody>
            {rows.length ? rows.map((r) => (
              <tr key={r.type} className={`pick${pick && r.type === pick.type ? " on" : ""}`} onClick={() => a.setCmpPick(r.type)}>
                <td><button type="button" className="rowbtn" onClick={(e) => { e.stopPropagation(); a.setCmpPick(r.type); }}>{r.type}</button></td>
                <td><Cell entry={r.a} /></td>
                <td><Cell entry={r.b} /></td>
                <td><span className={`pill ${r.kind === "both" ? "ok" : r.kind === "neither" ? "" : "warn"}`}>{KINDS[r.kind]}</span></td>
              </tr>
            )) : (
              <tr><td colSpan={4} className="faint">No clause types in this group.</td></tr>
            )}
          </tbody>
        </table>
        <p className="faint" style={{ fontSize: 12, marginTop: 8 }}>Numbers next to model names are held-out test macro-F1. Agreement is per clause type, not per segment.</p>
      </div>
      {detail}
    </div>
  );
}
