from __future__ import annotations

import argparse
import gc
import json
import os
import subprocess
import sys
import tempfile
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from src import config
from src import transformer as T

CPU = torch.device("cpu")
PRECISIONS = ("fp32", "int8")
INT8_SUFFIX = "|int8-dynamic"
MARKER = config.TUNED_DIR / "int8_heldout_run.json"
BENCH_OUT = config.EVAL_DIR / "quantize_bench.json"
LATENCY_NOTE = f"CPU, {config.QUANTIZE_THREADS} threads, tokenization included, model loaded and warmed"


def quantize(model) -> torch.nn.Module:
    engines = torch.backends.quantized.supported_engines
    torch.backends.quantized.engine = "x86" if "x86" in engines else "fbgemm" if "fbgemm" in engines else "qnnpack"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return torch.ao.quantization.quantize_dynamic(model.to(CPU).eval(), {torch.nn.Linear},
                                                      dtype=torch.qint8, inplace=True)


def load_tuned(precision: str = "fp32"):
    if precision not in PRECISIONS:
        raise ValueError(f"precision must be one of {PRECISIONS}, not {precision!r}")
    from src.infer import artifacts
    art = artifacts(config.TUNED_MODEL_NAME)
    tok = AutoTokenizer.from_pretrained(art.directory)
    model = AutoModelForSequenceClassification.from_pretrained(art.directory).float()
    if precision == "int8":
        return quantize(model), tok, art, art.version + INT8_SUFFIX
    return model, tok, art, art.version


def _rss_mb() -> float:
    out = subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True, check=True)
    return int(out.stdout.split()[0]) / 1024


def _peak_rss_mb() -> float:
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 2**20 if sys.platform == "darwin" else peak / 1024


def bench_contracts(segments: pd.DataFrame) -> list[pd.DataFrame]:
    val = segments[segments["split"] == "val"]
    ids = np.sort(val["contract_id"].unique())
    pick = np.random.default_rng(config.SEED).choice(ids, size=config.QUANTIZE_BENCH_CONTRACTS, replace=False)
    return [val[val["contract_id"] == c].reset_index(drop=True) for c in sorted(pick)]


def predict() -> None:
    from src.fresh.build import refuse_rerun
    from src.metrics import summary
    from src.predictions import read_label_order
    refuse_rerun(MARKER, fresh=False, force=False)
    model, tok, art, version = load_tuned("int8")
    segments, _, _, label_order = T.load_data()
    if label_order != art.label_order:
        raise SystemExit("Label order differs from the saved model")
    MARKER.write_text(json.dumps({"started_utc": T._now(), "model_version": version,
                                  "engine": torch.backends.quantized.engine}))
    name = config.TUNED_MODEL_NAME + "-int8"
    for split in ("val", "test", "shift"):
        part = segments[segments["split"] == split].reset_index(drop=True)
        proba, n_trunc, batch_ms = T.predict_proba(model, tok, part["text"], on=CPU)
        pred = T.apply_thresholds(proba, label_order, art.rule_b)
        T.write_predictions(T.to_prediction_frame(part, proba, pred, label_order, name, version, batch_ms, 0.0),
                            config.PREDICTIONS_DIR / f"{name}_{split}.parquet", label_order,
                            {"latency_ms": T.BATCH_NOTE + "; CPU, all threads", "truncated_segments": n_trunc,
                             "thresholds": "fp32 Rule B, unchanged"})
        ref = pd.read_parquet(config.PREDICTIONS_DIR / f"{config.TUNED_MODEL_NAME}_{split}.parquet")
        if read_label_order(config.PREDICTIONS_DIR / f"{config.TUNED_MODEL_NAME}_{split}.parquet") != label_order:
            raise SystemExit(f"{split}: fp32 file has another label order")
        ref = ref.set_index("segment_id").loc[part["segment_id"]]
        ref_proba = np.vstack(ref["proba"].to_numpy())
        ref_pred = T.apply_thresholds(ref_proba, label_order, art.rule_b)
        s = summary(T.indicator(part["labels"], label_order), pred, proba, label_order)
        print(f"=== {split}: {len(part)} segments, {part['contract_id'].nunique()} contracts; "
              f"truncated {n_trunc}; {batch_ms:.3f} ms/segment ===")
        print({k: round(v, 4) if isinstance(v, float) else v for k, v in s.items()})
        print(f"against fp32: flags agree on {(pred == ref_pred).all(axis=1).mean():.4%} of segments and "
              f"{(pred == ref_pred).mean():.4%} of segment-label pairs; flips {int((pred & ~ref_pred).sum())} "
              f"on, {int((~pred & ref_pred).sum())} off; max |p difference| {np.abs(proba - ref_proba).max():.4f}")
    MARKER.write_text(json.dumps({**json.loads(MARKER.read_text()), "completed_utc": T._now()}))
    print(f"Run `python -m src.evaluate model {name}` and "
          f"`python -m src.evaluate compare {name} {config.TUNED_MODEL_NAME}`.")


