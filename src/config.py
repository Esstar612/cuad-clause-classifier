"""Single source of truth for the random seed and project paths."""

import os
from pathlib import Path

# Every source of randomness (splits, sampling, bootstrap, model training) uses this.
SEED = 42

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
LLM_CACHE_DIR = DATA_DIR / "llm_cache"
DOCS_DIR = ROOT_DIR / "docs"

# CUAD v1 (CC BY 4.0), Zenodo DOI 10.5281/zenodo.4595826
CUAD_ZIP_URL = "https://zenodo.org/records/4595826/files/CUAD_v1.zip?download=1"
CUAD_DIR = RAW_DIR / "CUAD_v1"
CUAD_JSON = CUAD_DIR / "CUAD_v1.json"
CUAD_TXT_DIR = CUAD_DIR / "full_contract_txt"
CUAD_PDF_DIR = CUAD_DIR / "full_contract_pdf"
CUAD_MASTER_CSV = CUAD_DIR / "master_clauses.csv"

# Shift types never enter train, val, or test.
SHIFT_TYPES = ("Franchise", "Transportation")
SPLIT_FRACTIONS = (0.6, 0.2, 0.2)

# Segmentation (frozen 2026-09-23 from train-only stats, data/processed/segment_stats.txt).
# max_chars is not a hard cap: a piece shorter than min_chars (e.g. a heading) is folded
# into the next segment and can push it past max_chars.
SEGMENT_MIN_CHARS = 50
SEGMENT_MAX_CHARS = 1500
SEGMENT_MIN_COVERAGE = 0.5

# Pre-registered evaluation rules (fixed 2026-09-23, before any model output existed).
PER_LABEL_MIN_TEST_CONTRACTS = 10   # main test table; lower-support labels go to the appendix
PER_LABEL_MIN_SHIFT_CONTRACTS = 10  # per-label shift results
PER_LABEL_MIN_FRESH_CONTRACTS = 10  # Rule F, Step 9 fresh set (fixed 2026-10-04, before any fresh label)
PER_CLASS_THRESHOLD_MIN_VAL_CONTRACTS = 10  # below this, labels share one pooled threshold

# Model artifacts and predictions
PREDICTIONS_DIR = DATA_DIR / "predictions"
MODELS_DIR = ROOT_DIR / "models"
BASELINE_DIR = MODELS_DIR / "baseline"

# Rule B threshold grid, shared by every model
THRESHOLD_GRID_STEP = 0.01

# Baseline search (Step 2). Selection by validation macro-AP; ties within
# BASELINE_SELECTION_TIE go to higher macro-F1, then the simpler configuration.
BASELINE_NGRAM_RANGES = ((1, 1), (1, 2))
BASELINE_CLASS_WEIGHTS = (None, "balanced")
BASELINE_C_VALUES = (0.25, 1.0, 4.0, 16.0, 32.0, 64.0)  # 32, 64 added in round 2 (edge extension)
BASELINE_NONE_RATIOS = (1, 3, 5, None)  # none:positive in train; None keeps every none segment
BASELINE_SELECTION_TIE = 0.005
LATENCY_SAMPLE_SIZE = 200  # validation segments timed one call at a time

# Evaluation harness (Step 4a)
EVAL_DIR = DATA_DIR / "eval"
BOOTSTRAP_RESAMPLES = 2000  # contract-level, stratified by contract type; percentile intervals
CI_LEVEL = 0.95
BOOTSTRAP_RESAMPLES_COMPARE = 10_000   # paired comparisons (Step 4b): enough resamples for Bonferroni tails
COMPARE_PRIMARY_SCOPES = (("test", "Rule A"), ("shift", "Rule C"))
COMPARE_PRIMARY_METRICS = ("micro_f1", "macro_f1")
COMPARE_FAMILY_SIZE = 12               # 3 model pairs x 2 scopes x 2 metrics, pre-registered 2026-09-27
COMPARE_FAMILIES = {
    "4b": (("claude", "baseline"), ("gemini", "baseline"), ("gemini", "claude")),
    "6a": (("transformer", "baseline"), ("transformer", "claude"), ("transformer", "gemini")),
    "6c": (("transformer-tuned", "baseline"), ("transformer-tuned", "claude"), ("transformer-tuned", "gemini")),
    "6b": (("fireworks-deepseek", "baseline"), ("fireworks-deepseek", "claude"), ("fireworks-deepseek", "gemini")),
}
COMPARE_PAIRS = tuple(p for pairs in COMPARE_FAMILIES.values() for p in pairs)
COMPARE_SECONDARY = (("transformer-tuned", "transformer"),  # reported with 95% intervals, no claims
                     ("fireworks-deepseek", "transformer-tuned"))
