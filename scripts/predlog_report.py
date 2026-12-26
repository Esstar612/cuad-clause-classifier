from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from src import config
from src.predictions import read_label_order

PERCENTILES = (50, 90, 95, 99)
DRIFT_Z = 3.0
OOV_HIGH_PERCENTILE = 95.0
SEGMENTATION_NOTE = ("validation rates come from CUAD's segments; live text is split by segment_text, "
                     "so a shift in segment length alone can move every rate")


def fetch(conn, sql: str, params=()) -> pd.DataFrame:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [d.name for d in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)


def load(conn, since: datetime) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    req = fetch(conn, "SELECT * FROM prediction_request WHERE received_at >= %s", (since,))
    runs = fetch(conn, "SELECT r.*, q.service_mode FROM model_run r JOIN prediction_request q USING (request_id) "
                       "WHERE q.received_at >= %s", (since,))
    clauses = fetch(conn, "SELECT c.* FROM flagged_clause c JOIN model_run r USING (run_id) "
                          "JOIN prediction_request q USING (request_id) WHERE q.received_at >= %s", (since,))
    return req, runs, clauses


def percentiles(values: pd.Series) -> dict:
    v = pd.to_numeric(values, errors="coerce").dropna()
    out = {"n": len(v)}
    out.update({f"p{p}": (float(np.percentile(v, p)) if len(v) else np.nan) for p in PERCENTILES})
    return out


def volume(req: pd.DataFrame) -> dict[str, pd.DataFrame]:
    if req.empty:
        return {}
    day = pd.to_datetime(req["received_at"], utc=True).dt.strftime("%Y-%m-%d")
    by_day = req.assign(day=day, ok=req["http_status"] == 200).groupby("day").agg(
        requests=("request_id", "size"), ok=("ok", "sum"))
    by_day["error_share"] = 1 - by_day["ok"] / by_day["requests"]
    out = {"per day": by_day,
           "by endpoint and status": req.groupby(["endpoint", "http_status"]).size().rename("requests").to_frame(),
           "by mode and served model": req.groupby(["service_mode", req["served_model"].fillna("none")])
                                          .size().rename("requests").to_frame()}
    fell_back = req[req["fallback_reason"].notna()]
    if not fell_back.empty:
        reason = fell_back["fallback_reason"].str.split(":").str[0]
        out["fallbacks to the local model"] = fell_back.groupby(reason).size().rename("requests").to_frame()
    return out


def latency(req: pd.DataFrame, runs: pd.DataFrame) -> dict[str, pd.DataFrame]:
    out = {}
    ok = req[req["http_status"] == 200]
    if not ok.empty:
        out["request latency ms, successful requests"] = pd.DataFrame(
            {m: percentiles(g["total_latency_ms"]) for m, g in ok.groupby("served_model")}).T
    if not runs.empty:
        out["model latency ms per document"] = pd.DataFrame(
            {f"{role} | {m} | {s}": percentiles(g["latency_ms"])
             for (role, m, s), g in runs.groupby(["role", "model_name", "status"])}).T
    return out


def label_rates(runs: pd.DataFrame, clauses: pd.DataFrame, role: str = "served") -> pd.DataFrame:
    sel = runs[(runs["role"] == role) & runs["status"].isin(["ok"])]
    if sel.empty:
        return pd.DataFrame(columns=["model_name", "model_version", "operating_point", "label", "flagged",
                                     "segments", "rate"])
    sel = sel.assign(scored=sel["segments_total"] - sel["segments_not_classified"])
    keys = ["model_name", "model_version", "operating_point"]
    segments = sel.groupby(keys)["scored"].sum().rename("segments")
    flagged = (clauses.merge(sel[["run_id", *keys]], on="run_id").groupby([*keys, "label"]).size()
               .rename("flagged").reset_index())
    out = flagged.merge(segments.reset_index(), on=keys)
    out["rate"] = out["flagged"] / out["segments"]
    return out.sort_values([*keys, "flagged"], ascending=[True, True, True, False]).reset_index(drop=True)


