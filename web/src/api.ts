import { WAKE_LIMIT_MS, WAKE_NOTICE_MS, WAKE_PAUSE_MS, WAKE_TRY_MS } from "./constants";
import type { ClassifyResult, ModelsInfo, Point, UiError } from "./types";

export interface ApiError { status: number; detail: string }

export type Source = { kind: "pdf"; file: File } | { kind: "text"; text: string };

async function apiError(resp: Response): Promise<ApiError> {
  let detail: unknown;
  try { detail = (await resp.json()).detail; } catch { detail = resp.statusText; }
  return { status: resp.status, detail: typeof detail === "string" ? detail : JSON.stringify(detail) };
}

export async function classify(api: string, source: Source, model: string, point: Point, signal: AbortSignal): Promise<ClassifyResult> {
  let resp: Response;
  if (source.kind === "pdf") {
    const body = new FormData();
    body.append("file", source.file);
    body.append("model", model);
    body.append("operating_point", point);
    resp = await fetch(`${api}/classify/pdf`, { method: "POST", body, signal });
  } else {
    resp = await fetch(`${api}/classify`, {
      method: "POST", signal, headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: source.text, model, operating_point: point }),
    });
  }
  if (!resp.ok) throw await apiError(resp);
  return resp.json();
}

const isApiError = (e: unknown): e is ApiError => typeof e === "object" && e !== null && "status" in e;

export function explain(err: unknown): UiError | null {
  if ((err as { name?: string } | null)?.name === "AbortError") return null;
  if (!isApiError(err)) {
    return { where: "global", title: "We could not reach the model server",
             body: "Your contract is still here. Check your connection and try again in a moment." };
  }
  const d = err.detail || "";
  if (err.status === 413 && /file/.test(d)) {
    return { where: "input", title: "This file is too large", body: `${d}. Try a compressed copy, or paste the text.` };
  }
  if (err.status === 413) {
    return { where: "input", title: "This text is too long", body: `${d}. Split the contract and review each part.` };
  }
  if (err.status === 400 && /PDF/i.test(d)) {
    return { where: "input", title: "We could not open this PDF",
             body: "It may be password protected or damaged. Remove the password or export a fresh copy." };
  }
  if (err.status === 422) {
    return { where: "input", title: "No text found",
             body: "Nothing readable came out, even after OCR. Check the pages are not blank, or try a clearer scan." };
  }
  return { where: "global", title: `The review failed (${err.status})`, body: d };
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export async function waitForModels(api: string, onWaking: (waking: boolean) => void): Promise<ModelsInfo> {
  const started = Date.now();
  let lastErr: unknown = null;
  let waking = false;
  while (Date.now() - started < WAKE_LIMIT_MS) {
    try {
      const resp = await fetch(`${api}/models`, { signal: AbortSignal.timeout(WAKE_TRY_MS) });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const body = await resp.json();
      if (!body?.served || typeof body.served !== "object" || !Object.keys(body.served).length) {
        throw new Error("no models served yet");
      }
      return body;
    } catch (err) {
      lastErr = err;
      const now = Date.now() - started > WAKE_NOTICE_MS;
      if (now !== waking) { waking = now; onWaking(now); }
      if (Date.now() - started < WAKE_LIMIT_MS) await sleep(WAKE_PAUSE_MS);
    }
  }
  throw lastErr;
}
