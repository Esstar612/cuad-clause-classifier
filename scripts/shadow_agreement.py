from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from scripts.predlog_report import fetch, percentiles

PAIRS_SQL = """
SELECT q.request_id, q.received_at, q.operating_point,
       s.run_id AS served_run, s.model_name AS served_model, s.model_version AS served_version,
       s.segments_total, w.run_id AS shadow_run, w.model_name AS shadow_model, w.model_version AS shadow_version,
       w.status AS shadow_status, w.error AS shadow_error, w.latency_ms AS shadow_latency_ms,
       w.cost_usd AS shadow_cost_usd, w.segments_not_classified AS shadow_not_classified
FROM prediction_request q
JOIN model_run s ON s.request_id = q.request_id AND s.role = 'served'
JOIN model_run w ON w.request_id = q.request_id AND w.role = 'shadow'
WHERE q.service_mode = 'shadow' AND q.received_at >= %s
"""
CLAUSES_SQL = """
SELECT c.run_id, c.segment_index, c.label FROM flagged_clause c
JOIN model_run r USING (run_id) JOIN prediction_request q USING (request_id)
WHERE q.service_mode = 'shadow' AND q.received_at >= %s
"""


def load(conn, since: datetime) -> tuple[pd.DataFrame, pd.DataFrame]:
    return fetch(conn, PAIRS_SQL, (since,)), fetch(conn, CLAUSES_SQL, (since,))


def kappa(both: int, a_only: int, b_only: int, neither: int) -> float:
    n = both + a_only + b_only + neither
    if n == 0:
        return np.nan
    observed = (both + neither) / n
    pa, pb = (both + a_only) / n, (both + b_only) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    return np.nan if expected == 1 else (observed - expected) / (1 - expected)


def flag_sets(clauses: pd.DataFrame) -> dict[int, set[tuple[int, str]]]:
    out: dict[int, set[tuple[int, str]]] = {}
    for r in clauses.itertuples():
        out.setdefault(r.run_id, set()).add((r.segment_index, r.label))
    return out


def label_agreement(pairs: pd.DataFrame, clauses: pd.DataFrame) -> pd.DataFrame:
    flags = flag_sets(clauses)
    counts: dict[str, list[int]] = {}
    for p in pairs.itertuples():
        local, llm = flags.get(p.served_run, set()), flags.get(p.shadow_run, set())
        for lab in {lab for _, lab in local | llm}:
            a = {i for i, name in local if name == lab}
            b = {i for i, name in llm if name == lab}
            c = counts.setdefault(lab, [0, 0, 0, 0])
            c[0] += len(a & b)
            c[1] += len(a - b)
            c[2] += len(b - a)
    total = int(pairs["segments_total"].sum())
    rows = []
    for lab, (both, a_only, b_only, _) in counts.items():
        neither = total - both - a_only - b_only
        rows.append({"label": lab, "both": both, "local_only": a_only, "llm_only": b_only,
                     "positive_agreement": 2 * both / (2 * both + a_only + b_only),
                     "kappa": kappa(both, a_only, b_only, neither)})
    out = pd.DataFrame(rows, columns=["label", "both", "local_only", "llm_only", "positive_agreement", "kappa"])
    return out.sort_values("positive_agreement").set_index("label")


def document_agreement(pairs: pd.DataFrame, clauses: pd.DataFrame) -> pd.DataFrame:
    flags = flag_sets(clauses)
    same_doc, same_seg, segs = 0, 0, 0
    for p in pairs.itertuples():
        local, llm = flags.get(p.served_run, set()), flags.get(p.shadow_run, set())
        same_doc += local == llm
        for i in range(int(p.segments_total)):
            same_seg += {n for j, n in local if j == i} == {n for j, n in llm if j == i}
        segs += int(p.segments_total)
    both = sum(len(flags.get(p.served_run, set()) & flags.get(p.shadow_run, set())) for p in pairs.itertuples())
    local_n = sum(len(flags.get(p.served_run, set())) for p in pairs.itertuples())
    llm_n = sum(len(flags.get(p.shadow_run, set())) for p in pairs.itertuples())
    return pd.DataFrame({"documents": [len(pairs)], "identical_documents": [same_doc / len(pairs)],
                         "segments": [segs], "identical_segments": [same_seg / segs if segs else np.nan],
                         "local_flags": [local_n], "llm_flags": [llm_n],
                         "positive_agreement_all_labels": [2 * both / (local_n + llm_n) if local_n + llm_n
                                                           else np.nan]})


def report(pairs: pd.DataFrame, clauses: pd.DataFrame, include_late: bool = False) -> str:
    if pairs.empty:
        return "No shadow pairs logged in this window."
    parts = []

    def add(title, frame):
        parts.append(f"## {title}\n{frame.to_string()}\n")

    add("shadow outcomes (timeout: answered too late, or never; llm mode would have fallen back)",
        pairs.groupby(["shadow_model", "shadow_status"]).size().rename("requests").to_frame()
        .assign(share=lambda d: d["requests"] / len(pairs)))
    add("shadow latency ms per document", pd.DataFrame(
        {s: percentiles(g["shadow_latency_ms"]) for s, g in pairs.groupby("shadow_status")}).T)
    add("shadow cost", pd.DataFrame({"total_usd": [float(pairs["shadow_cost_usd"].fillna(0).sum())],
                                     "mean_usd_per_request": [float(pairs["shadow_cost_usd"].fillna(0).mean())]}))
    usable = ("ok", "timeout") if include_late else ("ok",)
    comparable = pairs[pairs["shadow_status"].isin(usable) & (pairs["shadow_not_classified"].fillna(0) == 0)]
    if comparable.empty:
        parts.append("No shadow runs to compare.")
        return "\n".join(parts)
    for (point, local, llm), g in comparable.groupby(["operating_point", "served_model", "shadow_model"]):
        title = f"{local} (served) against {llm} (shadow), {point}, shadow status in {', '.join(usable)}"
        add(f"{title}: documents", document_agreement(g, clauses))
        add(f"{title}: per label", label_agreement(g, clauses))
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description="Agreement between served and shadow predictions")
    parser.add_argument("--days", type=float, default=30.0)
    parser.add_argument("--include-late", action="store_true",
                        help="also compare shadow answers that arrived after the timeout")
    args = parser.parse_args()
    from src.predlog import connect, database_url
    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    with connect(database_url()) as conn:
        pairs, clauses = load(conn, since)
    print(f"# Shadow agreement, since {since.isoformat(timespec='seconds')}\n")
    print(report(pairs, clauses, args.include_late))


if __name__ == "__main__":
    main()
