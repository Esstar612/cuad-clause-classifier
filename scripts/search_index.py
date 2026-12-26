from __future__ import annotations

import argparse
import sys

import pandas as pd

from src import config, search

SPLITS = ("val", "test", "shift")


def load(model: str, splits=SPLITS):
    segments = pd.read_parquet(config.PROCESSED_DIR / "segments.parquet")
    contracts = pd.read_parquet(config.PROCESSED_DIR / "contracts.parquet")
    paths = [config.PREDICTIONS_DIR / f"{model}_{s}.parquet" for s in splits]
    missing = [p.name for p in paths if not p.exists()]
    if missing:
        sys.exit(f"missing predictions: {', '.join(missing)}")
    preds = pd.concat([pd.read_parquet(p, columns=["segment_id", "pred_labels", "model_name", "model_version"])
                       for p in paths], ignore_index=True)
    return segments[segments["segment_id"].isin(preds["segment_id"])], contracts, preds


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Index CUAD contracts and their predicted clauses into Elasticsearch.")
    ap.add_argument("--model", default="gemini")
    ap.add_argument("--splits", nargs="+", default=list(SPLITS), choices=SPLITS)
    ap.add_argument("--recreate", action="store_true", help="delete and recreate the index first")
    args = ap.parse_args(argv)
    s = search.settings()
    client = search.client_from_env()
    if client is None:
        sys.exit("SEARCH_URL is unset")
    segments, contracts, preds = load(args.model, args.splits)
    search.ensure_index(client, s["index"], recreate=args.recreate)
    n = search.index_docs(client, s["index"], search.cuad_docs(segments, contracts, preds))
    print(f"indexed {n} segments from {segments['contract_id'].nunique()} contracts "
          f"({args.model}, {'/'.join(args.splits)}) into {s['index']}")


if __name__ == "__main__":
    main()
