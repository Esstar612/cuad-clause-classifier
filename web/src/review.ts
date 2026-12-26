import { classify, explain, waitForModels, type Source } from "./api";
import { DEFAULT_LIMITS } from "./constants";
import { clauseLines, compareModels, exportRows, flagIndex, indices, pointsFor, resultKey, servedModels, toCsv } from "./text";
import type { ClassifyResult, Clauses, Extraction, Limits, Mode, ModelsInfo, Point, UiError, View } from "./types";

export type CompareFilter = "all" | "both" | "a" | "b" | "neither";

export interface State {
  info: ModelsInfo | null;
  clauses: Clauses;
  loadError: string | null;
  waking: boolean;
  mode: Mode;
  file: File | null;
  text: string;
  model: string | null;
  point: Point;
  view: View;
  error: UiError | null;
  results: Record<string, ClassifyResult>;
  docName: string;
  chars: string[];
  extraction: Extraction | null;
  active: number;
  pickedType: string | null;
  showAll: boolean;
  expanded: ReadonlySet<string>;
  nfOpen: boolean;
  menuOpen: boolean;
  cmpPick: string | null;
  cmpFilter: CompareFilter;
  loadingFor: { model: string; point: Point; started: number } | null;
  toast: string | null;
}

const TOAST_MS = 2200;