def reference_rates(model: str) -> tuple[str, int, pd.Series]:
    path = config.PREDICTIONS_DIR / f"{model}_val.parquet"
    frame = pd.read_parquet(path, columns=["pred_labels", "model_version", "parse_failure"])
    frame = frame[~frame["parse_failure"].astype(bool)]
    counts = pd.Series(0, index=read_label_order(path), dtype=float)
    for labs in frame["pred_labels"]:
        for lab in labs:
            counts[lab["label"]] += 1
    return str(frame["model_version"].iloc[0]), len(frame), counts / len(frame)


def drift(live: pd.DataFrame, live_segments: int, ref_rates: pd.Series, ref_segments: int) -> pd.DataFrame:
    flagged = live.set_index("label")["flagged"].reindex(ref_rates.index, fill_value=0)
    live_rate = flagged / live_segments
    pooled = (flagged + ref_rates * ref_segments) / (live_segments + ref_segments)
    se = np.sqrt(pooled * (1 - pooled) * (1 / live_segments + 1 / ref_segments))
    z = (live_rate - ref_rates) / se.replace(0, np.nan)
    out = pd.DataFrame({"live_flagged": flagged.astype(int), "live_rate": live_rate, "validation_rate": ref_rates,
                        "difference": live_rate - ref_rates, "z": z})
    out["check"] = np.where(out["z"].abs() >= DRIFT_Z, "check", "")
    return out.reindex(out["z"].abs().sort_values(ascending=False, na_position="last").index)


def drift_reports(runs: pd.DataFrame, clauses: pd.DataFrame, reference=reference_rates) -> dict[str, pd.DataFrame]:
    out = {}
    rates = label_rates(runs, clauses)
    sel = runs[(runs["role"] == "served") & (runs["status"] == "ok") & (runs["operating_point"] == "balanced")]
    for (model, version), g in sel.groupby(["model_name", "model_version"]):
        try:
            ref_version, ref_n, ref = reference(model)
        except FileNotFoundError:
            continue
        title = f"label drift, {model} balanced, live against validation"
        if ref_version != version:
            out[title] = pd.DataFrame({"note": [f"live version {version} differs from validation version "
                                                f"{ref_version}; not compared"]})
            continue
        segments = int((g["segments_total"] - g["segments_not_classified"]).sum())
        live = rates[(rates["model_name"] == model) & (rates["model_version"] == version)
                     & (rates["operating_point"] == "balanced")]
        out[f"{title} ({segments} live segments, {ref_n} validation segments)"] = drift(live, segments, ref, ref_n)
    return out


def oov(req: pd.DataFrame) -> pd.DataFrame | None:
    pct = pd.to_numeric(req["oov_validation_percentile"], errors="coerce").dropna() if not req.empty else []
    if len(pct) == 0:
        return None
    return pd.DataFrame({"requests": [len(pct)], "median_validation_percentile": [float(np.median(pct))],
                         f"share_above_p{OOV_HIGH_PERCENTILE:g}": [float((pct > OOV_HIGH_PERCENTILE).mean())],
                         "expected_share_if_like_validation": [1 - OOV_HIGH_PERCENTILE / 100]})


def report(req: pd.DataFrame, runs: pd.DataFrame, clauses: pd.DataFrame, reference=reference_rates) -> str:
    if req.empty:
        return "No requests logged in this window."
    parts = []

    def add(title, frame):
        parts.append(f"## {title}\n{frame.to_string()}\n")

    for title, frame in volume(req).items():
        add(f"volume: {title}", frame)
    for title, frame in latency(req, runs).items():
        add(title, frame)
    rates = label_rates(runs, clauses)
    if not rates.empty:
        add("label distribution, served predictions", rates.set_index(["model_name", "operating_point", "label"])
            [["flagged", "segments", "rate"]])
    for title, frame in drift_reports(runs, clauses, reference).items():
        add(title, frame)
        parts.append(f"note: {SEGMENTATION_NOTE}\n")
    table = oov(req)
    if table is not None:
        add("input vocabulary against validation contracts", table)
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description="Live monitoring report over the prediction log")
    parser.add_argument("--days", type=float, default=7.0)
    args = parser.parse_args()
    from src.predlog import connect, database_url
    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    with connect(database_url()) as conn:
        req, runs, clauses = load(conn, since)
    print(f"# Prediction log, since {since.isoformat(timespec='seconds')}\n")
    print(report(req, runs, clauses))


if __name__ == "__main__":
    main()
