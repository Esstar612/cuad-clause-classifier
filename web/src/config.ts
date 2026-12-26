const LIVE_API = "https://clause-review-api-128190849177.us-central1.run.app";

export function apiUrl(hostname: string, override?: string): string {
  if (override) return override.replace(/\/$/, "");
  return ["localhost", "127.0.0.1"].includes(hostname) ? `http://${hostname}:8000` : LIVE_API;
}

export const API = apiUrl(location.hostname, import.meta.env.VITE_API_URL);
export const REPO = "https://github.com/Esstar612/cuad-clause-classifier";
