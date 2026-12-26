import { REPO } from "../config";
import { POINT_NAMES, POINTS } from "../constants";
import { useActions, useReviewState } from "../store";
import { compareModels, modelName, pointsFor, servedModels } from "../text";
import { Icon } from "./Icon";

export function Top() {
  const s = useReviewState();
  const a = useActions();
  const res = a.result();
  const brand = (
    <button className="brand" type="button" aria-label="Clause Review, start over" onClick={a.goStart}>
      <span className="logo"><Icon name="logo" /></span><span>Clause Review</span>
    </button>
  );
  if (s.view === "start" || !res) {
    return (
      <header className="top">
        {brand}
        <span className="pill" style={{ marginLeft: 4 }}>Review aid</span>
        <nav className="top-right links" aria-label="Project">
          <a href={`${REPO}/blob/main/docs/results.md`} className="hide-sm">How it was evaluated</a>
          <a href={REPO}>Code and evaluation</a>
        </nav>
      </header>
    );
  }
  const pages = s.extraction ? `${s.extraction.pages} pages, ` : "";
  const canCompare = compareModels(s.info, s.model, s.point).length === 2;
  return (
    <header className="top">
      {brand}
      <span className="divider" />
      <span className="chip">
        <Icon name="file" />
        <span className="name">{s.docName}</span>
        <span className="faint" style={{ whiteSpace: "nowrap" }}>{`${pages}${res.segments_total} segments`}</span>
      </span>
      <div className="top-right">
        <label style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
          <span className="label">Model</span>
          <select className="sel" aria-label="Model" value={s.model ?? ""} onChange={(e) => void a.switchTo(e.target.value, s.point)}>
            {servedModels(s.info).map((m) => <option key={m} value={m}>{modelName(m)}</option>)}
          </select>
        </label>
        <div className="sw" role="group" aria-label="Operating point">
          {POINTS.map((p) => (
            <button key={p} type="button" className={p === "high_recall" ? "warn" : undefined} aria-pressed={p === s.point}
              disabled={!pointsFor(s.info, s.model).includes(p)} onClick={() => void a.switchTo(s.model!, p)}>
              {POINT_NAMES[p]}
            </button>
          ))}
        </div>
        <button className="btn" type="button" onClick={() => void a.rerun()}><Icon name="rerun" />Re-run</button>
        {s.view === "compare"
          ? <button className="btn" type="button" onClick={a.closeCompare}><Icon name="back" />Back to document</button>
          : <button className="btn" type="button" disabled={!canCompare} onClick={() => void a.openCompare()}><Icon name="compare" />Compare</button>}
        <div className="menu">
          <button className="btn btn-p" type="button" aria-haspopup="true" aria-expanded={s.menuOpen} onClick={a.toggleMenu}>
            <Icon name="download" />Export
          </button>
          {s.menuOpen && (
            <div className="menu-list" role="menu">
              <button type="button" role="menuitem" onClick={a.exportCsv}>Download CSV</button>
              <button type="button" role="menuitem" onClick={a.exportJson}>Download JSON</button>
              <button type="button" role="menuitem" onClick={() => { a.closeMenu(); a.copyAll(); }}>Copy all flags</button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