def _doc_ms(model, tok, docs) -> list[float]:
    out = []
    for doc in docs:
        t0 = time.perf_counter()
        T.predict_proba(model, tok, doc["text"], warm=False, on=CPU)
        out.append(1000 * (time.perf_counter() - t0))
    return out


def _summary(ms: list[float], segments: int) -> dict:
    return {"n": len(ms), "p50_ms": float(np.median(ms)), "p95_ms": float(np.percentile(ms, 95)),
            "mean_ms_per_segment": float(sum(ms) / segments)}


def _serialized_mb(model) -> float:
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "state.pt"
        torch.save(model.state_dict(), path)
        return path.stat().st_size / 1e6


def memory(precision: str) -> None:
    torch.set_num_threads(config.QUANTIZE_THREADS)
    model, tok, _, _ = load_tuned(precision)
    gc.collect()
    T.predict_proba(model, tok, ["Warm-up segment one.", "Warm-up segment two."], on=CPU)
    after_load = _rss_mb()
    segments, _, _, _ = T.load_data()
    for doc in bench_contracts(segments):
        T.predict_proba(model, tok, doc["text"], warm=False, on=CPU)
    print(json.dumps({"rss_after_load_mb": after_load, "rss_after_scoring_mb": _rss_mb(),
                      "peak_rss_mb": _peak_rss_mb()}))


