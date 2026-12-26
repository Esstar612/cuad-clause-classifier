import { MODELS } from "./constants";
import type { ClassifyResult, Extraction, ModelsInfo, Point, Segment } from "./types";

export const modelName = (m: string) => MODELS[m]?.name ?? m;
export const fmt = (x: number, d = 2) => Number(x).toFixed(d);
export const clip = (t: string, n: number) => (t.length > n ? `${t.slice(0, n)}…` : t);
export const reflow = (t: string) =>
  t.split(/\n[ \t]*\n\s*/).map((p) => p.replace(/[ \t]*\n[ \t]*/g, " ")).join("\n\n");
export const resultKey = (m: string, p: Point) => `${m}|${p}`;

export function segText(chars: string[], s: Segment): string {
  return chars.slice(s.start, s.end).join("");
}

export function indices<T>(list: T[], pred: (x: T) => boolean): number[] {
  return list.map((x, i) => (pred(x) ? i : -1)).filter((i) => i >= 0);
}

export const flagIndex = (res: ClassifyResult) => indices(res.segments, (s) => s.labels.length > 0);

export function typeCounts(res: ClassifyResult): [string, number][] {
  const counts: Record<string, number> = {};
  for (const s of res.segments) for (const l of s.labels) counts[l.label] = (counts[l.label] ?? 0) + 1;
  return Object.entries(counts).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

export function belowTarget(note?: string): string[] {
  const m = /Below the target on validation: (.*)\.$/.exec(note ?? "");
  return m ? m[1].split(", ") : [];
}

export function servedModels(info: ModelsInfo | null): string[] {
  if (!info) return [];
  const order = Object.keys(MODELS);
  const rank = (m: string) => (order.includes(m) ? order.indexOf(m) : order.length);
  return Object.keys(info.served).sort((a, b) => rank(a) - rank(b));
}

export const pointsFor = (info: ModelsInfo | null, m: string | null): Point[] =>
  (m && info?.served[m]?.operating_points) || ["balanced"];

export const heldOutF1 = (info: ModelsInfo | null, m: string): number | null =>
  info?.served[m]?.held_out?.["test | Rule A"]?.macro_f1 ?? null;

export function compareModels(info: ModelsInfo | null, model: string | null, point: Point): string[] {
  if (!model) return [];
  const other = servedModels(info).find((m) => m !== model && pointsFor(info, m).includes(point));
  return other ? [model, other] : [];
}

export function pageOf(extraction: Extraction | null, start: number): number {
  const starts = extraction?.page_starts ?? [];
  let p = 0;
  while (p + 1 < starts.length && starts[p + 1] <= start) p++;
  return p + 1;
}

export function noticeParts(n: string): [string, string] {
  const lead = /^(.*?:|.*?(?= for | were ))/.exec(n);
  const cut = lead ? lead[0].length : 0;
  return [n.slice(0, cut), n.slice(cut)];
}

export function clauseLines(chars: string[], res: ClassifyResult, i: number): string {
  const s = res.segments[i];
  const labels = s.labels.map((l) => `${l.label} ${fmt(l.confidence)}`).join(", ");
  return `Segment ${i + 1} | ${labels}\n${segText(chars, s)}`;
}

export type CompareKind = "both" | "a" | "b" | "neither";
export interface CompareEntry { segs: number[]; max: number }
export interface CompareRow { type: string; a?: CompareEntry; b?: CompareEntry; kind: CompareKind }

export function compareRows(a: ClassifyResult, b: ClassifyResult, labelOrder: string[]): CompareRow[] {
  const by = (res: ClassifyResult) => {
    const out: Record<string, CompareEntry> = {};
    res.segments.forEach((s, i) => s.labels.forEach((l) => {
      const e = out[l.label] ?? (out[l.label] = { segs: [], max: 0 });
      e.segs.push(i);
      e.max = Math.max(e.max, l.confidence);
    }));
    return out;
  };
  const A = by(a);
  const B = by(b);
  const types = [...new Set([...labelOrder, ...Object.keys(A), ...Object.keys(B)])];
  const kind = (t: string): CompareKind => (A[t] && B[t] ? "both" : A[t] ? "a" : B[t] ? "b" : "neither");
  const order: Record<CompareKind, number> = { a: 0, b: 0, both: 1, neither: 2 };
  return types.map((t) => ({ type: t, a: A[t], b: B[t], kind: kind(t) }))
    .sort((x, y) => order[x.kind] - order[y.kind] || x.type.localeCompare(y.type));
}

export interface ExportRow {
  segment: number; start: number; end: number; clause_type: string; confidence: number | "";
  model: string; model_version: string; operating_point: Point; text: string;
}

export function exportRows(chars: string[], res: ClassifyResult): ExportRow[] {
  const rows: ExportRow[] = [];
  res.segments.forEach((s, i) => {
    const row = (clause_type: string, confidence: number | ""): ExportRow => ({
      segment: i + 1, start: s.start, end: s.end, clause_type, confidence, model: res.model,
      model_version: res.model_version, operating_point: res.operating_point, text: segText(chars, s),
    });
    for (const l of s.labels) rows.push(row(l.label, l.confidence));
    if (!s.scored) rows.push(row("NOT CLASSIFIED", ""));
  });
  return rows;
}

const CSV_COLUMNS: (keyof ExportRow)[] = ["segment", "start", "end", "clause_type", "confidence", "model", "model_version", "operating_point", "text"];

export function toCsv(rows: ExportRow[]): string {
  const esc = (v: unknown) => `"${String(v).replace(/"/g, '""')}"`;
  return [CSV_COLUMNS.join(","), ...rows.map((r) => CSV_COLUMNS.map((c) => esc(r[c])).join(","))].join("\n");
}

export function elapsed(ms: number): string {
  const s = Math.max(0, Math.floor(ms / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