COMPARE_SENSITIVITY = {"6c": 24}  # extra adjusted interval: the transformer approach has two test looks
assert all(len(p) * len(COMPARE_PRIMARY_SCOPES) * len(COMPARE_PRIMARY_METRICS) == COMPARE_FAMILY_SIZE
           for p in COMPARE_FAMILIES.values())
CALIBRATION_BINS = 10
ERROR_SAMPLES_PER_LABEL = 5  # per failing label and error kind, on validation only

# Drift monitoring (Step 5): unlabeled checks, thresholds from validation only
DRIFT_DIR = MODELS_DIR / "drift"
DRIFT_BATCH_CONTRACTS = 5
DRIFT_NULL_BATCHES = 2_000
DRIFT_EVAL_BATCHES = 1_000
DRIFT_BOOTSTRAP = 10_000          # about 31 resamples per 99.375% tail
DRIFT_BOOTSTRAP_BATCHES = 100
DRIFT_BOOTSTRAP_CHUNK = 250       # resamples per chunk: 25,000 batch rows at a time
DRIFT_ALARM_QUANTILE = 0.99
DRIFT_MODELS = ("baseline", "claude", "gemini")
DRIFT_PRIMARY_SETS = ("shift:Franchise", "shift:Transportation")

# Human-readable split file (tracked in git)
SPLITS_CSV = DATA_DIR / "splits" / "contract_splits.csv"

# Prices are USD per 1M tokens; Gemini's are the paid Standard tier from 2027-01-01 (0.75 / 3.75 / 0.075 before).
LLM_MODELS = {
    "claude": {"provider": "anthropic", "model_id": "claude-sonnet-5",
               "price_in": 2.00, "price_out": 10.00, "price_cache_read": 0.20,
               "price_cache_write": 2.50, "effort": "low", "max_tokens": 8000},
    "gemini": {"provider": "google", "model_id": "gemini-3.8-flash",
               "price_in": 1.50, "price_out": 7.50, "price_cache_read": 0.15,
               "price_cache_write": 0.0, "thinking_level": "low", "max_tokens": 8000},
    # Step 6b: Fireworks serverless Standard tier (model page, 2026-09-29)
    "fireworks-deepseek": {"provider": "fireworks", "model_id": "accounts/fireworks/models/deepseek-v4p1-flash",
                           "price_in": 0.22, "price_out": 0.66, "price_cache_read": 0.007,
                           "price_cache_write": 0.0, "reasoning_effort": "none", "seed": SEED, "max_tokens": 8000,
                           "frozen_protocol": {"prompt": "v3", "batch_size": 10}},
}
STEP3_MODELS = ("claude", "gemini")  # historical Step 3 commands: estimate, yardstick, estimate-version, gate-v4
LLM_WINDOW_SIZE = 10             # fixed context window; batch size is 10 (whole window) or 1
LLM_CONFIDENCE_FLOOR = 0.1       # models list every label with confidence >= this; others score 0
LLM_ITERATION_MIN_SEGMENTS = 1500
LLM_ITERATION_CONTRACTS = PROCESSED_DIR / "llm_iteration_contracts.csv"
LLM_N1_CONTRACTS = PROCESSED_DIR / "llm_n1_contracts.csv"
LLM_ITERATION_DIR = PREDICTIONS_DIR / "iteration"
LLM_THIN_LABEL_SEGMENTS = 5      # iteration-sample labels below this are "too thin to judge"
LLM_MAX_PROMPT_VERSIONS = 5
LLM_PROBE_WINDOWS = 24           # Step 3i diagnostic probe: failing v1 windows sampled (stream "probe")
LLM_HEALTH_MAX_SHARE = 0.05       # validation or held-out run above this below-floor share is redone once (BUILD_LOG 3n, 3af)
LLM_V4_STOP_OUTPUT_TOKENS = 6000  # Rule E v4 gate: a smoke call above this excludes the model
LLM_V4_STOP_LATENCY_S = 90.0      # Rule E v4 gate: a smoke call slower than this excludes the model
LLM_REPEAT_WINDOWS = 30          # repeat check: first 30 windows of the iteration sample
LLM_REPEAT_RUNS = 2              # extra cache-bypassed runs, on top of the original
LLM_BUDGET_USD = 150.0           # hard cap across all LLM runs, enforced from the ledger
LLM_SOFT_CHECKPOINT_USD = 100.0  # a phase that would pass this total needs --past-checkpoint (Rule E)
LLM_LEDGER = LLM_CACHE_DIR / "ledger.jsonl"
LLM_WORKERS = 4
LLM_RPM = 50                     # request starts per minute, per model
LLM_MAX_ATTEMPTS = 8             # transport retries (429, 5xx, timeouts, connection errors)
LLM_TIMEOUT_S = 120.0
# Offline estimate assumptions (replaced by measured tokens after the smoke test)
LLM_EST_CHARS_PER_TOKEN = 4.0
LLM_EST_OUTPUT_TOKENS_PER_TARGET = 25
LLM_EST_THINKING_TOKENS_PER_CALL = 300