def bench() -> None:
    from src.baseline import single_segment_latency
    torch.set_num_threads(config.QUANTIZE_THREADS)
    segments, _, _, _ = T.load_data()
    docs = bench_contracts(segments)
    val = segments[segments["split"] == "val"].reset_index(drop=True)
    models = {p: load_tuned(p) for p in PRECISIONS}
    for p in PRECISIONS:
        model, tok = models[p][:2]
        T.predict_proba(model, tok, docs[0]["text"], warm=True, on=CPU)
    doc_ms = {p: [] for p in PRECISIONS}
    for _ in range(config.QUANTIZE_BENCH_PASSES):
        for doc in docs:
            for p in PRECISIONS:
                doc_ms[p] += _doc_ms(*models[p][:2], [doc])
    n_seg = sum(len(d) for d in docs) * config.QUANTIZE_BENCH_PASSES
    result = {"engine": torch.backends.quantized.engine, "threads": config.QUANTIZE_THREADS,
              "machine": f"{os.uname().sysname} {os.uname().machine}", "torch": torch.__version__,
              "contracts": [int(d["contract_id"].iloc[0]) for d in docs], "passes": config.QUANTIZE_BENCH_PASSES,
              "segments_per_pass": n_seg // config.QUANTIZE_BENCH_PASSES, "method": LATENCY_NOTE, "models": {}}
    fp32_file = models["fp32"][2].directory / "model.safetensors"
    for p in PRECISIONS:
        model, tok, _, version = models[p]
        single = single_segment_latency(lambda t: T.predict_proba(model, tok, t, warm=False, on=CPU)[0], val,
                                        where=LATENCY_NOTE)
        result["models"][p] = {"version": version, "document": _summary(doc_ms[p], n_seg), "single_segment": single,
                               "serialized_state_dict_mb": _serialized_mb(model)}
    result["models"]["fp32"]["safetensors_mb"] = fp32_file.stat().st_size / 1e6
    del models
    gc.collect()
    for p in PRECISIONS:
        out = subprocess.run([sys.executable, "-m", "src.quantize", "memory", "--precision", p],
                             capture_output=True, text=True, check=True)
        result["models"][p]["memory"] = json.loads(out.stdout.strip().splitlines()[-1])
    f, q = result["models"]["fp32"], result["models"]["int8"]
    result["ratios"] = {"document_p50_speedup": f["document"]["p50_ms"] / q["document"]["p50_ms"],
                        "document_p95_speedup": f["document"]["p95_ms"] / q["document"]["p95_ms"],
                        "single_segment_median_speedup": f["single_segment"]["median_ms"]
                        / q["single_segment"]["median_ms"],
                        "size_int8_over_fp32": q["serialized_state_dict_mb"] / f["serialized_state_dict_mb"],
                        "rss_after_load_int8_over_fp32": q["memory"]["rss_after_load_mb"]
                        / f["memory"]["rss_after_load_mb"]}
    BENCH_OUT.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    print(f"Wrote {BENCH_OUT}")


def _group(op: str) -> str:
    if "linear" in op or "addmm" in op or op in ("aten::mm", "aten::matmul") or "quantized" in op:
        return "linear layers"
    if any(k in op for k in ("attention", "bmm", "softmax", "baddbmm")):
        return "attention"
    if "layer_norm" in op:
        return "layer norm"
    if "gelu" in op:
        return "gelu"
    if "embedding" in op:
        return "embeddings"
    if "tokenize" in op:
        return "tokenization"
    return "other"


def profile() -> None:
    from torch.profiler import ProfilerActivity, record_function
    from torch.profiler import profile as torch_profile
    torch.set_num_threads(config.QUANTIZE_THREADS)
    segments, _, _, _ = T.load_data()
    docs = bench_contracts(segments)
    doc = sorted(docs, key=len)[len(docs) // 2]
    print(f"Contract {int(doc['contract_id'].iloc[0])}: {len(doc)} validation segments, "
          f"{config.QUANTIZE_THREADS} CPU threads, one pass after a warm-up pass")
    for p in PRECISIONS:
        model, tok, _, _ = load_tuned(p)
        T.predict_proba(model, tok, doc["text"], warm=True, on=CPU)
        with torch_profile(activities=[ProfilerActivity.CPU]) as prof:
            with record_function("tokenize"):
                T.encode(tok, doc["text"])
            T.predict_proba(model, tok, doc["text"], warm=False, on=CPU)
        events = prof.key_averages()
        total = sum(e.self_cpu_time_total for e in events)
        groups: dict[str, float] = {}
        for e in events:
            groups[_group(e.key)] = groups.get(_group(e.key), 0.0) + e.self_cpu_time_total
        print(f"\n=== {p}: self CPU time {total / 1000:.1f} ms, by group ===")
        for g, us in sorted(groups.items(), key=lambda kv: -kv[1]):
            print(f"{g:16s} {us / 1000:9.1f} ms  {us / total:6.1%}")
        print(f"\n=== {p}: top operators by self CPU time ===")
        print(events.table(sort_by="self_cpu_time_total", row_limit=12, max_name_column_width=40))


def main() -> None:
    parser = argparse.ArgumentParser(description="Int8 dynamic quantization of the tuned legal-BERT (Step 6d), CPU only")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("predict", help="int8 predictions on validation, test and shift, once")
    sub.add_parser("bench", help="latency, size and memory, fp32 against int8, on validation contracts")
    sub.add_parser("profile", help="torch.profiler breakdown of one validation contract, fp32 and int8")
    m = sub.add_parser("memory", help="RSS of one precision in this process (called by bench)")
    m.add_argument("--precision", choices=PRECISIONS, required=True)
    args = parser.parse_args()
    if args.cmd == "memory":
        memory(args.precision)
    else:
        {"predict": predict, "bench": bench, "profile": profile}[args.cmd]()


if __name__ == "__main__":
    main()
