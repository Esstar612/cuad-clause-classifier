import type { Limits, Point } from "./types";

export const WAKE_LIMIT_MS = 150000;
export const WAKE_TRY_MS = 30000;
export const WAKE_PAUSE_MS = 5000;
export const WAKE_NOTICE_MS = 3000;
export const WAKE_TEXT = "The server starts on demand, so the first review after a quiet spell can take up to a minute.";
export const DEFAULT_LIMITS: Limits = { max_upload_mb: 20, max_text_chars: 1000000 };

export const MODELS: Record<string, { name: string; desc: string }> = {
  "transformer-tuned": { name: "Tuned legal-BERT", desc: "Fine-tuned transformer. The stronger local model." },
  baseline: { name: "Baseline", desc: "TF-IDF and logistic regression. Fast and simple." },
  "fireworks-deepseek": { name: "DeepSeek V4.1 Flash", desc: "Open-weights LLM on Fireworks. Sends the text to Fireworks." },
  gemini: { name: "Gemini 3.8 Flash", desc: "LLM on Google. Sends the text to Google." },
};

export const POINTS: Point[] = ["balanced", "high_recall"];
export const POINT_NAMES: Record<Point, string> = { balanced: "Balanced", high_recall: "High recall" };
export const POINT_DESC: Record<Point, string> = {
  balanced: "Best balance of precision and recall. Recommended.",
  high_recall: "Catches more clauses, with many more false flags.",
};

export const VAL_MICRO_PRECISION: Record<string, Record<Point, number>> = {
  baseline: { balanced: 0.6667, high_recall: 0.1734 },
  "transformer-tuned": { balanced: 0.6883, high_recall: 0.0454 },
  "fireworks-deepseek": { balanced: 0.6806, high_recall: 0.4724 },
};

export const FALLBACK_NOTICES = [
  "Every flag is a suggestion for a lawyer to check; none is a decision.",
  "Unflagged text is not cleared: no model here finds every clause.",
  "Segments marked \"not classified\" were not scored and must be read.",
];

export const FEATURED_TYPES = ["Governing Law", "Anti-Assignment", "Change Of Control", "Cap On Liability", "Non-Compete",
  "Expiration Date", "License Grant", "Exclusivity", "Termination For Convenience", "Audit Rights"];