# Fine-tuned transformer (Step 6a): one fixed recipe, three encoders, selection on validation
TRANSFORMER_DIR = MODELS_DIR / "transformer"
TRANSFORMER_ENCODERS = {"legal-bert": "nlpaueb/legal-bert-base-uncased",
                        "bert": "google-bert/bert-base-uncased",
                        "deberta-v3": "microsoft/deberta-v3-base"}
TRANSFORMER_DOMAIN_PAIR = ("legal-bert", "bert")
TRANSFORMER_MAX_TOKENS = 512
TRANSFORMER_EPOCHS = 3
TRANSFORMER_BATCH_SIZE = 16          # effective batch
TRANSFORMER_ACCUMULATION = 4         # micro-batch 4: OOM fallback, then a pre-training amendment for DeBERTa-v3
TRANSFORMER_LR = 2e-5
TRANSFORMER_WEIGHT_DECAY = 0.01      # on every parameter
TRANSFORMER_WARMUP = 0.10
TRANSFORMER_INFER_BATCH = 64
TRANSFORMER_PROBE_SEGMENTS = 1_024   # seeded subset of train segments, timing only
TRANSFORMER_SIZE_TOLERANCE = 0.01    # encoder parameters within 1% count as the same size

# Tuned legal-BERT successor (Step 6c, post-hoc): 2x2 grid, a candidate per epoch, selection on validation
TUNED_DIR = MODELS_DIR / "transformer_tuned"
TUNED_CANDIDATE_PREDICTIONS_DIR = PREDICTIONS_DIR / "transformer-tuned-candidates"  # gitignored
TUNED_MODEL_NAME = "transformer-tuned"
TUNED_ENCODER = "legal-bert"
TUNED_EPOCHS = 5
TUNED_RUNS = {"u-lr2e-5": {"pos_weight": False, "lr": 2e-5}, "u-lr5e-5": {"pos_weight": False, "lr": 5e-5},
              "w-lr2e-5": {"pos_weight": True, "lr": 2e-5}, "w-lr5e-5": {"pos_weight": True, "lr": 5e-5}}
TUNED_SELECTION_TIE = 0.005

# Int8 dynamic quantization of the tuned model (Step 6d): CPU benchmark settings, Cloud Run runs --cpu 2
QUANTIZE_THREADS = 2
QUANTIZE_BENCH_CONTRACTS = 20
QUANTIZE_BENCH_PASSES = 3

# Review service (Step 7). High-recall thresholds and extraction checks are validation-only.
HIGH_RECALL_TARGET = 0.90            # per-label validation recall; never above the Rule B threshold
PDF_MIN_PAGE_CHARS = 20              # a page with less extracted text goes to OCR
PDF_OCR_DPI = 300
PDF_MAX_OCR_PAGES = 50               # per request; the extraction measurement runs without a limit
EXTRACTION_OCR_SAMPLE = 10           # validation contracts OCR'd in full for the extraction measurement
SERVICE_DIR = MODELS_DIR / "service"
SERVICE_LEDGER = LLM_CACHE_DIR / "service_ledger.jsonl"   # separate from the research ledger