export function createReview(api: string, clauses: Clauses) {
  let state: State = {
    info: null, clauses, loadError: null, waking: false, mode: "pdf", file: null, text: "", model: null, point: "balanced",
    view: "start", error: null, results: {}, docName: "", chars: [], extraction: null, active: 0, pickedType: null,
    showAll: false, expanded: new Set(), nfOpen: false, menuOpen: false, cmpPick: null, cmpFilter: "all", loadingFor: null,
    toast: null,
  };
  const listeners = new Set<() => void>();
  let abort: AbortController | null = null;
  let returnView: View = "results";
  let source: Source | null = null;
  let toastTimer: ReturnType<typeof setTimeout> | undefined;

  const get = () => state;
  const set = (patch: Partial<State>) => {
    state = { ...state, ...patch };
    listeners.forEach((l) => l());
  };
  const subscribe = (l: () => void) => {
    listeners.add(l);
    return () => { listeners.delete(l); };
  };

  const result = () => (state.model ? state.results[resultKey(state.model, state.point)] : undefined);
  const limits = (): Limits => state.info?.limits ?? DEFAULT_LIMITS;
  const ready = () => !!(state.info && state.model && (state.mode === "pdf" ? state.file : state.text.trim()));

  function toast(msg: string) {
    set({ toast: msg });
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => set({ toast: null }), TOAST_MS);
  }

  async function copy(text: string, done: string) {
    try {
      await navigator.clipboard.writeText(text);
      toast(done);
    } catch {
      toast("Copy failed: the browser blocked the clipboard");
    }
  }

  let loading: Promise<void> | null = null;

  function init() {
    loading ??= load().finally(() => { loading = null; });
    return loading;
  }

  async function load() {
    set({ loadError: null });
    try {
      const info = await waitForModels(api, (waking) => set({ waking }));
      const models = servedModels(info);
      set({ info, waking: false, model: state.model && models.includes(state.model) ? state.model : models[0] ?? null });
    } catch (err) {
      const why = err instanceof Error ? err.message : String(err);
      set({ waking: false, loadError: `The model server did not respond. Your contract is still here; try again in a moment. (${why})` });
    }
  }

  async function run(model: string, point: Point): Promise<ClassifyResult | null> {
    abort?.abort();
    const ctrl = new AbortController();
    abort = ctrl;
    const prevView = state.view === "loading" ? returnView : state.view;
    returnView = prevView;
    set({ error: null, view: "loading", loadingFor: { model, point, started: Date.now() } });
    try {
      const out = await classify(api, source!, model, point, ctrl.signal);
      if (abort !== ctrl) return null;
      const patch: Partial<State> = { results: { ...state.results, [resultKey(model, point)]: out } };
      if (out.extraction) {
        patch.extraction = out.extraction;
        source = { kind: "text", text: out.extraction.text };
      }
      if (!state.chars.length) patch.chars = Array.from(out.extraction?.text ?? (source as { text: string }).text);
      set({ ...patch, view: prevView === "compare" ? "compare" : "results" });
      return out;
    } catch (err) {
      if (abort !== ctrl) return null;
      const e = explain(err);
      set({ error: e, view: e?.where === "input" || !result() ? "start" : prevView === "compare" ? "compare" : "results" });
      return null;
    } finally {
      if (abort === ctrl) {
        abort = null;
        set({ loadingFor: null });
      }
    }
  }

  function startReview() {
    const chars = Array.from(state.text).length;
    const max = limits().max_text_chars;
    if (state.mode === "paste" && chars > max) {
      set({ error: { where: "input", title: "This text is too long",
        body: `It has ${chars.toLocaleString()} characters; the limit is ${max.toLocaleString()}. Split the contract and review each part.` } });
      return;
    }
    if (!state.model) return;
    source = state.mode === "pdf" && state.file ? { kind: "pdf", file: state.file } : { kind: "text", text: state.text };
    set({ results: {}, extraction: null, chars: [], docName: state.mode === "pdf" && state.file ? state.file.name : "Pasted text",
          expanded: new Set(), showAll: false });
    void run(state.model, state.point).then((out) => {
      if (out) set({ active: flagIndex(out)[0] ?? 0, pickedType: null });
    });
  }

  function keepActive(out: ClassifyResult) {
    const flags = flagIndex(out);
    return flags.includes(state.active) ? state.active : flags[0] ?? 0;
  }

  async function openCompare(model = state.model, point = state.point) {
    const pair = compareModels(state.info, model, point);
    if (pair.length < 2) {
      set({ view: "results" });
      return;
    }
    for (const m of pair) {
      if (!state.results[resultKey(m, point)] && !(await run(m, point))) return;
    }
    set({ view: "compare", cmpPick: null, cmpFilter: "all" });
  }

  async function switchTo(model: string, requested: Point) {
    const point = pointsFor(state.info, model).includes(requested) ? requested : "balanced";
    const wasCompare = state.view === "compare";
    set({ menuOpen: false });
    const cached = state.results[resultKey(model, point)];
    const out = cached ?? (await run(model, point));
    if (!out) return;
    set({ model, point, active: keepActive(out) });
    if (wasCompare) await openCompare(model, point);
  }

  async function rerun() {
    if (!state.model) return;
    const out = await run(state.model, state.point);
    if (out) set({ active: keepActive(out) });
  }

  function select(i: number, scroll = true) {
    set({ active: i });
    if (scroll) setTimeout(() => document.getElementById(`seg-${i}`)?.scrollIntoView?.({ behavior: "smooth", block: "center" }));
  }

  function step(dir: 1 | -1) {
    set({ pickedType: null });
    const res = result();
    if (!res) return;
    const flags = flagIndex(res);
    if (!flags.length) return;
    const pos = flags.indexOf(state.active);
    const next = pos < 0 ? (dir > 0 ? 0 : flags.length - 1) : (pos + dir + flags.length) % flags.length;
    select(flags[next]);
  }

  function jumpToType(label: string) {
    const res = result();
    if (!res) return;
    const hits = indices(res.segments, (s) => s.labels.some((l) => l.label === label));
    const after = hits.find((i) => i > state.active);
    set({ pickedType: label });
    select(after !== undefined && hits.includes(state.active) ? after : hits[0]);
  }

  function download(name: string, type: string, body: string) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([body], { type }));
    a.download = name;
    document.body.append(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }

  const actions = {
    init,
    startReview,
    rerun,
    switchTo,
    openCompare: () => openCompare(),
    select,
    step,
    jumpToType,
    ready,
    limits,
    result,
    cancel: () => abort?.abort(),
    goStart: () => set({ view: "start", error: null }),
    closeCompare: () => set({ view: "results" }),
    dismissError: () => set({ error: null }),
    setMode: (mode: Mode) => set({ mode, error: null }),
    setText: (text: string) => set({ text, error: null }),
    setModel: (model: string) => set({ model, point: pointsFor(state.info, model).includes(state.point) ? state.point : "balanced" }),
    setPoint: (point: Point) => set({ point }),
    chooseFile(file: File | null) {
      const max = limits().max_upload_mb;
      if (file && file.size > max * 1e6) {
        set({ file: null, error: { where: "input", title: "This file is too large",
          body: `${file.name} is ${(file.size / 1e6).toFixed(1)} MB; the limit is ${max} MB. Try a compressed copy, or paste the text.` } });
      } else {
        set({ file, error: null });
      }
    },
    toggleShowAll: () => set({ showAll: !state.showAll }),
    toggleRun(runId: string) {
      const expanded = new Set(state.expanded);
      if (expanded.has(runId)) expanded.delete(runId); else expanded.add(runId);
      set({ expanded });
    },
    toggleNotFound: () => set({ nfOpen: !state.nfOpen }),
    toggleMenu: () => set({ menuOpen: !state.menuOpen }),
    closeMenu: () => set({ menuOpen: false }),
    pickType: (pickedType: string) => set({ pickedType }),
    setCmpFilter: (cmpFilter: CompareFilter) => set({ cmpFilter, cmpPick: null }),
    setCmpPick: (cmpPick: string) => set({ cmpPick }),
    openInDocument(model: string, type: string, seg: number) {
      set({ model, view: "results", pickedType: type });
      select(seg);
    },
    copyClause() {
      const res = result();
      if (res) void copy(clauseLines(state.chars, res, state.active), "Copied this clause");
    },
    copyAll() {
      const res = result();
      if (!res) return;
      const flags = flagIndex(res);
      void copy(flags.map((i) => clauseLines(state.chars, res, i)).join("\n\n"), `Copied ${flags.length} flagged segments`);
    },
    exportCsv() {
      const res = result();
      set({ menuOpen: false });
      if (res) download("clause-review.csv", "text/csv", toCsv(exportRows(state.chars, res)));
    },
    exportJson() {
      const res = result();
      set({ menuOpen: false });
      if (!res) return;
      const body = { document: state.docName, model: res.model, model_version: res.model_version, operating_point: res.operating_point,
                     notices: res.notices, flags: exportRows(state.chars, res) };
      download("clause-review.json", "application/json", JSON.stringify(body, null, 2));
    },
  };

  return { get, subscribe, actions };
}

export type Review = ReturnType<typeof createReview>;
export type Actions = Review["actions"];
