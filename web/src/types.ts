export type Point = "balanced" | "high_recall";
export type Mode = "pdf" | "paste";
export type View = "start" | "loading" | "results" | "compare";

export interface Label {
  label: string;
  confidence: number;
}

export interface Segment {
  start: number;
  end: number;
  scored: boolean;
  labels: Label[];
}

export interface Extraction {
  pages: number;
  ocr_pages: number[];
  warnings: string[];
  text: string;
  page_starts?: number[];
}

export interface InputCheck {
  oov_rate: number;
  validation_percentile: number;
}

export interface ClassifyResult {
  model: string;
  model_version: string;
  operating_point: Point;
  operating_point_note?: string;
  notices: string[];
  segments_total: number;
  segments: Segment[];
  input_check?: InputCheck;
  extraction?: Extraction;
}

export interface ServedModel {
  version: string;
  operating_points: Point[];
  held_out?: Record<string, { macro_f1: number; micro_f1: number }>;
  caveat?: string;
}

export interface Limits {
  max_upload_mb: number;
  max_text_chars: number;
}

export interface ModelsInfo {
  served: Record<string, ServedModel>;
  operating_points: Record<string, string>;
  notices?: string[];
  limits?: Limits;
}

export interface Clauses {
  source?: string;
  label_order: string[];
  definitions: Record<string, string>;
}

export interface UiError {
  where: "input" | "global";
  title: string;
  body: string;
}
