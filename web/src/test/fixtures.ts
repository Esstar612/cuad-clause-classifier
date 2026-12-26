import type { ClassifyResult, Clauses, ModelsInfo, Point, Segment } from "../types";

export const CLAUSES: Clauses = {
  source: "CUAD v1 category descriptions",
  label_order: ["Governing Law", "Anti-Assignment", "Audit Rights"],
  definitions: { "Governing Law": "Which law governs.", "Anti-Assignment": "Consent to assign.", "Audit Rights": "Right to audit." },
};

export const INFO: ModelsInfo = {
  served: {
    baseline: { version: "b1", operating_points: ["balanced", "high_recall"], held_out: { "test | Rule A": { macro_f1: 0.6311, micro_f1: 0.66 } } },
    "transformer-tuned": { version: "t1", operating_points: ["balanced", "high_recall"], held_out: { "test | Rule A": { macro_f1: 0.6695, micro_f1: 0.69 } } },
  },
  operating_points: { balanced: "Rule B thresholds", high_recall: "lowered thresholds" },
  notices: ["Every flag is a suggestion for a lawyer to check; none is a decision."],
  limits: { max_upload_mb: 20, max_text_chars: 1000000 },
};

export const PARAGRAPHS = [
  "This Agreement is governed by the laws of New York.",
  "The parties met.",
  "Nothing else here.",
  "Neither party may assign this Agreement.",
  "Unreadable table.",
];
export const TEXT = PARAGRAPHS.join("\n\n");

export function segments(labels: Record<number, [string, number][]>, unscored: number[] = []): Segment[] {
  let start = 0;
  return PARAGRAPHS.map((p, i) => {
    const seg = { start, end: start + p.length, scored: !unscored.includes(i),
                  labels: (labels[i] ?? []).map(([label, confidence]) => ({ label, confidence })) };
    start += p.length + 2;
    return seg;
  });
}

export function result(model: string, point: Point, segs: Segment[], extra: Partial<ClassifyResult> = {}): ClassifyResult {
  return { model, model_version: `${model}-v`, operating_point: point, notices: [], segments_total: segs.length, segments: segs, ...extra };
}
