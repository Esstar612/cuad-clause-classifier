import { useEffect } from "react";
import { Compare } from "./components/Compare";
import { Loading } from "./components/Loading";
import { Notices } from "./components/Notices";
import { Results } from "./components/Results";
import { Start } from "./components/Start";
import { Top } from "./components/Top";
import { useActions, useReviewState } from "./store";
import { compareModels, resultKey } from "./text";

const FORM_TAGS = /^(INPUT|TEXTAREA|SELECT)$/;

export function App() {
  const s = useReviewState();
  const a = useActions();

  useEffect(() => { void a.init(); }, [a]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || FORM_TAGS.test((e.target as HTMLElement).tagName)) return;
      const res = a.result();
      if (s.view !== "results" || !res) return;
      const k = e.key.toLowerCase();
      if (k === "j") a.step(1);
      else if (k === "k") a.step(-1);
      else if (k === "u") a.toggleShowAll();
      else if (k === "c" && res.segments[s.active]?.labels.length) a.copyClause();
      else if (k === "escape" && s.menuOpen) a.closeMenu();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [a, s.view, s.active, s.menuOpen]);

  useEffect(() => {
    if (!s.menuOpen) return;
    const onClick = (e: MouseEvent) => {
      if (!(e.target as HTMLElement).closest(".menu")) a.closeMenu();
    };
    document.addEventListener("click", onClick);
    return () => document.removeEventListener("click", onClick);
  }, [a, s.menuOpen]);

  const res = a.result();
  const pair = compareModels(s.info, s.model, s.point);
  const compareReady = pair.length === 2 && pair.every((m) => s.results[resultKey(m, s.point)]);
  let body;
  if (s.view === "loading") body = <Loading />;
  else if (s.view === "compare" && compareReady) body = <Compare pair={pair} />;
  else if ((s.view === "results" || s.view === "compare") && res) body = <Results res={res} />;
  else body = <Start />;

  return (
    <>
      <Top />
      <Notices />
      {s.view === "results" && res ? <div id="app">{body}</div> : <main id="app">{body}</main>}
      <div className="toast" role="status" hidden={!s.toast}>{s.toast}</div>
    </>
  );
}