SERVICE_MODES = ("local", "shadow", "llm")


def service_settings(env=os.environ) -> dict:
    """Deployment settings (Step 8 sets them through the environment)."""
    models = env.get("SERVICE_MODELS", "baseline,transformer-tuned,fireworks-deepseek")
    return {"models": tuple(m.strip() for m in models.split(",") if m.strip()),
            "llm_cap_usd": float(env.get("SERVICE_LLM_CAP_USD", "5")),
            "request_cap_usd": float(env.get("SERVICE_REQUEST_CAP_USD", "0.5")),
            "max_upload_mb": float(env.get("SERVICE_MAX_UPLOAD_MB", "20")),
            "max_text_chars": int(env.get("SERVICE_MAX_TEXT_CHARS", "1000000")),
            "cors_origins": tuple(o.strip() for o in env.get("SERVICE_CORS_ORIGINS", "").split(",") if o.strip()),
            "require_all_models": env.get("SERVICE_REQUIRE_ALL_MODELS", "0") == "1",
            "tuned_precision": env.get("SERVICE_TUNED_PRECISION", "fp32"),
            "mode": _choice(env.get("SERVICE_MODE", "local"), SERVICE_MODES, "SERVICE_MODE"),
            "primary_model": env.get("SERVICE_PRIMARY_MODEL", TUNED_MODEL_NAME),
            "llm_model": env.get("SERVICE_LLM_MODEL", "gemini"),
            "llm_timeout_s": float(env.get("SERVICE_LLM_TIMEOUT_S", "60")),
            "llm_concurrency": int(env.get("SERVICE_LLM_CONCURRENCY", "2")),
            "database_url": env.get("DATABASE_URL", "").strip() or None,
            "predlog_store_text": env.get("PREDLOG_STORE_TEXT", "0") == "1",
            "predlog_queue_size": int(env.get("PREDLOG_QUEUE_SIZE", "1000"))}


def _choice(value: str, allowed: tuple[str, ...], name: str) -> str:
    if value not in allowed:
        raise ValueError(f"{name}={value!r}: expected one of {', '.join(allowed)}")
    return value


_SERVICE = service_settings()
SERVICE_MODELS = _SERVICE["models"]
SERVICE_LLM_CAP_USD = _SERVICE["llm_cap_usd"]
SERVICE_REQUEST_CAP_USD = _SERVICE["request_cap_usd"]
SERVICE_MAX_UPLOAD_MB = _SERVICE["max_upload_mb"]
SERVICE_MAX_TEXT_CHARS = _SERVICE["max_text_chars"]
SERVICE_CORS_ORIGINS = _SERVICE["cors_origins"]
SERVICE_REQUIRE_ALL_MODELS = _SERVICE["require_all_models"]   # on in the deployed image: a failed model fails startup
SERVICE_TUNED_PRECISION = _SERVICE["tuned_precision"]
SERVICE_MODE = _SERVICE["mode"]
SERVICE_PRIMARY_MODEL = _SERVICE["primary_model"]
SERVICE_LLM_MODEL = _SERVICE["llm_model"]
SERVICE_LLM_TIMEOUT_S = _SERVICE["llm_timeout_s"]
SERVICE_LLM_CONCURRENCY = _SERVICE["llm_concurrency"]
DATABASE_URL = _SERVICE["database_url"]
PREDLOG_STORE_TEXT = _SERVICE["predlog_store_text"]
PREDLOG_QUEUE_SIZE = _SERVICE["predlog_queue_size"]

# Deployment (Step 8)
DEPLOY_PARITY_CONTRACTS = 20         # validation contracts sent to the deployed service

# MCP server
MCP_DEFAULT_SERVICE_URL = "https://clause-review-api-128190849177.us-central1.run.app"
MCP_SERVICE_URL = os.environ.get("CLAUSE_REVIEW_URL", MCP_DEFAULT_SERVICE_URL).rstrip("/")
MCP_TIMEOUT_S = 150.0                # the Cloud Run service takes about a minute to start after a quiet spell
MCP_DEFAULT_MODEL = "transformer-tuned"
CLAUSE_DEFINITIONS = ROOT_DIR / "web" / "clauses.json"
