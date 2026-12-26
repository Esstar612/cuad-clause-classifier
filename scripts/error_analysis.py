from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src import config
from src.evaluate import load_predictions
from src.metrics import per_label
from src.report import MODELS

TARGETS = ("transformer", "transformer-tuned", "fireworks-deepseek")
THRESHOLDS = {"transformer": config.TRANSFORMER_DIR / "legal-bert" / "thresholds.json",
              "transformer-tuned": config.TUNED_DIR / "w-lr2e-5" / "epoch-4" / "thresholds.json",
              "fireworks-deepseek": config.MODELS_DIR / "fireworks-deepseek" / "thresholds.json"}
PAIRS_PER_MODEL = 8
EXAMPLE_LABELS = 3
SNIPPET_CHARS = 320


def counts(name: str) -> dict:
    df, labels, y_true, y_pred, proba = load_predictions(name, "val")
    recorded = json.loads((config.EVAL_DIR / f"{name}.json").read_text())
    if set(df["model_version"]) != {recorded["model_version"]}:
        raise SystemExit(f"{name}: validation predictions are not the evaluated version {recorded['model_version']!r}")
    fp = y_pred & ~y_true
    fn = y_true & ~y_pred
    labeled = y_true.any(axis=1)
    pairs = y_true.T.astype(np.int64) @ fp.astype(np.int64)
    top = recorded["error_analysis_val"]["confused_pairs"]
    for row in top:
        a, b = labels.index(row["true"]), labels.index(row["predicted"])
        if pairs[a, b] != row["segments"]:
            raise SystemExit(f"{name}: confused pair {row} differs from the saved predictions")
    return {"labels": labels, "pairs": pairs, "top": top, "table": per_label(y_true, y_pred, proba, labels),
            "fp": int(fp.sum()), "fp_unlabeled": int(fp[~labeled].sum()), "fn": int(fn.sum()),
            "fn_none": int(fn[~y_pred.any(axis=1)].sum()), "segments": len(df),
            "failing": recorded["error_analysis_val"]["failing_labels"],
            "samples": recorded["error_analysis_val"]["samples"]}


def main() -> None:
    pd.set_option("display.width", 200)
    print("Validation error analysis from saved predictions (validation only; test errors are not examined). "
          "Post-hoc and descriptive; no model is loaded or rerun.")
    c = {m: counts(m) for m in MODELS}

    print("\n=== Error totals on validation, all 33 labels ===")
    print(pd.DataFrame([{"model": m, "false_positives": v["fp"], "fp_on_unlabeled_segments": v["fp_unlabeled"],
                         "fp_unlabeled_share": round(v["fp_unlabeled"] / max(v["fp"], 1), 3),
                         "false_negatives": v["fn"], "fn_with_no_prediction": v["fn_none"],
                         "fn_no_prediction_share": round(v["fn_none"] / max(v["fn"], 1), 3),
                         "failing_labels": len(v["failing"])} for m, v in c.items()]).to_string(index=False))

    labels = c[MODELS[0]]["labels"]
    keys = []
    for m in TARGETS:
        for row in c[m]["top"][:PAIRS_PER_MODEL]:
            if (row["true"], row["predicted"]) not in keys:
                keys.append((row["true"], row["predicted"]))
    print(f"\n=== Confused pairs (true A, also predicted B, B wrong): top {PAIRS_PER_MODEL} of each of "
          f"{', '.join(TARGETS)}, counted for every model ===")
    print(pd.DataFrame([{"true": a, "also_predicted": b,
                         **{m: int(c[m]["pairs"][labels.index(a), labels.index(b)]) for m in MODELS}}
                        for a, b in keys]).to_string(index=False))

    for m in TARGETS:
        t = c[m]["table"].assign(fp=lambda d: d["predicted"] - d["tp"], fn=lambda d: d["support"] - d["tp"])
        print(f"\n=== {m}: per-label validation precision, recall and F1 at Rule B, by F1 ===")
        print(t[["label", "support", "predicted", "tp", "fp", "fn", "precision", "recall", "f1"]]
              .sort_values("f1").round(3).to_string(index=False))
        print(f"Failing labels (F1 below 0.30 or zero recall): {c[m]['failing']}")
        thr = json.loads(THRESHOLDS[m].read_text())
        print(f"Rule B thresholds: median {np.median(list(thr.values())):.3f}; failing labels: "
              + ", ".join(f"{lab} {thr[lab]:.3f}" for lab in c[m]["failing"]))

    for m in TARGETS:
        print(f"\n=== {m}: worked examples (seeded samples saved by src.evaluate, first {EXAMPLE_LABELS} "
              "failing labels, one false negative and one false positive each) ===")
        for lab in c[m]["failing"][:EXAMPLE_LABELS]:
            for kind in ("false_negative", "false_positive"):
                s = next((s for s in c[m]["samples"] if s["label"] == lab and s["kind"] == kind), None)
                if s is None:
                    print(f"\n[{lab} | {kind}] none on validation")
                    continue
                print(f"\n[{lab} | {kind} | {s['segment_id']} | p={s['p']:.3f}]\ntrue={s['true']}\n"
                      f"predicted={s['predicted']}\n{' '.join(s['text'].split())[:SNIPPET_CHARS]}")


if __name__ == "__main__":
    main()
