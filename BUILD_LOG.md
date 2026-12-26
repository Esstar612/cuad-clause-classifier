# Build Log

One dated entry per completed step, newest at the bottom. Every number must come from pasted output, with the command and file that produced it.

## Entry template

```
## YYYY-MM-DD: <step name>

### What we built

### Decisions made
- Decision:
  - Alternatives considered:
  - Why rejected:

### Numbers measured
- Figure:
  - Command:
  - File:

### Problems hit and how we solved them

### Surprises in the data or results

### Resume-worthy
<one line, or "none">
```

---

## 2026-09-23: Project scaffolding

### What we built
- `CLAUDE.md` with working rules.
- `BUILD_LOG.md` (this file), `docs/labeling_schema.md`, `docs/results.md`.
- `pyproject.toml` (Python 3.11+, sole dependency declaration), `requirements.txt` (generated lock file), `.env.example`, `.gitignore`.
- `src/config.py` holding the global seed and project paths.
- Folders: `data/`, `src/`, `notebooks/`, `service/`, `tests/`, `docs/`.

### Decisions made
- Dependencies declared only in `pyproject.toml`; `requirements.txt` is a generated lock file of pinned versions (`pip freeze --exclude-editable`).
  - Alternatives considered: the same unpinned list mirrored in both files; pyproject only, with no lock file.
  - Why rejected: two hand-maintained lists drift apart; no lock file means runs cannot be reproduced with the exact package versions. Pyproject also enables `pip install -e .` so `src` imports cleanly in tests and the service.
- Single `SEED` constant in `src/config.py`.
  - Alternatives considered: per-component seeds, seeds via environment variables.
  - Why rejected: one source of truth is easier to audit; derived seeds can be computed from it if independent streams are needed.
- LLM response cache at `data/llm_cache/`, gitignored.
  - Alternatives considered: committing the cache for reproducibility.
  - Why rejected: may be large and contain contract text; revisit if reproducibility of LLM runs requires sharing it.

### Numbers measured
None yet.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None yet (no data loaded).

### Resume-worthy
none

---

## 2026-09-23: Environment and lock file

### What we built
- Virtual environment at `.venv/` (Python 3.14, per the `cp314` wheels pip installed).
- Editable install of the project with the dev extra.
- `requirements.txt` generated as a pinned lock file.
- `CLAUDE.md` rule: dependencies are declared only in `pyproject.toml`; the lock file is regenerated after any change.

### Decisions made
- Lock file generated with `pip freeze --exclude-editable`.
  - Alternatives considered: pip-tools (`pip-compile`), uv, Poetry.
  - Why rejected: each adds a tool to install and learn; plain pip is enough for a single-developer project. Revisit if cross-platform or hash-pinned locks become necessary.
- Kept Python 3.14 (the system default) instead of pinning an older interpreter.
  - Alternatives considered: creating the venv with Python 3.11 or 3.12.
  - Why rejected: every dependency installed from a prebuilt 3.14 wheel with no errors, so there was no compatibility reason to downgrade.

### Numbers measured
- 53 pinned packages in `requirements.txt`; the editable project itself is excluded.
  - Command: `pip freeze --exclude-editable > requirements.txt`
  - File: `requirements.txt`
- Pinned versions of direct dependencies: anthropic 1.8.0, fastapi 0.141.1, google-genai 2.25.0, numpy 2.5.3, pandas 3.0.6, pyarrow 25.0.1, pytest 9.1.1, python-dotenv 1.2.3, scikit-learn 1.9.1, uvicorn 0.53.0.
  - Command: `pip install -e ".[dev]"`
  - File: `requirements.txt`
- pip upgraded from 25.2 to 26.2.1.
  - Command: `python -m pip install --upgrade pip`

### Problems hit and how we solved them
None. All packages installed from prebuilt wheels.

### Surprises in the data or results
- pandas resolved to 3.x. pandas 3 changes some defaults compared with 2.x (for example, copy-on-write). Keep this in mind when reading older CUAD example code.
- anthropic 1.8.0 pulls in `httpx2`/`httpcore2`, while google-genai uses `httpx`/`httpcore`. Both HTTP stacks are installed side by side.

### Resume-worthy
none

---

## 2026-09-23: Step 1a, CUAD downloaded, loaded, and inspected

### What we built
- `src/data.py`: loader and inspection report. It reads `CUAD_v1.json`, builds one row per answer span (plus one row per empty contract/category pair), maps contract types from pdf folder names, runs integrity checks, and measures cross-category span overlap. It writes `data/processed/spans.parquet` and `data/processed/contracts.parquet`.
- `src/config.py`: CUAD URL and paths.
- Source: Zenodo DOI 10.5281/zenodo.4595826, `CUAD_v1.zip`, license CC BY 4.0. Citation: Hendrycks et al., NeurIPS 2021, arXiv:2103.06268.

### Decisions made
- Use the Zenodo v1 zip, not the GitHub `data.zip` or HF `cuad-qa`.
  - Alternatives considered: the HF `cuad-qa` loader and its predefined split.
  - Why rejected: that split is a random contract split made for QA. We need our own split, stratified by contract type, with a held-out shift set. Zenodo is the versioned, DOI'd release.
- Contract type is taken from pdf folder names through an explicit mapping; nothing unmatched is dropped silently.
  - Alternatives considered: inferring type from the title string (for example "DISTRIBUTOR AGREEMENT").
  - Why rejected: titles are free text and inconsistent; the folders are the dataset authors' own assignment.
- `contract_id` is the index of the contract's NFC-normalized title in sorted order.
  - Alternatives considered: file order, a hash of the title.
  - Why rejected: file order depends on the filesystem; a hash is harder to read in logs.

### Numbers measured
All from `python -m src.data | tee data/processed/step1_inspect.txt` (output file `data/processed/step1_inspect.txt`).
- Zip SHA-256: `88b694d99007d39777fa44cd72daf8297773d285dc3eab0091ba32078888d18e` (command: `shasum -a 256 data/raw/CUAD_v1.zip`).
- Contracts: 510. Unique titles: 510. Every contract has exactly 1 paragraph (the full text) and 41 category questions.
- Categories: 41.
- (contract, category) pairs: 20,910. Pairs with at least one answer: 6,702.
- Answer spans: 13,823. Spans per non-empty pair: mean 2.06, median 1, max 55.
- Contract types: 25, all 510 pdfs mapped, 0 unmapped folders, 0 titles without a pdf.
  - Per type: Affiliate 10, Agency 13, Co-Branding 22, Collaboration/Cooperation 26, Consulting 11, Development 29, Distributor 32, Endorsement 24, Franchise 15, Hosting 20, IP 17, Joint Venture 23, License 33, Maintenance 34, Manufacturing 17, Marketing 17, Non-Compete/No-Solicit/Non-Disparagement 3, Outsourcing 18, Promotion 12, Reseller 12, Service 28, Sponsorship 31, Strategic Alliance 32, Supply 18, Transportation 13.
- Categories by number of contracts with a label, ranging from Document Name (510 contracts, 521 spans) to Source Code Escrow (13 contracts, 66 spans). The full table is in `data/processed/step1_inspect.txt`.
- Span length (characters): median 196, 25th percentile 37, 75th 365, 90th 587, 99th 1,330, max 3,884. Spans containing a newline: 467.
- Contract length (characters): min 645, median 33,143, mean 52,563, max 338,211.
- Integrity:
  - 0 spans where `context[start:end] != answer_text`.
  - 0 `is_impossible` inconsistencies.
  - 0 exact duplicate spans.
  - 510 of 510 contexts equal their `full_contract_txt` file.
- Overlapping spans within the same (contract, category): 349.
- Spans overlapping a span of a different category: 3,151 of 13,823 (22.8%). Top pairs:
  - Agreement Date / Effective Date: 265
  - License Grant / Non-Transferable License: 216
  - Irrevocable Or Perpetual License / License Grant: 155
  - Cap On Liability / Uncapped Liability: 141
  - Exclusivity / License Grant: 113
- Redaction markers:
  - `***`: in 110 contracts and 648 answer spans.
  - `_____`: in 105 contracts and 42 answer spans.
  - `<omitted>`: 0 contracts.
- `master_clauses.csv`: 510 rows by 83 columns.

### Problems hit and how we solved them
- Contract-type folders are spelled inconsistently: 28 folder names map to 25 types (for example `Affiliate_Agreements` and `Affiliate Agreement`, `Joint Venture` and `Joint Venture _ Filing`). Solved with a normalized mapping. All 510 pdfs mapped and the per-type counts match the datasheet.
- One title (`HarpoonTherapeutics..._Development Agreement`) has a pdf name with an extra `_Option Agreement` suffix. It was resolved by a unique prefix match, which the report prints.

### Surprises in the data or results
- The published figures hold up: 510 contracts, 41 categories, 25 types, and 13,823 spans (the "13,000+ labels" claim).
- The datasheet mentions `<omitted>` splices in answers, but the JSON contains none.
- 349 same-category spans overlap each other, so spans must be merged into their union before labeling segments.
- The Cap On Liability and Uncapped Liability labels overlap 141 times, though they sound mutually exclusive. The likely cause is a cap clause with carve-outs, where the same text is labeled both. This goes in `docs/labeling_schema.md`.
- 110 contracts contain `***` redactions, and 648 labeled spans include them.

### Resume-worthy
Audited CUAD (510 contracts, 41 lawyer-labeled categories, 13,823 spans) end to end: verified every span offset, reconciled 28 inconsistent contract-type folders into 25 types, and quantified 22.8% cross-category span overlap to justify a multi-label design.

---

## 2026-09-23: Step 1b, dataset design decisions

### What we built
- `docs/labeling_schema.md`: label set, span-to-segment rule, and the first ambiguous cases.
- `docs/plan.md`: roadmap, shared prediction format, and design constraints for later steps.

### Decisions made
- **Multi-label task.** Every model outputs a set of labels, each with a confidence; an empty set means none. The baseline is one-vs-rest with per-class thresholds tuned on validation.
  - Alternatives considered: single-label with a "primary" category.
  - Why rejected: 22.8% of spans overlap another category (Step 1a), and pairs like License Grant / Non-Transferable License are both true of the same text.
- **Extraction categories become none.** Document Name, Parties, Agreement Date, and Effective Date are treated as no clause type; segments whose only labels are these become none.
  - Alternatives considered: keep them as labels; remove those segments.
  - Why rejected: they are names and dates, not clause types. Removing the segments would make the none class unrealistically clean.
- **Four answer-type categories kept:** Governing Law, Expiration Date, Renewal Term, Notice Period To Terminate Renewal.
  - Alternatives considered: drop all 8 answer-type categories.
  - Why rejected: their spans are clause length (median 178 to 298 characters) and mark real clauses.
- **Rare categories.** Affiliate License-Licensor and -Licensee merged into Affiliate License. Source Code Escrow, Price Restrictions, and Unlimited/All-You-Can-Eat-License dropped, and segments carrying only those labels are removed. Result: 33 labels plus none.
  - Alternatives considered: keep them and report metrics anyway; relabel their segments as none.
  - Why rejected: 13 to 17 contracts gives about 2 to 4 validation contracts, which is noise. Relabeling real clauses as none teaches the wrong signal.
  - Caveat: the cutoff used label counts from all 510 contracts, including future test contracts. No model output was used.
- **Warranty Duration flagged,** not dropped (GitHub issue #23).
- **None downsampled in train only,** starting at 3:1 none to positive, with the ratio tuned on validation. Validation, test, and shift keep their natural distribution.
  - Alternatives considered: no downsampling; downsampling everywhere.
  - Why rejected: no downsampling makes training slow and dominated by none; downsampling evaluation sets would inflate precision.
- **Split 60/20/20 by contract, stratified by contract type.**
  - Alternatives considered: 70/15/15; a random segment-level split.
  - Why rejected: 70/15/15 leaves too few validation and test contracts for rare categories. A segment-level split leaks contract-specific wording.
- **Segmentation thresholds** will be frozen from statistics on train contracts only.
  - Alternatives considered: stats over all contracts.
  - Why rejected: it keeps validation and test out of every choice, even ones that use no model output.
- **Shift set:** pending the category coverage table for the candidate types.

### Planned later steps (design constraints recorded now; details in `docs/plan.md`)
- **OCR input.** The service will accept PDFs (text layer first, OCR fallback). The segmenter is therefore a standalone `segment_text(text)` with no dependency on CUAD spans. CUAD ships PDFs alongside gold text, so extraction quality can be measured.
- **More models.** A fine-tuned transformer (PyTorch, Hugging Face) and an open model on Fireworks. The shared prediction format includes model name, model version, latency, and cost per prediction from the start.
- **Docker and GKE plus Vercel.** Service config is environment-driven. To verify later: whether Vercel's bundle size limits force the transformer to be GKE-only.

### Numbers measured
None new; the decisions cite Step 1a figures.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None new.

### Resume-worthy
none

---

## 2026-09-23: Step 1c, shift set chosen, split and segmenter code placed

### What we built
- `src/segment.py`: standalone `segment_text(text)` returning character-offset segments. It rejoins hard-wrapped lines, splits blocks over `max_chars` at sentence breaks, and folds pieces under `min_chars` into the next segment.
- `src/labels.py`: category-to-label mapping, span union, span-to-segment labeling, and the pre-registered `SHIFT_MEASURABLE_LABELS`.
- `src/splits.py`: contract-level split with the shift set held out. `tests/test_splits.py`: split integrity and reproducibility tests.
- `src/segment_stats.py`: train-only segmentation statistics over a 3 by 3 threshold grid.
- `src/config.py`: `SHIFT_TYPES` and `SPLIT_FRACTIONS`.

### Decisions made
- **Shift set: Franchise (15) + Transportation (13) = 28 contracts.**
  - Franchise keeps a broad label mix with distinct vocabulary (franchisor, territory, royalties): a vocabulary shift.
  - Transportation has no License Grant contracts and is heavy on Volume Restriction (10 of 13): a label-distribution shift.
  - Alternatives considered: Franchise + Sponsorship (46 contracts); Sponsorship alone (31).
  - Why rejected:
    - Endorsement, Promotion, and Marketing would stay in training, so a Sponsorship shift is mild.
    - It would remove 31 more contracts from train, validation, and test.
    - Sponsorship is thin on Audit Rights (7), Revenue/Profit Sharing (5), and Renewal Term (4) anyway.
- **Cost of the shift set:** No-Solicit Of Customers loses 8 of its 34 contracts (Franchise 7, Transportation 1), leaving 26 for train, validation, and test. That is still above the rarity cutoff.
  - Other kept labels losing 8 or more contracts: Covenant Not To Sue 10 of 100, Volume Restriction 11 of 82, Rofr/Rofo/Rofn 9 of 85, Competitive Restriction Exception 9 of 76, No-Solicit Of Employees 8 of 59.
- **Shift reporting, pre-registered before any model exists:**
  - Results per type and combined, with bootstrap CIs resampling whole contracts.
  - Per-label results only for the 17 labels with at least 10 shift contracts.
  - The other 16 kept labels are listed as not measurable on the shift set.
  - The list is fixed now so it cannot be tuned to results later.
  - Caveat: Affiliate License's shift count comes from two pre-merge columns (Licensee 1, Licensor 1, both Franchise), so its union is 1 or 2 contracts. It is below 10 either way.
- **Split method: per-type shuffle with the config seed, then cut at 60% and 80%.**
  - Alternatives considered: two-stage `sklearn.model_selection.train_test_split` with `stratify`.
  - Why rejected: it needs at least 2 contracts per type in each stage, and Non-Compete/No-Solicit/Non-Disparagement has 3, so the second stage would fail. Grouping small types as "other" does not help because it is the only type under 10. The per-type cut keeps every type within one contract of 60/20/20 and does not depend on input row order.
- **Segmenter handles both paragraph conventions.** It unwraps hard-wrapped lines rather than assuming blank lines separate paragraphs, so the same code works for CUAD text, PDF text layers, and OCR.

### Numbers measured
From the coverage command (`python -c ...` printing per-type contract counts per category), saved as `data/processed/shift_coverage.txt`. These are contracts with at least one span in that category.
- Shift contracts per label, combined (Franchise + Transportation):
  - Governing Law 23 (11+12), Expiration Date 23 (10+13), Anti-Assignment 20 (10+10), Insurance 15 (10+5), Renewal Term 15 (7+8)
  - Cap On Liability 14 (6+8), Minimum Commitment 14 (7+7), Audit Rights 13 (10+3)
  - Non-Compete 11 (10+1), Notice Period To Terminate Renewal 11 (3+8), Revenue/Profit Sharing 11 (10+1), Volume Restriction 11 (1+10)
  - License Grant 10 (10+0), Exclusivity 10 (7+3), Post-Termination Services 10 (8+2), Covenant Not To Sue 10 (9+1), Liquidated Damages 10 (6+4)
- Below 10:
  - Change Of Control 9, Rofr/Rofo/Rofn 9, Competitive Restriction Exception 9, Ip Ownership Assignment 8, No-Solicit Of Employees 8, No-Solicit Of Customers 8, Termination For Convenience 7
  - Uncapped Liability 5, Non-Disparagement 5, Third Party Beneficiary 5, Non-Transferable License 4, Warranty Duration 2, Irrevocable Or Perpetual License 2, Affiliate License 1 or 2, Most Favored Nation 1, Joint Ip Ownership 0

### Problems hit and how we solved them
- The first attempt to share the coverage table pasted the loader output instead. Rerun with `tee` to save it.

### Surprises in the data or results
- Transportation has zero License Grant contracts, while Volume Restriction appears in 10 of its 13.

### Resume-worthy
Designed a held-out contract-type shift set (28 contracts) covering both vocabulary and label-distribution shift, with per-label reporting pre-registered before training so drift results cannot be cherry-picked.

---

## 2026-09-23: Step 1d, split produced, split tests, segment statistics

### What we built
- `data/processed/splits.parquet`: 510 contracts assigned to train, val, test, or shift.
- Segment statistics over a 3 by 3 threshold grid on train contracts only.
- Fixed the synthetic fixture in `tests/test_splits.py` and added a test that the fixture's ids are unique.

### Decisions made
- The segmentation thresholds are proposed below and not yet frozen; they will be logged when frozen.

### Numbers measured
From `python -m src.splits | tee data/processed/splits_report.txt`:
- Contracts per split: train 300, val 96, test 86, shift 28.
- Every in-distribution type is within one contract of 60/20/20. Non-Compete/No-Solicit/Non-Disparagement (3 contracts) went 2/1/0.
- Smallest per-label contract counts (train / val / test / shift):
  - No-Solicit Of Customers 18 / 2 / 6 / 8
  - Most Favored Nation 17 / 4 / 6 / 1
  - Third Party Beneficiary 18 / 7 / 2 / 5
  - Non-Disparagement 22 / 7 / 4 / 5
  - Joint Ip Ownership 30 / 9 / 7 / 0
- Largest: Governing Law 256 / 86 / 72 / 23.

From `pytest tests/test_splits.py -v` (first run):
- 12 passed and 3 failed. All failures were in the synthetic fixture; every test on real data passed, including `test_saved_splits_match_config_seed`.

From `python -m src.segment_stats | tee data/processed/segment_stats.txt` (train contracts only, 300):
- Line structure: 44,260 non-empty lines, median line length 140 characters. 57,532 of 115,079 newlines are part of a blank-line break.
- Grid:

  | max_chars | min_cov | segments | median len | p90 len | over max | none % | excluded | 1 / 2 / 3+ labels (% of positive) | span recall % |
  |---|---|---|---|---|---|---|---|---|---|
  | 1000 | 0.3 | 39,794 | 286 | 896 | 371 | 89.0 | 55 | 80.4 / 14.6 / 5.0 | 100.0 |
  | 1000 | 0.5 | 39,794 | 286 | 896 | 371 | 89.1 | 53 | 80.5 / 14.6 / 4.9 | 100.0 |
  | 1000 | 0.7 | 39,794 | 286 | 896 | 371 | 89.2 | 51 | 80.5 / 14.7 / 4.8 | 99.8 |
  | 1500 | 0.3 | 36,216 | 261 | 1163 | 184 | 88.8 | 52 | 78.4 / 15.3 / 6.3 | 100.0 |
  | 1500 | 0.5 | 36,216 | 261 | 1163 | 184 | 88.9 | 50 | 78.5 / 15.3 / 6.3 | 100.0 |
  | 1500 | 0.7 | 36,216 | 261 | 1163 | 184 | 89.0 | 48 | 78.5 / 15.2 / 6.3 | 99.9 |
  | 2500 | 0.3 | 34,225 | 246 | 1135 | 80 | 88.9 | 49 | 76.2 / 16.5 / 7.2 | 100.0 |
  | 2500 | 0.5 | 34,225 | 246 | 1135 | 80 | 88.9 | 47 | 76.4 / 16.4 / 7.2 | 100.0 |
  | 2500 | 0.7 | 34,225 | 246 | 1135 | 80 | 89.0 | 45 | 76.2 / 16.5 / 7.2 | 99.9 |

- Train segments per label at max_chars=1500, min_cov=0.5: from License Grant 492 down to Most Favored Nation 21 and Third Party Beneficiary 18.
- Segments carrying both Cap On Liability and Uncapped Liability: 96.

### Problems hit and how we solved them
- 3 synthetic-fixture test failures (duplicate ids, contracts in two splits, row-order dependence) were one bug in the test, not the splitter. The fixture built ids with `len(rows) + i` inside a generator passed to `rows.extend`, so `len(rows)` grew during the extend and produced duplicate ids (0, 2, 4, ...). Duplicate ids then broke uniqueness and made sorting ambiguous. Fixed by computing the start id once per type.

### Surprises in the data or results
- `min_coverage` barely matters: from 0.3 to 0.7, none % moves 0.2 points and span recall stays at 99.8% or higher. Spans mostly sit inside a single segment.
- Test got 86 contracts and val 96, although both targets are 20% (about 96). The per-type cut rounds in train's and val's favor (train takes positions below 0.6n, val below 0.8n). Across 23 types this moves about 10 contracts from test to val and train. It is deterministic and uses no label or model information.
- Segments longer than `max_chars` exist (184 at 1500). A short piece (under 50 characters, such as a heading) is folded into the next segment and can push it past the cap.
- The CUAD text is paragraph-per-line: about half of all newlines belong to blank-line breaks, and the median line is 140 characters.

### Resume-worthy
none

---

## 2026-09-23: Step 1e, thresholds frozen, split fix designed, evaluation rules pre-registered

### What we built
- `src/config.py`:
  - `SEGMENT_MIN_CHARS=50`, `SEGMENT_MAX_CHARS=1500`, `SEGMENT_MIN_COVERAGE=0.5`
  - `PER_LABEL_MIN_TEST_CONTRACTS=10`, `PER_LABEL_MIN_SHIFT_CONTRACTS=10`, `PER_CLASS_THRESHOLD_MIN_VAL_CONTRACTS=10`
- `segment_text()` defaults now read from config.
- `tests/test_splits.py`: tests that val and test are within one contract overall and per type, and that train is the rounded 60% share per type.
- `docs/plan.md` (pre-registered rules), `docs/results.md` (rule lists and appendix template), `docs/labeling_schema.md` (frozen thresholds and the max_chars caveat).

### Decisions made
- **Segmentation frozen at max_chars=1500, min_coverage=0.5, min_chars=50**, from train-only stats (Step 1d).
  - Alternatives considered: max_chars 1000 or 2500; min_coverage 0.3 or 0.7.
  - Why rejected:
    - 1000 splits spans longer than 1,000 characters; the 99th-percentile span is 1,330.
    - 2500 raises the multi-label share by merging adjacent clauses (23.6% vs 21.6% of positive segments).
    - min_coverage changed none % by at most 0.2 points across 0.3 to 0.7, so the midpoint was chosen.
  - `max_chars` is documented as not a hard cap (headings are folded forward).
  - Known item for the fine-tuning step: check segment token lengths against the transformer's input limit and report truncation.
- **Split fix: val and test balanced to within one contract.**
  - The original per-type cut gave val 96 and test 86 because rounding favored train and val.
  - New rule:
    - Per type, train gets `round_half_up(0.6 n)`.
    - The remainder is split evenly between val and test.
    - When the remainder is odd, the extra contract goes to whichever of val and test has fewer so far (types taken in sorted order).
    - Contracts within a type are still shuffled with `config.SEED`.
  - The fix is mechanical and outcome-blind. It uses only per-type contract counts, never labels, and was made before any model output existed. It was prompted by the size imbalance, not by any label or metric.
  - Alternatives considered: keep 96/86 and document it.
  - Why rejected: rare labels need every test contract. Nothing downstream existed yet, so the rerun cost was low.
- **Rule A (pre-registered 2026-09-23): per-label test reporting.**
  - The main table shows labels with at least 10 test contracts.
  - An appendix covers all 33 labels with test contract and segment counts and contract-bootstrap CIs; labels below the bar are marked "insufficient support, not interpreted".
- **Rule B (pre-registered 2026-09-23): thresholds.**
  - Per-class thresholds for labels with at least 10 validation contracts.
  - The remaining labels share one threshold tuned on validation pooled across them.
  - Identical for every model.
- Both rules are applied to the post-fix split. The label lists are logged after the rerun.

### Numbers measured
None new. The rerun results will be logged in the next entry.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None new.

### Resume-worthy
Pre-registered evaluation rules (support thresholds for per-label reporting and per-class threshold tuning) before any model was trained, and fixed a split imbalance with an outcome-blind rule.

---

## 2026-09-23: Step 1f, split fix applied, rule lists fixed, Step 1 complete

### What we built
- The balanced split fix in `src/splits.py`; `data/processed/splits.parquet` regenerated.
- The label lists for Rules A, B, and C, recorded in `docs/results.md`.

### Decisions made
- **Rule A lists (fixed 2026-09-23):**
  - Main test table: 26 labels.
  - Appendix only, test contracts in parentheses: Third Party Beneficiary (3), Non-Disparagement (6), Most Favored Nation (6), No-Solicit Of Customers (7), Joint Ip Ownership (9), Affiliate License (9), Irrevocable Or Perpetual License (9).
- **Rule B lists (fixed 2026-09-23):**
  - Per-class thresholds: 28 labels.
  - Shared pooled threshold, validation contracts in parentheses: No-Solicit Of Customers (1), Non-Disparagement (5), Most Favored Nation (5), Third Party Beneficiary (7), Joint Ip Ownership (8).
- **Rule C:** unchanged (17 labels); the shift set does not depend on the split.
- **Frozen segmentation settings confirmed** on the new train set; see the numbers below. No change.

### Numbers measured
From `python -m src.splits | tee data/processed/splits_report.txt`:
- Contracts per split: train 289, val 97, test 96, shift 28. Before the fix: 300 / 96 / 86 / 28.
- Per type, val and test differ by at most one contract. Non-Compete/No-Solicit/Non-Disparagement (3 contracts) went 2/1/0.
- Moved from the appendix list to the main table by the fix: No-Solicit Of Employees (9 to 12 test contracts) and Competitive Restriction Exception (9 to 13).

From `pytest tests/test_splits.py -v`: 20 passed.

From `python -m src.segment_stats | tee data/processed/segment_stats.txt` (289 train contracts):
- At the frozen settings (1500, 0.5):
  - 34,921 segments, median length 260, 90th percentile 1,168, 178 segments over 1,500.
  - 88.9% none, 50 excluded.
  - Positive segments by label count: 78.5% one label, 15.5% two, 6.1% three or more.
  - Span recall 100.0%.
- The other grid cells show the same pattern as before the fix: min_coverage moves none % by at most 0.2 points, and multi-label share rises with max_chars.
- Smallest train segment counts: Third Party Beneficiary 17, Most Favored Nation 20, No-Solicit Of Customers 22.
- Cap On Liability plus Uncapped Liability on one segment: 95.

### Problems hit and how we solved them
None.

### Surprises in the data or results
- No-Solicit Of Customers has 1 validation contract after the fix (2 before). Its threshold comes entirely from the pooled group, and its validation metrics are close to meaningless.
- The fix moved No-Solicit Of Customers test contracts from 6 to 7 and Third Party Beneficiary from 2 to 3. Both remain below the Rule A bar.

### Step 1 summary
- CUAD verified: 510 contracts, 41 categories, 25 contract types, 13,823 spans.
- Task: multi-label over 33 labels plus none, on paragraph-like segments.
- Data: contract-level 289/97/96 split, stratified by type, with a 28-contract shift set (Franchise, Transportation) held out.
- Segmentation thresholds frozen from train only. Reporting and threshold rules pre-registered before any model output.

### Resume-worthy
Built a leakage-proof evaluation setup for CUAD: contract-level stratified 289/97/96 splits with a held-out contract-type shift set, 20 passing split-integrity tests, and reporting rules pre-registered before training.

---

## 2026-09-24: Step 1g, segment dataset built (completes Step 1)

Recorded as the completion of Step 1, although it runs as part of Step 2.

### What we built
- `src/build_segments.py`: writes `data/processed/segments.parquet` (all 510 contracts, frozen segmentation settings). Excluded segments are kept with `exclude=True` and filtered at load.
- Shared modules for every model: `src/predictions.py` (shared prediction format), `src/metrics.py`, `src/thresholds.py` (Rule B).
- Tests: `tests/test_build_segments.py`, `tests/test_thresholds.py`, `tests/test_downsampling.py`, `tests/test_predictions.py`.
- `joblib` added to `pyproject.toml` as a direct dependency; lock file regenerated.

### Decisions made
- Excluded segments stay in the parquet file, flagged, rather than being deleted.
  - Alternatives considered: dropping them at build time.
  - Why rejected: keeping them lets the exclusion counts be audited and tested.
- Rule A and B lists stay defined on span-based contract counts, as pre-registered. The segment-based counts are reported alongside.

### Numbers measured
From `python -m src.build_segments | tee data/processed/build_segments_report.txt` (60,600 segments written):

| split | segments | excluded | positive | none | none from extraction-only | none % |
|---|---|---|---|---|---|---|
| train | 34,921 | 50 | 3,829 | 31,042 | 722 | 89.0 |
| val | 11,661 | 5 | 1,336 | 10,320 | 199 | 88.5 |
| test | 9,433 | 55 | 1,211 | 8,167 | 257 | 87.1 |
| shift | 4,585 | 1 | 613 | 3,971 | 74 | 86.6 |

- 33 labels present.
- For all 33 labels, contracts-with-a-labeled-segment per split equal the span-based counts in `data/processed/splits_report.txt`. No lawyer-labeled contract lost its label in segmentation.
- Test segment counts per label (Rule A appendix) are recorded in `docs/results.md`: from Cap On Liability 121 and License Grant 112 down to Third Party Beneficiary 3.

From `pytest tests -v`: 41 passed.

### Problems hit and how we solved them
None in this part. The crash in the first baseline search is logged with Step 2.

### Surprises in the data or results
- Test has 55 excluded segments against 5 in validation, so test contains noticeably more rare-dropped clause text.
- Rare labels cluster in a few contracts on the shift set: No-Solicit Of Customers has 18 shift segments from 8 contracts, against 2 validation segments from 1 contract.
- 722 train segments became none only because their sole categories were extraction ones (Parties, dates, Document Name). They are the hard negatives the extraction-to-none decision created.

### Resume-worthy
none

---

## 2026-09-24: Step 2a, baseline search on validation (test not yet touched)

### What we built
- `src/baseline.py`: TF-IDF plus one-vs-rest logistic regression.
  - `search` runs the 64-configuration grid on validation, selects by macro-AP, tunes Rule B thresholds for the chosen configuration, and saves the artifacts.
  - `heldout` is the guarded one-time test and shift run.
- Artifacts in `models/baseline/`: `model.joblib`, `thresholds.json`, `labels.json`, `config.json`, `search_log.csv`.
- Validation predictions in the shared format: `data/predictions/baseline_val.parquet`, the reference distribution for drift in Step 5.

### Decisions made
- **Chosen configuration: config 62.** Word 1-2 grams, class_weight "balanced", C = 16, none:positive = 5 in train (22,974 train segments), model_version `7253e7a8662b`.
  - Selection followed the pre-set rule exactly. The best macro-AP was config 63 (0.5632); only config 62 (0.5598) was within 0.005; config 62 has the higher macro-F1 (0.5652 vs 0.5624).
  - The selection metric changed the outcome. Selecting by validation macro-F1 would have picked config 31 (unigrams, balanced, C = 16, all none), macro-F1 0.5692 but macro-AP 0.5411. The AP rule was fixed before the search ran.
- **Serial training (`n_jobs` removed).**
  - Alternatives considered: keep parallel fitting and add a pipeline step that sorts the sparse matrix indices first.
  - Why rejected: it adds a custom step to the saved model and depends on a scipy detail. A one-time search does not need the speed. Results are identical either way, since each classifier has a fixed `random_state`.

### Numbers measured
From `python -m src.baseline search | tee data/processed/baseline_search.txt` (full per-configuration log in `models/baseline/search_log.csv`):
- Rule B pooled labels computed from data: Joint Ip Ownership, Most Favored Nation, No-Solicit Of Customers, Non-Disparagement, Third Party Beneficiary. This matches the pre-registered 5.
- Train segments before downsampling: 34,871 (3,829 positive). Validation segments: 11,656.
- Chosen configuration, validation. Thresholds were tuned on this same set, so F1 is optimistic.
  - All 33 labels: macro-F1 0.5652, micro-F1 0.6363, macro-AP 0.5598.
  - 28 per-class labels: macro-F1 0.6084, micro-F1 0.6391, macro-AP 0.5895.
  - None false-positive rate: 0.0283 of 10,320 true-none segments.
- Latency:
  - Batch-amortized: 0.0370 ms per segment.
  - Single-segment, one call per segment, n = 200 seeded validation segments: median 1.53 ms, p95 1.68 ms.
- Per-label validation F1:
  - Best: Governing Law 0.967, No-Solicit Of Employees 0.848, Anti-Assignment 0.847, Insurance 0.818.
  - Failing (F1 below 0.30 or zero recall):
    - No-Solicit Of Customers: F1 0, AP 0.010, 2 validation segments, 0 predicted.
    - Most Favored Nation: F1 0, AP 0.428, 5 validation segments, 0 predicted.
    - Competitive Restriction Exception: F1 0.219, AP 0.108, threshold 0.10.
    - Volume Restriction: F1 0.273, AP 0.211.
  - Near the failure line: Post-Termination Services 0.344, Minimum Commitment 0.358.
- Shared pooled threshold (Rule B): 0.62.

All 64 configurations (validation; thresholds tuned per configuration for the macro-F1 columns):

| config | n-gram | weighted | C | none ratio | train segs | macro-AP | macro-F1 | micro-F1 | macro-F1 (28) | none FP rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1-1 | no | 0.25 | 1 | 7658 | 0.4438 | 0.4252 | 0.2402 | 0.4916 | 0.4107 |
| 1 | 1-1 | no | 0.25 | 3 | 15316 | 0.4559 | 0.4264 | 0.5271 | 0.4948 | 0.0398 |
| 2 | 1-1 | no | 0.25 | 5 | 22974 | 0.4572 | 0.4041 | 0.5171 | 0.4640 | 0.0518 |
| 3 | 1-1 | no | 0.25 | all | 34871 | 0.4589 | 0.3955 | 0.5312 | 0.4619 | 0.0311 |
| 4 | 1-1 | no | 1 | 1 | 7658 | 0.4849 | 0.4831 | 0.5624 | 0.5537 | 0.0439 |
| 5 | 1-1 | no | 1 | 3 | 15316 | 0.4949 | 0.4873 | 0.5736 | 0.5589 | 0.0346 |
| 6 | 1-1 | no | 1 | 5 | 22974 | 0.4982 | 0.4818 | 0.5770 | 0.5528 | 0.0313 |
| 7 | 1-1 | no | 1 | all | 34871 | 0.4993 | 0.4785 | 0.5856 | 0.5493 | 0.0329 |
| 8 | 1-1 | no | 4 | 1 | 7658 | 0.5177 | 0.5334 | 0.6030 | 0.5810 | 0.0364 |
| 9 | 1-1 | no | 4 | 3 | 15316 | 0.5329 | 0.5417 | 0.6082 | 0.5867 | 0.0302 |
| 10 | 1-1 | no | 4 | 5 | 22974 | 0.5340 | 0.5421 | 0.6112 | 0.5887 | 0.0297 |
| 11 | 1-1 | no | 4 | all | 34871 | 0.5362 | 0.5426 | 0.6118 | 0.5897 | 0.0288 |
| 12 | 1-1 | no | 16 | 1 | 7658 | 0.5219 | 0.5369 | 0.6066 | 0.5851 | 0.0375 |
| 13 | 1-1 | no | 16 | 3 | 15316 | 0.5383 | 0.5457 | 0.6155 | 0.5940 | 0.0292 |
| 14 | 1-1 | no | 16 | 5 | 22974 | 0.5407 | 0.5466 | 0.6166 | 0.5941 | 0.0248 |
| 15 | 1-1 | no | 16 | all | 34871 | 0.5436 | 0.5439 | 0.6097 | 0.5924 | 0.0228 |
| 16 | 1-1 | yes | 0.25 | 1 | 7658 | 0.4894 | 0.5083 | 0.5687 | 0.5543 | 0.0416 |
| 17 | 1-1 | yes | 0.25 | 3 | 15316 | 0.5023 | 0.5168 | 0.5803 | 0.5628 | 0.0328 |
| 18 | 1-1 | yes | 0.25 | 5 | 22974 | 0.5070 | 0.5195 | 0.5829 | 0.5648 | 0.0345 |
| 19 | 1-1 | yes | 0.25 | all | 34871 | 0.5131 | 0.5241 | 0.5914 | 0.5710 | 0.0286 |
| 20 | 1-1 | yes | 1 | 1 | 7658 | 0.5069 | 0.5241 | 0.5905 | 0.5696 | 0.0365 |
| 21 | 1-1 | yes | 1 | 3 | 15316 | 0.5250 | 0.5357 | 0.6048 | 0.5824 | 0.0279 |
| 22 | 1-1 | yes | 1 | 5 | 22974 | 0.5304 | 0.5371 | 0.6037 | 0.5834 | 0.0304 |
| 23 | 1-1 | yes | 1 | all | 34871 | 0.5353 | 0.5391 | 0.6031 | 0.5855 | 0.0293 |
| 24 | 1-1 | yes | 4 | 1 | 7658 | 0.5194 | 0.5372 | 0.6065 | 0.5826 | 0.0353 |
| 25 | 1-1 | yes | 4 | 3 | 15316 | 0.5370 | 0.5660 | 0.6123 | 0.5937 | 0.0309 |
| 26 | 1-1 | yes | 4 | 5 | 22974 | 0.5427 | 0.5669 | 0.6148 | 0.5963 | 0.0297 |
| 27 | 1-1 | yes | 4 | all | 34871 | 0.5464 | 0.5637 | 0.6108 | 0.5941 | 0.0285 |
| 28 | 1-1 | yes | 16 | 1 | 7658 | 0.5233 | 0.5367 | 0.6001 | 0.5814 | 0.0420 |
| 29 | 1-1 | yes | 16 | 3 | 15316 | 0.5366 | 0.5661 | 0.6091 | 0.5933 | 0.0339 |
| 30 | 1-1 | yes | 16 | 5 | 22974 | 0.5381 | 0.5686 | 0.6165 | 0.5944 | 0.0259 |
| 31 | 1-1 | yes | 16 | all | 34871 | 0.5411 | 0.5692 | 0.6140 | 0.5950 | 0.0250 |
| 32 | 1-2 | no | 0.25 | 1 | 7658 | 0.4527 | 0.4150 | 0.2821 | 0.4816 | 0.3151 |
| 33 | 1-2 | no | 0.25 | 3 | 15316 | 0.4622 | 0.3800 | 0.5086 | 0.4411 | 0.0533 |
| 34 | 1-2 | no | 0.25 | 5 | 22974 | 0.4621 | 0.3691 | 0.5240 | 0.4350 | 0.0321 |
| 35 | 1-2 | no | 0.25 | all | 34871 | 0.4616 | 0.3312 | 0.5063 | 0.3904 | 0.0297 |
| 36 | 1-2 | no | 1 | 1 | 7658 | 0.4862 | 0.4693 | 0.4650 | 0.5406 | 0.0934 |
| 37 | 1-2 | no | 1 | 3 | 15316 | 0.4912 | 0.4655 | 0.5752 | 0.5326 | 0.0377 |
| 38 | 1-2 | no | 1 | 5 | 22974 | 0.4920 | 0.4598 | 0.5700 | 0.5260 | 0.0336 |
| 39 | 1-2 | no | 1 | all | 34871 | 0.4934 | 0.4617 | 0.5701 | 0.5272 | 0.0345 |
| 40 | 1-2 | no | 4 | 1 | 7658 | 0.5197 | 0.5303 | 0.6026 | 0.5783 | 0.0376 |
| 41 | 1-2 | no | 4 | 3 | 15316 | 0.5269 | 0.5309 | 0.5824 | 0.5815 | 0.0454 |
| 42 | 1-2 | no | 4 | 5 | 22974 | 0.5244 | 0.5304 | 0.6025 | 0.5853 | 0.0360 |
| 43 | 1-2 | no | 4 | all | 34871 | 0.5302 | 0.5344 | 0.6075 | 0.5803 | 0.0306 |
| 44 | 1-2 | no | 16 | 1 | 7658 | 0.5347 | 0.5476 | 0.6068 | 0.5925 | 0.0397 |
| 45 | 1-2 | no | 16 | 3 | 15316 | 0.5450 | 0.5486 | 0.6162 | 0.5945 | 0.0332 |
| 46 | 1-2 | no | 16 | 5 | 22974 | 0.5484 | 0.5506 | 0.6241 | 0.5969 | 0.0282 |
| 47 | 1-2 | no | 16 | all | 34871 | 0.5501 | 0.5535 | 0.6274 | 0.5980 | 0.0274 |
| 48 | 1-2 | yes | 0.25 | 1 | 7658 | 0.4920 | 0.5124 | 0.5779 | 0.5557 | 0.0343 |
| 49 | 1-2 | yes | 0.25 | 3 | 15316 | 0.5006 | 0.5200 | 0.5914 | 0.5659 | 0.0355 |
| 50 | 1-2 | yes | 0.25 | 5 | 22974 | 0.5036 | 0.5238 | 0.5871 | 0.5697 | 0.0355 |
| 51 | 1-2 | yes | 0.25 | all | 34871 | 0.5069 | 0.5303 | 0.5947 | 0.5738 | 0.0328 |
| 52 | 1-2 | yes | 1 | 1 | 7658 | 0.5128 | 0.5301 | 0.5901 | 0.5723 | 0.0399 |
| 53 | 1-2 | yes | 1 | 3 | 15316 | 0.5219 | 0.5378 | 0.6037 | 0.5820 | 0.0353 |
| 54 | 1-2 | yes | 1 | 5 | 22974 | 0.5253 | 0.5445 | 0.6082 | 0.5885 | 0.0333 |
| 55 | 1-2 | yes | 1 | all | 34871 | 0.5304 | 0.5459 | 0.6095 | 0.5877 | 0.0289 |
| 56 | 1-2 | yes | 4 | 1 | 7658 | 0.5302 | 0.5461 | 0.6070 | 0.5899 | 0.0383 |
| 57 | 1-2 | yes | 4 | 3 | 15316 | 0.5412 | 0.5507 | 0.6174 | 0.5972 | 0.0325 |
| 58 | 1-2 | yes | 4 | 5 | 22974 | 0.5460 | 0.5524 | 0.6190 | 0.5962 | 0.0326 |
| 59 | 1-2 | yes | 4 | all | 34871 | 0.5525 | 0.5552 | 0.6193 | 0.5975 | 0.0319 |
| 60 | 1-2 | yes | 16 | 1 | 7658 | 0.5416 | 0.5521 | 0.6093 | 0.5981 | 0.0396 |
| 61 | 1-2 | yes | 16 | 3 | 15316 | 0.5531 | 0.5565 | 0.6197 | 0.6021 | 0.0348 |
| 62 | 1-2 | yes | 16 | 5 | 22974 | 0.5598 | 0.5652 | 0.6363 | 0.6084 | 0.0283 |
| 63 | 1-2 | yes | 16 | all | 34871 | 0.5632 | 0.5624 | 0.6303 | 0.6067 | 0.0293 |

### Problems hit and how we solved them
- **First search run crashed on configuration 1:** `ValueError: WRITEBACKIFCOPY base is read-only`.
  - Cause: with `n_jobs=-1`, joblib passes the large TF-IDF matrix to worker processes as a read-only memory map. `LogisticRegression.fit` calls `np.max(X)`, which makes scipy sort the sparse indices in place, and that fails on read-only memory.
  - Fix: fit the 33 binary classifiers serially.
  - The unit tests did not catch it because they never fit on data large enough to trigger memory mapping.

### Surprises in the data or results
- **The chosen region is at the edge of the grid.** The top six configurations by macro-AP all use C = 16, the largest value tried, and macro-AP still rises from C = 4 to C = 16 in every bigram cell. The optimum may lie above 16. Extending the grid is a validation-only decision, pending.
- **The pooled threshold silences two labels.** At 0.62, Most Favored Nation and No-Solicit Of Customers get zero validation predictions. Most Favored Nation still ranks reasonably (AP 0.428); the shared threshold, not the ranking, is what fails it. This is the cost of pre-registered Rule B and is reported, not tuned away.
- **Several per-class thresholds sit near the grid ends:** Minimum Commitment 0.95, Anti-Assignment 0.87, Competitive Restriction Exception 0.10, No-Solicit Of Employees 0.16, Liquidated Damages 0.19. Probabilities are poorly calibrated per label, as expected with "balanced" weighting plus none downsampling. Evidence for the Step 4 calibration item.
- **Strong regularization with 1:1 none sampling is pathological.** Config 0 (unigrams, unweighted, C = 0.25, none 1:1) labels 41.1% of true-none segments, with micro-F1 0.2402.
- **Governing Law is nearly solved lexically** (F1 0.967, AP 0.988). Competitive Restriction Exception, defined only relative to other restrictions, is close to unlearnable with bag-of-words (AP 0.108).

### Resume-worthy
Built a TF-IDF plus logistic regression baseline for 33-label clause classification (validation macro-F1 0.565, micro-F1 0.636), with model selection on a threshold-free metric fixed in advance. That choice changed which model was selected.

---

## 2026-09-24: Step 2b, second (post-hoc) round of validation-only search declared

### What we built
- `src/config.py`: `BASELINE_C_VALUES` extended from (0.25, 1, 4, 16) to (0.25, 1, 4, 16, 32, 64). Grid: 2 n-gram ranges x 2 weightings x 6 C values x 4 none ratios = 96 configurations.
- Round 1 artifacts preserved for audit in `models/baseline/round1/` (`search_log.csv`, `config.json`, `thresholds.json`). The round 2 run overwrites `models/baseline/`.

### Decisions made
- **Run a second, post-hoc round of search, on validation only.** Test and shift remain untouched (no `heldout_run.json` exists).
  - Why: in round 1 the top six configurations by macro-AP all used C = 16, the largest value tried, and macro-AP rose from C = 4 to C = 16 in every bigram cell. The optimum may lie beyond the grid edge.
  - The full 96-configuration grid is rerun rather than just the new cells, so all candidates are compared under one run and one selection rule.
  - Same selection rule over all 96: best validation macro-AP; within 0.005, higher macro-F1; then the simpler configuration.
  - **Stopping rule, declared before the run:** if the winner is at C = 64, stop and report it as an edge result. No further rounds.
  - Alternatives considered: freeze round 1's config 62.
  - Why rejected: an unexplored grid edge is a predictable reviewer question, and the extension uses validation only.
  - Risk accepted: a second round slightly raises the chance of fitting validation noise. It is disclosed here.
- **Config id mapping, round 1 to round 2** (the product order is n-gram, weighting, C, ratio):
  - Round 1: `id = 32*ngram_idx + 16*weight_idx + 4*c_idx + ratio_idx`
  - Round 2: `id = 48*ngram_idx + 24*weight_idx + 4*c_idx + ratio_idx`
  - Here `ngram_idx` is 0 for (1,1) and 1 for (1,2); `weight_idx` is 0 for None and 1 for balanced; `ratio_idx` is 0..3 for 1, 3, 5, all; and `c_idx` is 0..3 for C = 0.25, 1, 4, 16.
  - C = 32 and 64 are `c_idx` 4 and 5, new in round 2.
  - Examples: round 1 config 62 becomes round 2 config 86; round 1 config 63 becomes 87; round 1 config 31 becomes 39.

### Comparison point recorded for Step 4 (LLMs)
- Most Favored Nation has baseline validation F1 0 with AP 0.428 (round 1, config 62).
- The ranking carries signal. The zero comes from the pooled Rule B threshold (0.62 shared across the 5 pooled labels), which none of its 5 validation segments reached.
- When LLMs are compared on this label, report both a threshold-free measure and F1 under Rule B, so a threshold artifact is not read as the baseline lacking signal.

### Numbers measured
None yet; round 2 results go in the next entry.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None new.

### Resume-worthy
none

---

## 2026-09-24: Step 2c, round 2 search results; stopping rule triggered; configuration frozen pending held-out run

### What we built
- Round 2 of the validation-only search: 96 configurations (C extended to 32 and 64).
- New artifacts in `models/baseline/` (model_version `9692b04f03fb`); round 1 artifacts kept in `models/baseline/round1/`.
- `data/predictions/baseline_val.parquet` regenerated from the round 2 model.

### Decisions made
- **Chosen configuration: round 2 config 95.** Word 1-2 grams, class_weight "balanced", C = 64, no none downsampling (all 34,871 train segments).
  - Selection followed the pre-set rule. The best macro-AP was config 95 (0.5671). Within 0.005 of it were configs 91 (C = 32, 0.5655) and 87 (C = 16, 0.5632; round 1's config 63). Config 95 also had the highest macro-F1 of the three (0.5670 vs 0.5647 and 0.5624).
  - Config 94 (C = 64, none 5:1, macro-AP 0.5617) fell just outside the 0.005 band.
- **Stopping rule triggered.** The winner is at C = 64, the new grid edge. As declared before the run, the search stops here and the result is reported as an edge result, with no further rounds. Macro-AP gains flattened as C grew, from 0.5632 (C = 16) to 0.5655 (C = 32) to 0.5671 (C = 64) in this cell, so any gain beyond the edge is likely small. This is an observation, not a reason to search further.
- **Round 1's choice (config 62, now config 86) is superseded.** Its validation macro-AP was 0.5598 against 0.5671.

### Numbers measured
From `python -m src.baseline search | tee data/processed/baseline_search.txt` (round 2):
- **Reproduction check.** Compared `models/baseline/round1/search_log.csv` to the round 2 `search_log.csv` through the id mapping in Step 2b (a script reading both CSVs). All 64 round 1 configurations matched with:
  - identical hyperparameters, train segment counts, and vocabulary sizes;
  - a maximum absolute difference of 0.0 on macro-AP, macro-F1, micro-F1, macro-F1 (28), and none FP rate.
  - Mapping examples: round 1 62 becomes 86, 63 becomes 87, 31 becomes 39.
- **Chosen configuration, validation.** Thresholds were tuned on this same set, so F1 is optimistic.
  - All 33 labels: macro-F1 0.5670, micro-F1 0.6307, macro-AP 0.5671.
  - 28 per-class labels: macro-F1 0.6107, micro-F1 0.6336, macro-AP 0.5979.
  - None false-positive rate: 0.0300 of 10,320 true-none segments.
- **Latency:**
  - Batch-amortized: 0.0370 ms per segment.
  - Single-segment, one call per segment, n = 200: median 1.52 ms, p95 1.66 ms.
- **Pooled Rule B threshold:** 0.42 (round 1: 0.62).
- **Failing labels** (F1 below 0.30 or zero recall):
  - No-Solicit Of Customers: F1 0, AP 0.011.
  - Most Favored Nation: F1 0, AP 0.440.
  - Competitive Restriction Exception: F1 0.222, AP 0.111, threshold 0.04.
  - Volume Restriction: F1 0.286, AP 0.230.
  - Minimum Commitment is exactly at the line: F1 0.300 as printed, not flagged. Post-Termination Services 0.356.
- **Best labels:** Governing Law 0.967, No-Solicit Of Employees 0.848, Anti-Assignment 0.844, Insurance 0.832.

All 96 configurations (round 2, validation):

| config | n-gram | weighted | C | none ratio | train segs | macro-AP | macro-F1 | micro-F1 | macro-F1 (28) | none FP rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1-1 | no | 0.25 | 1 | 7658 | 0.4438 | 0.4252 | 0.2402 | 0.4916 | 0.4107 |
| 1 | 1-1 | no | 0.25 | 3 | 15316 | 0.4559 | 0.4264 | 0.5271 | 0.4948 | 0.0398 |
| 2 | 1-1 | no | 0.25 | 5 | 22974 | 0.4572 | 0.4041 | 0.5171 | 0.4640 | 0.0518 |
| 3 | 1-1 | no | 0.25 | all | 34871 | 0.4589 | 0.3955 | 0.5312 | 0.4619 | 0.0311 |
| 4 | 1-1 | no | 1 | 1 | 7658 | 0.4849 | 0.4831 | 0.5624 | 0.5537 | 0.0439 |
| 5 | 1-1 | no | 1 | 3 | 15316 | 0.4949 | 0.4873 | 0.5736 | 0.5589 | 0.0346 |
| 6 | 1-1 | no | 1 | 5 | 22974 | 0.4982 | 0.4818 | 0.5770 | 0.5528 | 0.0313 |
| 7 | 1-1 | no | 1 | all | 34871 | 0.4993 | 0.4785 | 0.5856 | 0.5493 | 0.0329 |
| 8 | 1-1 | no | 4 | 1 | 7658 | 0.5177 | 0.5334 | 0.6030 | 0.5810 | 0.0364 |
| 9 | 1-1 | no | 4 | 3 | 15316 | 0.5329 | 0.5417 | 0.6082 | 0.5867 | 0.0302 |
| 10 | 1-1 | no | 4 | 5 | 22974 | 0.5340 | 0.5421 | 0.6112 | 0.5887 | 0.0297 |
| 11 | 1-1 | no | 4 | all | 34871 | 0.5362 | 0.5426 | 0.6118 | 0.5897 | 0.0288 |
| 12 | 1-1 | no | 16 | 1 | 7658 | 0.5219 | 0.5369 | 0.6066 | 0.5851 | 0.0375 |
| 13 | 1-1 | no | 16 | 3 | 15316 | 0.5383 | 0.5457 | 0.6155 | 0.5940 | 0.0292 |
| 14 | 1-1 | no | 16 | 5 | 22974 | 0.5407 | 0.5466 | 0.6166 | 0.5941 | 0.0248 |
| 15 | 1-1 | no | 16 | all | 34871 | 0.5436 | 0.5439 | 0.6097 | 0.5924 | 0.0228 |
| 16 | 1-1 | no | 32 | 1 | 7658 | 0.5216 | 0.5314 | 0.6031 | 0.5793 | 0.0365 |
| 17 | 1-1 | no | 32 | 3 | 15316 | 0.5366 | 0.5483 | 0.6181 | 0.5948 | 0.0260 |
| 18 | 1-1 | no | 32 | 5 | 22974 | 0.5384 | 0.5639 | 0.6156 | 0.5944 | 0.0239 |
| 19 | 1-1 | no | 32 | all | 34871 | 0.5405 | 0.5468 | 0.6051 | 0.5931 | 0.0281 |
| 20 | 1-1 | no | 64 | 1 | 7658 | 0.5196 | 0.5320 | 0.5989 | 0.5792 | 0.0377 |
| 21 | 1-1 | no | 64 | 3 | 15316 | 0.5325 | 0.5633 | 0.6136 | 0.5919 | 0.0299 |
| 22 | 1-1 | no | 64 | 5 | 22974 | 0.5345 | 0.5652 | 0.6162 | 0.5924 | 0.0244 |
| 23 | 1-1 | no | 64 | all | 34871 | 0.5359 | 0.5617 | 0.6075 | 0.5902 | 0.0235 |
| 24 | 1-1 | yes | 0.25 | 1 | 7658 | 0.4894 | 0.5083 | 0.5687 | 0.5543 | 0.0416 |
| 25 | 1-1 | yes | 0.25 | 3 | 15316 | 0.5023 | 0.5168 | 0.5803 | 0.5628 | 0.0328 |
| 26 | 1-1 | yes | 0.25 | 5 | 22974 | 0.5070 | 0.5195 | 0.5829 | 0.5648 | 0.0345 |
| 27 | 1-1 | yes | 0.25 | all | 34871 | 0.5131 | 0.5241 | 0.5914 | 0.5710 | 0.0286 |
| 28 | 1-1 | yes | 1 | 1 | 7658 | 0.5069 | 0.5241 | 0.5905 | 0.5696 | 0.0365 |
| 29 | 1-1 | yes | 1 | 3 | 15316 | 0.5250 | 0.5357 | 0.6048 | 0.5824 | 0.0279 |
| 30 | 1-1 | yes | 1 | 5 | 22974 | 0.5304 | 0.5371 | 0.6037 | 0.5834 | 0.0304 |
| 31 | 1-1 | yes | 1 | all | 34871 | 0.5353 | 0.5391 | 0.6031 | 0.5855 | 0.0293 |
| 32 | 1-1 | yes | 4 | 1 | 7658 | 0.5194 | 0.5372 | 0.6065 | 0.5826 | 0.0353 |
| 33 | 1-1 | yes | 4 | 3 | 15316 | 0.5370 | 0.5660 | 0.6123 | 0.5937 | 0.0309 |
| 34 | 1-1 | yes | 4 | 5 | 22974 | 0.5427 | 0.5669 | 0.6148 | 0.5963 | 0.0297 |
| 35 | 1-1 | yes | 4 | all | 34871 | 0.5464 | 0.5637 | 0.6108 | 0.5941 | 0.0285 |
| 36 | 1-1 | yes | 16 | 1 | 7658 | 0.5233 | 0.5367 | 0.6001 | 0.5814 | 0.0420 |
| 37 | 1-1 | yes | 16 | 3 | 15316 | 0.5366 | 0.5661 | 0.6091 | 0.5933 | 0.0339 |
| 38 | 1-1 | yes | 16 | 5 | 22974 | 0.5381 | 0.5686 | 0.6165 | 0.5944 | 0.0259 |
| 39 | 1-1 | yes | 16 | all | 34871 | 0.5411 | 0.5692 | 0.6140 | 0.5950 | 0.0250 |
| 40 | 1-1 | yes | 32 | 1 | 7658 | 0.5211 | 0.5456 | 0.6024 | 0.5781 | 0.0372 |
| 41 | 1-1 | yes | 32 | 3 | 15316 | 0.5335 | 0.5662 | 0.6119 | 0.5932 | 0.0334 |
| 42 | 1-1 | yes | 32 | 5 | 22974 | 0.5321 | 0.5650 | 0.6153 | 0.5909 | 0.0248 |
| 43 | 1-1 | yes | 32 | all | 34871 | 0.5351 | 0.5673 | 0.6118 | 0.5915 | 0.0240 |
| 44 | 1-1 | yes | 64 | 1 | 7658 | 0.5182 | 0.5507 | 0.5969 | 0.5763 | 0.0391 |
| 45 | 1-1 | yes | 64 | 3 | 15316 | 0.5284 | 0.5604 | 0.6106 | 0.5908 | 0.0302 |
| 46 | 1-1 | yes | 64 | 5 | 22974 | 0.5273 | 0.5620 | 0.6134 | 0.5881 | 0.0263 |
| 47 | 1-1 | yes | 64 | all | 34871 | 0.5308 | 0.5617 | 0.6035 | 0.5862 | 0.0258 |
| 48 | 1-2 | no | 0.25 | 1 | 7658 | 0.4527 | 0.4150 | 0.2821 | 0.4816 | 0.3151 |
| 49 | 1-2 | no | 0.25 | 3 | 15316 | 0.4622 | 0.3800 | 0.5086 | 0.4411 | 0.0533 |
| 50 | 1-2 | no | 0.25 | 5 | 22974 | 0.4621 | 0.3691 | 0.5240 | 0.4350 | 0.0321 |
| 51 | 1-2 | no | 0.25 | all | 34871 | 0.4616 | 0.3312 | 0.5063 | 0.3904 | 0.0297 |
| 52 | 1-2 | no | 1 | 1 | 7658 | 0.4862 | 0.4693 | 0.4650 | 0.5406 | 0.0934 |
| 53 | 1-2 | no | 1 | 3 | 15316 | 0.4912 | 0.4655 | 0.5752 | 0.5326 | 0.0377 |
| 54 | 1-2 | no | 1 | 5 | 22974 | 0.4920 | 0.4598 | 0.5700 | 0.5260 | 0.0336 |
| 55 | 1-2 | no | 1 | all | 34871 | 0.4934 | 0.4617 | 0.5701 | 0.5272 | 0.0345 |
| 56 | 1-2 | no | 4 | 1 | 7658 | 0.5197 | 0.5303 | 0.6026 | 0.5783 | 0.0376 |
| 57 | 1-2 | no | 4 | 3 | 15316 | 0.5269 | 0.5309 | 0.5824 | 0.5815 | 0.0454 |
| 58 | 1-2 | no | 4 | 5 | 22974 | 0.5244 | 0.5304 | 0.6025 | 0.5853 | 0.0360 |
| 59 | 1-2 | no | 4 | all | 34871 | 0.5302 | 0.5344 | 0.6075 | 0.5803 | 0.0306 |
| 60 | 1-2 | no | 16 | 1 | 7658 | 0.5347 | 0.5476 | 0.6068 | 0.5925 | 0.0397 |
| 61 | 1-2 | no | 16 | 3 | 15316 | 0.5450 | 0.5486 | 0.6162 | 0.5945 | 0.0332 |
| 62 | 1-2 | no | 16 | 5 | 22974 | 0.5484 | 0.5506 | 0.6241 | 0.5969 | 0.0282 |
| 63 | 1-2 | no | 16 | all | 34871 | 0.5501 | 0.5535 | 0.6274 | 0.5980 | 0.0274 |
| 64 | 1-2 | no | 32 | 1 | 7658 | 0.5397 | 0.5522 | 0.6158 | 0.5964 | 0.0354 |
| 65 | 1-2 | no | 32 | 3 | 15316 | 0.5493 | 0.5555 | 0.6173 | 0.5989 | 0.0330 |
| 66 | 1-2 | no | 32 | 5 | 22974 | 0.5525 | 0.5602 | 0.6294 | 0.6022 | 0.0265 |
| 67 | 1-2 | no | 32 | all | 34871 | 0.5555 | 0.5579 | 0.6351 | 0.6002 | 0.0243 |
| 68 | 1-2 | no | 64 | 1 | 7658 | 0.5414 | 0.5535 | 0.6166 | 0.5973 | 0.0357 |
| 69 | 1-2 | no | 64 | 3 | 15316 | 0.5524 | 0.5585 | 0.6236 | 0.6013 | 0.0317 |
| 70 | 1-2 | no | 64 | 5 | 22974 | 0.5570 | 0.5603 | 0.6323 | 0.6027 | 0.0266 |
| 71 | 1-2 | no | 64 | all | 34871 | 0.5616 | 0.5588 | 0.6309 | 0.6033 | 0.0268 |
| 72 | 1-2 | yes | 0.25 | 1 | 7658 | 0.4920 | 0.5124 | 0.5779 | 0.5557 | 0.0343 |
| 73 | 1-2 | yes | 0.25 | 3 | 15316 | 0.5006 | 0.5200 | 0.5914 | 0.5659 | 0.0355 |
| 74 | 1-2 | yes | 0.25 | 5 | 22974 | 0.5036 | 0.5238 | 0.5871 | 0.5697 | 0.0355 |
| 75 | 1-2 | yes | 0.25 | all | 34871 | 0.5069 | 0.5303 | 0.5947 | 0.5738 | 0.0328 |
| 76 | 1-2 | yes | 1 | 1 | 7658 | 0.5128 | 0.5301 | 0.5901 | 0.5723 | 0.0399 |
| 77 | 1-2 | yes | 1 | 3 | 15316 | 0.5219 | 0.5378 | 0.6037 | 0.5820 | 0.0353 |
| 78 | 1-2 | yes | 1 | 5 | 22974 | 0.5253 | 0.5445 | 0.6082 | 0.5885 | 0.0333 |
| 79 | 1-2 | yes | 1 | all | 34871 | 0.5304 | 0.5459 | 0.6095 | 0.5877 | 0.0289 |
| 80 | 1-2 | yes | 4 | 1 | 7658 | 0.5302 | 0.5461 | 0.6070 | 0.5899 | 0.0383 |
| 81 | 1-2 | yes | 4 | 3 | 15316 | 0.5412 | 0.5507 | 0.6174 | 0.5972 | 0.0325 |
| 82 | 1-2 | yes | 4 | 5 | 22974 | 0.5460 | 0.5524 | 0.6190 | 0.5962 | 0.0326 |
| 83 | 1-2 | yes | 4 | all | 34871 | 0.5525 | 0.5552 | 0.6193 | 0.5975 | 0.0319 |
| 84 | 1-2 | yes | 16 | 1 | 7658 | 0.5416 | 0.5521 | 0.6093 | 0.5981 | 0.0396 |
| 85 | 1-2 | yes | 16 | 3 | 15316 | 0.5531 | 0.5565 | 0.6197 | 0.6021 | 0.0348 |
| 86 | 1-2 | yes | 16 | 5 | 22974 | 0.5598 | 0.5652 | 0.6363 | 0.6084 | 0.0283 |
| 87 | 1-2 | yes | 16 | all | 34871 | 0.5632 | 0.5624 | 0.6303 | 0.6067 | 0.0293 |
| 88 | 1-2 | yes | 32 | 1 | 7658 | 0.5427 | 0.5516 | 0.6121 | 0.5982 | 0.0377 |
| 89 | 1-2 | yes | 32 | 3 | 15316 | 0.5546 | 0.5604 | 0.6281 | 0.6049 | 0.0283 |
| 90 | 1-2 | yes | 32 | 5 | 22974 | 0.5612 | 0.5657 | 0.6266 | 0.6090 | 0.0313 |
| 91 | 1-2 | yes | 32 | all | 34871 | 0.5655 | 0.5647 | 0.6291 | 0.6094 | 0.0306 |
| 92 | 1-2 | yes | 64 | 1 | 7658 | 0.5436 | 0.5551 | 0.6161 | 0.5999 | 0.0364 |
| 93 | 1-2 | yes | 64 | 3 | 15316 | 0.5554 | 0.5604 | 0.6259 | 0.6066 | 0.0313 |
| 94 | 1-2 | yes | 64 | 5 | 22974 | 0.5617 | 0.5643 | 0.6269 | 0.6082 | 0.0354 |
| 95 | 1-2 | yes | 64 | all | 34871 | 0.5671 | 0.5670 | 0.6307 | 0.6107 | 0.0300 |

### Problems hit and how we solved them
None.

### Surprises in the data or results
- **The winner uses no none downsampling at all** (ratio "all"). Class weighting ("balanced") does the rebalancing instead. The Step 4 calibration item therefore changes. Downsampling no longer applies to the chosen model, but "balanced" weighting inflates positive-class probabilities in a similar way, so the reliability check is still needed.
- **Most Favored Nation remains the clearest threshold artifact** (comparison point for Step 4). Its AP rose to 0.440 and the pooled threshold dropped to 0.42, yet none of its 5 validation segments reached 0.42, so validation F1 is still 0. Its ranking carries signal; the shared Rule B threshold is what zeroes it.
- **Competitive Restriction Exception's threshold fell to 0.04,** effectively predicting it on anything faintly similar, and it still reaches only F1 0.222. The failure is in representation, not thresholding.
- **More capacity helped bigrams but not unigrams.** Unigram macro-AP peaked at C = 4 to 16 and declined at C = 32 to 64 (for example, weighted, all: 0.5464 at C = 4 against 0.5308 at C = 64). Bigram macro-AP kept rising to C = 64.

### Resume-worthy
Ran a two-round, validation-only hyperparameter search (96 configurations) with a pre-declared stopping rule, and verified that all 64 first-round configurations reproduced bit-for-bit under the fixed seed.

---

## 2026-09-24: Step 2d, baseline one-time held-out run (test and shift); Step 2 complete

### What we built
- `data/predictions/baseline_test.parquet` (9,378 segments) and `data/predictions/baseline_shift.parquet` (4,584 segments), in the shared format.
  - Verified by reading them: all required columns, 33 labels in the file metadata, `model_version` 9692b04f03fb, `cost_usd` 0.0.
- Guard file `models/baseline/heldout_run.json`: started 2026-09-24T05:55:10Z, completed 05:55:11Z, `forced: false`. Test has been touched exactly once for this model.
- `docs/results.md`: test summary and Rule A main table; appendix metric column (point estimates, CIs pending); shift summary per type and combined; Rule C per-label table.

### Decisions made
- None. Everything was frozen before this run. The label lists for Rules A and C were computed by the code from the pre-registered cutoffs.

### Numbers measured
From `python -m src.baseline heldout | tee data/processed/baseline_heldout.txt`. Point estimates; contract-bootstrap CIs come in the evaluation step.
- **Test (96 contracts, 9,378 segments, 8,167 true-none):**
  - Rule A, 26 labels: macro-F1 0.6311, micro-F1 0.6659, macro-AP 0.6602.
  - All 33 labels: macro-F1 0.5486, micro-F1 0.6543, macro-AP 0.5928.
  - None false-positive rate: 0.0255.
  - Best main-table labels: Governing Law 0.960, Renewal Term 0.914, Anti-Assignment 0.814, Notice Period To Terminate Renewal 0.808.
  - Weakest main-table labels:
    - Volume Restriction 0.148 (recall 0.083)
    - Competitive Restriction Exception 0.245
    - Minimum Commitment 0.330 (recall 0.209)
    - Warranty Duration 0.375 (the label flagged for GitHub issue #23)
  - Appendix-only labels (insufficient support, not interpreted): Most Favored Nation F1 0 (AP 0.360), No-Solicit Of Customers 0, Third Party Beneficiary 0, Affiliate License 0.083, Non-Disparagement 0.167, Irrevocable Or Perpetual License 0.711, Joint Ip Ownership 0.733.
- **Shift (28 contracts, 4,584 segments, 3,971 true-none):**
  - Combined, Rule C (17 labels): macro-F1 0.4740, micro-F1 0.5027, macro-AP 0.5279.
  - Franchise, Rule C (17): macro-F1 0.4478, micro-F1 0.5141, macro-AP 0.5510.
  - Transportation, Rule C (16 with support): macro-F1 0.4291, micro-F1 0.4741, macro-AP 0.5412.
  - Combined, all labels (32 with support): macro-F1 0.3614.
  - None false-positive rate: combined 0.0340, Franchise 0.0443, Transportation 0.0207.
  - Largest per-label shift failures (Rule C, combined):
    - Volume Restriction: F1 0, 0 predicted for 31 true.
    - Minimum Commitment: F1 0.067, 2 predicted for 58 true.
    - Post-Termination Services 0.360, Exclusivity 0.364, License Grant 0.390, Non-Compete 0.394 (18 predicted for 53 true).
- **Validation vs test, chosen configuration, all 33 labels:**
  - Macro-F1: 0.5670 validation vs 0.5486 test.
  - Micro-F1: 0.6307 vs 0.6543.
  - Macro-AP: 0.5671 vs 0.5928.

### Problems hit and how we solved them
None.

### Surprises in the data or results
- **Test macro-AP (0.5928) and micro-F1 (0.6543) are higher than validation (0.5671, 0.6307), while macro-F1 is lower (0.5486 vs 0.5670).**
  - The lower macro-F1 fits the expected optimism of validation-tuned thresholds.
  - The higher AP and micro-F1 suggest the 96 test contracts are somewhat easier to rank than the 97 validation contracts, at least for frequent labels.
  - The contract-bootstrap CIs will show whether these gaps are within sampling noise.
- **Under shift the baseline fails mainly by under-predicting, not by over-predicting:**
  - Predicted counts collapse relative to support (Minimum Commitment 2 of 58, Volume Restriction 0 of 31, Non-Compete 18 of 53, Renewal Term 14 of 33).
  - The none false-positive rate barely moves (test 0.0255, shift combined 0.0340).
  - Implication for Step 5: a monitor on the predicted-positive rate per label should catch this kind of shift better than one on false alarms.
- **Franchise (vocabulary shift) and Transportation (label-mix shift) degrade by similar amounts** on Rule C labels: macro-F1 0.4478 and 0.4291, against 0.6311 for test Rule A labels. The comparison label sets differ, and CIs are still to come.
- **Warranty Duration**, the label with known annotation problems (issue #23), is among the weakest main-table labels at F1 0.375.

### Resume-worthy
Evaluated a TF-IDF plus logistic regression clause classifier once on a held-out test set (Rule A macro-F1 0.631 over 26 labels) and on a held-out contract-type shift set (macro-F1 0.474 on 17 pre-registered labels), showing that shift failures come from missed clauses rather than false alarms.

---

## 2026-09-24: Step 4a, evaluation harness part 1 (baseline CIs, paired comparison, calibration, error analysis)

Numbering follows the project's step numbers: the LLMs remain Step 3, and pairwise model comparisons are Step 4b.

### What we built
- `src/bootstrap.py`: contract-level resampling weights (stratified by contract type, seeded, with a named random stream); count-based F1, micro-F1, and none FP rate under resampling; weighted AP; percentile intervals; paired differences.
- `src/calibration.py`: per-contract reliability bins and ECE, so ECE bootstraps with the same weights.
- `src/evaluate.py`: reads prediction files only and never loads a model.
  - `model NAME` covers every scope with intervals, the test-minus-shift drop, calibration on test, and error analysis on validation. It writes `data/eval/NAME.json`.
  - `compare A B` produces paired differences on identical resamples.
- `tests/test_evaluate.py` (10 tests):
  - hand-computed F1, micro-F1, AP, and ECE;
  - point estimates equal `metrics.summary` (toy and real data);
  - weighted counts and AP equal explicit duplication;
  - resamples reproducible and stratified;
  - self-comparison exactly zero.
- `src/config.py`: `BOOTSTRAP_RESAMPLES=2000`, `CI_LEVEL=0.95`, `CALIBRATION_BINS=10`, `ERROR_SAMPLES_PER_LABEL=5`, `EVAL_DIR`.
- `docs/results.md`: every "CI pending" replaced by intervals from `data/eval/baseline.json`. Added a test-on-Rule-C row, the test-minus-shift table, calibration, and the error analysis section.
- `docs/labeling_schema.md`: four documented case groups from the validation error analysis (no relabeling).
- `docs/plan.md`: steps renumbered to match the project's step numbers.

### Decisions made
- **2000 resamples, percentile intervals.**
  - Alternatives considered: BCa; the basic (reverse) interval; more resamples.
  - Why rejected: BCa needs a per-scope jackknife and behaves erratically with discrete, few-contract F1. The basic interval can leave [0, 1]. More resamples mostly add runtime to the per-resample AP loop.
- **Resample contracts, stratified by contract type.**
  - Alternatives considered: segment-level resampling; unstratified contract resampling.
  - Why rejected: segments within a contract are correlated, so segment resampling understates uncertainty. Stratification mirrors the stratified split; unstratified would be slightly more conservative.
- **Named random streams** (`test`, `shift`, `shift:Franchise`, `shift:Transportation`) mixed into the seed. This was added after the first version of the code: without it, test and shift would reuse one random sequence, weakly correlating two bootstraps the drop interval treats as independent.
- **Error analysis on validation, not test,** so that test errors cannot inform Step 3 prompt design. Calibration was run on test because it is descriptive only; any recalibration would be fit on validation.
- **The labeling schema records ambiguities without relabeling.** Changing labels after seeing model errors would bias every later comparison.

### Numbers measured
From `pytest tests -v`: 51 passed.

From `python -m src.evaluate model baseline | tee data/processed/eval_baseline.txt` (baseline version 9692b04f03fb; 2000 resamples; 95% percentile intervals):
- **Test, Rule A (26 labels):** macro-F1 0.6311 [0.6043, 0.6532], micro-F1 0.6659 [0.6434, 0.6907], macro-AP 0.6602 [0.6408, 0.6962], none FP rate 0.0255 [0.0218, 0.0296].
- **Test, all 33 labels:** macro-F1 0.5486 [0.5217, 0.5743], micro-F1 0.6543 [0.6303, 0.6792], macro-AP 0.5928 [0.5729, 0.6339].
- **Test, Rule C labels (17):** macro-F1 0.6619 [0.6257, 0.6929], micro-F1 0.6902 [0.6640, 0.7180], macro-AP 0.7019 [0.6714, 0.7464].
- **Shift, Rule C:**
  - Combined: macro-F1 0.4740 [0.4186, 0.5332], micro-F1 0.5027 [0.4472, 0.5631], macro-AP 0.5279 [0.4918, 0.6150], none FP rate 0.0340 [0.0256, 0.0415].
  - Franchise: macro-F1 0.4478 [0.3994, 0.5315]. Transportation: macro-F1 0.4291 [0.3502, 0.5618].
- **Test minus shift on the same 17 Rule C labels:**
  - Macro-F1 +0.1879 [+0.1200, +0.2524]; micro-F1 +0.1875 [+0.1210, +0.2511]; macro-AP +0.1740 [+0.0843, +0.2287].
  - None FP rate -0.0085 [-0.0171, +0.0008].
- **Calibration on test:**
  - Pooled ECE 0.0015 [0.0009, 0.0025] over 309,474 segment-label pairs, of which 306,899 have probability below 0.1.
  - Upper bins, mean predicted vs observed: [0.5, 0.6) 0.5539 vs 0.3577; [0.8, 0.9) 0.8533 vs 0.5512; [0.9, 1.0] 0.9753 vs 0.7439.
  - Highest per-label ECE: Minimum Commitment 0.0207, with mean predicted probability 0.0272 against an observed rate of 0.0092.
- **Error analysis, validation:**
  - Top confused pairs (true label, wrongly predicted label): License Grant / Exclusivity 24, License Grant / Affiliate License 13, Anti-Assignment / Change Of Control 10, Non-Transferable License / Exclusivity 10.
  - Failing labels: Competitive Restriction Exception, Most Favored Nation, No-Solicit Of Customers, Volume Restriction.

From `python -m src.evaluate compare baseline baseline | tee data/processed/eval_compare_self.txt`: all 36 differences and interval bounds exactly 0 ("Self-comparison check ... True").

### Problems hit and how we solved them
- **A documentation bug introduced in Step 2d, found and fixed here.**
  - When filling the appendix after the held-out run, the fill script located each label's row by its first occurrence in `docs/results.md`. For the 26 main-table labels, that was the row in the main test table, not the appendix. So the Precision column of the main test table was overwritten with text, and those labels' appendix rows were left empty.
  - No figure in BUILD_LOG was affected; they were written from the pasted output.
  - Fix: everything from "## Test results" onward in `docs/results.md` was regenerated from `data/eval/baseline.json`. The rebuilt values were spot-checked against the pasted output (for example, Governing Law precision 0.955, test Rule A macro-F1 0.6311 [0.6043, 0.6532]).
  - Lesson: generate result tables from the saved JSON, never by string-matching rows.

### Surprises in the data or results
- **The shift drop is real, and it is misses, not false alarms.** The test-minus-shift macro-F1 interval, +0.1200 to +0.2524, excludes zero, while the none FP rate interval (-0.0171 to +0.0008) includes zero. This confirms the Step 2d reading with intervals.
- **Franchise and Transportation cannot be told apart.** Their Rule C macro-F1 intervals overlap almost entirely (0.3994 to 0.5315 vs 0.3502 to 0.5618). Transportation's are the widest in the table (micro-F1 0.3320 to 0.6213) with 13 contracts.
- **Pooled ECE (0.0015) looks excellent but hides clear overconfidence.** Above 0.1, observed rates sit well below predicted in every bin, confirming the "balanced" weighting known item. Pooled ECE alone would have hidden it.
- **Several AP intervals are asymmetric,** with the point estimate near the lower bound (shift all labels macro-AP 0.4497 [0.4340, 0.5486]; Minimum Commitment test AP 0.288 [0.205, 0.541]). F1 intervals are more centered. Claims rely on F1 intervals and intervals excluding zero; AP intervals are reported as measured.
- **Most Favored Nation has a literal "Most Favored Nation" heading in one validation segment (169_105) scored p = 0.009.** With 20 training segments, bag-of-words did not learn the phrase. This is a direct test case for the LLMs.

### Resume-worthy
Built a model-agnostic evaluation harness with contract-level stratified bootstrap CIs and paired comparisons (verified exactly zero on self-comparison). It showed a significant shift drop (macro-F1 -0.19, CI excluding zero) driven by missed clauses, and overconfidence that pooled ECE hid.

---

## 2026-09-24: Step 3a, LLM classifier design, pre-registration, and split CSV (no API calls yet)

### What we built
- `src/llm/` (the four core modules are pending review):
  - `clients.py`: Anthropic and Gemini wrappers; usage-to-cost formulas; our own retry loop; latency timing.
  - `cache.py`: per-call response cache and spend ledger with a thread-safe budget reservation.
  - `run.py`: CLI with `sample`, `estimate`, `iterate`, `compare`, `freeze`, `val`, `thresholds`, `repeat`, `heldout`.
  - Pending review: `prompt.py`, `parse.py`, `windows.py`, `selection.py`.
- `src/config.py`: model ids and prices, window size, confidence floor, iteration sample size, repeat-check settings, the $100 cap, concurrency and rate limits, estimate assumptions, `SPLITS_CSV`.
- `src/predictions.py`: optional shared-format columns `parse_failure` and `call_latency_ms`, with defaults, so baseline files still load.
- `src/bootstrap.py` and `src/evaluate.py`:
  - Parse failures count as empty predictions for F1.
  - The none false-positive rate is computed on parsed segments only.
  - The parse-failure rate is a new scope metric with an interval.
  - Evaluation output flags sparse-score AP.
- `data/splits/contract_splits.csv`: 510 rows, `contract_id,contract_type,split`. It is written by `write_contract_splits_csv()`, now called from `python -m src.splits`, and was generated once from the existing `splits.parquet` (read, not recomputed).
- `tests/test_llm.py` (no network) and a CSV test in `tests/test_splits.py`.
- `docs/plan.md`: Rule D (LLM scores) and a Limitations section.

### Decisions made
- **Models:** `claude-sonnet-5` and `gemini-3.8-flash`.
  - Claude Opus 5 was the default recommendation; Sonnet 5 was chosen at about 40% of the cost.
  - Gemini 3.1 Pro exists only as a preview, which can change without a version bump, so it was rejected for a frozen, citable result. 3.5 Flash-Lite was rejected as a cost-tier rather than like-for-like comparison.
  - The exact served model ids are recorded from each response.
- **No temperature 0, contrary to the original instruction.**
  - Claude Sonnet 5 rejects sampling parameters (400). The installed `anthropic` 1.8.0 `messages.create` does not even take `temperature`.
  - Google's Gemini 3 guide strongly recommends the default 1.0 and warns lower values can cause looping or degraded output.
  - Neither model gets a temperature. Gemini gets `seed=42`, best effort only.
  - Reproducibility comes from caching every response, and variation is measured by a repeat check: 30 fixed validation windows (about 300 segments) re-run twice more with the cache bypassed, reporting pairwise and three-way label-set agreement.
- **Thinking:** Claude adaptive (the model default) with `effort="low"`; Gemini `thinking_level="low"`. Thinking tokens are billed as output on both.
- **Output: sparse with a 0.1 floor.** Every label with confidence of at least 0.1 is listed; unlisted labels score 0.
  - Rule D is pre-registered before any LLM output: F1 under Rule B is the primary cross-model metric, and LLM AP is a flagged lower bound.
  - Alternative considered: dense scores for all 33 labels.
  - Why rejected: roughly 8x the output tokens (estimated), and verbalized scores for 33 labels tend to cluster at a few values.
- **Prompt:**
  - Category definitions are loaded verbatim from `CUAD_v1.json`. A research check confirmed they are identical to the official `category_descriptions.csv` for all 41 categories.
  - Labels are listed in CUAD's order, so the Competitive Restriction Exception definition's "above" still points at Non-Compete, Exclusivity and No-Solicit Of Customers.
  - Only the three rules `docs/labeling_schema.md` documents: extraction-only text is none; Cap On Liability and Uncapped Liability can co-occur; Most Favored Nation is not limited to price.
  - No rule for Competitive Restriction Exception or Volume Restriction: the schema says "document only", and adding rules there would contradict gold labels.
  - No contract type is given: the baseline doesn't see it, and it would reveal the shift type.
- **Fixed context windows:**
  - Each contract is cut into consecutive 10-segment windows.
  - N=10 labels a whole window per call; N=1 labels one segment per call but shows the same whole window. Context is identical, and only the number of targets per call varies.
  - The N=1 latency is labeled "one target per call, full window context".
- **Selection rules, declared before any run:**
  - Prompt versions are selected by micro-F1@0.5 on the iteration sample, with a paired contract-bootstrap adoption rule: a new version replaces the incumbent only if its micro-F1 difference has a 95% interval excluding zero. At most 5 versions.
  - Batch size: N=10 unless N=1 is better by a paired interval excluding zero.
  - Macro-F1 is reported, not used.
- **Why prompt versions are selected differently from the baseline** (macro-AP for the baseline, micro-F1@0.5 with the paired adoption rule for the LLMs)
  - With sparse output, unlisted labels tie at 0, so LLM AP is a lower bound that penalizes labels the model left out. It cannot rank prompt versions fairly.
  - Micro rather than macro, because the iteration sample's thin labels (0 to 3 positives) would dominate macro-F1.
  - A fixed threshold of 0.5 is used during iteration because Rule B thresholds are tuned once, on full validation, after freezing.
- **Unstratified bootstrap on the iteration sample.**
  - Most of the 23 validation types will have a single contract in the sample, and a stratified bootstrap always redraws a single-contract stratum, which would make intervals too narrow.
  - Full validation, test and shift keep stratified resampling. Validation's one single-contract type, Non-Compete/No-Solicit/Non-Disparagement, is negligible across 97 contracts.
- **Parse failures:**
  - An invalid response is retried once; then the segment gets an empty prediction and `parse_failure=True`.
  - It counts as empty for F1, is excluded from the none false-positive rate, and the parse-failure rate is reported separately.
- **Latency:**
  - Measured around the SDK call for the successful attempt only.
  - Rate-limiter and pool waits, backoff sleeps and failed attempts are excluded; retries and backoff are recorded separately.
  - SDK auto-retries are disabled, so every attempt is timed here. The installed google-genai 2.25.0 does not retry by default anyway (checked in `_api_client.py`).
- **Refusal fallbacks off:** a server-side fallback would silently mix model versions in one prediction file. A refusal counts as an invalid response.
- **No test sampling:** estimated costs fit the $100 cap, so test and shift run in full, keeping Rule A and C lists and contract-bootstrap intervals identical to the baseline's. If measured costs project above the cap, the fallback is a stratified sample of whole contracts.
- **Held-out guard:** a completed run blocks reruns unless forced. A started but incomplete run (budget stop or transport failure) can resume from the cache, because no predictions or metrics were shown.
- **Split CSV:**
  - `splits.parquet` was already tracked in git (commit `b832404`), and the new CSV path is not gitignored, so no `.gitignore` change was needed.
  - The CSV makes the fixed split readable on GitHub and in diffs without Python.

### Numbers measured
- Segment volumes, read from `data/processed/segments.parquet` (excluded segments removed): validation 11,656 segments / 97 contracts / 5,013,154 characters; test 9,378 / 96 / 4,258,883; shift 4,584 / 28 / 2,250,421.
- `data/splits/contract_splits.csv`: 510 rows; train 289, val 97, test 96, shift 28. This matches `splits.parquet`.
- No API calls yet, and no spend.

### Problems hit and how we solved them
- None yet.

### Surprises in the data or results
- Several assumptions in the Step 3 prompt did not hold: temperature 0, Gemini caching at our prompt size, and a `data/splits` folder. Details are under Decisions.

### Resume-worthy
none

---

## 2026-09-24: Paused mid Step 3 (resume point)

### State
- All Step 3a code, tests and docs are written but **not committed** (see `git status`).
- Four core modules await review and placement. Drafts are in `drafts/step3_llm/` (`windows.py`, `prompt.py`, `parse.py`, `selection.py`); they go into `src/llm/`. Until they are placed, `src/llm/run.py` and `tests/test_llm.py` fail to import.
- No API calls have been made and nothing has been spent. The $100 ledger starts empty.

### To resume, in order
1. Done (2026-09-24): the four drafts were reviewed and moved unchanged (byte-identical to the reviewed versions) into `src/llm/`; `drafts/` deleted.
2. Commit the split file: `git add data/splits/contract_splits.csv src/splits.py tests/test_splits.py` then `git commit -m "Add human-readable contract split file"`.
3. Put `ANTHROPIC_API_KEY` and `GEMINI_API_KEY` in `.env`; confirm the gemini-3.8-flash prices in `src/config.py` against Google's pricing page.
4. Run, and paste the output: `pytest tests -v`, `python -m src.llm.run sample | tee data/processed/llm_sample.txt`, `python -m src.llm.run estimate | tee data/processed/llm_estimate.txt`. None of these call an API.
5. Then the smoke test (3 calls per model), v1 at N=10 and N=1, the adoption and batch-size rules, freeze, full validation, thresholds, the repeat check, and held-out, per the plan.

### Numbers measured
None.

### Resume-worthy
none

---

## 2026-09-24: Step 3b, account setup and offline checks (tests, iteration sample, cost estimate; no API calls)

### What we built
- Placed the four reviewed core modules (`windows.py`, `prompt.py`, `parse.py`, `selection.py`) into `src/llm/`, byte-identical to the reviewed versions; deleted `drafts/`.
- API accounts:
  - Anthropic: key `cuad-classifier`, 30-day expiry, default workspace, prepaid credits with auto-reload off.
  - Google: a dedicated Gemini project `cuad-classifier` so its bill shows only this work; linked billing account; the setup screen confirmed "Gemini API Paid Tier activated". Prepaid credits, auto-reload off, so running out of credit is a hard stop behind the $100 ledger cap.
  - Keys live in `.env` (gitignored, confirmed with `git check-ignore`).
- Gemini prices confirmed on ai.google.dev/gemini-api/docs/pricing (page "Last updated 2026-09-24 UTC"), `gemini-3.8-flash`, Standard, paid tier, per 1M tokens: input $0.75, output including thinking $3.75, context caching $0.075. They match `src/config.py`. The config comment now records the confirmation and the price change date.

### Decisions made
- Decision: Standard (synchronous) Gemini API, not Batch.
  - Alternatives considered: the Batch API at 50% off.
  - Why rejected: batch jobs return asynchronously, so per-call latency, one of the reported figures, would not be measurable; and it would differ from the Claude setup.
- Decision: keep auto-reload off on both providers.
  - Alternatives considered: auto-reload, which the Google screen marks "Recommended".
  - Why rejected: a finite prepaid balance is a second, provider-side hard stop if our ledger cap had a bug.
- Decision: finish all Gemini runs by 2026-12-31.
  - Alternatives considered: none needed yet.
  - Why: the pricing page lists gemini-3.8-flash at $1.50 / $7.50 / $0.15 from 2027-01-01, double the current prices. Any later run needs the config updated so the ledger stays correct.

### Numbers measured
- Tests: 83 passed.
  - Command: `pytest tests -v`
- Iteration sample: 9 validation contracts, 1,668 segments, one contract each from Co-Branding, Consulting, Distributor, Hosting, IP, License, Manufacturing, Outsourcing, Reseller. Total positive label instances 229; segments with any label 166. Labels with fewer than 5 positive segments ("too thin to judge"): 15 of 33, of which 4 have zero (Most Favored Nation, No-Solicit Of Customers, Third Party Beneficiary, Non-Disparagement). Largest: License Grant 25 segments in 6 contracts, Cap On Liability 20 in 8.
  - Command: `python -m src.llm.run sample | tee data/processed/llm_sample.txt`
  - Files: `data/processed/llm_sample.txt`, `data/processed/llm_iteration_contracts.csv`
- Casebook: 14 segments (4 Most Favored Nation, 5 License Grant misread as Exclusivity, 5 Anti-Assignment misread as Change Of Control); none falls inside the iteration sample, so they run as separate calls.
  - Same command and file.
- Offline cost estimate (assumptions: 4.0 characters per token; v1 prefix about 1,823 tokens; 25 output tokens per target; 300 thinking tokens per call):

  | phase | segments | calls | runs | Claude $ | Gemini $ |
  |---|---|---|---|---|---|
  | iteration, 5 versions, N=10 | 1,668 | 171 | 5 | 6.80 | 3.60 |
  | batch-size check, v1, N=1 | 1,668 | 1,668 | 1 | 9.65 | 5.67 |
  | full validation | 11,656 | 1,212 | 1 | 9.77 | 5.15 |
  | test | 9,378 | 985 | 1 | 8.01 | 4.21 |
  | shift | 4,584 | 470 | 1 | 3.96 | 2.06 |
  | repeat check, 2 extra runs | 300 | 30 | 2 | 0.48 | 0.25 |

  Totals: Claude $38.67, Gemini $20.94, combined $59.61 against the $100 cap. Full validation is an overestimate because it reuses cached iteration calls.
  - Command: `python -m src.llm.run estimate | tee data/processed/llm_estimate.txt`
  - File: `data/processed/llm_estimate.txt`

### Problems hit and how we solved them
- The estimate leaves out the casebook calls (up to 14 extra calls per iteration run, since no case is in the sample). Small next to the totals, but the table should include them. To fix together with the sample decision below.
- The totals line prints raw floats (38.669999999999995). Cosmetic; to fix with the above.

### Surprises in the data or results
- The 1,500-segment floor was reached after only 9 contracts (about 185 segments each), so the iteration sample has 9 contract clusters and covers 9 of the 23 validation types. The paired contract bootstrap that decides prompt adoption and batch size therefore resamples only 9 units. Decision pending before any API call (see the next entry).
- The v1 system prompt is about 1,823 tokens by the character estimate, about half the 3.5k assumed in the plan. Still above Claude Sonnet 5's 1,024-token caching minimum; still below Gemini's 4,096, as expected.

### Resume-worthy
none

---

## 2026-09-24: Step 3c, iteration sample widened and budget fallback pre-registered (before any API call)

### What we built
- Pre-registered Rule E in `docs/plan.md` (dated 2026-09-24, before any API call and before any LLM output existed).
- Also moved Steps 7 and 8 in `docs/plan.md` back under "Steps"; an earlier edit had left them after Rule D.

### Decisions made
- Decision: the iteration sample takes whole validation contracts in the same seeded round-robin order until it has at least 1,500 segments **and** at least one contract from every validation type (23 types).
  - Alternatives considered: keep the 9-contract sample (the segment floor alone); a 15-contract middle ground.
  - Why rejected: with 9 contracts, the paired contract bootstrap that decides prompt adoption and batch size resamples only 9 units, so the rule would rarely fire and the intervals rest on very few clusters; 15 of 33 labels were too thin to judge; 14 of 23 types were absent. The middle ground still leaves 8 types out. The decision is outcome-blind: no model output exists.
  - Consequence: the seeded order is unchanged, so the 9 contracts already drawn (300, 285, 431, 214, 34, 91, 291, 46, 307) remain the first 9, and the new sample adds to them. The old `data/processed/llm_iteration_contracts.csv` must be deleted once so `sample` can write the new one (its guard refuses to overwrite a differing file).
- Decision: budget fallback order, applied only if the smoke test re-projects the total above the $100 cap, one at a time with a re-projection after each, until it fits:
  1. Maximum prompt versions per model from 5 to 3.
  2. The N=1 batch-size check on a seeded half of the iteration contracts (whole contracts, unstratified), logged as reduced power.
  3. Only then, the contract sample of test from the plan.
  - Alternatives considered: the plan's earlier fallback, which went straight to sampling test.
  - Why rejected: sampling test weakens every model's final numbers and the cross-model comparison; cutting iteration spend first costs only tuning power on validation.
  - Details, confirmed on 2026-09-24: "half" is rounded up (12 of 23 contracts); the N=10 side of that paired comparison is restricted to the same contracts, since `paired_micro_f1` requires identical segments. The fallback code is written only if the fallback triggers.

### Numbers measured
None yet. `sample` and `estimate` are re-run after the sampling change is placed.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None.

### Resume-worthy
Pre-registered the iteration-sample rule and an ordered budget fallback before any API spend, so cost pressure could not bend evaluation choices after results were seen.

---

## 2026-09-24: Step 3d, widened iteration sample measured and re-estimated (no API calls)

### What we built
- Placed the Rule E stopping rule in `src/llm/windows.py` (`iteration_contracts`) and two test additions in `tests/test_llm.py` (every validation type covered; first 9 contracts unchanged).
- `estimate` now includes the casebook calls and prints rounded totals.
- Deleted the old 9-contract `data/processed/llm_iteration_contracts.csv` once so `sample` could write the new one.

### Decisions made
- Decision: proceed to the smoke test with the full plan (5 versions, N=1 check on all 23 contracts), no fallback step applied.
  - Alternatives considered: applying fallback step 1 now.
  - Why rejected: Rule E triggers the fallback on the smoke test's measured re-projection, not on the offline estimate; the estimate is under the cap.

### Numbers measured
- Tests: 84 passed (83 before plus `test_widened_sample_keeps_the_first_nine_contracts`).
  - Command: `pytest tests -v`
- Iteration sample: 23 validation contracts, 3,354 segments, one contract from each of the 23 validation types. Total positive label instances 474; segments with any label 358. Labels too thin to judge (< 5 segments): 7 of 33 (was 15 of 33 with 9 contracts): Third Party Beneficiary 1, Most Favored Nation 1, Non-Disparagement 2, No-Solicit Of Customers 2, Volume Restriction 3, Joint Ip Ownership 3, Notice Period To Terminate Renewal 4. Largest: License Grant 55 segments in 12 contracts.
  - Command: `python -m src.llm.run sample | tee data/processed/llm_sample.txt`
  - Files: `data/processed/llm_sample.txt`, `data/processed/llm_iteration_contracts.csv`
- Casebook: 2 of the 14 cases now fall inside the iteration sample (56_97, License Grant misread as Exclusivity; 56_143, Anti-Assignment misread as Change Of Control), because contract 56 was drawn. The other 12 run as separate calls.
  - Same command and file.
- Offline cost estimate (same assumptions as Step 3b: 4.0 characters per token; prefix about 1,823 tokens; 25 output tokens per target; 300 thinking tokens per call):

  | phase | segments | calls | runs | Claude $ | Gemini $ |
  |---|---|---|---|---|---|
  | iteration, 5 versions, N=10 | 3,354 | 345 | 5 | 14.35 | 7.50 |
  | casebook, 5 versions, N=10 | 120 | 12 | 5 | 0.55 | 0.27 |
  | batch-size check, v1, N=1 | 3,354 | 3,354 | 1 | 20.75 | 11.91 |
  | casebook, v1, N=1 | 12 | 12 | 1 | 0.08 | 0.04 |
  | full validation | 11,656 | 1,212 | 1 | 9.77 | 5.15 |
  | test | 9,378 | 985 | 1 | 8.01 | 4.21 |
  | shift | 4,584 | 470 | 1 | 3.96 | 2.06 |
  | repeat check, 2 extra runs | 295 | 30 | 2 | 0.53 | 0.27 |

  Totals: Claude $58.00, Gemini $31.41, combined $89.41 against the $100 cap. Full validation is still an overestimate because the frozen version's iteration calls are cached.
  - Command: `python -m src.llm.run estimate | tee data/processed/llm_estimate.txt`
  - File: `data/processed/llm_estimate.txt`

### Problems hit and how we solved them
- The rough projection before the change ($70 to $75 combined) was too low: the sample came out at 3,354 segments, not the roughly 2,800 assumed, and the N=1 check scales with it. The measured estimate ($89.41) is what counts.

### Surprises in the data or results
- Headroom under the cap is $10.59 on assumed token counts, and thinking tokens per call are the main unknown. The smoke test's measured tokens decide whether Rule E's fallback applies.
- The repeat check covers 295 segments, not 300: some of the first 30 windows are a contract's shorter last window.
- Prepaid balances ($50 Anthropic, $20 Gemini) are below the per-provider estimates ($58.00, $31.41); top-ups are sized after the smoke test re-projection.

### Resume-worthy
none

---

## 2026-09-24: Step 3e, smoke test (first API calls)

### What we built
- Nothing new; this step exercised the API path, cache, ledger, and retries on the first 3 to 6 iteration calls.
- Mechanical fix afterwards: Gemini's automatic function calling is disabled client-side (we send no tools) to silence the SDK warning. It is not part of the payload, so request hashes and cached calls are unchanged.

### Decisions made
- Decision: do not re-project the full budget from the smoke test alone.
  - Alternatives considered: re-project now, as Rule E's wording says.
  - Why rejected: all smoke calls came from the first windows of one contract (contract 15), which carry no gold labels (macro-F1 NaN: no label had support; no predictions made). Output tokens there are a floor, not a typical value. The next planned run (v1, N=10, full iteration sample) is representative and is used for the re-projection before the N=1 check, which is the largest single phase. Pending user confirmation (next entry).

### Numbers measured
Commands: `python -m src.llm.run iterate --model {claude,gemini} --prompt v1 --batch-size 10 --limit {3,6} --max-cost 1`, then `wc -l data/llm_cache/ledger.jsonl`. Output pasted in the session; smoke runs write no prediction file.
- Claude (served `claude-sonnet-5`):
  - Run 1, 3 new calls: cache_creation_input_tokens 9,339 (all 3 wrote the prefix, as expected with parallel calls), cache_read 0, input_tokens 6,232, output_tokens 450, cost $0.0403; latency per call median 3,352 ms, p95 4,455 ms.
  - Run 2, `--limit 6`, 3 new calls: cache_read_input_tokens 9,339, so each new call read the cached prefix. Prompt caching works. Cumulative cost over 6 calls $0.0618.
  - Run 3: new_calls_this_run 0. Reruns are free.
  - Derived from the above: the cached prefix is 3,113 tokens per call (9,339 / 3), against 1,823 in the character-based estimate; output was 150 tokens per 10-target call on these label-free windows; parse failures 0.
- Gemini (served `gemini-3.8-flash`):
  - Run 1: 1 of 3 calls failed after 5 attempts, each `503: This model is currently experiencing high demand`. The 2 completed calls were cached.
  - Run 2: resumed with 1 new call, which succeeded after 4 transport retries. Totals over the 3 calls: prompt_token_count 8,672, candidates_token_count 669, thoughts_token_count 0, cached_content_token_count 0, cost $0.009; latency per call median 2,470 ms, p95 19,655 ms (3 calls only).
  - Derived: 2,891 prompt tokens and 223 output tokens per call; no thinking tokens at thinking_level "low"; no implicit caching, as expected below 4,096 tokens.
- Ledger: 9 lines (6 Claude + 3 Gemini completed calls; failed 503 attempts are not billed or logged as spend).
- Parse-failure rate 0.0 for both models.

### Problems hit and how we solved them
- Gemini 503 "high demand": the backoff (1, 2, 4, 8 seconds plus jitter, about 15 s in total over 5 attempts) was too short for this capacity spike. The resume-from-cache design worked as intended: the rerun paid only for the missing call. A longer retry budget is proposed in the next entry.
- `micro_f1` printed 0.0 where it is undefined (no positives and no predictions in the smoke sample), and numpy warned "Mean of empty slice" for AP. Both come from the smoke sample having no labeled segments; neither can occur on the full iteration sample. Noted, not changed.

### Surprises in the data or results
- Claude counts about 1.7 times as many tokens as the 4-characters-per-token estimate for the prefix (3,113 against 1,823). The same 3 windows cost Gemini 2,891 prompt tokens per call including its prefix, so the gap is Claude's tokenizer and the structured-output schema, not our text.
- Neither model spent visible thinking tokens on these windows (Claude's 150 output tokens per call is about the size of the empty JSON answer; Gemini reported 0 thoughts). The estimate assumed 300 per call.

### Resume-worthy
none

---

## 2026-09-24: Step 3f, budget checkpoint, batch-size outcome rule, longer retries (before any labeled output)

### What we built
- `src/config.py`: `LLM_BUDGET_USD` 100 to 150 (hard cap); new `LLM_SOFT_CHECKPOINT_USD = 100.0`; `LLM_MAX_ATTEMPTS` 5 to 8.
- `src/llm/run.py`: `soft_checkpoint()`, run by `iterate`, `val`, `repeat` and `heldout` before any call. It counts the command's uncached calls, projects their cost, prints spend so far, the projection and its basis, and stops if the total would pass $100 unless the command carries `--past-checkpoint`. `heldout` runs it before its one-time guard is marked as started, so a stop does not use up the held-out run.
  - Projection basis: the ledger's mean cost per completed call for the same model and batch size (all attempts; errs high for Claude because early calls include cache writes); the offline estimate formula when there is no ledger history at that batch size (the first N=1 run).
  - Calls already cached project $0 and never trip the checkpoint.
- Tests: `test_soft_checkpoint_stops_before_any_call_unless_approved`, `test_soft_checkpoint_falls_back_to_the_offline_estimate`.
- `docs/plan.md` Rule E amended with the cap, the checkpoint, the fallback trigger, and the batch-size outcome rule, dated 2026-09-24.

### Decisions made
- Decision: if N=1 beats N=10 on the iteration sample, validation, test and shift still run at N=10; the N=1 gain is reported as a measured accuracy/cost trade-off.
  - Alternatives considered: drop the N=1 check (saves about $33 by the estimate, but leaves no evidence on label bleed from batching); act on a win (about $250 more at the estimate's per-segment rates: 25,618 val+test+shift segments at $20.75/3,354 per segment for Claude and $11.91/3,354 for Gemini).
  - Why rejected: acting on it is beyond any budget considered; dropping it loses a result a law firm would care about (what batching costs in accuracy).
  - Gap this closes: the original rule said "use N=10 unless N=1 wins" without saying what happens when N=1 wins but cannot be afforded. Fixed before any N=1 output exists.
- Decision: hard cap $150 with a soft checkpoint at $100 that needs explicit approval (`--past-checkpoint`) to pass; Rule E's fallback order applies only if continuing is declined.
  - Alternatives considered: keep a $100 hard cap (fallback triggers automatically); a $150 cap with no checkpoint.
  - Why rejected: the first forces cuts to iteration power even when a larger spend would be accepted to avoid them; the second removes the human decision at the point where spending passes the original plan.
  - Timing: set after the smoke test, whose only outputs were label-free windows (no metric carries information), so the change is outcome-blind.
- Decision: `LLM_MAX_ATTEMPTS` 5 to 8, so backoff runs 1, 2, 4, 8, 16, 32, 60 seconds plus jitter (about 2 minutes) before a call is left for a rerun.
  - Alternatives considered: keep 5 and rerun by hand.
  - Why rejected: the smoke test hit 9 consecutive 503s on Gemini; at full-run scale, 5 attempts would leave many calls for manual reruns. Latency is unaffected (only the successful attempt is timed).
- Note: the retry jitter uses Python's unseeded `random`. It affects only sleep timing, never a request, a prediction or a metric, so it is outside the fixed-seed rule by design.

### Numbers measured
None new. The $250 figure above is arithmetic on the Step 3d estimate, not a measurement.

### Problems hit and how we solved them
- `worst_case_cost` (the per-call reservation for the hard cap) assumes 3 characters per token, while Claude measured about 1.7 times the 4-characters-per-token count. The reservation still holds as an upper bound because its output term (8,000 max tokens, about $0.08 per Claude call) dwarfs input; measured calls cost about $0.007. Noted, not changed.

### Surprises in the data or results
None.

### Resume-worthy
Built a spend checkpoint that pauses a paid LLM run for human approval before it passes the planned budget, with projections from measured per-call costs.

---

## 2026-09-24: Step 3g, Claude v1 at N=10; parser floor; yardstick; prompt-version plan and v4 cost gate

### What we built
- `src/llm/parse.py`: labels listed below the 0.1 floor are dropped after a repeated label keeps its max, so they score as unlisted (Rule D). `build_frame` applies the same floor to records cached before this change. Test: `test_label_below_the_floor_scores_as_unlisted`.
- `python -m src.llm.run yardstick` (no API calls): the frozen baseline's saved validation predictions restricted to the 23 iteration contracts, scored with the same `score()` at its tuned Rule B thresholds and at 0.5, plus a paired unstratified bootstrap of each model's v1 N=10 against it (context only, not a selection criterion).
- `docs/plan.md` Rule E: the v2, v3, v4 plan and the v4 cost gate, dated 2026-09-24.

### Decisions made
- Decision: drop below-floor entries at parse time and in `build_frame`, applied before v1 is compared with anything.
  - Alternatives considered: keep them as small scores.
  - Why rejected: Rule D defines unlisted labels as score 0; a 0.05 kept as 0.05 would rank above unlisted positives in AP and could shift a tuned threshold. Effect on v1: none numerically, because all 338 stored below-floor scores in Claude's v1 cache are exactly 0.
- Decision: score the baseline on the iteration contracts as a yardstick before drafting v2.
  - Caveat recorded: the baseline's thresholds were tuned on full validation, which includes these 23 contracts, so its tuned-threshold figure is optimistic; the 0.5 figure has no such tuning.
- Decision: versions v2 (per-call object schema, floor instruction, Change Of Control note), v3 (v2 plus TF-IDF-retrieved train examples), v4 (v3 with dense output), each through the adoption rule.
  - Recorded limits: v2 bundles three changes, so an adoption cannot be attributed to one of them; v3's retrieved examples differ per window and therefore go in the user message, not the cached prefix, raising input cost; about 89% of segments carry no label, so nearest neighbours will mostly be none examples.
  - v4 motivation, as it can be stated truthfully: v1 spontaneously listed rejected labels at confidence 0 in 513 of 1,248 label entries (41%), a format behaviour, and Rule D's sparse-AP caveat. Not motivated by scores. v1's missing and duplicate ids are addressed by v2's schema, not by dense output. Dense verbalized confidences are coarse with many ties, so v4 would change the AP caveat rather than remove it.
- Decision: the v4 cost gate (Rule E). Why: by a rough count, dense output is about 2,300 to 2,600 output tokens per 10-segment call against about 210 in v1, so running validation, test and shift in v4 format could exceed the $150 cap. Measured by a smoke test before v4 runs.

### Numbers measured
- Claude v1, N=10, iteration sample (23 contracts, 3,354 segments), threshold 0.5: micro-F1 0.4062, macro-F1 0.3398, macro-AP (sparse, lower bound) 0.3193, none false-positive rate on parsed segments 0.0419, parse-failure rate 0.0057.
  - Usage: 345 calls, 366 attempts, 21 parse retries, 0 transport retries; tokens cache_creation 15,565, cache_read 1,123,793, input 636,636, output 80,852; cost $2.3455 for the iteration calls, $0.6993 per 1,000 segments; latency per call median 3,125 ms, p95 6,433 ms; per segment (call-amortized) median 321 ms; served `claude-sonnet-5`.
  - Checkpoint line before the run: spent $0.07, projected $3.62 (ledger mean $0.0103 per call at N=10).
  - Casebook (threshold 0.5, not a selection criterion): Most Favored Nation 0 of 4 (no labels predicted); License Grant misread as Exclusivity 3 of 5 pass (the 2 misses predicted nothing); Anti-Assignment misread as Change Of Control 2 of 5 pass (Anti-Assignment was predicted in all 5, but 3 also got Change Of Control at 0.5 to 0.7).
  - Command: `python -m src.llm.run iterate --model claude --prompt v1 --batch-size 10 --max-cost 6 | tee data/processed/llm_iter_claude_v1_n10.txt`
  - Files: `data/processed/llm_iter_claude_v1_n10.txt`, `data/predictions/iteration/claude_v1_n10.parquet`
- From the cached Claude v1 responses (read-only inspection, `data/llm_cache/claude/v1/`): all 379 attempts finished normally; 513 of 1,248 label entries had confidence below 0.1 in 152 of 357 calls; all 21 parse retries were truncated answers covering 1 or 2 ids instead of 10, often repeating S1; 3 calls failed twice (19 segments: 17_50, 300_120 to 300_129, 460_32 to 460_39); output tokens per call median 210, max 699.
- Gemini v1 N=10: still running at the time of writing; about 3 calls per minute under repeated 503s (175 of about 357 calls after 56 minutes, $0.53 spent). Logged when it finishes.

### Problems hit and how we solved them
- Gemini capacity: see above. The run continues; resumable from cache if stopped.

### Surprises in the data or results
- Claude's truncated answers (1 or 2 ids of 10) happened under a schema that allowed any array length; this is what v2's fixed-key schema targets.

### Resume-worthy
none

---

## 2026-09-24: Step 3h, baseline yardstick on the iteration sample; Gemini v1 resumes

### What we built
Nothing new; ran the parser-floor tests, rewrote Claude's v1 file from cache, ran `yardstick`, resumed Gemini v1.

### Decisions made
None.

### Numbers measured
- Tests: 87 passed. Command: `pytest tests -v`
- Claude v1 N=10 rewritten from cache with the floor applied: identical figures (micro-F1 0.4062, macro-F1 0.3398, macro-AP sparse 0.3193, none FP 0.0419, parse failures 0.0057), `new_calls_this_run: 0`, checkpoint "all calls cached".
  - Command: `python -m src.llm.run iterate --model claude --prompt v1 --batch-size 10 | tee data/processed/llm_iter_claude_v1_n10.txt`
- Baseline on the same 23 iteration contracts (3,354 segments), from its saved validation predictions:
  - At its tuned Rule B thresholds (optimistic, tuned on full validation including these contracts): micro-F1 0.6182, macro-F1 0.5512, macro-AP 0.5815, none FP 0.0317.
  - At 0.5: micro-F1 0.5831, macro-F1 0.4941, none FP 0.0280.
  - The output labels the baseline's AP "sparse_lower_bound" because `score()` names the field that way; the baseline's scores are dense, so for it this is ordinary macro-AP.
  - Claude v1 N=10 minus baseline (tuned), micro-F1, paired unstratified contract bootstrap (2,000 resamples): -0.2121 [-0.2634, -0.1616].
  - Command: `python -m src.llm.run yardstick | tee data/processed/llm_yardstick.txt`
- Gemini v1 resume: 6 of 345 calls still incomplete (8 attempts each, all 503); checkpoint projected $0.22 before the run; spend before it $3.31.
  - Command: `python -m src.llm.run iterate --model gemini --prompt v1 --batch-size 10 --max-cost 3 | tee data/processed/llm_iter_gemini_v1_n10.txt`

### Problems hit and how we solved them
- Gemini 503s continue; each rerun sends only the missing calls.

### Surprises in the data or results
- Zero-shot Claude v1 is well below the TF-IDF baseline on the same segments: 0.21 micro-F1 lower than the baseline at tuned thresholds, with an interval that excludes zero, and still 0.18 below the baseline at a plain 0.5 threshold (0.4062 against 0.5831). It also flags more true-none segments (0.0419 against 0.0317). The baseline learned CUAD's labeling conventions from 289 train contracts; v1 sees only the category definitions. This is a v1 validation result on the iteration sample, not a test result.

### Resume-worthy
Measured a zero-shot frontier LLM against a TF-IDF baseline on identical contracts with paired contract-bootstrap intervals, and found the LLM behind by 0.21 micro-F1.

---

## 2026-09-25: Step 3i, why Claude v1 under-labels: breakdown, zero-confidence finding, CoC train check, probe plan

### What we built
- `python -m src.llm.run breakdown` (per-label support, predictions, precision, recall, F1 for an iteration run next to the baseline at its tuned thresholds on the same segments; validation only).
- Read-only inspections of the Claude v1 cache and of train gold (no API calls, no model runs).

### Decisions made
- Decision: run a diagnostic probe before writing v2, with four variants: A v1 text at effort "medium"; B v1 plus a paragraph reframing the question-style definitions as clause types, effort "low"; C B plus a short `evidence` quote before each confidence; D B at effort "medium". All four reported side by side, with thinking tokens for A and D.
  - Alternatives considered: fold the likely fix straight into v2.
  - Why rejected: an adopted v2 could not say which change fixed the zero-confidence failure.
  - Discipline: the probe runs on iteration windows selected for failures and is used only to choose v2's contents. The adoption decision comes only from `compare` on the full iteration sample. Probe variants live outside `PROMPT_VERSIONS`, so they cannot be adopted or count toward the 5-version limit.
- Decision: roadmap after v2 unchanged: v3 adds retrieved train examples (nearest neighbours by the frozen baseline TF-IDF vectorizer, with gold labels); v4 tries dense output under the cost gate. If v2 only partly fixes the zero-confidence failure, retrieved examples target it directly: they show the model what CUAD's annotators labeled, which is the convention the question-style definitions leave unclear.
- Decision: keep the Change Of Control note in v2, narrowed to what train gold supports (see numbers). Draft: an assignment clause is also Change Of Control only when a party's change of control itself triggers consent, notice or a termination right (for example by being deemed an assignment); a clause that only permits or restricts assignment, including to a successor in a merger or "by operation of law", is Anti-Assignment only.

### Numbers measured
- Claude v1 N=10 against the baseline (tuned) on the 23 iteration contracts: micro precision 0.5197 vs 0.6362; micro recall 0.3333 vs 0.6013. Largest recall gaps: Governing Law 0.136 vs 0.955 (22 gold segments; Claude predicted 4), Expiration Date 0.182 vs 0.727, Revenue/Profit Sharing 0.043 vs 0.391, Irrevocable Or Perpetual License 0.143 vs 0.857, Affiliate License 0.167 vs 0.750, Competitive Restriction Exception 0.062 vs 0.250, Liquidated Damages 0 predicted (13 gold). Claude is ahead on Exclusivity (F1 0.478 vs 0.304), Rofr/Rofo/Rofn (0.643 vs 0.571), Covenant Not To Sue (0.533 vs 0.500), Joint Ip Ownership (0.400 vs 0.333).
  - Command: `python -m src.llm.run breakdown --model claude --prompt v1 | tee data/processed/llm_breakdown_claude_v1.txt`
- Zero-confidence finding (read-only, `data/llm_cache/claude/v1/`, with gold from `data/predictions/iteration/claude_v1_n10.parquet`): Claude names the correct category and gives it confidence 0.0. Example 15_213, "SECTION 13. GOVERNING LAW AND TIME. This Agreement shall be governed by and construed in accordance with the laws of the State of New York...", returned `{"label":"Governing Law","confidence":0}`; the same held for 34_268, 56_138, 91_53 and 93_38. The zero sits on the correct local id, so it is not an alignment bug, and these segments parsed normally. Labels listed below 0.1 versus at or above 0.1 in v1's final answers: License Grant 49 vs 60, Termination For Convenience 41 vs 28, Governing Law 40 vs 7, Post-Termination Services 31 vs 73, Ip Ownership Assignment 30 vs 54, Cap On Liability 26 vs 27, Competitive Restriction Exception 23 vs 5, Minimum Commitment 22 vs 19, Most Favored Nation 21 vs 7.
- Hypotheses to test: (1) CUAD's definitions are questions about the whole contract ("Which state/country's law governs the interpretation of the contract?", "On what date will the contract's initial term expire?"), while v1 asks for confidence that a category applies to a segment; (2) effort "low" produced no thinking, so the label is committed before it is weighed.
- CoC train check (train split only, read-only): 312 train Anti-Assignment segments in 209 contracts. Of the 123 that mention merger, change of/in control, operation of law or "substantially all", 28 also carry Change Of Control and 95 (77%) do not; of the 189 that mention none of these, 6 do. Among the 28 with CoC, 9 say the change is deemed or constitutes an assignment or mention termination, against 4 of the 95 without; 13 of 28 name "change of/in control" explicitly, against 17 of 95. Keyword proxies, not a reading of each clause.
- Gemini v1: 4 of 345 calls still incomplete after the latest resume (503s); spend before that run $3.51, projection $0.02.
  - Command: `python -m src.llm.run iterate --model gemini --prompt v1 --batch-size 10 --max-cost 3 | tee data/processed/llm_iter_gemini_v1_n10.txt`

### Problems hit and how we solved them
- `breakdown --model gemini` failed with FileNotFoundError because Gemini's v1 file is written only when every call has completed. Expected; rerun after the resume completes.

### Surprises in the data or results
- The low recall is not missed reading but miscalibrated reporting: the model identifies the clause type and scores it 0.

### Resume-worthy
Traced a frontier LLM's recall gap on contract clauses to a specific failure (correct category, zero confidence) by reading raw structured outputs, and set up a controlled four-variant probe to find the cause before changing the prompt.

---

## 2026-09-25: Step 3j, probe placed; Change Of Control note checked against train gold

### What we built
- Probe code placed per the Step 3i plan: `PROBE_VARIANTS` A to D, `REFRAME` and `EVIDENCE` texts, `version_spec`, `schema_for` and the optional `evidence` field in `src/llm/prompt.py`; `make_classifier(**overrides)` and a `thinking_blocks` count in Claude usage in `src/llm/clients.py`; `probe`, `probe_windows`, `probe_stats`, `_cached_records`, `_raw_entries` in `src/llm/run.py`; `LLM_PROBE_WINDOWS = 24` in `src/config.py`. v1 requests are byte-identical to before (tested: `schema_for("v1")` equals the old schema; probe_A's system prompt equals v1's), so v1's cache stays valid.
- Tests: `test_probe_variants_stay_outside_the_versions_and_leave_v1_unchanged`, `test_probe_windows_pick_only_failures_and_are_seeded`.

### Decisions made
- Decision: word the Change Of Control note as guidance, not a strict "only when" rule, after checking the 19 train CoC segments the trigger pattern missed and counting consent triggered by a change of control.
  - Proposed wording (finalized in Step 3m): "An assignment clause that mentions mergers, sales of all or substantially all assets, or assignment by operation of law only as ways an assignment can happen is usually "Anti-Assignment" only. Also label it "Change Of Control" when the clause addresses a change in a party's ownership or control as an event in its own right: for example, it names a change of control, deems one to be an assignment, or gives a right to terminate because of one."
  - Why this wording: the features that separate the 28 from the 95 are explicit naming of a change of control and treating it as an event with its own consequence; a consent requirement over an assignment "by merger, operation of law or otherwise" does not separate them (counts below).
  - Expected trade-off: some Change Of Control misses among clauses like the 19 below, in exchange for fewer false positives on the far more common clauses without the label. Judged only by the adoption rule.

### Numbers measured
All from train gold, read-only (`data/processed/segments.parquet`, split == "train"); keyword proxies, not a legal reading of each clause.
- Base: 312 train Anti-Assignment segments; 123 mention merger, change of/in control, operation of law or "substantially all"; 28 of those also carry Change Of Control (23%), 95 do not.
- The 19 of 28 without "deemed / constitutes an assignment / terminate" (read in full): mostly assignment bans that list a merger, change of control or operation of law among the prohibited forms and require consent (for example 44_249 "including by way of change of Control ... subject to the prior written consent", 103_106 and 258_47 "by operation of law, merger or otherwise, without the express written consent", 221_247 and 293_62 "by operation of law"), plus carve-outs that let a party assign on a merger or sale of assets, sometimes with notice (123_393, 173_30, 451_189, 469_126 "No transfer ... by operation of law or change in Control ... shall be considered an assignment"), and two with a dedicated change-of-control provision (330_235 "20.4 Change of Control", 334_235 "Assignment or Change of Control").
- Consent counts, per segment, 28 with CoC vs 95 without:
  - A, a sentence with a change-of-control event term and "consent" or "approval": 17 of 28 (61%) vs 66 of 95 (69%).
  - B, A excluding sentences with exception wording ("without ... consent", "need not", "shall not constitute", "may assign"): 8 of 28 (29%) vs 16 of 95 (17%).
  - X, a sentence with an event term and exception wording: 14 of 28 (50%) vs 61 of 95 (64%).
  - From Step 3i: explicit "change of/in control" 13 of 28 (46%) vs 17 of 95 (18%); "deemed / constitutes an assignment" or "terminate" 9 of 28 (32%) vs 4 of 95 (4%).
- Reading of the counts: a consent requirement tied to mergers or operation of law appears at similar rates with and without the label, so it cannot be the rule. Near-identical clauses go both ways (221_247 in train is labeled Change Of Control; the validation casebook segment 318_156, "by operation of law or otherwise, without the prior written consent", is not). CUAD's Change Of Control labeling on assignment clauses is not fully consistent, which caps what any wording can achieve.

### Problems hit and how we solved them
None.

### Surprises in the data or results
- Consent-over-merger language, the most natural rule, does not separate the labeled from the unlabeled train clauses (61% vs 69%).

### Resume-worthy
Checked a proposed prompt rule against the training annotations before using it, and found the gold labels inconsistent on near-identical clauses; worded the rule to follow the features that do separate them.

---

## 2026-09-25: Step 3k, diagnostic probe results (Claude, 24 failure-selected windows)

### What we built
Nothing new; ran the probe.

### Decisions made
- Decision (proposed): add a control variant E, v1 text at effort "low" in a fresh cache namespace, before choosing v2's contents.
  - Why: the 24 windows were selected because v1 failed on them. A plain rerun of v1 could also improve there (regression to the mean on a nondeterministic model), so A to D cannot be credited with their gains until a same-settings rerun is measured. About $0.17.
  - Alternatives considered: choose v2 contents from A to D as they stand.
  - Why rejected: the effect sizes could be partly or wholly selection plus run-to-run noise.

### Numbers measured
- Probe windows: 24 of 62 iteration windows in which v1 listed a gold label below 0.1 (seeded, stream "probe"). Diagnostic only; used to choose v2's contents; adoption comes only from `compare` on the full iteration sample.
- Results on those 24 windows (threshold 0.5):

  | variant | recall | precision | gold listed < 0.1 | any listed < 0.1 | parse-failed segments | input tokens | output tokens | thinking blocks | cost $ |
  |---|---|---|---|---|---|---|---|---|---|
  | v1 (cache), effort low | 0.1461 | 0.6500 | 33 | 63 | 0 | 146,056 | 7,024 | 0 | 0.2055 |
  | A: v1 text, effort medium | 0.7528 | 0.6442 | 0 | 0 | 0 | 124,203 | 8,090 | 3 | 0.2091 |
  | B: v1 + reframing, effort low | 0.7303 | 0.7065 | 0 | 0 | 0 | 128,019 | 6,754 | 0 | 0.1898 |
  | C: B + evidence quote, effort low | 0.7640 | 0.5913 | 0 | 0 | 0 | 129,723 | 11,641 | 0 | 0.2468 |
  | D: B at effort medium | 0.7640 | 0.7312 | 0 | 0 | 0 | 128,019 | 8,022 | 3 | 0.2024 |

- Estimated thinking tokens (output minus the same windows at effort low; also absorbs any change in answer length): A minus v1 1,066; D minus B 1,268. Only 3 of 24 calls returned a thinking block under effort "medium" in A and in D.
- Checkpoint lines: spent $3.53 before the probe; projections $0.16, $0.17, $0.17, $0.17; spent $4.17 before D. Probe cost from the table: $0.848 for A to D.
  - Command: `python -m src.llm.run probe --max-cost 2 | tee data/processed/llm_probe.txt`
- Gemini v1: 2 of 345 calls still incomplete (c300_w12, c93_w2; 503s); spent $3.52 before that run. `breakdown --model gemini` failed again for lack of the file.
- Tests: 89 passed.

### Problems hit and how we solved them
- Gemini 503s persist on two calls; rerun later.

### Surprises in the data or results
- Every variant removed below-floor listings entirely (63 to 0), including A, which changes only effort and thinks on just 3 of 24 calls. That effort changes behaviour without thinking is plausible, but so is regression to the mean; control E separates them.
- The evidence field (C) raised output tokens by about 70% over B and lowered precision (0.5913 against 0.7065).

### Resume-worthy
none

---

## 2026-09-25: Step 3l, control E added; reading rule pre-registered before running it

### What we built
- `PROBE_VARIANTS["probe_E"]`: v1 text at effort "low" in a fresh namespace (same request as v1, so the same request hash, but a new cache path and therefore a real new call). Rerunning `probe` serves A to D from cache and sends only E's 24 calls (about $0.17).

### Decisions made
- Decision, reading rule for E, fixed before E runs, on E's recall over the same 24 windows:
  - E recall <= 0.30: the gains in A to D are real; v2 = reframing + effort "medium" (D's recipe).
  - E recall >= 0.60: the probe mostly measured noise; v2 = reframing at effort "low", and effort "medium" is not adopted without evidence from the full sample.
  - Between 0.30 and 0.60: the gains are treated as partly real; v2 = D's recipe, and the log notes that the probe likely overstates the effect.
  - In all cases the evidence quote (C) is dropped, and v2 replaces v1 only under the adoption rule on the full iteration sample.
  - Why: the windows were selected for v1's failures on a nondeterministic model, so a same-settings rerun is the only way to separate the variants' effect from regression to the mean.

### Numbers measured
None yet.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None.

### Resume-worthy
Added a same-settings rerun control to a failure-selected prompt probe and pre-registered how its result would decide the next prompt version.

---

## 2026-09-25: Step 3m, Change Of Control note for v2 finalized

### What we built
Nothing new; the wording below goes into v2's rules.

### Decisions made
- Decision: final Change Of Control note for v2:
  > An assignment clause that mentions mergers, sales of all or substantially all assets, or assignment by operation of law only as ways an assignment can happen is usually "Anti-Assignment" only. Also label it "Change Of Control" when the clause treats a change in a party's ownership or control as an event with its own consequences: for example, it deems a change of control to be an assignment, or gives a right to terminate because of one.
- Counts behind it (train gold, read-only, keyword proxies; Steps 3i and 3j), among the 123 train Anti-Assignment segments that mention merger, change of/in control, operation of law or "substantially all" (28 also labeled Change Of Control, 95 not):
  - "Usually Anti-Assignment only": 95 of 123 (77%) carry no Change Of Control label.
  - Kept as examples: "deemed / constitutes an assignment" or "terminate", 9 of 28 labeled vs 4 of 95 unlabeled. Used as a sufficient signal within this pool, it would add about 9 true positives against 4 false positives.
  - Left out, naming a change of control: 13 of 28 (46%) vs 17 of 95 (18%). Although more common among labeled clauses, as a sufficient signal it would add about 13 true positives against 17 false positives, so more false positives than true ones.
  - Left out, consent tied to a change-of-control event: 17 of 28 (61%) vs 66 of 95 (69%) in the same sentence; 8 of 28 (29%) vs 16 of 95 (17%) after excluding exception wording. It does not separate labeled from unlabeled clauses.
  - Caveat: CUAD labels near-identical clauses both ways (train 221_247 labeled Change Of Control; validation casebook 318_156 not), which caps what any wording can achieve.
- Decision: the v2 breakdown reports Change Of Control precision and recall on their own line, against v1 and the baseline, to show whether the note helped precision or cost recall. `breakdown` already prints per-label precision and recall, so this needs no code change; the log will quote that row explicitly.

### Numbers measured
None new.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None.

### Resume-worthy
none

---

## 2026-09-25: Step 3n, control E result; run-health rule, v1 incumbent and raw-text scoring pre-registered (before any further run)

### What we built
Nothing implemented yet. This entry fixes the rules before any further API call.

### Decisions made
- Reading-rule outcome (pre-registered in 3l): control E recall 0.7640 >= 0.60, so the probe mostly measured noise. v2 = reframing paragraph at effort "low"; effort "medium" is not adopted without full-sample evidence; the evidence quote (C) is dropped; v2 replaces its incumbent only under the adoption rule on the full iteration sample.
  - A to D's gains over v1 on the probe windows cannot be credited to their changes. On the same windows in the same period, reframing (B: 0.7303 / 0.7065) did not beat plain v1 rerun (E: 0.7640 / 0.7640).
- Decision, run-health rule, pre-registered 2026-09-25:
  - Metric: the share of calls whose raw response, in any attempt, lists any label with confidence below 0.1; computed on raw text before parsing, without gold labels; non-JSON responses counted separately and not flagged.
  - Reported for every run: iteration, rerun, validation, test, shift, repeat (per namespace), probe.
  - Scope: sparse output only. A dense format lists every label, so below-floor entries are expected; if a dense version (v4) is ever run, its own health metric is defined and logged before its first call. The code refuses to compute it for a dense version.
  - Threshold: if a held-out (test or shift) run exceeds 5% of calls, that run is declared invalid for infrastructure reasons and redone once, in a fresh cache namespace, under an explicit override; both runs are logged with this rule cited. One redo only, and the redo stands. If the redo also exceeds 5%, its results are reported with the health figure and flagged in the write-up as unreliable for infrastructure reasons, with no further reruns.
  - Descriptive companions, label-free, report only, trigger nothing: the share of target segments whose parsed list (labels at or above 0.1) is empty, and the mean number of labels listed at or above 0.1 per segment; parse-failed segments excluded and counted separately.
- Decision, incumbent: v2's adoption test compares against a contemporaneous rerun of v1 (`v1-r2`), not the original v1 run. Both comparisons are logged; v2 vs `v1-r2` decides. `v1-r2` and v2 are run back to back and both run windows are logged.
  - Why: the adoption rule compares prompts; the original run's failure mode (below) is not a property of the prompt.
- Decision, raw-text scoring: every prediction file (used by `compare`, `breakdown`, `yardstick`, threshold tuning) is built by re-parsing each record's final raw response with the current parser, not from the `scores` stored when the record was cached. So v1, v1-r2 and v2 are scored by identical rules.
  - Found: `build_frame` read stored scores and applied the 0.1 floor on top (Step 3g). For the floor rule that equals re-parsing (the parser keeps a repeated label's maximum, then applies the floor), so v1's figures should not change; a future parser change would not have reached old records.

### Numbers measured
- Control E on the 24 probe windows: recall 0.7640, precision 0.7640, gold listed below 0.1: 0, any listed below 0.1: 0, parse-failed segments 0, input tokens 124,203, output tokens 6,849, thinking blocks 0, cost $0.1967. Checkpoint: spent $4.38, projected $0.17; A to D were served from cache ("all calls cached").
  - Command: `python -m src.llm.run probe --max-cost 1 | tee data/processed/llm_probe.txt`
- Original v1 run versus the probe runs (read-only, cache timestamps and raw responses): the original v1 run (2026-09-24, records 20:20 to 20:50 UTC) has below-floor entries in 148 of 357 final answers; all probe calls (2026-09-25, 16:28 to 16:35 UTC), E included, have none. Served model `claude-sonnet-5` for all 357 v1 records.
- Correlates in the original v1 run, per attempt (379 attempts with readable JSON): attempt 1 152/357 (43%), attempt 2 18/22 (82%); cache write 0/5 and cache read 170/374 (45%), but all 5 writes were smoke-test calls, so write versus read is confounded with time; smoke-test calls 0/6; main run 94/233 (40%) in the 15 to 20 minute bin and 76/140 (54%) in the 20 to 25 minute bin after the first record; worker thread not recorded (added to records from now on). Flagged attempts were slower (median latency 3,859 ms vs 2,527 ms) and longer (median 248 vs 168 output tokens).
- Gemini v1: 1 of 345 calls still incomplete (c300_w12, 503s); spent $4.57 before that run.
- Tests: 89 passed.

### Problems hit and how we solved them
- The zero-confidence failure is tied to one run, not to the prompt; cause unknown (served model id unchanged). Handled by the health rule and a contemporaneous incumbent rather than by prompt changes.

### Surprises in the data or results
- A same-settings rerun of v1 on its worst windows lifted recall from 0.1461 to 0.7640. Run-to-run variation on this model can be as large as any prompt change we tested.

### Resume-worthy
Found that an LLM's apparent prompt failure was a transient run-level fault by adding a same-settings rerun control, then pre-registered a label-free run-health check that invalidates and redoes affected held-out runs.

---

## 2026-09-25: Step 3o, raw-text scoring, run health, reruns and the held-out rule placed

### What we built
- `src/llm/run.py`: `record_scores` (re-parses each record's final raw answer with the current parser; `build_frame` and `probe_stats` no longer read stored `scores` or `parse_failures`); `run_health`, `_label_items`, `is_sparse`; `usage_report` gains `record_window_utc` and `run_health`; `repeat` stores health per namespace; `probe` rows gain health columns; records gain `worker`; `iterate --rerun TAG`; `yardstick` includes v1 rerun files; `heldout_namespace`, `record_health`, `heldout --redo-invalid`.
- `src/config.py`: `LLM_HEALTH_MAX_SHARE = 0.05`.
- Comments and docstrings added earlier in Step 3 trimmed to one-line reasons (comments only where the why is not obvious).
- 9 new tests.

### Decisions made
None new; implements Step 3n.

### Numbers measured
- Tests: 98 passed. Command: `pytest tests -v`
- Claude v1 rebuilt from cache with raw-text scoring: identical to before (micro-F1 0.4062, macro-F1 0.3398, macro-AP sparse 0.3193, none FP 0.0419, parse failures 0.0057), confirming that flooring stored scores equalled re-parsing for the floor rule.
  - Run window (records): 2026-09-24T20:27:31 to 20:50:06 UTC.
  - Run health (iteration calls only): 143 of 345 calls listed a label below 0.1 (0.4145); unreadable attempts 0; empty-set share 0.8366; mean labels listed 0.2003; parse-failed segments 19.
  - Command: `python -m src.llm.run iterate --model claude --prompt v1 --batch-size 10 | tee data/processed/llm_iter_claude_v1_n10.txt`
- Probe, all from cache, with health columns (below-floor share / empty-set share / mean labels listed): v1 1.0 / 0.8750 / 0.1292 (1.0 by construction: windows were selected for below-floor listings); A 0.0 / 0.5583 / 0.6708; B 0.0 / 0.5833 / 0.6083; C 0.0 / 0.5708 / 0.6458; D 0.0 / 0.5958 / 0.6042; E 0.0 / 0.5625 / 0.6208.
  - Command: `python -m src.llm.run probe --max-cost 1 | tee data/processed/llm_probe.txt`

### Problems hit and how we solved them
- The expected test count was given as 99; the correct count was 98 (9 new, not 8).

### Surprises in the data or results
- The unhealthy v1 run left 83.7% of segments empty; healthy runs on the probe windows left 56% to 60% empty, and those windows were chosen for containing gold labels.

### Resume-worthy
none

---

## 2026-09-25: Step 3p, v2 placed

### What we built
- `src/llm/prompt.py`: `V2_INSTRUCTIONS` and `PROMPT_VERSIONS["v2"]` (keyed schema); `output_schema(..., target_ids)` builds `segments` as an object with exactly the call's target ids, all required, `additionalProperties: false`; `schema_for` uses the call's target ids for keyed versions and a full-window template for the prompt hash.
- `src/llm/run.py`: `_request` passes the call's local target ids; v1 ignores them, so v1 requests and cache keys are unchanged (tested).
- `src/llm/parse.py`: reads the list format and the keyed format, then applies the same checks (unexpected, duplicate and missing ids, labels, confidence range, floor).
- Tests: v2 schema requires exactly the call's targets at N=1 and N=10; keyed parsing with extra and missing keys; v2 prompt carries the additions from this entry. `drafts/` removed.

### Decisions made
- v2 = v1 plus: variant B's reframing paragraph verbatim; the floor sentence "Never list a category with confidence below 0.1."; rule 1 narrowed; the Change Of Control note (Step 3m); the return line for the keyed format. Effort "low", per the reading rule (Step 3n).
- Decision, rule 1 wording: "The names of the contract or of the parties, and the dates of signing or effectiveness, are not categories here. A segment that only states them gets an empty list unless it also contains one of the categories. Dates and periods that a category below describes, such as when the term ends or renews, the notice period to prevent renewal, or how long a warranty lasts, are labeled with that category."
  - Alternative considered: the earlier draft, "Dates on which the term ends or renews, notice periods and durations are covered by their own categories below."
  - Why rejected: "notice periods and durations" could pull in ordinary durations, such as payment or notice deadlines, that belong to no category.

### Numbers measured
None yet.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None.

### Resume-worthy
none

---

## 2026-09-25: Step 3q, v2 smoke test; Gemini v1 complete

### What we built
Nothing new.

### Decisions made
- Decision: keep v2's schema as placed, although Claude's cached prefix grows.
  - Alternative considered: define the label list once with `$defs`/`$ref` so it is not repeated per target key.
  - Why rejected for now: the extra cost is small (cache reads at $0.20 per million tokens; about 5,500 extra prefix tokens per call is about $0.001 per call), and schema-reference support on both providers is unverified; a change would need its own smoke test. Revisit only if cost becomes binding.

### Numbers measured
- Tests: 102 passed. Command: `pytest tests -v`
- Claude v2 smoke (`--limit 3`): 3 new calls, 0 parse failures, run health 0 of 3 below floor, empty-set share 1.0 on these label-free opening windows; tokens cache_creation 25,824 (8,608 per call, against 3,113 for v1), input 6,232, output 210 (70 per call, against 150 for v1); cost $0.0791 (mostly cache writes); latency per call median 3,619 ms.
  - v2 schema is 9,936 characters against 1,227 for v1 (the 33-label item repeats once per target key); v2 system prompt 8,632 characters against 7,291.
  - Command: `python -m src.llm.run iterate --model claude --prompt v2 --batch-size 10 --limit 3 --max-cost 1`
- Gemini v2 smoke: 1 of 3 calls completed; 2 failed after 8 attempts (503). The completed call (c15_w0) returned a valid keyed answer with all 10 ids, finish ok, no parse errors, prompt_token_count 3,285, candidates 83. Gemini accepts the keyed schema.
  - Command: `python -m src.llm.run iterate --model gemini --prompt v2 --batch-size 10 --limit 3 --max-cost 1`
- Gemini v1, N=10, iteration sample (23 contracts, 3,354 segments), threshold 0.5, now complete: micro-F1 0.5934, macro-F1 0.5849, macro-AP (sparse, lower bound) 0.5693, none false-positive rate 0.0761, parse-failure rate 0.0.
  - Usage: 345 calls, 345 attempts, 0 parse retries, 801 transport retries (503s over several resumes); tokens prompt 911,400, candidates 97,746, thoughts 0, cached 0; cost $1.0501, $0.3131 per 1,000 segments; latency per call median 3,575 ms, p95 11,216 ms (successful attempts only, under heavy load); served `gemini-3.8-flash`.
  - Record window 2026-09-24T20:27:53 to 2026-09-25T17:23:32 UTC (spread over resumes).
  - Run health: 0 of 345 calls below floor; unreadable 0; empty-set share 0.8014; mean labels listed 0.2558; parse-failed segments 0.
  - Casebook (not a selection criterion): Most Favored Nation 4 of 4; License Grant misread as Exclusivity 4 of 5 (239_122 also got Exclusivity 0.75); Anti-Assignment misread as Change Of Control 1 of 5 (Change Of Control added at 0.65 to 0.95 in 4).
  - Command: `python -m src.llm.run iterate --model gemini --prompt v1 --batch-size 10 --max-cost 3 | tee data/processed/llm_iter_gemini_v1_n10.txt`

### Problems hit and how we solved them
- Gemini 503s: v1 needed 801 transport retries across resumes; the resume-from-cache design paid only for completed calls.

### Surprises in the data or results
- Gemini's v1 run was healthy throughout (0 below-floor calls), unlike Claude's; its micro-F1 at 0.5 (0.5934) is close to the baseline at 0.5 (0.5831) on the same segments, though it flags more true-none segments (0.0761 against 0.0280).
- Gemini's Change Of Control over-labeling on assignment clauses (4 of 5 casebook cases) is the pattern v2's note targets.

### Resume-worthy
none

---

## 2026-09-25: Step 3r, Claude v1-r2 and v2 (contemporaneous); v2 adopted; Gemini v1 yardstick and breakdown

### What we built
Nothing new.

### Decisions made
- Adoption (pre-registered rule, incumbent `v1-r2` per Step 3n): Claude v2 replaces v1. v2 minus v1-r2, micro-F1, paired unstratified contract bootstrap: +0.0280 [+0.0052, +0.0456]; the interval excludes zero.
  - v2 bundles five changes (keyed schema, reframing, floor sentence, narrowed rule 1, Change Of Control note), so the gain cannot be attributed to any one of them.
- Claude's incumbent for later versions is v2.

### Numbers measured
All on the 23 iteration contracts (3,354 segments), threshold 0.5.
- Claude v1-r2 (v1 prompt, fresh namespace): micro-F1 0.5806, macro-F1 0.5636, macro-AP sparse 0.5908, none FP 0.0751, parse failures 0.0. 345 calls, 0 parse retries, 0 transport retries; tokens cache_creation 6,226, cache_read 1,067,759, input 593,748, output 76,512, thinking blocks 0; cost $2.1817 ($0.6505 per 1,000 segments); latency per call median 2,524 ms, p95 4,186 ms. Record window 2026-09-25T17:26:56 to 17:33:52 UTC. Health: 0 of 345 below floor; empty-set share 0.7323; mean labels listed 0.3581; parse-failed segments 0. Checkpoint before: spent $4.66, projected $2.65.
  - Command: `python -m src.llm.run iterate --model claude --prompt v1 --rerun r2 --batch-size 10 --max-cost 4 > data/processed/llm_iter_claude_v1-r2_n10.txt 2>&1 &`
- Claude v2: micro-F1 0.6086, macro-F1 0.5841, macro-AP sparse 0.5693, none FP 0.0594, parse failures 0.0. 345 calls, 0 parse retries, 0 transport retries; tokens cache_creation 90,740, cache_read 2,824,108, input 593,748, output 46,570, thinking blocks 0; cost $2.4449 ($0.7289 per 1,000 segments); latency per call median 2,203 ms, p95 4,496 ms. Record window 2026-09-25T17:18:10 (the smoke calls) to 17:33:47 UTC. Health: 0 of 345 below floor; empty-set share 0.7579; mean labels listed 0.3160; parse-failed segments 0. Checkpoint before: spent $4.66, projected $2.63.
  - Command: `python -m src.llm.run iterate --model claude --prompt v2 --batch-size 10 --max-cost 4 > data/processed/llm_iter_claude_v2_n10.txt 2>&1 &`
- Paired comparisons (Claude, micro-F1; macro-F1 reported only):
  - v2 minus v1-r2 (decisive): +0.0280 [+0.0052, +0.0456]; macro-F1 +0.0205 [-0.0061, +0.0432].
  - v2 minus v1 (original, reported): +0.2024 [+0.1548, +0.2579]; macro-F1 +0.2443 [+0.1833, +0.3224].
  - v1-r2 minus v1 (same prompt, run-to-run): +0.1744 [+0.1382, +0.2239]; macro-F1 +0.2238 [+0.1664, +0.3049].
  - Commands: `python -m src.llm.run compare --model claude --a v2:10 --b v1-r2:10`, `--b v1:10`, and `--a v1-r2:10 --b v1:10`; files in `data/eval/llm_selection/`.
- Claude v2 breakdown: micro precision 0.5790, micro recall 0.6414 (baseline 0.6362, 0.6013). Change Of Control (19 gold segments): v2 precision 0.407, recall 0.579 (27 predicted); original v1 0.250, 0.158; baseline 0.368, 0.368. v1-r2's row not yet produced, so the note's effect against the contemporaneous v1 is not yet readable.
  - Command: `python -m src.llm.run breakdown --model claude --prompt v2 | tee data/processed/llm_breakdown_claude_v2.txt`
- Casebook (not a selection criterion): v2 Most Favored Nation 4 of 4, License Grant misread as Exclusivity 4 of 5, Anti-Assignment misread as Change Of Control 0 of 5 (Change Of Control still added at 0.6 to 0.85); v1-r2 4 of 4, 3 of 5, 0 of 5.
- Yardstick: Gemini v1 minus baseline (tuned), micro-F1: -0.0248 [-0.0528, +0.0198]; Claude original v1 unchanged at -0.2121 [-0.2634, -0.1616].
  - Command: `python -m src.llm.run yardstick | tee data/processed/llm_yardstick.txt`
- Gemini v1 breakdown: micro precision 0.5147, micro recall 0.7004 (baseline 0.6362, 0.6013). Largest over-predictions: Third Party Beneficiary 22 predicted for 1 gold (precision 0.045), Post-Termination Services 67 for 29 (0.149), Competitive Restriction Exception 36 for 16 (0.250), Non-Compete 28 for 9 (0.214), Ip Ownership Assignment 23 for 9 (0.261). Change Of Control precision 0.435, recall 0.526.
  - Command: `python -m src.llm.run breakdown --model gemini --prompt v1 | tee data/processed/llm_breakdown_gemini_v1.txt`

### Problems hit and how we solved them
None.

### Surprises in the data or results
- The run-to-run difference of the same prompt (+0.1744 micro-F1, unhealthy against healthy run) is about six times the prompt effect that got v2 adopted (+0.0280). Health checks and contemporaneous incumbents are what make the adoption meaningful.
- The Change Of Control note did not change the casebook pattern (v2 still adds Change Of Control to all 5 assignment clauses); the full-sample row against v1-r2 decides whether it helped.
- v2's keyed output is shorter (46,570 output tokens against 76,512 for v1-r2) but costs more overall ($2.4449 against $2.1817) because the larger schema raises cache writes.

### Resume-worthy
Adopted a new prompt version only after a paired contract bootstrap against a same-period rerun of the incumbent, after showing that run-to-run variation of one prompt could be six times larger than the prompt effect.

---

## 2026-09-26: Step 3s, Gemini v1-r2 and v2 complete; Claude Change Of Control against v1-r2

### What we built
Nothing new. The two Gemini runs were resumed together in a loop (restart both, wait, 10 minutes between rounds, stop when both complete); they completed in round 1 on 2026-09-26.

### Decisions made
None yet; Gemini's adoption waits for `compare`.

### Numbers measured
All on the 23 iteration contracts (3,354 segments), threshold 0.5.
- Claude Change Of Control (19 gold segments), same period: v1-r2 28 predicted, precision 0.393, recall 0.579; v2 27 predicted, precision 0.407, recall 0.579. The note removed one false positive and left recall unchanged on the full sample. Claude v1-r2 micro precision 0.5247, micro recall 0.6498.
  - Command: `python -m src.llm.run breakdown --model claude --prompt v1-r2 | tee data/processed/llm_breakdown_claude_v1-r2.txt`
- Gemini v1-r2 (v1 prompt, fresh namespace): micro-F1 0.5964, macro-F1 0.5843, macro-AP sparse 0.5682, none FP 0.0731, parse failures 0.0. 345 calls, 0 parse retries, 790 transport retries; tokens prompt 911,400, candidates 97,699, thoughts 0, cached 0; cost $1.0499 ($0.3130 per 1,000 segments); latency per call median 3,803 ms, p95 12,460 ms (successful attempts, under load). Record window 2026-09-25T18:03:04 to 2026-09-26T13:48:27 UTC. Health: 0 of 345 below floor; empty-set share 0.8002; mean labels listed 0.2558; parse-failed segments 0.
- Gemini v2: micro-F1 0.6217, macro-F1 0.6045, macro-AP sparse 0.5790, none FP 0.0674, parse failures 0.0. 345 calls, 0 parse retries, 753 transport retries; tokens prompt 1,005,585, cached 131,811, candidates 49,885, thoughts 0; cost $0.8523 ($0.2541 per 1,000 segments); latency per call median 4,459 ms, p95 18,944 ms. Record window 2026-09-25T17:18:32 (smoke call) to 2026-09-26T13:46:36 UTC. Health: 0 of 345 below floor; empty-set share 0.8187; mean labels listed 0.2305; parse-failed segments 0.
  - Both runs were in progress over the same periods (resumed side by side each time); windows overlap.
  - Commands: `python -m src.llm.run iterate --model gemini --prompt v1 --rerun r2 --batch-size 10 --max-cost 3` and `... --prompt v2 ...`, outputs in `data/processed/llm_iter_gemini_v1-r2_n10.txt` and `llm_iter_gemini_v2_n10.txt`. Checkpoint before the final round: spent $10.73.
- Casebook (not a selection criterion): Gemini v2 Anti-Assignment misread as Change Of Control 4 of 5 pass (v1-r2: 1 of 5); Most Favored Nation 4 of 4 in both; License Grant misread as Exclusivity 4 of 5 in both.

### Problems hit and how we solved them
- Gemini 503s: 790 and 753 transport retries; resumed side by side until complete.

### Surprises in the data or results
- Gemini reported implicit cache hits on v2 (131,811 cached prompt tokens) although per-call prompts are below the documented 4,096-token caching minimum; v1 and v1-r2 had none. Recorded as observed; the ledger priced cached tokens at the cached rate.
- Gemini's same-prompt rerun barely moved (v1 0.5934, v1-r2 0.5964), unlike Claude's unhealthy v1.
- On the casebook, v2's Change Of Control note appears to help Gemini (4 of 5 against 1 of 5) but not Claude (0 of 5 in both); the full-sample Change Of Control row decides.

### Resume-worthy
none

---

## 2026-09-26: Step 3t, Gemini v2 not adopted; incumbents diverge

### What we built
Nothing new.

### Decisions made
- Adoption (pre-registered rule, incumbent v1-r2): Gemini v2 is not adopted. v2 minus v1-r2, micro-F1: +0.0254 [-0.0025, +0.0524]; the interval includes zero. Gemini's incumbent stays the v1 prompt; its same-period run is v1-r2.
  - v2 minus the original v1 run excludes zero (+0.0283 [+0.0008, +0.0519]) but is reported only; using it would switch the comparison after seeing results.
- Incumbents now differ by model: Claude v2, Gemini v1. v3 is still defined as v2 plus retrieved examples (Step 3i roadmap), so for Gemini, v3 against v1 also carries v2's changes; the log will say so when v3 is compared.

### Numbers measured
- Gemini paired comparisons (micro-F1; macro-F1 reported only):
  - v2 minus v1-r2 (decisive): +0.0254 [-0.0025, +0.0524]; macro-F1 +0.0203 [+0.0009, +0.0489].
  - v2 minus v1 (reported): +0.0283 [+0.0008, +0.0519]; macro-F1 +0.0196 [-0.0004, +0.0467].
  - v1-r2 minus v1 (same prompt, run-to-run): +0.0030 [-0.0082, +0.0131]; macro-F1 -0.0007 [-0.0120, +0.0079].
  - Commands: `python -m src.llm.run compare --model gemini --a v2:10 --b v1-r2:10`, `--b v1:10`, `--a v1-r2:10 --b v1:10`.
- Gemini breakdowns: v2 micro precision 0.5589, recall 0.7004; v1-r2 0.5240, 0.6920 (baseline 0.6362, 0.6013).
  - Change Of Control (19 gold): v2 20 predicted, precision 0.500, recall 0.526; v1-r2 23 predicted, 0.435, 0.526. Three fewer false positives, same recall.
  - Largest v2 over-predictions: Post-Termination Services 68 for 29 (precision 0.147), Ip Ownership Assignment 23 for 9 (0.261), Competitive Restriction Exception 22 for 16 (0.318), Third Party Beneficiary 15 for 1 (0.067).
  - Commands: `python -m src.llm.run breakdown --model gemini --prompt v2 | tee data/processed/llm_breakdown_gemini_v2.txt`; `... --prompt v1-r2 | tee data/processed/llm_breakdown_gemini_v1-r2.txt`
- Change Of Control note, both models, against the same-period v1 rerun: Claude 1 fewer false positive (28 to 27 predicted), Gemini 3 fewer (23 to 20); recall unchanged for both.

### Problems hit and how we solved them
None.

### Surprises in the data or results
- A healthy same-prompt rerun moves Gemini by only +0.0030, so its run-to-run noise is small next to Claude's unhealthy-run gap; v2's Gemini gain (+0.0254) is close to the adoption bar but not over it.

### Resume-worthy
none

---

## 2026-09-26: Step 3u, v3 design fixed before any v3 call

### What we built
- `CLAUDE.md` (Logging): BUILD_LOG entries describe decisions, numbers and problems without recording who made, wrote, placed or approved anything. Earlier entries were reworded to match; content unchanged (61 lines).

### Decisions made
- v3 = v2 plus retrieved training examples in the user message, before the window.
  - Retrieval, per target: the nearest train segment with at least one gold label, plus the nearest train segment overall (if that is the same segment, the next nearest overall). Cosine similarity on the frozen baseline TF-IDF vectorizer; ties to the lower segment by (contract_id, seg_idx); de-duplicated within a call.
  - Pool: every train segment with `exclude == False` (34,871, the set the frozen baseline was fit on). Excluded segments are never examples: shown as "none", they would teach that real clauses carry no label. Training-time none downsampling does not apply (the frozen configuration used none: `none_ratio` None).
  - Labels shown are the gold labels from `segments.parquet`, never baseline predictions.
  - Alternatives considered: 1 or 2 plain nearest neighbours per target.
  - Why rejected: 89% of train segments are unlabeled (train mean 428 characters, labeled mean 735), so plain neighbours often show only "none" examples. The chosen rule guarantees one labeled example of the convention and one realistic near-miss, which also targets Gemini's over-labeling.
  - Instruction added after the context paragraph: "Before the window you will see examples: segments from other contracts, with the categories CUAD's lawyers gave them, chosen because they resemble the targets. Use them to see how the categories are applied. They are not part of this contract; do not label them."
- Comparisons: decisive, v3 against each model's incumbent (Claude v2; Gemini v1-r2). Secondary, v3 against v2 for both. For Gemini, a v3 win cannot separate the examples from v2's changes.
- No incumbent rerun alongside v3. The run-health check covers the 2026-09-24 failure mode; it catches only that mode, and Claude's healthy run-to-run spread is not yet measured (the repeat check will). Gemini's healthy-to-healthy spread was +0.0030 [-0.0082, +0.0131].
- The N=1 batch-size check moves to each model's frozen prompt, on a seeded half of the iteration contracts (the fallback design), and comes back as its own decision before freezing. By the Step 3d estimate ($20.75 Claude, $11.91 Gemini on the full sample), half is about $16.
- Cost is estimated from the real retrieved text and each model's measured characters per token before any v3 call.

### Risks recorded before any v3 output
- Every target, including the roughly 89% with no gold label, gets a labeled example, which may prime false positives. Early signals: `mean_labels_listed` in run health, and precision in `breakdown`.
- Third Party Beneficiary, Gemini's largest over-prediction (22 predicted for 1 gold in v1), is one of the 5 pooled Rule B labels, so its tuned threshold is shared and can only partly correct it.
- Candidate for a later version, logged now: if v3 raises `mean_labels_listed` or lowers precision, include the labeled example only above a cosine-similarity cutoff, with the cutoff chosen on train or validation only.

### Numbers measured
- Read-only: `segments.parquet` train split has 34,871 segments with `exclude == False` and 50 with `exclude == True`; the frozen baseline config lists `train_segments` 34,871 and `none_ratio` None.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None.

### Resume-worthy
none

---

## 2026-09-26: Step 3v, v3 retrieval and prompt in place

### What we built
- `src/llm/retrieval.py`: `TrainIndex` (pool: train segments with `exclude == False`, ordered by contract_id and seg_idx; gold labels from `segments.parquet`; refuses a vectorizer without L2 norm), `neighbours` (nearest labeled, then nearest overall that is not the same segment; ties to the earlier pool row), `examples_for` (de-duplicated within a call), `train_index` (the frozen baseline's `tfidf` step, built once per process).
- `src/llm/prompt.py`: `EXAMPLES_PARAGRAPH`, `V3_INSTRUCTIONS` (v2 plus the paragraph after the context paragraph), `PROMPT_VERSIONS["v3"]` with `retrieval: True`; `user_message(call, examples=None)` returns the old message unchanged without examples and prepends `<examples>` otherwise.
- `src/llm/run.py`: `_request` adds examples for retrieval versions; `estimate-version --prompt V --base B` (no API calls) prices the real retrieved text with each model's measured characters per input token on B's cached iteration run.
- Tests: tie-breaking to the earlier segment, distinct labeled and overall examples, de-duplication, refusal of unnormalised vectors (synthetic); gold labels, no excluded segment returned, determinism, a labeled first example per target (real data); v1 and v2 messages unchanged, examples before the window, targets unchanged, v3 prompt equals v2 plus the paragraph.

### Decisions made
None new; implements Step 3u.

### Numbers measured
None yet.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None.

### Resume-worthy
none

---

## 2026-09-26: Step 3w, v3 cost estimate from real retrieved text (no API calls)

### What we built
- `src/baseline.py`: `load_frozen_pipeline()`; `src/llm/retrieval.py` now loads the frozen baseline through it.
- `estimate-version` measures Claude's rate on the uncached user message only.

### Decisions made
None new.

### Numbers measured
- Tests: 107 passed. Command: `pytest tests -v`
- v3 retrieval on the iteration sample: 17.2 examples per call on average (max 20); labeled share 0.515; mean example length 524 characters.
- Claude: 2.92 characters per uncached user-message token on the cached v2 run (1,734,022 characters over 593,748 input tokens). v2 iteration cost $2.44 (345 calls). v3 iteration: examples add $2.32, projected $4.76. If v3 were adopted, examples add $16.44 to validation, test and shift (2,667 calls) on top of about $18.90 at v2's measured cost per call.
- Gemini: 4.69 characters per prompt token on v2. v2 iteration cost $0.85. v3 iteration: examples add $0.54, projected $1.39. If adopted, examples add $3.84 on top of about $6.59.
  - Command: `python -m src.llm.run estimate-version --prompt v3 --base v2 | tee data/processed/llm_estimate_v3.txt`
- Ledger check against the provider console: ledger Claude spend $8.2943; Anthropic console for the `cuad-classifier` key $8.29. Ledger Gemini spend $3.0709; total $11.3652.
- Projection of the remaining Step 3 plan from these figures (arithmetic, not measured): v3 iteration both models about $6.15; validation, test and shift at v3 for both models about $45.77; N=1 check on half the iteration contracts about $16; repeat check about $1. Total about $80, under the $100 checkpoint.

### Problems hit and how we solved them
- `train_index()` failed with `AttributeError: module '__main__' has no attribute 'preprocess'`: `models/baseline/model.joblib` was pickled under `python -m src.baseline`, so it refers to `__main__.preprocess`, the only `__main__` reference in the file. `load_frozen_pipeline()` supplies that name before loading; the frozen file is unchanged. The frozen model had never been loaded outside `src.baseline` before.
- The first estimate measured Claude at 1.34 characters per input token and projected $5.04 and $35.74 for the examples. It divided system and user characters by all billed input tokens, which on Claude include the output schema (sent as a request parameter, about 9,900 characters of JSON) in the cached prefix. The examples add only uncached user-message tokens, so the rate is now user characters over `input_tokens`.

### Surprises in the data or results
- The Anthropic account's prepaid balance is shared with another project's key (console: $6.56 on that key). The ledger and caps count only this project's key; the shared balance is checked in the console before large runs.

### Resume-worthy
Reconciled a self-built LLM cost ledger with the provider's billing to the cent ($8.2943 against $8.29).

---

## 2026-09-26: Step 3x, first independent code review (Cursor CLI) and fixes

### What we built
- `scripts/review.sh`: a read-only review of a diff (`cursor-agent -p --mode ask`, no `--force`) against the rules in `CLAUDE.md`, reporting findings with file:line and a failure scenario.
- Fixes in `src/llm/run.py` for all four findings of the first review (all Step 3 LLM code since commit 78f10a7):
  1. Budget checkpoint: projects only from ledger history of the same namespace (prompt version); without history, the offline estimate is built from the real request, retrieved examples included (`_messages`). A cached record still awaiting its retry counts as not cached.
  2. Paid attempt kept: if the retry fails (budget stop or transport failure) after a paid first attempt, the record is saved with `retry_pending`; a resume sends only the retry.
  3. Best attempt kept: scores merge across attempts, a later attempt overriding an earlier one only for segments it parsed (`_merged_scores`, used by `_run_one` and `record_scores`).
  4. Freeze pins run settings: `prompt.json` records `run_settings` (model_id, effort or thinking_level, max_tokens); `load_frozen` refuses if the current config differs.
- Four tests, one per fix.

### Decisions made
- All four findings accepted: each was confirmed against the code before any change.

### Numbers measured
- Impact check before fixing (read-only): no ledger entry pays the same (model, namespace, call, attempt) twice, so finding 2 has not cost anything; of the 22 retried calls (all in Claude's original v1 run), none had an earlier attempt that parsed more targets than the final one, so finding 3 changes no existing result; nothing is frozen yet (finding 4); spend is $11.37, far below the $100 checkpoint (finding 1).
  - Review command: `scripts/review.sh 78f10a7 src/llm src/baseline.py src/config.py tests/test_llm.py`

### Problems hit and how we solved them
- See the four findings above.

### Surprises in the data or results
None.

### Resume-worthy
Added an independent automated code review step for LLM pipeline changes and fixed its four findings, each first checked against the code and the cost ledger for real impact.

---

## 2026-09-26: Step 3y, second code-review round; plan review loop

### What we built
- `src/llm/run.py`, `_run_one`: on resume, whether a `retry_pending` call still needs its retry is decided by re-parsing the saved attempt with the current parser, not from the `parse_errors` stored at the time; a call counts toward `new_calls` only if a request was sent in that call (`sent_before`).
- Tests: `test_checkpoint_projects_calls_still_awaiting_their_retry` (a pending record exists, the checkpoint projects its ledger rate of $0.001, and $0 after a successful resume); `test_pending_record_that_now_parses_resumes_without_a_retry` (0 requests sent, `retry_pending` False, no new call counted); `test_retrieval_version_estimate_includes_the_examples` (v3's offline estimate exceeds v2's by the example text priced as uncached input plus the longer prompt priced as a cache read).
- `CLAUDE.md` (Process): a plan review loop before any plan is shown: plan file path at the top, `/plan-review`, each finding verified against the code, up to 3 rounds, a stop for questions of user decision, clause meaning or pre-registered rules, every round saved to `docs/reviews/`, and the final verdict with findings applied and rejected.

### Decisions made
- Second Cursor review of commit ac1169c (`scripts/review.sh HEAD~1`), four findings, all confirmed against the code:
  1. Resume decision from stored `parse_errors`: fixed as above.
  2. `_raw_entries` (probe only) reads the last attempt while scoring merges attempts: kept as is. `probe_windows` depends on it, so a change would alter which windows a rerun of the finished probe selects; the Step 3x check found no retried call where an earlier attempt parsed more targets than the final one (it compared counts, not target sets).
  3. The checkpoint's handling of `retry_pending` records was untested: test added.
  4. No test that a retrieval version's estimate includes the examples: test added.
- Plan review of this step: three rounds (`docs/reviews/2026-09-26-3y-r1.md`, `-r2.md`, `-r3.md`), each "Approve with changes". Round 3's single change (the estimate test compares with `pytest.approx` and divides by 1e6) was applied without a fourth round, as the loop allows at most three.
  - Rejected in part: round 2's point that the 0.6086 figure was not verifiable. It is from pasted output (below); the plan was reworded to state that source.

### Numbers measured
- After the Step 3x fixes: tests 111 passed; Claude v2 rebuilt from cache with merged scoring, identical to Step 3r (micro-F1 0.6086, macro-F1 0.5841, `new_calls_this_run: 0`), then committed as ac1169c.
  - Commands: `pytest tests -v`; `python -m src.llm.run iterate --model claude --prompt v2 --batch-size 10 | tee data/processed/llm_iter_claude_v2_n10.txt`

### Problems hit and how we solved them
- See the four findings above.

### Surprises in the data or results
None.

### Resume-worthy
none

---

## 2026-09-26: Step 3z, clean code review; v3 smoke test

### What we built
- `scripts/review.sh`: `REVIEW_MODEL` variable passed as `--model`. Set to `auto` because Cursor's free plan allows no named models; the intended non-Claude model is `gpt-5.6-sol-high` once the plan allows it. Under Auto the reviewer may be a Claude model, so for now the code review is independent but not necessarily a different model family.
- `.claude/agents/plan-reviewer.md`: `model: claude-fable-5-1` (the building session runs on Claude Opus 5.5; the Claude Code subagent docs accept a full model ID in this field).

### Decisions made
None new.

### Numbers measured
- Tests: 114 passed. Command: `pytest tests -v`
- Code review of the Step 3y fix and the script changes (`scripts/review.sh HEAD~4 src tests scripts`, Auto): no findings.
- v3 smoke, `--limit 3` (the first three windows of contract 15, no gold labels), threshold 0.5:
  - Claude: 3 new calls, 0 parse retries, 0 transport retries; tokens input 16,156 (v2 on the same calls: 6,232), cache_creation 17,366, cache_read 8,683, output 210; cost $0.0796; latency per call median 2,192 ms; health 0 of 3 below floor, empty-set share 1.0, parse-failed segments 0. Checkpoint projected $0.04 from the offline estimate (no v3 history), spent $11.37 before.
  - Gemini: 3 new calls, 0 transport retries; prompt tokens 16,133 for the 3 calls; c15_w0 prompt tokens 5,457 (v2: 3,285); candidates 249; cost $0.0130; latency per call median 1,850 ms; health 0 of 3 below floor, empty-set share 1.0. Checkpoint projected $0.02, spent $11.44 before.
  - Commands: `python -m src.llm.run iterate --model {claude,gemini} --prompt v3 --batch-size 10 --limit 3 --max-cost 1`; c15_w0 read from `data/llm_cache/gemini/v3/c15_w0_n10_15_0_*.json`.
- Examples reached the request: Claude's uncached input rose by 9,924 tokens over 3 calls (about 3,300 per call; Step 3w implied about 3,000); Gemini's c15_w0 prompt rose by 2,172 tokens.

### Problems hit and how we solved them
- The checkpoint's offline estimate ($0.04) was about half Claude's actual smoke cost ($0.0796): the estimate assumes 4 characters per token and a cached prefix, while Claude runs at about 2.92 characters per user token and the first calls of a new version write the prefix cache. From now on v3 has its own ledger history, which the checkpoint uses in preference.

### Surprises in the data or results
- On these label-free opening windows neither model labeled anything despite every target being shown a labeled example (empty-set share 1.0 on 30 segments); too small to say anything about priming.

### Resume-worthy
none

---

## 2026-09-26: Step 3aa, v3 results; v4 (dense) rules fixed before any v4 call

### What we built
- `docs/plan.md` Rule E: the v4 gate amendment (below), dated.
- `cmd_yardstick` now compares every iteration run with the baseline (`{model}_v*_n10.parquet`).
- Plan review of this step: four rounds (`docs/reviews/2026-09-26-3aa-r1.md` to `-r4.md`). Rounds 1 to 3 "approve with changes"; rounds beyond the 3-round limit were authorised as an exception (up to 3 more); round 4 "approve".

### Decisions made
- Adoption (pre-registered rule):
  - Claude v3 not adopted: v3 minus v2, micro-F1, +0.0080 [-0.0193, +0.0335]; macro-F1 -0.0012 [-0.0208, +0.0277]. Claude's incumbent stays v2.
  - Gemini v3 adopted: v3 minus v1-r2, micro-F1, +0.0480 [+0.0140, +0.0798]; macro-F1 +0.0276 [-0.0003, +0.0599]. Gemini's incumbent becomes v3. Secondary v3 minus v2: +0.0227 [-0.0039, +0.0491]; the win cannot separate the retrieved examples from v2's changes (recorded in 3u).
- Priming risk (3u) did not materialise, so the similarity-cutoff candidate is not triggered: mean labels listed fell (Claude v2 0.3160 to v3 0.2743; Gemini v1-r2 0.2558 and v2 0.2305 to v3 0.2105); precision Claude 0.5790 to 0.5799, Gemini v1-r2 0.5240 and v2 0.5589 to v3 0.6029.
- v4 ("v3 with dense output", Rule E) handled by its pre-registered cost gate, with these rules fixed before any v4 call:
  - A `--limit 3` gate smoke on both models.
  - Gate applied per model: both options fit, v4 for both; only Gemini-only fits, v4 for Gemini and Claude stays on v2; neither fits, no v4. Reason: Gemini's v4 against its incumbent v3 changes one variable (dense output); Claude's v4 against v2 changes two (examples and dense output), and Claude's v4 would also be compared against v3 as a secondary.
  - A model whose smoke fails is excluded (schema rejected; fewer than 3 smoke records; output above 6,000 tokens or latency above 90 s on any call; any `retry_errors` entry starting `connection:`, `408` or `504`; a segment unparsed after its retry). Gemini excluded means no v4 for either model; Claude excluded leaves Gemini-only at most.
  - Above $100 and under $150: decided when the gate prints, before any full v4 run. If the combined option is declined and Gemini-only is under $100, fall back to Gemini-only; if Gemini-only is also above $100 and declined, the Rule E fallback applies (removes v4).
  - Dense health is descriptive only (degenerate-call share, zero-confidence share, mean labels at or above 0.5 per segment), with no held-out invalidation rule, because no label-free signal separates an obvious clause scored 0 from a window with no clause when every label is scored.
  - Alternatives considered: skip v4 and freeze now; an all-or-nothing gate; an invalidation rule on degenerate dense calls; a Claude-only branch. Rejected because they depart from the pre-registered roadmap, lose the one-variable Gemini test, or would raise false alarms on legitimately empty windows.

### Numbers measured
All on the 23 iteration contracts (3,354 segments), threshold 0.5.
- Claude v3: micro-F1 0.6166, macro-F1 0.5829, macro-AP sparse 0.5897, none FP 0.0607, parse failures 0.0. 345 calls, 0 parse retries, 0 transport retries; tokens cache_creation 83,032, cache_read 2,857,691, input 1,738,961, output 43,577; cost $4.6928 ($1.3992 per 1,000 segments); latency per call median 2,019 ms, p95 3,378 ms. Record window 2026-09-26T16:55:26 (smoke) to 20:13:44 UTC. Health 0 of 345 below floor; empty-set share 0.7826; mean labels listed 0.2743. Checkpoint before: spent $11.46, projected $9.39 (v3 ledger mean $0.0265 per call, inflated by the smoke's cache writes).
  - Command: `python -m src.llm.run iterate --model claude --prompt v3 --batch-size 10 --max-cost 7 > data/processed/llm_iter_claude_v3_n10.txt 2>&1 &`
  - Files: `data/processed/llm_iter_claude_v3_n10.txt`, `data/predictions/iteration/claude_v3_n10.parquet`
- Gemini v3: micro-F1 0.6444, macro-F1 0.6118, macro-AP sparse 0.5921, none FP 0.0561, parse failures 0.0. 345 calls, 0 parse retries, 181 transport retries; tokens prompt 1,745,430, cached 387,100, candidates 47,967, thoughts 0; cost $1.2277 ($0.3660 per 1,000 segments); latency per call median 3,475 ms, p95 11,223 ms. Record window 2026-09-26T16:55:35 (smoke) to 20:20:37 UTC. Health 0 of 345 below floor; empty-set share 0.8342; mean labels listed 0.2105. Checkpoint before: projected $1.54.
  - Command: `python -m src.llm.run iterate --model gemini --prompt v3 --batch-size 10 --max-cost 3 > data/processed/llm_iter_gemini_v3_n10.txt 2>&1 &`
  - Files: `data/processed/llm_iter_gemini_v3_n10.txt`, `data/predictions/iteration/gemini_v3_n10.parquet`
- Casebook (not a selection criterion): Claude v3 Most Favored Nation 4 of 4, License Grant misread as Exclusivity 4 of 5, Anti-Assignment misread as Change Of Control 1 of 5; Gemini v3 4 of 4, 4 of 5, 3 of 5.
- Comparisons: commands `python -m src.llm.run compare --model claude --a v3:10 --b v2:10`, `--model gemini --a v3:10 --b v1-r2:10`, `--model gemini --a v3:10 --b v2:10`; files in `data/eval/llm_selection/`.
- Breakdowns: Claude v3 micro precision 0.5799, recall 0.6582; Gemini v3 0.6029, 0.6920 (baseline 0.6362, 0.6013). Change Of Control (19 gold): Claude v3 24 predicted, precision 0.417, recall 0.526; Gemini v3 18 predicted, 0.556, 0.526. Gemini Third Party Beneficiary 8 predicted, 0 correct.
  - Commands: `python -m src.llm.run breakdown --model {claude,gemini} --prompt v3 | tee data/processed/llm_breakdown_{claude,gemini}_v3.txt`
- Yardstick (paired, against the baseline at tuned thresholds 0.6182): Claude v1-r2 -0.0376 [-0.0666, +0.0021]; Gemini v1-r2 -0.0219 [-0.0527, +0.0241]; v1 figures unchanged. Incumbent runs are not yet in this file (the glob change above adds them on the next run, written to a new file).
  - Command: `python -m src.llm.run yardstick | tee data/processed/llm_yardstick.txt`

### Problems hit and how we solved them
- The first launch of the Step 3aa plan review read the previous plan because the plan file had not been saved; that review was stopped and restarted on the saved file.

### Surprises in the data or results
- Retrieved examples lowered the number of labels each model listed rather than raising it, the opposite of the recorded priming risk.

### Resume-worthy
Showed that retrieved training examples raised Gemini's micro-F1 by 0.048 [+0.014, +0.080] over a same-period incumbent while cutting over-labeling, and kept a pre-registered cost gate in front of the next, more expensive prompt variant.

---

## 2026-09-26: Step 3ab, v4 code in place; code review and pre-smoke verification

### What we built
- v4 as approved in 3aa: `V4_INSTRUCTIONS` (v3 with four checked edits), the dense schema through `schema_for`, the dense parser (exactly the 33 labels, no floor), dense-aware scoring at every parse site (`_merged_scores`, `_record`, `_run_one`, `record_scores`), `_raw_entries` refusing dense records, `scores_note`, descriptive `dense_health`, `heldout_health` (no invalidation for dense), and `gate-v4` with `smoke_check`, `dense_call_cost`, `n1_call_cost`, `project` and `gate_branch`.
- `src/config.py`: `LLM_V4_STOP_OUTPUT_TOKENS = 6000`, `LLM_V4_STOP_LATENCY_S = 90.0`.
- `scripts/review.sh`: reviewer pinned to `gpt-5.6-sol-high` (Cursor plan upgraded); the review prompt ends with an optional "Simplification" section (at most 3 items; nothing touching results or cache keys without a test proving identical output; never blocking).
- Tests: 16 new (v4 prompt edits, dense schema and unchanged v1 to v3 hashes, dense parser, stub v4 run, dense health, the heldout dense notes, scores notes, timeout strings, smoke stop condition, gate arithmetic and branches, reference completeness, AP naming).

### Decisions made
- Code review of the v4 diff (`scripts/review.sh HEAD src tests`, gpt-5.6-sol-high), three findings, each confirmed against the code and fixed:
  1. The three v4 smoke calls were counted in spend and again in the iteration projection: the projection now charges `iteration_calls_left(v4_smoke)` (357 minus smoke calls).
  2. `gate-v4` did not check that its reference runs were complete (a partial cache biased means, a missing smoke match zeroed the input difference, an empty cache divided by zero): `_complete` now stops the gate unless the v3 iteration run (345), the v3 smoke (3) and Claude's v2 iteration run (345) are fully cached.
  3. `score()` labelled every AP as "sparse lower bound", false for dense output and for the baseline: `score(..., sparse=)` names it `macro_ap` for dense scores; the yardstick passes `sparse=False` for the baseline.
  - Re-review: "No correctness findings." Two optional simplifications deferred to the next change to `gate-v4`, since neither alters a result: the 357-call total is defined twice (`V4_ITERATION_CALLS` and `project()`'s default); the v3 smoke records are loaded separately from the full v3 cache.

### Numbers measured
- Tests: 130 passed. Command: `pytest tests -v`
- Guarded rebuilds from cache (`--max-cost 0.01`, no paid calls; spend $17.52 before and after):
  - Claude v2: micro-F1 0.6086, macro-F1 0.5841, `new_calls_this_run: 0`; identical to the logged file (no diff).
    - Command: `python -m src.llm.run iterate --model claude --prompt v2 --batch-size 10 --max-cost 0.01 | tee data/processed/llm_rebuild_claude_v2_n10.txt`
  - Gemini v3: micro-F1 0.6444, macro-F1 0.6118; the only difference from the logged file is `new_calls_this_run` (354 in the original run, 0 from cache), as expected.
    - Command: `python -m src.llm.run iterate --model gemini --prompt v3 --batch-size 10 --max-cost 0.01 | tee data/processed/llm_rebuild_gemini_v3_n10.txt`

### Problems hit and how we solved them
- See the three review findings above.

### Surprises in the data or results
None.

### Resume-worthy
none

---

## 2026-09-26: Step 3ac, v4 gate: dense schema rejected by both providers; v4 not run

### What we built
Nothing new; ran the v4 gate smoke and `gate-v4`.

### Decisions made
- v4 is recorded as not runnable for both models, as pre-registered in 3aa and Rule E: a provider that rejects the dense schema excludes that model, and Gemini excluded means no v4 for either model. The gate printed "neither: Gemini failed the smoke, so no v4 for either model".
- Incumbents stand: Claude v2, Gemini v3. Iteration on prompt versions ends here (4 of the 5 allowed versions used, v4 unrunnable).

### Numbers measured
- Claude v4 smoke: all 3 calls rejected with `400 invalid_request_error: The compiled grammar is too large, which would cause performance issues. Simplify your tool schemas or reduce the number of strict tools.` (request ids req_011CfSrGpScgtNU5W6m94aDt, req_011CfSrGu8eJmpkdXWeibj33, req_011CfSrGzFidJXctp8hMYKWQ). The dense schema has 33 required properties per target, 330 per 10-target call.
  - Command: `python -m src.llm.run iterate --model claude --prompt v4 --batch-size 10 --limit 3 --max-cost 1`
- Gemini v4 smoke: all 3 calls rejected with `400 INVALID_ARGUMENT: Request contains an invalid argument.` (no further detail; the schema size is the likely cause, not confirmed).
  - Command: `python -m src.llm.run iterate --model gemini --prompt v4 --batch-size 10 --limit 3 --max-cost 1`
- `gate-v4`: both models "smoke FAIL, 0 of 3 smoke records"; projections NaN (no smoke records to measure); N=1 upper bound 2,658 calls per model (segments of the 12 largest iteration contracts); spent $17.52; branch "neither".
  - Command: `python -m src.llm.run gate-v4 | tee data/processed/llm_gate_v4.txt`
- Spend unchanged: rejected requests are not billed and never reached the ledger (no v4 ledger entries).

### Problems hit and how we solved them
- The dense schema exceeds what both structured-output implementations accept. Not worked around: a different dense encoding would be a new, post-hoc version, not the pre-registered v4.

### Surprises in the data or results
- Both providers reject a schema of 330 required numeric properties per call, while v2 and v3's keyed sparse schema (10 required arrays over a 33-label enum) is accepted.

### Resume-worthy
none

---

## 2026-09-26: Step 3ad, N=1 batch-size check designed and drawn (before any N=1 call)

### What we built
- `src/llm/run.py` `_messages`: retrieved examples now come from the whole window (`call.texts`) rather than only the call's targets. At N=10 every window segment is a target, so every N=10 request is unchanged; at N=1 the example block equals the N=10 call's block for the same window.
- `src/llm/windows.py` `n1_half_contracts`: the seeded half of the iteration contracts, rounded up; whole contracts, unstratified; `np.random.default_rng([config.SEED, crc32(b"n1-half")])`.
- `src/llm/run.py`: `n1-sample` (saves the draw to `data/processed/llm_n1_contracts.csv`, refuses a differing saved file); `iterate --subset n1-half` (batch size 1 only, no `--rerun` or `--limit`, refuses unless the saved draw equals the seeded one, no casebook calls, output `{model}_{prompt}-n1half_n1.parquet`, cache namespace unchanged); `compare --restrict-b-to-a` (restricts B to A's segments, refuses if any are missing); `config.LLM_N1_CONTRACTS`.
- 6 tests (draw determinism and shape; window-level examples leave N=10 unchanged and match at N=1; subset calls match the full-sample N=1 calls and the N=10 windows; refusals for other batch sizes, `--rerun`, `--limit`; refusals for a missing or differing saved draw; `restrict_to`).
- Plan review: three rounds (`docs/reviews/2026-09-26-3ad-r1.md` to `-r3.md`); rounds 1 and 2 "approve with changes", round 3 "approve".

### Decisions made
- The check follows the pre-registered design (docs/plan.md:77; adopted for the N=1 check in 3u): a seeded half of the iteration contracts, rounded up, whole contracts, unstratified, on each model's prompt to be frozen (Claude v2, Gemini v3); the N=10 side is restricted to the same contracts so the pair is matched.
- Retrieved examples at N=1 are chosen for the whole window, so for Gemini v3 the example block is identical to N=10's and only the number of targets per call varies (3a's design). v3's examples paragraph says the examples "resemble the targets"; at N=1 they are chosen for the whole window, which is what each target sees at N=10.
  - Alternative considered: per-target examples at N=1.
  - Why rejected: Gemini's N=1 calls would show 2 examples against up to 20 at N=10, changing batch size and example count together.
- Reading rule (docs/plan.md:90, 3f), restated before any N=1 output: validation, test and shift run at N=10 whatever the check shows. If N=1 beats N=10 (paired unstratified contract bootstrap, 95% interval excluding zero, micro-F1), the gain is reported as a measured accuracy and cost trade-off on validation, not acted on.
- Caveats fixed now: reduced power (12 contracts); the N=10 runs (Claude v2 2026-09-25, Gemini v3 2026-09-26) and the N=1 runs are not contemporaneous; healthy run-to-run variance is not in the interval (the bootstrap resamples contracts, not reruns).
- Cost caps: `--max-cost 18` (Claude) and `--max-cost 10` (Gemini) stand. Re-projected from the drawn count (arithmetic, not measured): Claude about $0.0058 per call, up to about $0.0071 if none of each call's roughly 135 fixed output tokens is shared at N=1, so about $8.5 and at most about $10.4 for 1,467 calls; Gemini about $0.0031 per call (slightly high), about $4.5. The checkpoint has no N=1 history and uses the offline estimate, so `--max-cost` is the real guard.

### Numbers measured
- Tests: 136 passed. Command: `pytest tests -v`
- Guarded rebuilds before any N=1 run (no paid calls, spend $17.52): Claude v2 micro-F1 0.6086, macro-F1 0.5841, identical to the logged file; Gemini v3 micro-F1 0.6444, macro-F1 0.6118, `new_calls_this_run: 0` (the window-level change left every v3 N=10 request unchanged), the only diff against the logged file being `new_calls_this_run` 354 against 0.
  - Commands: `python -m src.llm.run iterate --model claude --prompt v2 --batch-size 10 --max-cost 0.01 | tee data/processed/llm_rebuild2_claude_v2_n10.txt`; the Gemini v3 equivalent to `llm_rebuild2_gemini_v3_n10.txt`.
- The draw: 12 of 23 iteration contracts, 1,467 segments (N=1 calls per model): 56 Collaboration/Cooperation (156), 91 Consulting (81), 93 Sponsorship (47), 99 Maintenance (31), 140 Development (139), 287 Marketing (191), 291 License (24), 300 Distributor (154), 307 Outsourcing (295), 335 Strategic Alliance (284), 368 Non-Compete/No-Solicit/Non-Disparagement (26), 438 Service (39).
  - Command: `python -m src.llm.run n1-sample | tee data/processed/llm_n1_sample.txt`
  - File: `data/processed/llm_n1_contracts.csv`

### Problems hit and how we solved them
- Code review (`scripts/review.sh`): the half-draw test compared against a hardcoded seed 7, which would fail if `config.SEED` were 7; it now uses `config.SEED + 1`. Optional simplification taken: `iterate --subset n1-half` no longer loads the casebook it discards.

### Surprises in the data or results
None.

### Resume-worthy
none

## 2026-09-27: Step 3ae, N=1 batch-size check results (validation only; reported, not acted on)

### What we built
Nothing new. The N=1 runs used the Step 3ad code (commit 0d02646).

### Decisions made
- Batch size stays at 10 for the freeze, validation, test and shift, as pre-registered (docs/plan.md:90, 3f). N=1 did not beat N=10 for either model; the point estimates favor N=10, but neither interval excludes zero.

### Numbers measured
- Claude v2, N=1 against N=10 on the 12 drawn contracts (1,467 segments; unstratified paired contract bootstrap, 2,000 resamples, seed 42, stream "iteration"):
  - micro-F1: N=1 0.6100, N=10 0.6364, difference -0.0264 [-0.0561, +0.0052]
  - macro-F1 (reported only): N=1 0.5820, N=10 0.5990, difference -0.0170 [-0.0432, +0.0474]
  - Command: `python -m src.llm.run compare --model claude --a v2-n1half:1 --b v2:10 --restrict-b-to-a`
  - File: `data/eval/llm_selection/claude_v2-n1halfn1_vs_v2n10.json`
- Gemini v3, same design:
  - micro-F1: N=1 0.6680, N=10 0.6876, difference -0.0197 [-0.0486, +0.0080]
  - macro-F1 (reported only): N=1 0.6173, N=10 0.6375, difference -0.0203 [-0.0448, +0.0478]
  - Command: `python -m src.llm.run compare --model gemini --a v3-n1half:1 --b v3:10 --restrict-b-to-a`
  - File: `data/eval/llm_selection/gemini_v3-n1halfn1_vs_v3n10.json`
- Claude v2 N=1 run: 1,467 calls, 0 parse retries, 27 transport retries; tokens cache_creation 512,080, cache_read 4,563,740, input 2,488,544, output 35,900, thinking blocks 0; cost $7.529 ($5.1323 per 1,000 segments); latency per call median 1,394 ms, p95 1,938 ms (one target per call, full window context). Record window 2026-09-27T01:50:38 to 07:01:17 UTC. Health 0 of 1,467 below floor; empty-set share 0.7055; mean labels listed 0.3940; parse-failed segments 0. Checkpoint before: spent $17.52, projected $9.17 (offline estimate).
  - Command: `python -m src.llm.run iterate --model claude --prompt v2 --batch-size 1 --subset n1-half --max-cost 18`
  - File: `data/processed/llm_iter_claude_v2-n1half_n1.txt`
- Gemini v3 N=1 run: 1,467 calls, 0 parse retries, 599 transport retries; tokens prompt 7,531,335, cached 132,374, candidates 39,271, thoughts 0; cost $5.7064 ($3.8899 per 1,000 segments); latency per call median 2,757 ms, p95 9,011 ms (one target per call, full window context). Record window 2026-09-27T01:54:50 to 07:41:15 UTC. Health 0 of 1,467 below floor; empty-set share 0.7873; mean labels listed 0.2693; parse-failed segments 0. Checkpoint before the first attempt projected $8.46 (offline estimate); before the resume, spent $30.75.
  - Command: the Gemini equivalent with `--prompt v3 --max-cost 10`, then the same command again to resume
  - Files: `data/processed/llm_iter_gemini_v3-n1half_n1.txt` (first attempt), `data/processed/llm_iter_gemini_v3-n1half_n1_resume.txt` (resume and final metrics)
- For reference, the N=10 iteration runs over all 23 iteration contracts (not restricted to the 12): Claude v2 $0.7289 per 1,000 segments, latency per call median 2,203 ms (227 ms per segment, call-amortized); Gemini v3 $0.366 per 1,000 segments, latency per call median 3,475 ms (357 ms per segment, call-amortized).
  - Files: `data/processed/llm_iter_claude_v2_n10.txt`, `data/processed/llm_iter_gemini_v3_n10.txt`

### Problems hit and how we solved them
- Gemini's first N=1 run finished 1,466 of 1,467 calls; `c300_w7_n1_300_79` returned 503 "high demand" on all 8 attempts. The resume sent only that call (`new_calls_this_run: 1`); the other 1,466 came from cache.

### Surprises in the data or results
- Both models score lower at N=1 than at N=10 on the same windows, with the same context and, for Gemini, the same examples. The intervals include zero, so this is a direction, not a finding. Claude at N=1 lists more labels per segment (0.3940) and has a higher none false-positive rate (0.1032) than its full N=10 iteration run (0.3160 and 0.0594); those N=10 figures cover all 23 contracts, so this is indicative only.

### Caveats
- Reduced power: 12 contracts.
- Not contemporaneous: the N=10 runs are from 2026-09-25 (Claude v2) and 2026-09-26 (Gemini v3); the N=1 runs are from 2026-09-27.
- The contract bootstrap resamples contracts, not reruns, so healthy run-to-run variance is not in the intervals.
- The N=10 cost and latency figures above cover all 23 iteration contracts, not the 12.

### Resume-worthy
- Measured the batch-size trade-off on matched windows: one target per call cost about 7 times (Claude) and 11 times (Gemini) as much per segment as ten targets per call, with no accuracy gain.

## 2026-09-27: Step 3af, validation health rule pre-registered and placed (before any full-validation call)

### What we built
- `src/llm/run.py`:
  - `val_state` and a new `cmd_val`: the run-health rule applied to full validation, reusing `record_health` and the held-out helpers, renamed `split_namespace` and `split_health` now that both validation and held-out runs use them, with split `"val"`; state in `models/<model>/val_run.json`, kept apart from `heldout_run.json` and its touch-once guard. An invalid run is written to `<model>_val_invalid.parquet` and exits with the redo command; `val --redo-invalid` redoes it once in namespace `<version>-redo1`. The prediction file notes carry the cache namespace and health status.
  - `cmd_thresholds` refuses unless `val_run.json` records a healthy validation run or a completed redo.
  - `--redo-invalid` is accepted by `val` as well as `heldout`.
- `src/config.py`: the `LLM_HEALTH_MAX_SHARE` comment covers validation.
- `tests/test_llm.py`: the thresholds gate (refuses with no state and with an invalid, unredone run; passes with health or a redo); `cmd_val` at command level with the API calls stubbed (an unhealthy run writes the `_invalid` file, records the state and refuses a rerun without the flag; the redo runs in `v2-redo1` and records `redone`; `--redo-invalid` without an invalid run refuses before any call; a healthy run records `health`).

### Decisions made
- The run-health rule (3n) extends to full validation, decided 2026-09-27 before any full-validation output. Rule B thresholds are tuned on validation and applied to test and shift, so an unhealthy validation run would carry into both held-out sets.
  - Rule: more than 5% of calls listing any label below the 0.1 floor declares the validation run invalid for infrastructure reasons; it is redone once in a fresh namespace, with every validation window sent again (no cache reuse); the redo stands, and if it also exceeds 5% it is reported as unreliable for infrastructure reasons, with no further reruns.
  - Denominator: all calls in the validation run, including up to 357 calls reused from cache in namespace `<version>` (345 iteration windows plus 12 casebook windows). This is the literal 3n metric.
  - Descriptive only, triggers nothing: the below-floor share over calls outside the 23 iteration contracts (the 12 cached casebook windows are among them).
  - Alternatives considered: health reported only, as before; or stop and decide if validation exceeds 5%.
  - Why rejected: the first leaves thresholds exposed to a known failure mode; the second decides after seeing the run.
  - A redo costs about one full validation run.
- Freeze and remaining order unchanged: Claude v2 and Gemini v3 at N=10; full validation; Rule B thresholds; repeat check; held-out once per model. The held-out run starts only after the frozen prompts, validation and thresholds are committed.

### Numbers measured
- Tests, final: 141 passed, 5 warnings ("Mean of empty slice" in `score`, from the stubbed `cmd_val` tests, whose synthetic segments carry no gold labels). Command: `pytest tests -v`
- Code review, third round: "No findings." Simplifications: none. Command: `scripts/review.sh HEAD src tests`
- Tests after the first review round: 140 passed, 5 warnings (same source). Command: `pytest tests -v`
- Tests before the review fixes: 139 passed, 3 warnings ("Mean of empty slice" in `score`, raised by the two stubbed `cmd_val` tests, whose synthetic segments carry no gold labels). Command: `pytest tests -v`

### Problems hit and how we solved them
- Code review (`scripts/review.sh`), two findings, both fixed:
  - `val_run.json` was not bound to the frozen prompt and was written before the prediction file, so after a forced refreeze, or a failed write, `thresholds` could tune on an older validation file. The state now carries the frozen prompt hash (a different hash starts a fresh state), it is written after the prediction file, and `thresholds` refuses unless both the state and the file's `model_version` carry the frozen hash.
  - `thresholds` rewrote the validation file without its health and cache-namespace notes, so a file tuned after a redo would lose the record of it. It now keeps the existing notes and changes only `thresholds`.
  - Optional simplification taken: `heldout_health` renamed `split_health`, and `heldout_namespace` renamed `split_namespace` for the same reason; no behavior change.
- Code review, second round, one finding, fixed: the validation state was bound only to the prompt hash, so a forced refreeze of the same prompt with a different batch size, model id, effort or max tokens would let `thresholds` accept the old validation file. The state now carries `freeze_id`, a hash of the prompt hash, batch size and pinned run settings; a different `freeze_id` starts a fresh state, and `thresholds` refuses unless the state's `freeze_id` matches the current freeze and the file's `model_version` carries the frozen prompt hash.
- Two simplifications deferred from the 3ab review, applied now (no behavior change): `project` no longer carries its own default of 357 iteration calls, which duplicated `V4_ITERATION_CALLS` (both callers pass the count); `gate-v4` reads the v3 smoke records from the v3 iteration records it already loads instead of loading them a second time.

### Surprises in the data or results
None.

### Resume-worthy
none

## 2026-09-27: Step 3ag, frozen prompts, full validation, Rule B thresholds and repeat check (before any held-out call)

### What we built
Nothing new. The runs used the Step 3af code (commit 2ee1208).

### Decisions made
- Frozen for the held-out run: Claude v2 at batch size 10 (prompt hash dc2236da8a44), Gemini v3 at batch size 10 (prompt hash 8ec29d0ea6ca). Rule B thresholds as tuned below. Nothing is changed after this entry; test and shift run once per model.
- Both validation runs are healthy under the 3af rule, so no redo.

### Numbers measured
- Freeze: `python -m src.llm.run freeze --model claude --prompt v2 --batch-size 10` and `--model gemini --prompt v3`; files `data/processed/llm_freeze_{claude,gemini}.txt`, `models/{claude,gemini}/prompt.json`. Freeze ids in `val_run.json`: Claude 9baad05c8c4f, Gemini 5d5b68a618e6.
- Full validation, threshold 0.5 (97 contracts, 11,656 segments, 1,212 calls, 855 new):
  - Claude v2: micro-F1 0.6286, macro-F1 0.5989, macro-AP sparse 0.5764, none FP 0.0498, parse failures 0.0. 0 parse retries, 0 transport retries; latency per call median 2,115 ms, p95 3,516 ms (220 ms per segment, call-amortized). Health 0 of 1,212 below floor (descriptive share outside the iteration contracts 0.0000); empty-set share 0.7611; mean labels listed 0.3165. Checkpoint projected $6.07 for the new calls. Record window 2026-09-25T17:18:10 to 2026-09-27T09:14:44 UTC.
  - Gemini v3: micro-F1 0.6746, macro-F1 0.6455, macro-AP sparse 0.6017, none FP 0.0500, parse failures 0.0. 0 parse retries, 184 transport retries; latency per call median 1,416 ms, p95 6,435 ms (147 ms per segment). Health 0 of 1,212 below floor (outside the iteration contracts 0.0000); empty-set share 0.8295; mean labels listed 0.2185. Checkpoint projected $3.06. Record window 2026-09-26T16:55:35 to 2026-09-27T09:16:20 UTC.
  - Spend: $30.75 before validation, $38.83 after (both runs, $8.08).
  - Commands: `python -m src.llm.run val --model claude --max-cost 15`, `--model gemini --max-cost 8`; files `data/processed/llm_val_{claude,gemini}.txt`, `data/predictions/{claude,gemini}_val.parquet`.
- Rule B thresholds (tuned on validation, so these validation figures are optimistic):
  - Pooled labels (5, as pre-registered): Joint Ip Ownership, Most Favored Nation, No-Solicit Of Customers, Non-Disparagement, Third Party Beneficiary. Pooled threshold: Claude 0.61, Gemini 0.91.
  - Claude v2 with Rule B: micro-F1 0.6825, macro-F1 0.6322, none FP 0.0306.
  - Gemini v3 with Rule B: micro-F1 0.7117, macro-F1 0.6795, none FP 0.0346.
  - Per-class thresholds (28 labels each): Claude from 0.3 to 0.81, Gemini from 0.2 to 0.86; above 0.5 for 19 of 28 Gemini labels and 11 of 28 Claude labels, suggesting Gemini's stated confidences run high relative to its precision at 0.5. Full lists in the files.
  - Commands: `python -m src.llm.run thresholds --model claude` and `--model gemini`; files `data/processed/llm_thresholds_{claude,gemini}.txt`, `models/{claude,gemini}/thresholds.json`.
- Repeat check (first 30 iteration windows, 295 segments; the cached run plus 2 cache-bypassed runs; Rule B thresholds):
  - Claude v2: all-runs exact label-set agreement 0.9763; pairwise 0.9831, 0.9864, 0.9831; none-versus-some flip rate 0.0169, 0.0136, 0.0169; mean absolute confidence difference on labels listed in both 0.0518, 0.0567, 0.0638; per-label agreement 0.993 to 1.000; parse failures 0, 0, 0; health 0 below floor in each run. New spend $0.4571.
  - Gemini v3: all-runs exact agreement 1.0; every pairwise agreement 1.0; flip rate 0.0; confidence difference 0.0; parse failures 0; health 0 below floor in each run. New spend $0.2368.
  - Commands: `python -m src.llm.run repeat --model claude --max-cost 1` and `--model gemini`; files `data/processed/llm_repeat_{claude,gemini}.txt`, `data/eval/llm_repeat_{claude,gemini}.json`.
- Spend after the repeat check: about $39.52 ($39.28 before Gemini's repeat plus $0.2368).

### Problems hit and how we solved them
None.

### Surprises in the data or results
- Gemini's three runs are identical to the character. A read-only check of the cache found the raw response text identical for all 30 windows across the three namespaces, from separate calls (the original on 2026-09-26 at 20:07 UTC, the repeats on 2026-09-27 at 09:34 and 09:34 UTC, each billed). With `seed=42` (3a, best effort only) Gemini behaved deterministically for these inputs; Claude, which takes no seed or temperature, varied on about 2.4% of segments. Gemini's zero is measured on 30 windows and is not a guarantee of determinism under other load or model updates.

### Caveats
- Full validation includes the 23 iteration contracts used for prompt selection, so it is optimistic even at 0.5; with Rule B thresholds tuned on it, more so.
- Validation records span two periods: the reused iteration calls (2026-09-25 for Claude, 2026-09-26 for Gemini) and the new calls (2026-09-27).
- The repeat check's first run is the cached iteration run, so its comparison with the two new runs also spans a day or two.

### Resume-worthy
- Measured LLM run-to-run variation directly: three runs of the frozen prompts on the same windows gave 97.6% exact label-set agreement for Claude (no sampling control available) and 100% for Gemini with a fixed seed.

## 2026-09-27: Step 3ah, one-time held-out run and evaluation of Claude v2 and Gemini v3 (Step 3 complete)

### What we built
Nothing new. The held-out run used the frozen prompts and Rule B thresholds committed in 3ag; `src/evaluate.py` unchanged.

### Decisions made
None. Everything was frozen before this run. Test and shift were each run once per model; neither held-out marker was forced.

### Numbers measured
- Held-out run (N=10, frozen prompts, Rule B thresholds):
  - Claude v2, test: 985 calls, 0 parse retries, 0 transport retries, 1 thinking block; cost $6.4095 ($0.6835 per 1,000 segments); latency per call median 2,017 ms, p95 3,445 ms. Health 1 of 985 below floor (0.10%), ok; parse-failed segments 0. Record window 2026-09-27T09:52:47 to 10:12:26 UTC.
  - Claude v2, shift: 470 calls, 0 retries, 4 thinking blocks; cost $3.2500 ($0.7090 per 1,000); latency median 2,171 ms, p95 3,860 ms. Health 1 of 470 below floor (0.21%), ok; parse-failed segments 0. Window 10:12:28 to 10:21:51 UTC.
  - Gemini v3, test: 985 calls, 0 parse retries, 1 transport retry; cost $3.0320 ($0.3233 per 1,000); latency median 1,242 ms, p95 1,844 ms. Health 0 below floor, ok; parse-failed segments 0. Window 09:54:40 to 10:14:22 UTC.
  - Gemini v3, shift: 470 calls, 1 parse retry, 0 transport retries; cost $1.4930 ($0.3257 per 1,000); latency median 1,394 ms, p95 3,429 ms. Health 0 below floor, ok; 2 unreadable attempts; parse-failed segments 10 (one call, below). Window 10:14:24 to 10:23:49 UTC.
  - Checkpoint projections: Claude $9.50, Gemini $4.77; spend before $39.52, about $53.70 after.
  - Commands: `python -m src.llm.run heldout --model claude --max-cost 15`, `--model gemini --max-cost 8`; files `data/processed/llm_heldout_{claude,gemini}.txt`, `data/predictions/{claude,gemini}_{test,shift}.parquet`, `models/{claude,gemini}/heldout_run.json`.
- Evaluation (2,000 contract-level bootstrap resamples, stratified by type, percentile 95% intervals, seed 42; sparse scores, so macro-AP is a lower bound):
  - Claude v2, test, Rule A (26 labels): macro-F1 0.6754 [0.6476, 0.7019], micro-F1 0.7156 [0.6920, 0.7404], macro-AP 0.6489 [0.6213, 0.6870], none FP 0.0304 [0.0261, 0.0352], parse failures 0.
  - Claude v2, test, all 33: macro-F1 0.6440 [0.6080, 0.6746], micro-F1 0.7060 [0.6837, 0.7306].
  - Claude v2, shift, Rule C (17): macro-F1 0.5246 [0.4749, 0.5853], micro-F1 0.5688 [0.5254, 0.6224], none FP 0.0521 [0.0392, 0.0649]. Franchise Rule C macro-F1 0.4988 [0.4658, 0.5693]; Transportation Rule C (16) 0.4744 [0.4122, 0.6025].
  - Claude v2, test minus shift, Rule C: macro-F1 +0.1787 [+0.1109, +0.2366], micro-F1 +0.1666 [+0.1081, +0.2172].
  - Gemini v3, test, Rule A: macro-F1 0.7237 [0.6997, 0.7455], micro-F1 0.7506 [0.7273, 0.7757], macro-AP 0.6840 [0.6590, 0.7196], none FP 0.0315 [0.0260, 0.0380], parse failures 0.
  - Gemini v3, test, all 33: macro-F1 0.6804 [0.6470, 0.7056], micro-F1 0.7412 [0.7181, 0.7667].
  - Gemini v3, shift, Rule C: macro-F1 0.5753 [0.5349, 0.6278], micro-F1 0.5843 [0.5453, 0.6364], none FP 0.0497 [0.0379, 0.0613], parse-failure rate 0.0022 [0.0000, 0.0073]. Franchise Rule C macro-F1 0.5642 [0.5371, 0.6293]; Transportation Rule C 0.5178 [0.4313, 0.6453].
  - Gemini v3, test minus shift, Rule C: macro-F1 +0.1580 [+0.1006, +0.2035], micro-F1 +0.1775 [+0.1213, +0.2225].
  - Weakest main-table test labels: Volume Restriction (Claude F1 0.118, Gemini 0.065), Minimum Commitment (0.370, 0.531), Post-Termination Services (0.404, 0.453). Strongest: Governing Law (0.983, 0.989), Renewal Term (0.944, 0.958), Insurance (0.903, 0.907).
  - Largest shift failures (Rule C): Volume Restriction (Claude 0.062, Gemini 0.000), Minimum Commitment (0.257, 0.342), Post-Termination Services (0.190, 0.371).
  - Calibration on test: pooled ECE Claude 0.0021 [0.0018, 0.0024], Gemini 0.0022 [0.0019, 0.0025]. In the top bins Gemini overstates: 0.8 to 0.9 has mean predicted 0.8365 against observed 0.4713 (401 pairs), 0.7 to 0.8 has 0.7385 against 0.3248; Claude's corresponding bins are 0.8314 against 0.8137 and 0.7029 against 0.6310.
  - Commands: `python -m src.evaluate model claude | tee data/processed/eval_claude.txt` and the Gemini equivalent; files `data/eval/{claude,gemini}.json`.
- For reference only, the baseline's held-out point estimates (Step 2, BUILD_LOG above): test Rule A macro-F1 0.6311, micro-F1 0.6659; shift Rule C macro-F1 0.4740, micro-F1 0.5027. Paired comparisons with intervals are Step 4b; no difference between models is claimed here.

### Problems hit and how we solved them
- Gemini refused one shift window: contract 130, window 5 (segments 130_50 to 130_59). Both attempts returned finish reason `refusal` with 0 output tokens in under 200 ms (read-only check of the cached record). Under the rules fixed in 3a and Rule D, a refusal is an invalid response; after its one retry the 10 segments are empty predictions with `parse_failure=True`, counted as misses for F1, excluded from the none false-positive rate, and reported in the parse-failure rate (shift 0.0022, Transportation 0.0053).

### Surprises in the data or results
- Pooled ECE is near zero for both models because about 99% of segment-label pairs sit in the [0, 0.1) bin (Claude 306,360 and Gemini 307,333 of 309,474) (sparse output, unlisted labels at 0). It hides Gemini's overconfidence above 0.7, visible in the reliability table; Gemini's Rule B thresholds (19 of 28 above 0.5, 3ag) are consistent with it.
- Both LLMs lose about 0.16 to 0.18 F1 from test to shift (Rule C), with intervals excluding zero.

### Caveats
- Possible training-data contamination (docs/plan.md Limitations): CUAD has been public since 2021, so both models may have seen its contracts and labels; the shift set is part of the same release. This caveat goes next to every LLM score.
- Macro-AP is a sparse-score lower bound and is not comparable to the baseline's AP (Rule D).
- Test and shift were run on 2026-09-27; Rule B thresholds were tuned on validation records spanning 2026-09-25 to 2026-09-27.

### Resume-worthy
- Evaluated two frozen LLM classifiers (Claude Sonnet 5, Gemini 3.8 Flash) once on held-out and distribution-shifted contracts with contract-level bootstrap intervals: Gemini reached test Rule A micro-F1 0.7506 [0.7273, 0.7757] at about $0.32 per 1,000 segments, and both models lost 0.16 to 0.18 F1 on unseen contract types.

## 2026-09-27: Step 4b, pairwise comparison rules pre-registered and code placed (before any paired comparison)

### What we built
- `src/config.py`: `BOOTSTRAP_RESAMPLES_COMPARE = 10_000`, `COMPARE_PAIRS` (the three pre-registered pairs), `COMPARE_PRIMARY_SCOPES`, `COMPARE_PRIMARY_METRICS`, `COMPARE_FAMILY_SIZE = 12`.
- `src/evaluate.py`:
  - `Part` takes `n_resamples` (default 2,000, as in 4a) and `with_ap` (default on); `scope()` reports macro-AP only when AP was bootstrapped; `per_label` refuses a Part built without AP.
  - `paired_row`: the paired difference with its 95% interval, plus, for the primary rows, a Bonferroni-adjusted interval and a claim ("A higher", "B higher" or "none") from that interval.
  - `scope_verdict`: the per-scope verdict from the two co-primary claims, named with the models.
  - `compare`: 10,000 resamples, no AP, primary rows and verdicts printed first, secondary rows after; it refuses duplicate segment ids, files that disagree on contract, split, segment boundaries or true labels, and a model whose name or version differs between test and shift; the JSON carries both models' versions, `COMPARE_METHOD`, the family size and the verdicts; the self-check covers the adjusted bounds. Primary rows and verdicts exist only for the three pairs in `COMPARE_PAIRS` and for the self-comparison; any other pair, including a reversed one, gets secondary rows only.
- `src/report.py`: markdown tables for `docs/results.md` generated from `data/eval/{baseline,claude,gemini}.json` and the three cross-model compare files, read by name. It composes no claims, takes the family size from the compare JSON, escapes `|` inside table cells, shows the parse-failure rate per scope, marks macro-AP as a sparse lower bound only for models whose evaluation file records sparse scores, shows the share of calibration pairs in the lowest bin next to pooled ECE instead of asserting that bin dominates, refuses to render when the method, family size, adjusted level, scope list or calibration bins differ between files, and refuses to render when a compare file's model versions differ from the model evaluation files.
- `tests/test_evaluate.py`: `paired_row` (primary rows only, adjusted interval containing the 95% one, the three claims, exact zeros on identical samples); `scope_verdict`; `Part` defaults and the AP switch; `compare` on toy prediction files (4 primary rows, 2 verdicts, no AP rows, no NaN, self-comparison all zero, a reversed pair with no primary rows or verdicts, model versions recorded), `compare` refusing mixed names or versions, mismatched true labels or boundaries, and duplicate segment ids, and the report's comparison table and version check built from it.

### Decisions made
Fixed 2026-09-27, before any paired interval was computed. Each model's marginal test and shift results (4a, 3ah) were already known when these rules were set.
- Micro-F1 and macro-F1 under Rule B thresholds are co-primary (Rule D named F1 without choosing between them).
- Primary family: 3 pairs (Claude minus baseline, Gemini minus baseline, Gemini minus Claude) x 2 scopes (test Rule A, shift Rule C) x 2 metrics = 12 comparisons. Each gets a Bonferroni-adjusted percentile interval at 1 - 0.05/12 (99.583%); a difference is claimed only if that interval excludes zero.
  - Alternatives considered: unadjusted 95% intervals with the number of comparisons stated; Holm on bootstrap p-values.
  - Why rejected: the first leaves 12 chances at a false claim; the second needs p-values that percentile intervals do not give directly.
- Verdicts are per scope, never across test and shift (different contract populations): "A higher on both co-primary metrics" only when micro and macro adjusted intervals both exclude zero in the same direction; otherwise stated per metric.
- The family covers cross-model comparisons only. Within-model test minus shift intervals (4a, 3ah) stay at 95%.
- Secondary, unadjusted 95%, reported without claims: test all labels and Rule C; shift all labels, Franchise, Transportation; none false-positive rate; parse-failure rate.
- Macro-AP is not compared. Under Rule D no AP difference can support a claim (LLM AP is a sparse-score lower bound, and the baseline's AP is not comparable to it), and bootstrapping AP at 10,000 resamples would take about 2.6 million sklearn calls per compare. Each model's marginal macro-AP stays in its own evaluation file, LLM values labelled as sparse lower bounds.
- Paired comparisons use 10,000 resamples, a change to the 4a decision of 2,000 for this use only: at 99.583% each tail holds 0.208% of resamples, about 4 of 2,000 against about 21 of 10,000. Marginal intervals stay at 2,000. A and B share identical resamples (same contracts, stream, seed and count).

### Numbers measured
- Tests: 146 passed. Command: `pytest tests -v`
- `data/eval/baseline.json` regenerated (`python -m src.evaluate model baseline`, printout in `data/processed/eval_baseline_rerun.txt`): the git diff against the 4a file is 61 lines added, 0 removed, so every 4a value is unchanged. The additions are `sparse_scores: false` and `parse_failure_rate` in all 9 scopes and in test minus shift, each 0.0 [0.0, 0.0].

### Problems hit and how we solved them
- Code review found twenty issues over seven rounds; sixteen were fixed, two in part, before any compare run: `compare` gave primary rows and claims to any pair, not only the three pre-registered ones; the report's rows carry keys such as `test | Rule A | micro_f1`, whose unescaped `|` split the markdown cells; the report printed the configured family size instead of the one saved in the compare JSON; compare files recorded no model versions, so a stale comparison could be reported beside regenerated model results; the scope tables left out the parse-failure rate (Gemini has parse failures on shift); pairing checked segment ids but not contract, split or true labels; the saved version came from the test file only and was not checked to be uniform; the report took the family size and adjusted level from the first compare file only, labelled every non-baseline macro-AP as sparse without reading the sparse-score flag, and asserted that the lowest calibration bin dominates pooled ECE without deriving it. The same one-file assumption was then fixed where the review had not flagged it: the scope list, method strings and calibration bin names are now checked across all files, and the label count is shown per model. Pairing now also checks segment boundaries, segment-id uniqueness and that every row belongs to the split loaded; the report's interval headings come from the configured level and rendering stops unless every method string states it. `evaluate model` now stops unless the test and shift files share one model version, since the version it records, and the report checks, came from the test file alone.
- In part: that each file's `model_name` should equal the requested model name. The baseline files carry `tfidf-ovr-logreg`, not `baseline`, and the file path already names the model; `compare` instead requires one name per model across test and shift. Raised again in a later round and rejected for the same reason.
- Rejected: that two requested models must have distinct name and version. The only way two names could share an identity is a prediction file copied under another name; `compare` checks that files are paired, not that the files were produced by the right pipeline, and the self-comparison relies on one identity on both sides.
- Rejected: that `compare` breaks the one-touch test rule. It reads the prediction files written by the single test and shift run of each model; no model is run again and nothing is tuned on the result, and the comparison rules are committed before any compare run.
- `data/eval/baseline.json` dates from 4a, before the harness gained the parse-failure rate and the sparse-score flag (29e1eba), so the report cannot read it. It is regenerated from the unchanged baseline prediction files before any compare run, and every value in the 4a file is checked to be unchanged in the new one.

### Surprises in the data or results
None.

### Resume-worthy
none

## 2026-09-27: Step 4b, pairwise model comparisons and calibration across models (Step 4b complete)

### What we built
Nothing new. The runs used the code committed in 967d892. `docs/results.md` gained the setup, the LLM validation rows, the three-model test and shift tables, the model comparisons, calibration across models, LLM cost, latency and repeatability, the LLM validation error analysis, and an appendix with every paired difference. Its tables are copied from the generated `data/processed/results_tables.md`. `docs/plan.md` marks Steps 3 and 4b complete and corrects the Step 3 cap to $150 hard, $100 soft checkpoint.

### Decisions made
None. The comparison rules were fixed in the Step 4b pre-registration entry above, before any paired interval existed.

### Numbers measured
- Self-check at 10,000 resamples: every difference, 95% bound and adjusted bound exactly 0 (`python -m src.evaluate compare baseline baseline | tee data/processed/eval_compare_self_10k.txt`).
- Primary comparisons, A minus B: difference [95% CI] [99.583% adjusted CI], claim.
  - Claude minus baseline, test Rule A: macro-F1 +0.0443 [+0.0148, +0.0767] [+0.0004, +0.0919] Claude higher; micro-F1 +0.0496 [+0.0287, +0.0713] [+0.0180, +0.0819] Claude higher.
  - Claude minus baseline, shift Rule C: macro-F1 +0.0506 [+0.0010, +0.1003] [-0.0215, +0.1230] none; micro-F1 +0.0661 [+0.0223, +0.1118] [+0.0016, +0.1323] Claude higher.
  - Gemini minus baseline, test Rule A: macro-F1 +0.0926 [+0.0618, +0.1250] [+0.0466, +0.1432] Gemini higher; micro-F1 +0.0847 [+0.0600, +0.1091] [+0.0484, +0.1208] Gemini higher.
  - Gemini minus baseline, shift Rule C: macro-F1 +0.1013 [+0.0558, +0.1527] [+0.0365, +0.1736] Gemini higher; micro-F1 +0.0817 [+0.0373, +0.1267] [+0.0173, +0.1460] Gemini higher.
  - Gemini minus Claude, test Rule A: macro-F1 +0.0483 [+0.0305, +0.0655] [+0.0218, +0.0753] Gemini higher; micro-F1 +0.0350 [+0.0202, +0.0498] [+0.0140, +0.0571] Gemini higher.
  - Gemini minus Claude, shift Rule C: macro-F1 +0.0508 [+0.0184, +0.0838] [+0.0018, +0.0966] Gemini higher; micro-F1 +0.0155 [-0.0101, +0.0439] [-0.0203, +0.0577] none.
  - 10 of 12 claimed. Verdicts: on test Rule A, Claude over the baseline, Gemini over the baseline and Gemini over Claude on both co-primary metrics; on shift Rule C, Gemini over the baseline on both, and the other two pairs per metric (Claude over the baseline on micro-F1 only, Gemini over Claude on macro-F1 only).
  - Commands: `python -m src.evaluate compare claude baseline`, `compare gemini baseline`, `compare gemini claude`; files `data/processed/eval_compare_{claude_baseline,gemini_baseline,gemini_claude}.txt`, `data/eval/compare_*.json`.
- Notable secondary rows (95%, no claims): both LLMs have a higher none false-positive rate than the baseline on shift (Claude minus baseline +0.0181 [+0.0059, +0.0299], Gemini minus baseline +0.0157 [+0.0072, +0.0247]); Claude minus baseline on Transportation Rule C includes zero on both F1 metrics (macro +0.0453 [-0.0185, +0.1156], micro +0.0913 [-0.0055, +0.1750]).
- Calibration on test (`python -m src.report | tee data/processed/results_tables.md`): share of pairs in the [0.0, 0.1) bin 99.17% (baseline), 98.99% (Claude), 99.31% (Gemini). Gemini [0.7, 0.8) 0.7385 predicted against 0.3248 observed, [0.8, 0.9) 0.8365 against 0.4713; Claude [0.8, 0.9) 0.8314 against 0.8137, [0.9, 1.0] 0.9139 against 0.9513, [0.2, 0.3) 0.2000 against 0.0329; baseline [0.9, 1.0] 0.9753 against 0.7439.
- LLM validation error analysis (`data/eval/{claude,gemini}.json`): false negatives on segments with no label listed at all, 437 of 599 (Claude) and 358 of 514 (Gemini).

### Problems hit and how we solved them
None in the runs. The report and compare code went through seven code-review rounds before the commit (pre-registration entry above).

### Surprises in the data or results
- Claude's reliability-bin means fall on exact tenths (0.2000, 0.4000, 0.5000, 0.6000), consistent with rounded verbal confidences.
- Three claims rest on adjusted lower bounds within 0.002 of zero (Claude minus baseline test macro-F1 +0.0004 and shift micro-F1 +0.0016; Gemini minus Claude shift macro-F1 +0.0018). They meet the rule; with about 21 resamples in each adjusted tail they are reported as marginal.
- Claude trails the baseline on some test labels (descriptive, outside the family): Ip Ownership Assignment 0.4286 against 0.6349, Uncapped Liability 0.4490 against 0.6531, Post-Termination Services 0.4035 against 0.4973.

### Caveats
- Possible training-data contamination for both LLMs (docs/plan.md Limitations), stated next to every LLM table in `docs/results.md`.
- The comparison rules were fixed after each model's marginal results were known.
- LLM macro-AP is a sparse lower bound (Rule D) and was not compared.

### Resume-worthy
- Compared three contract clause classifiers with a pre-registered, Bonferroni-adjusted paired bootstrap (12 comparisons, 10,000 contract-level resamples): Gemini 3.8 Flash beat a TF-IDF baseline by +0.0847 micro-F1 on test and +0.0817 on unseen contract types, and beat Claude Sonnet 5 on test at under half the cost per segment.

## 2026-09-27: Step 5, drift checks pre-registered and code placed (before any drift statistic is computed)

### What we built
- `src/drift.py`: unlabeled drift checks on batches of 5 contracts.
  - `calibrate` builds a validation-only null and writes `models/drift/reference.json` with a `freeze_id`.
  - `evaluate` scores test and shift once against it and writes `data/eval/drift.json`. It refuses:
    - without the reference, or on an edited reference;
    - on any model-version, vocabulary-version or bin-edge mismatch;
    - on settings (calibration, evaluation and bootstrap constants) that differ from the reference's;
    - when the baseline artifacts do not hash to the declared baseline version;
    - when a prediction file's contracts differ from the canonical split;
    - on validation prediction files or segments whose SHA-256 differs from calibration;
    - on rows from another split;
    - on a rerun without `--force` (recorded as `forced` in the output).
  - `drift.json` records SHA-256 hashes of every prediction file and the segments file it read.
- `src/config.py`: `DRIFT_*` constants.
- `pyproject.toml`: `scipy` declared (imported directly for sparse matrices; previously only a transitive dependency).
- `src/report.py`: `drift_tables`, rendered when `data/eval/drift.json` exists; it refuses if the drift file's model versions differ from the model evaluation files.
- `tests/test_drift.py`:
  - PSI and Jensen-Shannon against hand-computed values;
  - unigram and OOV counts;
  - the weight-matrix statistics against a direct computation;
  - batch draws; leave-one-out p-values; tie-safe thresholds;
  - `calibrate` using validation only;
  - `evaluate` and its refusals; the NaN policy; the report tables.
  - All run on toy files and never touch the real reference or results.

### Decisions made
Fixed 2026-09-27, before any drift statistic was computed on any split. Every model's test and shift performance was already known (4a, 3ah, 4b); no drift statistic was.
- **Monitoring unit: a batch of 5 contracts.**
- **Reference: the 97 validation contracts.**
  - Validation prediction files at Rule B thresholds for the baseline, Claude v2 and Gemini v3.
  - The frozen baseline TF-IDF vocabulary (fitted on train; version 9692b04f03fb).
- **Input statistics (model-free):**
  - OOV unigram rate minus the reference rate (one-sided);
  - 1 minus the cosine of summed TF-IDF vectors;
  - PSI of segment lengths (10 bins at validation deciles).
- **Model statistics, per model:**
  - Jensen-Shannon distance of predicted-positive counts over the 33 labels;
  - absolute difference in the share of parsed segments predicted none;
  - PSI of the per-segment maximum score (inner edges 0.05, 0.15, ..., 0.95).
- **NaN policy.** A zero denominator or an empty histogram gives NaN, a p-value of 1 and no alarm, and is counted.
- **Parse failures** are an uncalibrated operational counter (validation has none).
- **Null and thresholds.**
  - 2,000 batches of 5 validation contracts, each against the other 92.
  - p-values are leave-one-out within the null.
  - Alarm groups are each statistic alone and four families (input, baseline, Claude, Gemini), each scored by the minimum p over its statistics.
  - A group's threshold is the largest attained null score whose null share at or below it is at most 1%, so the null alarm rate is at most 1% with ties.
  - If `calibrate` reports a rate above 1%, that is a code bug and is fixed in code; the rule does not change.
- **Evaluation.**
  - Sets: test (false-alarm rate), shift, Franchise and Transportation, with 1,000 point batches per set.
  - Intervals come from 10,000 contract-level bootstrap resamples within each set (stratified by type) x 100 batches each. That leaves about 31 resamples per 99.375% tail.
  - The reference and thresholds are held fixed, so the intervals cover sampling of the monitored contracts only.
- **Primary reading rule: 4 families x 2 shift types = 8 cells.** A family detects a type when the lower bound of its detection-rate interval at 1 - 0.05/8 = 99.375% exceeds the upper bound of the same family's 99.375% interval on test.
- **Known reasons validation and test differ for the model families:**
  - Rule B thresholds were tuned on validation, so its label mix and none share are in-sample.
  - LLM validation includes the 23 prompt-iteration contracts.
  - The null reference has 92 contracts, evaluation's 97.
  - So the test false-alarm rate may depart from 1%. The rule compares shift with test, not with 1%, and the test rate against 1% is reported as a calibration check, not a claim.
- **Secondary (95% or points, no claims):** combined shift, per-statistic rates, NaN counts, the parse-failure counter, mean statistic values, and the Spearman correlation of each statistic with each model's batch micro-F1 on Rule C labels (within test, within shift, pooled).
- "Detects" means a batch's distribution differs from validation, not that accuracy fell.
- Alternatives considered:
  - conventional cutoffs such as PSI above 0.2;
  - input-only or prediction-only checks;
  - batches of 10 contracts;
  - 500 or 2,000 bootstrap resamples.
- Why rejected:
  - Cutoffs leave the false-alarm rate unknown until test is scored.
  - Single-sided checks cannot show whether model outputs reveal shift the text misses.
  - Transportation has 13 contracts, too few for many distinct batches of 10.
  - At 500 resamples a 99.375% tail rests on about 1.6 resamples.

### Numbers measured
- Tests: 158 passed. Command: `pytest tests -v`
- Calibration (validation only; `python -m src.drift calibrate | tee data/processed/drift_calibrate.txt`; `models/drift/reference.json`, freeze_id 5f2143f3067c):
  - 97 contracts, 11,656 segments, 2,000 leave-batch-out batches of 5; no NaN batch in any statistic.
  - Null median, 90th and 99th percentile:
    - oov_rate_diff -0.0022, 0.0118, 0.0417;
    - tfidf_centroid_distance 0.2417, 0.3216, 0.4239;
    - length_psi 0.0889, 0.2409, 0.7200;
    - label_mix_js 0.3741, 0.4931, 0.6070 (baseline), 0.3766, 0.4950, 0.6053 (Claude), 0.3787, 0.4896, 0.5869 (Gemini);
    - none_share_diff 0.0202, 0.0541, 0.1020 (baseline), 0.0238, 0.0600, 0.1282 (Claude), 0.0254, 0.0614, 0.1186 (Gemini);
    - confidence_psi 0.0331, 0.1348, 0.3253 (baseline), 0.0350, 0.1079, 0.3025 (Claude), 0.0369, 0.1478, 0.2853 (Gemini).
  - Family thresholds on the minimum p, with exact null alarm rates: input 0.0035 (0.0100), baseline 0.0040 (0.0100), Claude 0.0035 (0.0090), Gemini 0.0045 (0.0095). Every single statistic: 0.0100 (0.0100). Claude's and Gemini's rates sit below 1% because of ties at the cut.

### Problems hit and how we solved them
- Code review before the commit, first round, found five issues; four were fixed:
  - the reference did not hash its input files;
  - rows were not checked against the requested split;
  - `evaluate` did not compare its settings with the reference's;
  - an empty histogram was smoothed to uniform, giving a large PSI instead of NaN.
- A second review round found five more; four were fixed: contracts are checked against the canonical split; evaluation and bootstrap settings join the frozen constants; the baseline artifacts are hashed against the declared version; `drift.json` records hashes of the test and shift files it read.
- Rejected: that reading test labels for the degradation correlations breaks the one-touch rule. No model runs on test and nothing is tuned on it; the labels were already used in 4a, 3ah and 4b, and the correlation is a pre-registered secondary with no claims.
- Rejected: that `--force` permits repeated test evaluation. `evaluate` reads frozen prediction files, runs no model and tunes nothing. With the settings and inputs checked against the reference, a rerun is seeded and reproduces the same result, and a forced run is recorded in `drift.json`.

## 2026-09-27: Step 5, drift evaluation on test and shift (Step 5 complete)

### What we built
Nothing new. The run used the code committed in 4792df9 and the reference frozen from validation (freeze_id 5f2143f3067c). `docs/results.md` gained a "Drift monitoring" section and an appendix of drift correlations, both copied from the generated `data/processed/results_tables.md`. `docs/plan.md` marks Step 5 complete.

### Decisions made
None. Every rule was fixed in the Step 5 pre-registration entry above. The evaluation ran once, not forced.

### Numbers measured
- Command: `python -m src.drift evaluate | tee data/processed/drift_evaluate.txt`; file `data/eval/drift.json`. 1,000 batches of 5 contracts per set; 10,000 bootstrap resamples x 100 batches; adjusted level 99.375%.
- Family alarm rates, point [95% CI] [adjusted CI]:
  - Input: test 0.0580 [0.0000, 0.1800] [0.0000, 0.2275]; Franchise 0.0910 [0.0000, 0.4800] [0.0000, 0.7200]; Transportation 0.0460 [0.0000, 0.5400] [0.0000, 0.7900].
  - Baseline: test 0.0500 [0.0000, 0.1700] [0.0000, 0.2100]; Franchise 0.0020 [0.0000, 0.0800] [0.0000, 0.1875]; Transportation 0.1280 [0.0000, 0.6800] [0.0000, 0.9075].
  - Claude: test 0.0080 [0.0000, 0.0500] [0.0000, 0.0600]; Franchise 0.0020 [0.0000, 0.0900] [0.0000, 0.2075]; Transportation 0.0080 [0.0000, 0.2100] [0.0000, 0.4100].
  - Gemini: test 0.0200 [0.0000, 0.0900] [0.0000, 0.1275]; Franchise 0.0160 [0.0000, 0.2000] [0.0000, 0.3800]; Transportation 0.1520 [0.0200, 0.7800] [0.0000, 0.9900].
- Primary rule: 0 of 8 cells detect. Every shift adjusted lower bound is 0.0000; test adjusted upper bounds are 0.2275 (input), 0.2100 (baseline), 0.0600 (Claude), 0.1275 (Gemini).
- Calibration check: every family's 95% test interval contains 1%. The point rates are input 0.0580, baseline 0.0500, Claude 0.0080 and Gemini 0.0200.
- Per-statistic alarm rates, test / Franchise / Transportation (secondary):
  - TF-IDF centroid distance 0.0720 / 0.2340 / 0.1750;
  - label-mix JS: baseline 0.0050 / 0.0030 / 0.3100, Claude 0.0080 / 0.0000 / 0.0420, Gemini 0.0100 / 0.0010 / 0.3340;
  - OOV rate difference 0 in every set, with mean difference -0.0011 (test), -0.0046 (Franchise), 0.0025 (Transportation).
- Parse-failure counter: Gemini 0.1740 of shift batches and 0.3860 of Transportation batches, matching 5/28 and 5/13 for the single refused contract.
- Spearman with batch micro-F1 on Rule C labels (descriptive):
  - Pooled: TF-IDF centroid distance -0.363 (baseline), -0.406 (Claude), -0.406 (Gemini); baseline label-mix JS -0.541, -0.489, -0.474.
  - Within test: every |rho| is at most 0.368, the largest positive.
  - Within shift: the baseline's label-mix JS is -0.443 with its own F1.
- No NaN batch in any statistic or set.

### Problems hit and how we solved them
- The pre-registered rule had no power at this sample size, and no power check was made before it was fixed.
  - With 13 or 15 contracts per shift type, contract-level resamples that leave out the alarming contracts have a detection rate of 0, so every adjusted lower bound is 0.
  - The rule is reported as written, not changed after seeing the result.
  - A power check (simulated detection intervals for the planned contract counts) belongs before any future pre-registered monitoring rule.

### Surprises in the data or results
- The vocabulary shift built into Franchise does not appear as unknown words. The OOV rate is lower on Franchise than on validation, because Franchise terms are already in the train vocabulary. It appears in TF-IDF weights (centroid distance).
- The input and baseline families alarm on about 5% to 6% of in-distribution test batches against a 1% null. That was allowed for in the pre-registration: validation and test are less alike than the leave-batch-out null assumed.
- Within one population, the drift statistics do not track accuracy. The largest within-test correlations are positive: more confidence drift went with higher LLM F1.

### Caveats
- Possible training-data contamination for both LLMs (docs/plan.md Limitations).
- The detection intervals cover sampling of the monitored contracts only; the validation reference and thresholds are held fixed.

### Resume-worthy
- Built and pre-registered a label-free drift monitor, calibrated on validation with a tie-safe 1% false-alarm guarantee and tested once on held-out contract types. It reported a null primary result honestly: the label-mix and TF-IDF signals moved under shift, but 13 to 15 shifted contracts per type gave no power to establish detection.

## 2026-09-27: Step 6a, fine-tuned transformer pre-registered and code placed (before any download or training)

### What we built
- `src/transformer.py`: `fetch` (pins hub revisions), `tokens`, `probe`, `train`, `validate`, `select`, `heldout`.
  - Encoders load only from the pinned local snapshot, in fp32.
  - `train` writes weights and training loss only.
  - `validate` refuses until every encoder is trained, so no validation result exists before training ends.
  - Run markers: `train_started.json`, `trained.json`, `failed.json`, `run.json`, `selected.json`, `heldout_run.json`.
  - `model_version` hashes every file that determines predictions (weights, HF config, tokenizer files, thresholds, labels).
- `src/config.py`: `TRANSFORMER_*` constants. `COMPARE_FAMILIES` holds the 4b and 6a families, and `COMPARE_PAIRS` is derived from them, with an assert that each family has size 12.
- `src/report.py`: the transformer added to the model tables; one primary and verdict table per family.
- `src/baseline.py`: `single_segment_latency` takes a predict function and a device label. The baseline's method string is unchanged.
- `pyproject.toml`: `torch>=2.6`, `transformers`, `huggingface_hub`, `sentencepiece`, `protobuf`. `.gitignore`: `models/**/*.safetensors`.
- `tests/test_transformer.py`: runs on a tiny local BERT on CPU with no downloads. It covers:
  - seeding and fp32;
  - truncation;
  - seeded training;
  - gradient accumulation equivalence;
  - a failed run on a non-finite loss;
  - input order in batched prediction;
  - the probe using train segments only;
  - the crash, restart and failure markers;
  - validate, select and heldout end to end, with their refusals;
  - the selection rule's parsimony and 1% size cases;
  - the compare families and per-family report tables.
- `tests/test_evaluate.py`: the two report calls pass their toy family.

### Decisions made
Fixed 2026-09-27, before any encoder was downloaded or trained. Every existing model's validation, test and shift results were known; no transformer output existed.
- **Encoders:** `nlpaueb/legal-bert-base-uncased`, `bert-base-uncased`, `microsoft/deberta-v3-base`, with revisions pinned by `fetch` and recorded here before any training.
  - Correction before any training (2026-09-27): the first `fetch` pinned legal-BERT, then failed on `bert-base-uncased`. That legacy ID is a redirect (HTTP 307) to `google-bert/bert-base-uncased`; the Hub's Xet download-token endpoint returns 404 for the legacy name and 200 for the canonical one. Both names resolve to the same repository at the same commit (86b5e0934494bd15c9632b12f734a8a67f723594), so the config now uses the canonical ID. The encoder, weights and recipe are unchanged. The failed run wrote no `sources.json`, so `fetch` is rerun in full.
  - Pinned by `fetch` (2026-09-27; `models/transformer/sources.json`, output in `data/processed/transformer_fetch.txt`), before any training:
    - legal-bert: `nlpaueb/legal-bert-base-uncased` at 15b570cbf88259610b082a167dacc190124f60f6
    - bert: `google-bert/bert-base-uncased` at 86b5e0934494bd15c9632b12f734a8a67f723594
    - deberta-v3: `microsoft/deberta-v3-base` at 8ccc9b6f36199bec6961081d44eb72fb3f7353f3
  - Token lengths from `tokens` (train and validation only; `data/processed/transformer_tokens.txt`). Descriptive; they decide nothing:

    | Encoder | Split | Segments | Median | p99 | Max | Above 512 |
    |---|---|---|---|---|---|---|
    | legal-bert | train | 34871 | 56 | 321 | 1170 | 86 |
    | legal-bert | val | 11656 | 60 | 320 | 847 | 9 |
    | bert | train | 34871 | 56 | 326 | 1170 | 88 |
    | bert | val | 11656 | 60 | 327 | 834 | 13 |
    | deberta-v3 | train | 34871 | 55 | 313 | 1171 | 83 |
    | deberta-v3 | val | 11656 | 59 | 316 | 840 | 9 |

  - Loading the DeBERTa-v3 tokenizer printed a transformers warning, "incorrect regex pattern ... set `fix_mistral_regex=True`". It is a false positive. In transformers 5.17.0 the check treats a local tokenizer as Mistral-like when its `config.json` has no `transformers_version`, and the DeBERTa-v3 config has none. The flag is not set. Setting it would replace DeBERTa's Metaspace pre-tokenizer with a Mistral split pattern and change the tokenization. The "sequence length is longer than the specified maximum" warnings come from the untruncated counting pass and are expected.
- **Recipe (fixed, not tuned):**
  - multi-label head, sigmoid, `BCEWithLogitsLoss` without class weights;
  - all 34,871 train segments, no none downsampling;
  - AdamW, learning rate 2e-5, weight decay 0.01 on every parameter;
  - linear warmup over 10% of optimizer steps, then linear decay;
  - effective batch 16, 3 epochs, gradient clipping at 1.0, fp32;
  - at most 512 tokens with truncation counted; dynamic padding;
  - seeds from `config.SEED` for head initialization and shuffle;
  - no early stopping and no epoch or hyperparameter search;
  - MPS is not bitwise deterministic and one run per encoder is made, so run-to-run variation is not measured.
- **Out-of-memory fallback:** gradient accumulation of 8 x 2 (same effective batch and steps).
- **Failed run:** a non-finite loss writes `failed.json`; the run is never retried by a flag and is decided with the user.
- **After the probe:** only the OOM fallback, on probe evidence, decided before the first `train`, applied to all encoders. A time-driven change (for example dropping an encoder) is a logged amendment decided with the user before any `train`.
  - Applied 2026-09-27, before any `train`: the OOM fallback, `TRANSFORMER_ACCUMULATION = 2` (micro-batches of 8, effective batch 16, same optimizer steps and schedule), for all three encoders.
    - Evidence: the first legal-BERT probe (accumulation 1) finished its worst-case step, 16 of the longest train segments at up to 512 tokens, in about 0.1 minutes and at loss 0.68409. The 64-step timing epoch then made no visible progress.
    - After 73 minutes the process had used 16 minutes of CPU. Its footprint was 19 GB on the 24 GB machine, and system swap was 44 of 45 GB used.
    - The power log shows no sleep after the probe started, so the stall was memory paging. The probe was stopped and wrote no `probe.json`.
    - On unified memory, MPS by default allocates past its recommended limit and pages to swap instead of raising an out-of-memory error.
  - Guard (not a recipe change): `src/transformer.py` sets `PYTORCH_MPS_HIGH_WATERMARK_RATIO=1.0` unless the environment already sets it. A memory shortfall now raises an error instead of swapping. The first rerun stopped before any training step with `RuntimeError: invalid low watermark ratio 1.4`: on Apple Silicon the low watermark (default 1.4) must not exceed the high one. `PYTORCH_MPS_LOW_WATERMARK_RATIO=0.8` is now set as well, keeping close to the default low-to-high ratio (1.4/1.7). Both values are recorded in `probe.json` and `trained.json`.
- **Order:** fetch, tokens (train and validation text only; decides nothing), probe x 3 (train segments only), train x 3, validate, select, heldout (selected encoder only, once).
- **Analysis 1, selection (validation, 33 labels, Rule B thresholds tuned on validation):**
  - `best` is the encoder with the highest macro-F1.
  - For each other encoder, compute a paired 95% contract-bootstrap interval for `best` minus that encoder (2,000 resamples, stream `transformer:select`). The intervals are unadjusted and hold the thresholds fixed.
  - The eligible set is `best` plus every encoder whose interval includes zero.
  - Size is measured as pretrained encoder parameters, excluding the classification head. The smallest-size group is every eligible encoder with (count - m) / m <= 0.01, where m is the smallest eligible count.
  - Within that group, the higher micro-F1 wins. It can fall on an encoder below `best` on macro-F1; that is the rule, not a deviation.
- **Analysis 2, domain comparison:**
  - legal-BERT minus BERT on validation: macro-F1 and micro-F1 paired differences with 95% intervals, plus macro-AP points.
  - It is a better-controlled domain comparison, not a clean causal isolation (tokenizer vocabulary and pretraining procedure may differ); no difference is attributed solely to legal-domain data.
  - Validation only; the non-selected encoders never see test or shift.
- **Comparisons, family 6a:**
  - Transformer minus baseline, minus Claude and minus Gemini, x 2 scopes x 2 metrics = 12, with Bonferroni at 99.583%.
  - The machinery is the same as 4b.
  - The 4b family and its files are unchanged, checked by regenerating all three 4b compare files with no diff.
  - Drift (Step 5) is not extended.
- Alternatives considered: two encoders (legal-BERT and DeBERTa-v3) with an exact-tie rule; exact parameter counts or named size classes; cloud GPU.
- Why rejected:
  - Two encoders that differ in corpus, architecture, objective and tokenizer cannot speak to domain pretraining.
  - An exact tie at 0.005 sits below single-seed noise.
  - Exact counts turn vocabulary-size differences into size differences, and named classes are ambiguous.
  - The local M4 Pro costs nothing, and a timing probe checks feasibility first.

### Numbers measured
- Tests: 166 passed, 5 warnings (the existing "Mean of empty slice" warnings from the toy LLM tests in `tests/test_llm.py`), committed as a42eb8f. Command: `pytest tests -v`
- Probes (train segments only, no weights kept; accumulation 2, MPS watermarks high 1.0 and low 0.8; `models/transformer/<key>/probe.json`, output in `data/processed/transformer_probe_<key>.txt`):

  | Encoder | Worst batch (s) | Train s/segment | Projected train hours (3 epochs) | Inference ms/segment | MPS pool at end (bytes) | MPS recommended max (bytes) | Parameters | Encoder parameters | dtype |
  |---|---|---|---|---|---|---|---|---|---|
  | legal-bert | 2.91 | 0.0439 | 1.28 | 3.88 | 11,871,633,408 | 17,179,885,568 | 109,507,617 | 109,482,240 | float32 |
  | bert | 2.46 | 0.0437 | 1.27 | 3.89 | 14,022,737,920 | 17,179,885,568 | 109,507,617 | 109,482,240 | float32 |

  - legal-bert: the worst-case step's loss was 0.67883 (about ln 2, an untrained head). The mean loss over the 64-step timing epoch was 0.47779, well below that, so the optimizer updates the model on MPS.
  - bert: worst-case step loss 0.70978; timing-epoch mean loss 0.45477.
  - deberta-v3: out of memory. The worst-case step finished (loss 0.70416). The timing epoch then stopped in DeBERTa's disentangled attention (`disentangled_attention_bias`) with `RuntimeError: MPS backend out of memory (MPS allocated: 15.98 GiB, other allocations: 13.28 MiB, max allowed: 16.00 GiB). Tried to allocate 96.00 MiB on shared pool.` The 96 MiB request is exactly one 8 x 12 x 512 x 512 float32 attention-score tensor. DeBERTa builds several such tensors per layer for its relative-position terms, so at micro-batch 8 it sits at the memory cap where the BERT models do not. No `probe.json` was written. The pre-registered OOM fallback is already applied, so any further change is a pre-training amendment.
- Amendment before any `train` (2026-09-27): `TRANSFORMER_ACCUMULATION = 4`, micro-batches of 4, for all three encoders.
  - The effective batch (16), optimizer steps, schedule and loss scaling are unchanged. The loss is still the mean over the full batch of 16, so the objective is the same; only floating-point rounding differs.
  - The same setting applies to every encoder, so the recipe stays identical, as `validate` requires.
  - The micro-batch-8 probes above are kept as a record. All three encoders are re-probed at micro-batch 4, and those probes are the ones that project training time.
  - Alternatives considered: dropping DeBERTa-v3, which would remove the stronger-architecture candidate from the pre-registered design; and gradient checkpointing, which needs more code, new tests and roughly 20-40% more time.
- Probes at micro-batch 4 (accumulation 4; these project training time; output in `data/processed/transformer_probe_<key>_mb4.txt`):

  | Encoder | Worst batch (s) | Train s/segment | Projected train hours (3 epochs) | Inference ms/segment | MPS pool at end (bytes) | MPS recommended max (bytes) | Parameters | Encoder parameters | dtype |
  |---|---|---|---|---|---|---|---|---|---|
  | deberta-v3 | 5.08 | 0.0879 | 2.55 | 15.94 | 14,242,627,584 | 17,179,885,568 | 184,447,521 | 183,831,552 | float32 |
  | legal-bert | 1.70 | 0.0409 | 1.19 | 3.94 | 8,803,483,648 | 17,179,885,568 | 109,507,617 | 109,482,240 | float32 |
  | bert | 1.56 | 0.0403 | 1.17 | 4.12 | 8,802,336,768 | 17,179,885,568 | 109,507,617 | 109,482,240 | float32 |

  - Worst-case step loss and timing-epoch mean loss: deberta-v3 0.70305 and 0.46442; legal-bert 0.67943 and 0.46364; bert 0.71025 and 0.45267.
  - Projected total training time is about 4.9 hours. DeBERTa-v3's pool ended at 83% of the recommended maximum, with its worst-case step included, against 51% for the BERT models.
  - Encoder sizes, recorded before any validation output: legal-bert and bert have 109,482,240 each; deberta-v3 has 183,831,552, which is 67.9% larger than the BERT count and far outside the 1% size tolerance. Selection's size groups are therefore fixed: {legal-bert, bert} and {deberta-v3}.
  - DeBERTa-v3 loading printed a `torch.jit.script` FutureWarning under Python 3.14, raised from torch's `jit/_script.py` during model loading. The probe ran to completion. The pooler is listed as MISSING (newly initialized), as expected, because DeBERTa's pooler belongs to its task head.
- Training (2026-09-28, one run per encoder, accumulation 4, MPS watermarks high 1.0 and low 0.8, seed 42, float32, 6,540 optimizer steps each, no restarts, no failed runs, no validation output; `models/transformer/<key>/trained.json` and `train_log.csv`, output in `data/processed/transformer_train_<key>.txt`):

  | Encoder | Train hours (process timer) | Probe projection (hours) | Epoch 1 mean loss | Epoch 2 mean loss | Epoch 3 mean loss |
  |---|---|---|---|---|---|
  | legal-bert | 1.11 | 1.19 | 0.09166 | 0.01774 | 0.01216 |
  | bert | 1.14 | 1.17 | 0.09343 | 0.02173 | 0.01627 |
  | deberta-v3 | 2.80 | 2.55 | 0.07756 | 0.01892 | 0.01432 |

  - deberta-v3's start and completion timestamps span 5.69 hours because the laptop slept for 3.03 hours mid-run. The process timer excludes most of that time.
  - Training losses are on the training data and say nothing about validation performance. The encoders are compared only through `validate` and `select`.
- Validation and selection (2026-09-28; output in `data/processed/transformer_validate.txt` and `transformer_select.txt`). 33 labels, Rule B thresholds tuned on validation (optimistic):

  | Encoder | Macro-F1 | Micro-F1 | Macro-AP | None FP rate |
  |---|---|---|---|---|
  | legal-bert | 0.4551 | 0.5501 | 0.4279 | 0.0198 |
  | bert | 0.3289 | 0.2284 | 0.2894 | 0.0489 |
  | deberta-v3 | 0.3512 | 0.3154 | 0.3005 | 0.0357 |

  - Selection: legal-bert has the best macro-F1. legal-bert minus bert is +0.1263 [+0.1106, +0.1432], and legal-bert minus deberta-v3 is +0.1040 [+0.0856, +0.1252]. Both intervals exclude zero, so the eligible set is {legal-bert} and legal-bert is selected (`legal-bert|82466a1eefd8`).
  - Domain comparison (legal-bert minus bert, validation; better-controlled, not causal): macro-F1 +0.1263 [+0.1106, +0.1432], micro-F1 +0.3217 [+0.3066, +0.3390], macro-AP 0.4279 against 0.2894.
  - Truncated validation segments: 9 (legal-bert), 13 (bert), 9 (deberta-v3).
  - Latency on local MPS, in ms per segment: legal-bert batch 3.190, single median 9.45, p95 30.95; bert 3.495, 8.41, 16.98; deberta-v3 10.021, 15.98, 53.41.
  - All three encoders are below the TF-IDF baseline's validation figures (macro-F1 0.5670, micro-F1 0.6307, macro-AP 0.5671).
- Diagnostic before the held-out run, on training data only (`scripts/transformer_train_fit.py`, 2,000 train segments sampled with `config.SEED`, output in `data/processed/transformer_train_fit.txt`). It separates a save or reload bug from genuine underfitting.
  - The saved tokenizers encode 300 validation texts identically to the pinned snapshot tokenizers, for all three encoders.
  - Predicting each label's train prior gives a BCE of 0.02646 on the sample (0.02657 on all train segments).
  - Eval-mode BCE of the saved models against their epoch-3 training mean: legal-bert 0.01126 against 0.01216; bert 0.01513 against 0.01627; deberta-v3 0.01262 against 0.01432. The saved models reproduce training, so the saved artifacts are intact.
  - At a 0.5 threshold on the sample's 282 positives, the models predicted 137 (126 true positives) for legal-bert, 48 (44) for bert and 114 (101) for deberta-v3. Positive scores are suppressed even on training data. Most tuned Rule B thresholds are well below 0.5, so this does not by itself establish underfitting. Underfitting, or the imbalance under unweighted BCE (89.0% none segments), is a plausible explanation, not an established cause. The pre-registered selection stands, and nothing was tuned before test.

### Problems hit and how we solved them
- The first test run failed twice in the new tests: the toy segments used text contract ids, while the shared prediction schema stores `contract_id` as an integer. The toy data now uses integer ids.
- Code review before the commit found five issues; four were fixed:
  - `validate` wrote `run.json` before the validation predictions, so a failed write could leave an encoder marked validated with stale predictions; `run.json` is now written last, and `select` checks each validation file's model name and version;
  - inference settings were not frozen; `validate`, `select` and `heldout` now refuse when the current recipe differs from the trained one;
  - `tokens` read test and shift text; it now reads train and validation only, and `heldout` records the test and shift truncation counts;
  - a test seeded with a literal 0; it now uses `config.SEED`.
- Rejected: that the held-out marker should be written after inference. A started held-out run counts as touching test, as for the baseline and LLM held-out runs; a rerun after a crash needs the logged override.
- A second review round found three issues, all fixed:
  - saved seeds were checked against each other but not against `config.SEED`; the recipe check now covers the seed too;
  - `select` checked validation segment ids but not the current true labels; it now refuses when the stored labels differ from the processed data;
  - the MPS warm-up batch was not synchronized, so queued work could leak into the latency timer; it now waits for the result before timing starts.
- A third review round found one issue, fixed: the optimizer was built before the model moved to MPS. The model now moves first, following the PyTorch guidance, so the optimizer is guaranteed to hold the device parameters. The CPU tests cannot show the difference, because there the move does nothing.
- The laptop lid closed during the deberta-v3 run, at epoch 3 step 5200 of 6540. `caffeinate -i` prevents idle sleep, not lid-closed sleep. macOS suspended the process, and it resumed when the lid opened, with no crash and no restart. A pause does not change the computation, so the run counts as one uninterrupted training run. Only its timing is affected, as recorded above. For future long runs the lid stays open.

## 2026-09-28: Step 6a, fine-tuned transformer trained, selected and evaluated once (Step 6a complete)

### What we built
Nothing new in `src/`. The runs used the code committed in a42eb8f, with the accumulation fallback, the MPS watermark guard and the micro-batch 4 amendment logged above. One diagnostic script was added before the held-out run: `scripts/transformer_train_fit.py`, which reads train data only. `docs/results.md` gained a "Fine-tuned transformer (Step 6a)" section and a transformer column in the calibration table. `docs/plan.md` marks 6a complete.

### Decisions made
None after training. Selection followed the pre-registered rule. The held-out run ran once, not forced. After the validation results, the recipe was not changed and nothing was tuned before test. A tuned successor, if built, is a separate post-hoc model that does not replace this result.

### Numbers measured
- Training, validation, selection, the domain comparison and the train-fit diagnostic are in the Step 6a entry above, all recorded before the held-out run.
- Held-out run: `python -m src.transformer heldout | tee data/processed/transformer_heldout.txt`; selected encoder legal-bert, version `legal-bert|82466a1eefd8`.
  - Test: 9,378 segments, 96 contracts, 4 truncated, batch 3.314 ms per segment on local MPS.
  - Shift: 4,584 segments, 28 contracts, 3 truncated, 3.754 ms per segment.
- Metrics and intervals: `python -m src.evaluate model transformer | tee data/processed/eval_transformer.txt`; file `data/eval/transformer.json`. 2000 resamples.
  - Test Rule A (26 labels): macro-F1 0.5408 [0.5180, 0.5591], micro-F1 0.5756 [0.5550, 0.5977], macro-AP 0.5621 [0.5443, 0.5914], none FP rate 0.0216 [0.0174, 0.0266].
  - Test, all 33: macro-F1 0.4512 [0.4298, 0.4693], micro-F1 0.5405 [0.5203, 0.5613], macro-AP 0.4632 [0.4482, 0.4909].
  - Shift Rule C (17 labels): macro-F1 0.4487 [0.4052, 0.5019], micro-F1 0.4867 [0.4467, 0.5300], macro-AP 0.5018 [0.4615, 0.5747], none FP rate 0.0383 [0.0294, 0.0469].
  - Test minus shift, Rule C: macro-F1 +0.1414 [+0.0821, +0.1904], micro-F1 +0.1514 [+0.0990, +0.2002].
  - Test F1 is 0 for Third Party Beneficiary, No-Solicit Of Customers, Most Favored Nation (all below the Rule A bar) and Volume Restriction (14 test contracts).
  - Calibration on test: pooled ECE 0.0024 [0.0022, 0.0027]. Above 0.3 every bin is underconfident, for example mean predicted 0.8395 against observed 0.9803 in [0.8, 0.9) (254 pairs). No pair scored 0.9 or above.
- Paired comparisons, family 6a (10,000 resamples, Bonferroni over 12, adjusted level 99.583%): `python -m src.evaluate compare transformer {baseline,claude,gemini}`; printouts `data/processed/eval_compare_transformer_{baseline,claude,gemini}.txt`, files `data/eval/compare_transformer_vs_*.json`. Transformer minus the other model, point [adjusted CI]:
  - Baseline, test Rule A: macro-F1 -0.0903 [-0.1267, -0.0554], micro-F1 -0.0903 [-0.1202, -0.0626]. Baseline higher on both.
  - Baseline, shift Rule C: macro-F1 -0.0253 [-0.0836, +0.0341], micro-F1 -0.0159 [-0.0747, +0.0426]. No claim.
  - Claude, test: -0.1346 [-0.1719, -0.1036] and -0.1399 [-0.1742, -0.1067]; shift: -0.0759 [-0.1421, -0.0120] and -0.0820 [-0.1418, -0.0167]. Claude higher on both, in both scopes.
  - Gemini, test: -0.1829 [-0.2207, -0.1523] and -0.1750 [-0.2116, -0.1375]; shift: -0.1267 [-0.1686, -0.0860] and -0.0976 [-0.1392, -0.0560]. Gemini higher on both, in both scopes.
  - 10 of 12 claims, all against the transformer. The two non-claims are the shift comparisons with the baseline.
- Regression check: after the family change, the three 4b compare files regenerated byte-identically (`git diff --exit-code` on `data/eval/compare_{claude_vs_baseline,gemini_vs_baseline,gemini_vs_claude}.json` printed "4b files unchanged").
- Tables: `python -m src.report | tee data/processed/results_tables.md > /dev/null`.

### Problems hit and how we solved them
- The pre-registration did not give the transformers a tuning budget comparable to the baseline's. The baseline chose among 96 configurations on validation, including `class_weight="balanced"`. The transformers had one fixed recipe with unweighted BCE, although the 89.0% none share and the rare labels were known beforehand.
  - The result is reported as the registered recipe produced it. It is not a statement about fine-tuned transformers in general.
  - For a future model: give every candidate a comparable, pre-registered validation budget, and build known imbalance into the recipe up front (positive weighting or none downsampling).
  - The probe measured time and memory only. A train-only check of positive recall could have shown suppressed positive scores before about 5 hours of training.
- The MPS memory and time amendments (accumulation 2, then 4; the watermark guard) are recorded in the entry above. None of them changed the objective.

### Surprises in the data or results
- The selected transformer is last among the four models on test. It sits closest to the baseline and cannot be distinguished from it on shift. On shift it loses less than the other models from test to shift (Rule C macro-F1 +0.1414, against +0.1580 to +0.1879), but it starts lower.
- The domain gap on validation is large: legal-bert minus bert is +0.1263 macro-F1 and +0.3217 micro-F1, with intervals excluding zero. The two share architecture and size, but bert's lower recall at 0.5 on training data (44 of 282 against 126) suggests this recipe left it further from convergence. The gap therefore describes this recipe, not the value of legal pretraining in general.
- DeBERTa-v3, the larger and generally stronger architecture, came second on validation (macro-F1 0.3512).
- The transformer is the only model that is underconfident in every bin from 0.2 to 0.9 (the baseline and Gemini are overconfident there, and Claude is underconfident only in its top bin). This fits the suppressed positive scores seen on training data.
- On some frequent labels the transformer matches or beats the other models on test: Anti-Assignment F1 0.8513 (the highest of the four) and Minimum Commitment 0.5478 (against 0.3303 to 0.5306). Its largest deficits are on Change Of Control (0.1718), Liquidated Damages (0.1500) and Covenant Not To Sue (0.2692).

### Caveats
- One training run per encoder on MPS, which is not bitwise deterministic, so run-to-run variation is not measured.
- Validation F1 for the encoders is optimistic (thresholds tuned on it).
- The domain comparison uses validation only and one run each. It is better controlled than a cross-architecture comparison, not a causal isolation.
- The claims against Claude and Gemini carry their contamination caveat (docs/plan.md Limitations).

### Resume-worthy
- Fine-tuned and compared three pretrained encoders (legal-BERT, BERT, DeBERTa-v3) on Apple-silicon MPS under a pre-registered selection rule, then evaluated the selected model once on test and on held-out contract types. It came in below a TF-IDF baseline and two LLMs; the result is reported as measured, with a check that ruled out a save or reload bug before test.

## 2026-09-28: Step 6c, tuned legal-BERT successor pre-registered and code placed (before any training)

### What we built
- `src/transformer_tuned.py`: `train --run KEY` (one grid run, a checkpoint after every epoch), `validate`, `select` and `heldout`.
  - `validate` refuses until every run has finished or failed.
  - Candidate validation predictions go to a gitignored directory. Only the selected candidate's file is kept as `transformer-tuned_val.parquet`.
  - It uses the same markers as 6a: `train_started.json`, `trained.json`, `failed.json`, a `run.json` per candidate, `selected.json`, `heldout_run.json`.
- `src/transformer.py`: `train_model` takes an optional learning rate, positive weights and an end-of-epoch callback, and `model_version` an optional root. The defaults give the 6a recipe and 6a versions unchanged.
- `src/evaluate.py`: a sensitivity interval on primary rows for families listed in `config.COMPARE_SENSITIVITY`. Other families' output is unchanged.
- `src/report.py`: the `transformer-tuned` column, the `COMPARE_SECONDARY` pair in the secondary table, and a sensitivity table per family that has one.
- `src/config.py`: the `TUNED_*` constants, the 6c family, `COMPARE_SECONDARY` and `COMPARE_SENSITIVITY`. `.gitignore`: the candidate prediction directory.
- `tests/test_transformer_tuned.py`: runs on CPU with no downloads. It covers:
  - positive weights and the learning-rate override;
  - the epoch callback;
  - the zero-positive refusal;
  - `model_version` with and without a root;
  - checkpoints and markers, crash and restart, and a failed run;
  - `validate` waiting for every run, and a failed run's pre-failure checkpoint being excluded;
  - the selection order;
  - `select` and `heldout` guards, with the 6a held-out files left untouched;
  - sensitivity rows only for listed families.

  `tests/test_transformer.py`: the family test now covers 9 pairs and checks that the 4b and 6a report tables are unchanged.
- Plan reviews: `docs/reviews/2026-09-28-6c-r1.md` and `-r2.md`.

### Decisions made
Fixed 2026-09-28, before any 6c training.
- **Status: post-hoc.** 6c was designed after the 6a validation results, the train-data diagnostic and the 6a test and shift results, which came last of four on test. The transformer approach is therefore evaluated on test twice. 6c does not replace 6a, and 6a's result stays as recorded.
- **Encoder:** legal-BERT only, at the 6a pinned revision (15b570cbf88259610b082a167dacc190124f60f6).
- **Shared with 6a:** max 512 tokens; effective batch 16 (micro-batch 4 x accumulation 4); weight decay 0.01 on every parameter; warmup 10% then linear decay; clipping 1.0; fp32; seed 42 for the head initialization and the shuffle; MPS watermarks 1.0 / 0.8.
- **Grid:** 2 x 2 runs, each on a 5-epoch schedule (10,900 optimizer steps), with warmup and decay spanning all 5 epochs.
  - `u-lr2e-5`: unweighted BCE, learning rate 2e-5
  - `u-lr5e-5`: unweighted BCE, 5e-5
  - `w-lr2e-5`: weighted BCE, 2e-5
  - `w-lr5e-5`: weighted BCE, 5e-5
- **Positive weight:** for each label, `sqrt(negatives / positives)` over train segments, passed as BCE `pos_weight`. The square root sits halfway on a log scale between unweighted and fully balanced. `train` refuses if a label has no train positives. Weighted and unweighted training losses are not comparable.
- **Candidates:** the checkpoints after epochs 1 to 5 of every completed run, 20 in all, against the baseline's 96 configurations. No early stopping: every run trains all 5 epochs.
- **Failed run:** a non-finite loss writes `failed.json`. That run contributes no candidates, including checkpoints saved before the failure, and it is never retried. `validate` proceeds once every run has finished or failed, and refuses if all failed.
- **Crash:** `--restart-after-crash` deletes the run's `epoch-*` directories and reruns it from scratch. It is logged and decided with the user first.
- **No probe:** memory and time are known from the 6a legal-BERT micro-batch 4 run (0.37 h per epoch), so the projection is about 7.4 h for the grid.
- **Selection:** on validation over 33 labels, with Rule B thresholds tuned per candidate:
  1. keep every candidate within 0.005 of the best macro-AP;
  2. choose the higher macro-F1;
  3. on an exact tie, the simpler candidate: fewer epochs, then unweighted, then the lower learning rate.

  This is the baseline's rule (`src/baseline.py:select`). The 6a design rejected a 0.005 tie as below single-seed noise. 6c adopts it because it is the baseline's own rule, and selection makes a choice, not a claim; there is no interval step. The run x epoch validation table is descriptive, one seed.
- **Comparisons, family 6c:** `transformer-tuned` minus baseline, Claude and Gemini, on test Rule A and shift Rule C, with micro- and macro-F1 co-primary: 12 comparisons at 99.583%, with 10,000 paired resamples.
  - Sensitivity: every 6c primary row also reports its interval at 1 - 0.05/24 = 99.792%, for the two test looks. The write-up states which claims survive. Those tails rest on about 10 resamples each.
  - Secondary, no claim: `transformer-tuned` minus `transformer` (6a), with 95% intervals.
  - The six earlier compare files must regenerate byte-identically.
- **What 6c can say:** whether a tuned legal-BERT, chosen on validation, closes the gap on test and shift. It cannot attribute the 6a gap to the recipe: 6c is post-hoc and was motivated by a test result, validation was already used for the 6a selection, and there is one run per configuration.

### Numbers measured (training, before any validation output)
- Commands: `caffeinate -i python -m src.transformer_tuned train --run <key> 2>&1 | tee data/processed/tuned_train_<key>.txt`, four runs chained with `;`. Files: `models/transformer_tuned/<key>/{trained.json,train_log.csv}` (weights not committed).
- Every run loaded legal-BERT at revision 15b570cbf88259610b082a167dacc190124f60f6 on MPS and trained on 34,871 train segments, 10,900 optimizer steps. Each run finished and wrote `trained.json`: no failed run, no crash, no restart.
- Positive weights (weighted runs), `sqrt(neg/pos)` over train: min 8.55, median 17.31, max 45.28.
- Hours (checkpoint saves included) and per-epoch mean training loss, epochs 1 to 5:

  | Run | Hours | Epoch 1 | Epoch 2 | Epoch 3 | Epoch 4 | Epoch 5 |
  |---|---|---|---|---|---|---|
  | u-lr2e-5 | 1.98 | 0.11045 | 0.01901 | 0.01203 | 0.00897 | 0.00723 |
  | u-lr5e-5 | 1.87 | 0.07940 | 0.01455 | 0.00907 | 0.00625 | 0.00445 |
  | w-lr2e-5 | 1.89 | 0.22144 | 0.07043 | 0.04299 | 0.02883 | 0.02135 |
  | w-lr5e-5 | 1.87 | 0.18963 | 0.06795 | 0.04013 | 0.02366 | 0.01461 |

  Total 7.61 h against the 7.4 h projection. Weighted and unweighted losses are on different scales and are not compared. Training loss says nothing about validation performance, which does not exist yet.

### Problems hit and how we solved them
- Part of the chain ran on battery (the adapter was disconnected). The macOS power log (`pmset -g log`) shows no sleep event from the start of training through 17:34 during run 2, and the per-run times (1.87 to 1.98 h) are consistent with no pause. The display turning off does not pause training.

### Numbers measured (validation and selection, before test)
- Commands: `python -m src.transformer_tuned validate 2>&1 | tee data/processed/tuned_validate.txt`; `python -m src.transformer_tuned select 2>&1 | tee data/processed/tuned_select.txt`. Files: `models/transformer_tuned/<run>/epoch-<e>/{run.json,thresholds.json,labels.json}`, `models/transformer_tuned/selected.json`, `data/predictions/transformer-tuned_val.parquet`.
- All 20 candidates validated (no failed run). Validation, 33 labels, F1 at Rule B thresholds tuned on validation (optimistic); descriptive, one seed:

  | Run | Metric | Epoch 1 | Epoch 2 | Epoch 3 | Epoch 4 | Epoch 5 |
  |---|---|---|---|---|---|---|
  | u-lr2e-5 | macro-AP | 0.0463 | 0.3324 | 0.4571 | 0.5093 | 0.5146 |
  | u-lr2e-5 | macro-F1 | 0.0452 | 0.3811 | 0.4962 | 0.5436 | 0.5552 |
  | u-lr2e-5 | micro-F1 | 0.0420 | 0.3621 | 0.6068 | 0.6424 | 0.6546 |
  | u-lr5e-5 | macro-AP | 0.2058 | 0.4411 | 0.5193 | 0.5485 | 0.5685 |
  | u-lr5e-5 | macro-F1 | 0.2514 | 0.4804 | 0.5555 | 0.5809 | 0.5926 |
  | u-lr5e-5 | micro-F1 | 0.1265 | 0.5708 | 0.6441 | 0.6736 | 0.6813 |
  | w-lr2e-5 | macro-AP | 0.4641 | 0.5472 | 0.5738 | 0.5894 | 0.5907 |
  | w-lr2e-5 | macro-F1 | 0.4980 | 0.5708 | 0.5901 | 0.6269 | 0.6234 |
  | w-lr2e-5 | micro-F1 | 0.5811 | 0.6455 | 0.6601 | 0.6763 | 0.6756 |
  | w-lr5e-5 | macro-AP | 0.4318 | 0.4910 | 0.5495 | 0.5695 | 0.5757 |
  | w-lr5e-5 | macro-F1 | 0.4831 | 0.5347 | 0.5939 | 0.6008 | 0.6225 |
  | w-lr5e-5 | micro-F1 | 0.5669 | 0.6184 | 0.6449 | 0.6657 | 0.6732 |

- Selection by the pre-registered rule: best macro-AP 0.5907 (`w-lr2e-5/epoch-5`); within 0.005 of it: `w-lr2e-5/epoch-4` (0.5894) and `w-lr2e-5/epoch-5`. Higher macro-F1 among them: **`w-lr2e-5/epoch-4`**, macro-F1 0.6269 against 0.6234. Version `w-lr2e-5/epoch-4|d51fe0f8601b`.
- Latency of the selected candidate on local MPS: batch-amortized 4.072 ms per segment on validation; single segment median 8.52 ms, p95 16.41 ms (200 segments).
- Reference points on the same validation set (descriptive, no claims): 6a legal-BERT macro-AP 0.4279, macro-F1 0.4551, micro-F1 0.5501; baseline macro-AP 0.5671, macro-F1 0.5670, micro-F1 0.6307 (selected from 96 configurations). The selected candidate's validation figures carry the optimism of choosing the best of 20 on the same set.

### Surprises in the data or results
- One seed per configuration, so these are observations, not claims:
  - The weighted run has the higher macro-AP than the unweighted run at every epoch, at both learning rates.
  - Every run's macro-AP rises at every epoch through epoch 5. The unweighted runs were still climbing at epoch 5, so the 5-epoch schedule is where they stopped, not where they plateaued. The selected run gained +0.0013 from epoch 4 to 5.
  - At epoch 1, `u-lr2e-5` is near chance (macro-AP 0.0463). Its training loss early in epoch 2 (0.02518 at step 2200) was close to the prior-only loss (0.0266, Step 6a), so after one epoch that model had learned little beyond label frequencies.
- The printed candidate tables show the `lr` column as `0.0` because they are rounded to 4 decimals. `selected.json` holds the actual values (2e-05, 5e-05). Display only; selection used the unrounded values.

## 2026-09-28: Step 6c, tuned successor evaluated once and compared (Step 6c complete)

### What we built
Nothing new in `src/`. The runs used the code committed in 1d16f63. `docs/results.md` gained a "Tuned successor (Step 6c, post-hoc)" section, a validation row and a calibration column. `docs/plan.md` marks 6c complete. `README.md` shows five models.

### Decisions made
None after selection. The selection was committed (a805839) before the held-out run. The held-out run ran once, not forced (080491a). Nothing was changed after the test result, and no further successor is planned: another attempt would be a third look at the same test set.

### Numbers measured
- Training, validation and selection are in the Step 6c pre-registration entry above, all recorded before the held-out run.
- Held-out run: `python -m src.transformer_tuned heldout 2>&1 | tee data/processed/tuned_heldout.txt`; version `w-lr2e-5/epoch-4|d51fe0f8601b`.
  - Test: 9,378 segments, 96 contracts, 4 truncated, 3.324 ms per segment on local MPS.
  - Shift: 4,584 segments, 28 contracts, 3 truncated, 3.643 ms per segment.
- Metrics and intervals: `python -m src.evaluate model transformer-tuned | tee data/processed/eval_transformer-tuned.txt`; file `data/eval/transformer-tuned.json`. 2000 resamples.
  - Test Rule A (26 labels): macro-F1 0.6695 [0.6422, 0.6924], micro-F1 0.6886 [0.6650, 0.7131], macro-AP 0.6986 [0.6737, 0.7347], none FP rate 0.0264 [0.0215, 0.0324].
  - Test, all 33: macro-F1 0.6125 [0.5862, 0.6376], micro-F1 0.6742 [0.6522, 0.6974], macro-AP 0.6343 [0.6110, 0.6756].
  - Shift Rule C (17 labels): macro-F1 0.5449 [0.5013, 0.5913], micro-F1 0.5763 [0.5329, 0.6181], macro-AP 0.5752 [0.5325, 0.6511], none FP rate 0.0342 [0.0259, 0.0418].
  - Test minus shift, Rule C: macro-F1 +0.1681 [+0.1126, +0.2214], micro-F1 +0.1502 [+0.1003, +0.2032].
  - Test F1 is 0 only for Third Party Beneficiary (3 test contracts, below the Rule A bar).
  - Calibration on test: pooled ECE 0.0083 [0.0075, 0.0094]. Overconfident in every bin from 0.1 up, for example mean predicted 0.8539 against observed 0.4040 in [0.8, 0.9) (349 pairs).
- Paired comparisons, family 6c (10,000 resamples, Bonferroni over 12 at 99.583%, sensitivity over 24 at 99.792%): `python -m src.evaluate compare transformer-tuned {baseline,claude,gemini}`; printouts `data/processed/eval_compare_transformer-tuned_{baseline,claude,gemini}.txt`, files `data/eval/compare_transformer-tuned_vs_*.json`. Transformer-tuned minus the other model, point [adjusted CI] [sensitivity CI]:
  - Baseline, test Rule A: macro-F1 +0.0384 [+0.0107, +0.0701] [+0.0089, +0.0720], transformer-tuned higher; micro-F1 +0.0227 [-0.0016, +0.0471] [-0.0043, +0.0488], no claim.
  - Baseline, shift Rule C: macro-F1 +0.0709 [+0.0044, +0.1386] [-0.0018, +0.1423], transformer-tuned higher (not at the sensitivity level); micro-F1 +0.0736 [+0.0061, +0.1260] [+0.0020, +0.1279], transformer-tuned higher.
  - Claude, test: -0.0059 [-0.0488, +0.0372] and -0.0270 [-0.0584, +0.0058]; shift: +0.0203 [-0.0511, +0.0867] and +0.0075 [-0.0574, +0.0659]. No claim.
  - Gemini, test: -0.0542 [-0.0956, -0.0116] and -0.0620 [-0.0919, -0.0293], Gemini higher on both; shift: -0.0304 [-0.0847, +0.0212] and -0.0080 [-0.0623, +0.0403], no claim.
  - 5 of 12 claims; 4 of the 5 hold at the 24-comparison level.
- Secondary, transformer-tuned minus transformer (6a), 95%, no claims (`data/processed/eval_compare_transformer-tuned_transformer.txt`): test Rule A macro-F1 +0.1287 [+0.1087, +0.1497], micro-F1 +0.1130 [+0.0980, +0.1280]; shift Rule C macro-F1 +0.0962 [+0.0644, +0.1298], micro-F1 +0.0895 [+0.0606, +0.1213]; test none FP rate +0.0049 [+0.0018, +0.0081].
- Regression check: after the 6c family and sensitivity changes, the six earlier compare files regenerated byte-identically (`git diff --exit-code` printed "earlier compare files unchanged").
- Tables: `python -m src.report | tee data/processed/results_tables.md > /dev/null`. Against the previous version, the 4b and 6a primary and verdict tables and the drift section are byte-identical. No earlier secondary row changed. Added: the transformer-tuned column, the 6c family and verdict tables, one sensitivity table (6c only), and secondary rows for the four 6c pairs.

### Problems hit and how we solved them
- None in the runs. The candidate tables print the learning rate as `0.0` (rounding to 4 decimals); `selected.json` holds the actual values. Recorded in the pre-registration entry above.

### Surprises in the data or results
- The same encoder moved from last of four to above the baseline on three of four co-primary measures, indistinguishable from Claude, and below Gemini on test. The recipe and selection changes (loss weighting, learning rate, 5 epochs with per-epoch checkpoints selected on validation) were the only differences.
- 6a's largest per-label deficits closed: Change Of Control 0.1718 to 0.5231, Liquidated Damages 0.1500 to 0.5797, Covenant Not To Sue 0.2692 to 0.8852 (test F1, descriptive).
- On Volume Restriction, where the other four models score 0.0000 to 0.1481 test F1, transformer-tuned scores 0.4242.
- Calibration flipped direction: 6a was underconfident in every bin from 0.2 to 0.9; 6c is overconfident from 0.1 up.

### Caveats
- Post-hoc, with two test looks for the transformer approach. The shift macro-F1 claim over the baseline does not hold at the 24-comparison level, and the other two shift claims over the baseline are marginal.
- One run per configuration on MPS, which is not bitwise deterministic. The grid's pattern (weighted ahead at every epoch) is one seed.
- The claims against Claude and Gemini carry their contamination caveat (docs/plan.md Limitations).

### Resume-worthy
- Diagnosed a fine-tuned legal-BERT that came last of four, pre-registered a post-hoc successor (loss weighting and learning-rate grid, validation-only selection, a stricter interval for the second test look), which beat a TF-IDF baseline and was statistically indistinguishable from Claude Sonnet 5 on held-out contracts; both results are reported.

## 2026-09-29: Step 6b, open model on Fireworks pre-registered and code placed (before any call)

### What we built
- `src/llm/clients.py`: `FireworksClassifier`, raw `httpx` to Fireworks' OpenAI-compatible chat completions endpoint, so the request body is exactly what the cache hashes. `fireworks_cost` (completion tokens include reasoning tokens). A response without token usage is charged the worst-case cost and flagged, so a paid call is never booked as free. `make_classifier` dispatches through a provider dict, and an unknown provider raises instead of falling through to Gemini.
- `src/llm/run.py`:
  - `iteration_run`, extracted from `iterate` without changing its behaviour: the iteration windows plus the casebook windows.
  - `smoke-check`: judges the `--limit 3` smoke with the Step 3 `smoke_check` criteria and projects the remaining spend from the measured cost per call.
  - The pre-registered rules are enforced in code for any model with a `frozen_protocol` in its config (`fireworks-deepseek`):
    - `iterate` runs only prompt v3 at batch size 10, without `--rerun` or `--subset`, and its smoke is exactly `--limit 3`.
    - The smoke writes `models/<key>/smoke_<version>.json` before any call (status "started") and again when it finishes, with the calls that returned and the failures of that invocation. `smoke-check` judges only those calls, so a later rerun cannot fill a gap. An interrupted smoke stays "started" and counts as a failure: no resume.
    - A second smoke is refused unless the judged invocation finished with no model output and only setup errors (HTTP 401, 402, 403 or 404, or an exception in our own code), and `--after-setup-fix` is given. The earlier invocation is kept in the marker. A 400 or 422, or exhausted retries, count as a smoke failure.
    - A full `iterate` is refused unless the judged smoke passed.
  - `RUN_SETTINGS` gains `reasoning_effort`. Claude's and Gemini's frozen settings are unchanged, because a spec without the key contributes nothing.
  - The Step 3 commands `estimate`, `yardstick`, `estimate-version` and `gate-v4` loop over `config.STEP3_MODELS` (Claude, Gemini), so their historical output is unchanged.
- `src/config.py`: the `fireworks-deepseek` spec, `STEP3_MODELS`, the 6b comparison family, and a second secondary pair. `src/report.py`: the `fireworks-deepseek` column.
- `pyproject.toml`: `httpx` declared (already in the lock at 0.28.1). `.env.example`: `FIREWORKS_API_KEY`.
- Tests (offline, `httpx.MockTransport`):
  - the payload fields;
  - usage, cost, and reasoning tokens counted once;
  - a 429 retried, a 400 raised, a timeout recorded as `connection:` and failing the smoke check;
  - unknown finish reasons and missing cache counts;
  - provider dispatch;
  - unchanged frozen Claude and Gemini settings;
  - an end-to-end `run_calls` with the config spec and a ledger;
  - `iteration_run` matching `iterate`, and the smoke reading its first three calls;
  - `smoke-check` output and registration;
  - the 6b family and unchanged 4b, 6a and 6c report tables.
- Plan reviews: `docs/reviews/2026-09-28-6b-r1.md` and `-r2.md`.

### Decisions made
Fixed before any Fireworks call.
- **Question:** can an open-weights model, served by Fireworks under the frozen LLM protocol with no prompt iteration of its own, match Claude and Gemini? Every other model's validation, test and shift results were known when this was fixed; no DeepSeek output was.
- **Model:** DeepSeek V4.1 Flash, key `fireworks-deepseek`, ID `accounts/fireworks/models/deepseek-v4p1-flash`.
  - Prices from the Fireworks docs pricing table (Standard tier, per 1M tokens): input $0.30, cached input $0.006, output $1.20. The model card shows $0.22 / $0.66; the higher figures are used for the budget.
  - The ID, the three prices, JSON-schema support and `reasoning_effort` "none" are checked on the model page before any call. Any difference is amended here and in config, and logged, before the smoke run.
  - Standard (global) tier: CUAD is public.
  - Alternatives considered: GLM 5.3 Flash (cheaper), GLM 5.3 and Qwen 3.8 Max (stronger, about $31 and $44 by a rough estimate).
  - Why rejected: DeepSeek V4.1 Flash is in the same tier as Gemini 3.8 Flash at low cost. GLM 5.3 Flash is kept as the fallback.
- **Protocol:** Gemini's frozen v3 (prompt hash 8ec29d0ea6ca: the v2 instructions plus retrieved train examples), batch size 10, sparse scores at 0.1 or above, Rule B thresholds on full validation. No iteration and no other version.
- **Run settings (frozen with the prompt):**
  - `seed` 42 (best effort, and part of the frozen run settings, so a changed seed is refused after freezing); temperature at the provider default, as for Gemini; `max_tokens` 8000.
  - `reasoning_effort` "none". Gemini ran at thinking level "low" but recorded 0 thought tokens across its v3 calls, and JSON-schema mode disables reasoning output on Fireworks. Reasoning tokens are printed by the smoke check and reported descriptively, not as a failure criterion.
- **Smoke gate:** `iterate --limit 3`, judged on its first invocation only, with no resume, by the Step 3 `smoke_check` criteria. A failure means any of:
  - fewer than 3 records;
  - an output above 6,000 tokens or a latency above 90 s;
  - a `connection:`, `408` or `504` retry error;
  - a segment unparsed after its retry.

  **Setup errors are not smoke failures.** A request that never reached the model is fixed, logged and rerun: 401, 402, 403, 404, or an exception in our own code. The judged invocation is the first one the endpoint accepts. A 400 or 422 rejecting the schema or `reasoning_effort`, retries that give up, and a budget stop count as failures.
- **Fallback:** on a smoke failure, GLM 5.3 Flash (`accounts/fireworks/models/glm-5p3-flash`; $0.15 input, $0.03 cached, $0.50 output) replaces DeepSeek once, under the same protocol, settings and gate.
  - The switch changes the `LLM_MODELS` entry (key `fireworks-glm-flash`), `COMPARE_FAMILIES["6b"]`, the secondary pair and `report.MODELS`, with the matching tests and commands.
  - It is committed and logged before the new smoke. If GLM also fails, 6b ends with no model.
  - After a pass, nothing triggers the switch, whatever the iteration or validation output shows.
  - If the model is retired, or keeps returning non-transient errors before the held-out run completes, 6b ends without a held-out result, and that is logged.
- **Health, repeat check and held-out:** as for Claude and Gemini (Steps 3af to 3ah):
  - a validation or held-out run above the 5% below-floor share is redone once;
  - the repeat check uses 30 windows with 2 extra runs;
  - one held-out run on test and shift.
- **Budget:** the same ledger, $150 hard cap and $100 soft checkpoint, with about $53.70 spent (3ah).
  - 6b makes about 2,727 calls: 357 iteration (reused by validation), 855 new validation, 60 repeat, 985 test and 470 shift.
  - The smoke check projects the rest from the measured cost per call before the full run.
- **Comparisons, family 6b:** `fireworks-deepseek` minus baseline, minus Claude and minus Gemini, on test Rule A and shift Rule C, with micro- and macro-F1 co-primary.
  - 12 comparisons at 99.583%, with 10,000 paired resamples.
  - No sensitivity check: this is the model's first and only test look.
  - Secondary, no claim: `fireworks-deepseek` minus `transformer-tuned`.
  - The ten earlier compare files must regenerate byte-identically.
- **What 6b can say:** whether this open model, under a protocol it did not shape, reaches the proprietary LLMs on this data. Limits:
  - Against Claude, both the model and the prompt differ (v3 against v2).
  - v3 was selected on Gemini's own iteration run, which favours Gemini.
  - Fireworks serving (quantization, kernels) may differ from self-hosted weights, so self-hosting is a direction, not a measurement.
  - DeepSeek carries the CUAD contamination caveat.
  - The recorded served model is the requested ID, not a weights version.
- **Roadmap after 6b:**
  - Step 7, the service, designed for human review: highlighted clauses with confidence, and a high-recall option tuned on validation only.
  - Step 8, deployment.
  - Step 9, a fresh test set of non-CUAD contracts, which also removes the contamination caveat.
  - Step 10, an ensemble (for example the tuned legal-BERT with Gemini), evaluated only on Step 9's set.

## 2026-09-29: Step 6b, model page check before any call (amendment)

### Decisions made
- **Prices amended to the model page.** The DeepSeek V4.1 Flash page (Serverless, Standard) lists input $0.22, cached input $0.007 and output $0.66 per 1M tokens. The pre-registration used the docs table ($0.30, $0.006, $1.20). Config and tests now use the model page prices, so the ledger and the reported cost per call match what Fireworks bills.
  - Alternatives considered: keep the higher figure of each pair for the budget.
  - Why rejected: it would inflate the reported cost per call, and the budget has ample room at either price.
- **Confirmed, unchanged:**
  - the ID `accounts/fireworks/models/deepseek-v4p1-flash` (status Ready, serverless);
  - JSON-schema output in the request shape used (`response_format` of type `json_schema` with `name` and `schema`, per the Structured Outputs guide);
  - `reasoning_effort` "none" disables reasoning (chat completions API reference).
- No Fireworks call had been made. Nothing else in the pre-registration changes.

## 2026-09-29: Step 6b, DeepSeek on Fireworks evaluated once and compared (Step 6b complete)

### What we built
Nothing new in `src/` after the price amendment (f0d385c). `docs/results.md` gained an "Open model on Fireworks (Step 6b)" section, a calibration column and cost rows. `docs/plan.md` marks 6b complete and sets the roadmap. `README.md` shows six models.

### Decisions made
- None after the smoke gate. The gate passed on its first judged invocation, so the GLM 5.3 Flash fallback was not used. Validation and the held-out run were healthy, so neither was redone. The held-out run ran once.
- **Roadmap after 6b:**
  - Step 7, the service, designed for human review: highlighted clauses with confidence, and a high-recall option tuned on validation only.
  - Step 8, deployment.
  - Step 9, a fresh non-CUAD test set, which also removes the contamination caveat.
  - Step 10, an ensemble, evaluated only on Step 9's set.
  - Alternatives considered: an ensemble evaluated on the CUAD test set now.
  - Why rejected: every component has already been seen on that test set, so a combination chosen after those results would be judged on data that shaped it.

### Numbers measured
- Smoke: `python -m src.llm.run iterate --model fireworks-deepseek --prompt v3 --batch-size 10 --limit 3 --max-cost 1` and `smoke-check`; files `data/processed/llm_smoke_fireworks-deepseek.txt`, `data/processed/llm_smoke_check_fireworks-deepseek.txt`, `models/fireworks-deepseek/smoke_v3.json`.
  - PASS, judged invocation 2026-09-29T16:15:46 UTC, 0 setup reruns. 3 calls, 0 retries, 0 parse failures, 0 reasoning tokens, maximum output 56 tokens, maximum latency 2,131 ms, $0.00178 per call. Projection for the rest of 6b: $4.86.
  - All 30 segments were predicted empty; none has a gold label, and Gemini's cached v3 responses for the same windows are also empty.
- Iteration: `python -m src.llm.run iterate --model fireworks-deepseek --prompt v3 --batch-size 10 --max-cost 1`; file `data/processed/llm_iterate_fireworks-deepseek_v3.txt`.
  - 23 contracts, 3,354 segments, threshold 0.5: micro-F1 0.626, macro-F1 0.6042, macro-AP sparse 0.5778, none FP 0.0557, parse failures 0.0.
  - 345 calls (354 new including the casebook), 0 parse retries, 0 transport retries; tokens prompt 2,624,440, cached 1,252,958, completion 31,270, reasoning 0; cost $0.3311; latency per call median 1,689 ms, p95 3,503 ms. Health 0 of 345 below floor; empty-set share 0.8232; mean labels listed 0.2257.
  - Casebook: 10 of 14 pass (not a selection criterion).
- Freeze: `python -m src.llm.run freeze --model fireworks-deepseek --prompt v3 --batch-size 10`; file `data/processed/llm_freeze_fireworks-deepseek.txt`, `models/fireworks-deepseek/prompt.json` (v3, hash 8ec29d0ea6ca).
- Full validation: `python -m src.llm.run val --model fireworks-deepseek --max-cost 3`; file `data/processed/llm_val_fireworks-deepseek.txt`.
  - 97 contracts, 11,656 segments, threshold 0.5: micro-F1 0.6444, macro-F1 0.6038, macro-AP sparse 0.5791, none FP 0.0472, parse failures 0.0.
  - 1,212 calls, 855 new; 0 parse retries, 0 transport retries; cost all calls $0.9735; latency per call median 1,606 ms, p95 3,456 ms. Health 1 of 1,212 below floor (share 0.0008; outside the iteration contracts 0.0012); empty-set share 0.8215; mean labels listed 0.2364.
- Rule B thresholds: `python -m src.llm.run thresholds --model fireworks-deepseek`; file `data/processed/llm_thresholds_fireworks-deepseek.txt`, `models/fireworks-deepseek/thresholds.json`. Pooled labels as pre-registered (5), pooled threshold 0.61; per-class thresholds 0.2 to 0.81. Validation with Rule B (optimistic): micro-F1 0.677, macro-F1 0.6455, none FP 0.0398.
- Repeat check: `python -m src.llm.run repeat --model fireworks-deepseek`; file `data/processed/llm_repeat_fireworks-deepseek.txt`, `data/eval/llm_repeat_fireworks-deepseek.json`. 295 segments, 3 runs: all-runs exact agreement 0.9627; pairwise 0.9729, 0.9729, 0.9797; none-versus-some flip rate 0.0271, 0.0237, 0.0169; mean absolute confidence difference 0.0759 to 0.0933; per-label agreement 0.993 to 1.000; parse failures 0, 0, 0. New spend $0.0119.
- Held-out run, once: `python -m src.llm.run heldout --model fireworks-deepseek --max-cost 4`; file `data/processed/llm_heldout_fireworks-deepseek.txt`.
  - Test: 985 calls, 9,378 segments, 0 parse failures, 0 retries; health 3 below floor (share 0.0030); cost $0.7452; latency per call median 1,524 ms, p95 3,560 ms. Record window 2026-09-29T17:35:20 to 17:55:01 UTC.
  - Shift: 470 calls, 4,584 segments, 0 parse failures, 0 retries; health 0 below floor; cost $0.3726; latency per call median 1,885 ms, p95 4,193 ms. Record window 17:55:03 to 18:04:28 UTC.
- Metrics and intervals: `python -m src.evaluate model fireworks-deepseek`; files `data/processed/eval_fireworks-deepseek.txt`, `data/eval/fireworks-deepseek.json`. Version `accounts/fireworks/models/deepseek-v4p1-flash|prompt v3 8ec29d0ea6ca|thresholds 01261b8608c6`. 2000 resamples.
  - Test Rule A (26 labels): macro-F1 0.6828 [0.6570, 0.7076], micro-F1 0.7136 [0.6904, 0.7398], macro-AP sparse 0.6383 [0.6138, 0.6771], none FP rate 0.0370 [0.0320, 0.0430].
  - Test, all 33: macro-F1 0.6655 [0.6351, 0.6918], micro-F1 0.7087 [0.6857, 0.7345].
  - Shift Rule C (17 labels): macro-F1 0.5552 [0.4984, 0.6199], micro-F1 0.5842 [0.5284, 0.6440], none FP rate 0.0489 [0.0398, 0.0568]. Franchise macro-F1 0.5225 [0.4688, 0.6000]; Transportation 0.5143 [0.4115, 0.6469].
  - Test minus shift, Rule C: macro-F1 +0.1571 [+0.0888, +0.2183], micro-F1 +0.1543 [+0.0903, +0.2153].
  - Calibration on test: pooled ECE 0.0019 [0.0016, 0.0021]; overconfident from 0.1 to 0.8 (for example 0.5068 against 0.2947 in [0.5, 0.6), 207 pairs), close at the top (0.9256 against 0.9137 in [0.9, 1.0], 591 pairs).
  - Failing labels on validation: Post-Termination Services and Volume Restriction.
- Paired comparisons, family 6b (10,000 resamples, Bonferroni over 12 at 99.583%): `python -m src.evaluate compare fireworks-deepseek {baseline,claude,gemini}`; printouts `data/processed/eval_compare_fireworks-deepseek_{baseline,claude,gemini}.txt`, files `data/eval/compare_fireworks-deepseek_vs_*.json`. DeepSeek minus the other model, macro-F1 then micro-F1, point [adjusted CI]:
  - Baseline, test Rule A: +0.0518 [+0.0106, +0.0953] and +0.0477 [+0.0143, +0.0790], DeepSeek higher on both. Shift Rule C: +0.0812 [+0.0046, +0.1634] and +0.0815 [+0.0152, +0.1497], DeepSeek higher on both.
  - Claude, test: +0.0075 [-0.0238, +0.0411] and -0.0019 [-0.0263, +0.0234]; shift: +0.0306 [-0.0275, +0.0812] and +0.0154 [-0.0404, +0.0614]. No claim.
  - Gemini, test: -0.0408 [-0.0698, -0.0107] and -0.0370 [-0.0593, -0.0140], Gemini higher on both; shift: -0.0202 [-0.0652, +0.0226] and -0.0001 [-0.0497, +0.0450], no claim.
  - 6 of 12 claims.
- Secondary, DeepSeek minus transformer-tuned, 95%, no claims (`data/processed/eval_compare_fireworks-deepseek_transformer-tuned.txt`): test Rule A macro-F1 +0.0133 [-0.0099, +0.0370], micro-F1 +0.0250 [+0.0031, +0.0463]; shift Rule C macro-F1 +0.0103 [-0.0371, +0.0571], micro-F1 +0.0079 [-0.0326, +0.0509]; test none FP rate +0.0105 [+0.0070, +0.0144].
- Regression check: the ten earlier compare files regenerated byte-identically (`git diff --exit-code` printed "earlier compare files unchanged").
- Tables: `python -m src.report | tee data/processed/results_tables.md > /dev/null`. Against the previous version, only additions: the fireworks-deepseek column, the 6b family and verdict tables, and secondary rows for the four 6b pairs. No earlier value changed.
- Spend: ledger $53.71 before the smoke, $54.05 before validation, $54.68 before the repeat check, $54.69 before the held-out run, which added $1.1178. About $2.10 for 6b; ledger total about $55.81 of the $150 cap.

### Problems hit and how we solved them
- Fireworks refused to create an API key while the account had no credit (suspended, CREDIT_DEPLETED). Credit was added before any call.
- The direct model-page URL on fireworks.ai returned 404; the page was found through the Model Library search.

### Surprises in the data or results
- DeepSeek was close to Gemini on the iteration contracts (macro-F1 0.6042 against 0.6118 at 0.5) but behind it on full validation (0.6038 against 0.6455) and on test.
- It had 0 transport retries in its iteration, validation and held-out runs; Gemini had 181 in its 345 iteration calls.
- About 59% of its test prompt tokens were cache hits (4,249,752 of 7,226,459), which kept the held-out run at $1.1178.
- `seed=42` did not make it deterministic: 0.9627 all-runs agreement, the lowest of the three LLMs.

### Caveats
- Against Claude, both the model and the prompt differ (v3 against v2). v3 was selected on Gemini's own iteration run, which favours Gemini.
- Fireworks-served results; quantization and kernels may differ from self-hosted weights. The recorded served model is the requested ID, not a weights version.
- DeepSeek carries the CUAD contamination caveat (docs/plan.md Limitations).
- The shift macro-F1 claim over the baseline is marginal (adjusted lower bound +0.0046).

### Resume-worthy
- Evaluated an open-weights LLM (DeepSeek V4.1 Flash on Fireworks) under a pre-registered, frozen protocol with a judged smoke gate: statistically indistinguishable from Claude Sonnet 5 on held-out contracts at about a ninth of Claude's held-out cost, and below Gemini on in-distribution test.

## 2026-09-29: Step 7, review service pre-registered and code placed (before any new number exists)

### What we built
- `src/infer.py`: inference on new text for the served models. Each model loads through its frozen artifacts and refuses a changed one: the baseline via `load_frozen_pipeline` and `model_version`; the tuned legal-BERT via `selected.json`, `model_version` and `check_recipe`; DeepSeek via `load_frozen` and the same `_version_tag` string its validation predictions carry. A model that fails to load is left out with the reason. Records follow the shared prediction format plus `scored`.
- DeepSeek in the service: cache namespace `service`, its own ledger `data/llm_cache/service_ledger.jsonl`, a per-request worst-case cap, and errors for a budget stop (402) and for every call failing (502). A failed call or parse failure marks segments "not classified" instead of empty.
- `src/pdf_text.py`: pypdf text layer, Tesseract OCR (via pypdfium2 rendering) for pages without one, a warning when Tesseract is missing, `PdfError` for unreadable files.
- `src/high_recall.py`, `src/service_reference.py`, `src/extraction_eval.py`: the measurements below.
- `service/app.py`: FastAPI with `/health`, `/models`, `/classify`, `/classify/pdf`, and a review page that highlights flagged segments with label and confidence, marks unscored ones, and shows fixed notices (every flag needs a lawyer's check; unflagged text is not cleared; DeepSeek sends text to Fireworks).
- `src/config.py`: Step 7 settings; `SERVICE_MODELS`, `SERVICE_LLM_CAP_USD`, `SERVICE_REQUEST_CAP_USD` and `SERVICE_MAX_UPLOAD_MB` are read from the environment. `pyproject.toml`: pypdf, pypdfium2, pytesseract, pillow, python-multipart.
- Tests: `tests/test_{high_recall,infer,pdf_text,extraction_eval,service}.py`, offline with stub models.
- Plan reviews: `docs/reviews/2026-09-29-7-r1.md` and `-r2.md`.

### Decisions made
Fixed before any Step 7 number is computed. No model is retrained, no prompt or frozen artifact changes, and no test or shift data is read.
- **Models served:** the baseline and the tuned legal-BERT (local, no cost), and DeepSeek on Fireworks (optional API model).
  - Alternatives considered: all six models; local models only.
  - Why rejected: Claude and Gemini add cost and code without a use the three do not cover, and 6a is weaker than 6c; local-only drops the strongest model served.
- **High-recall operating point (validation only):**
  - Per label: the lower of the Rule B threshold and the highest Rule B grid threshold (0.01 to 0.99) with validation recall at least 0.90. If no grid threshold reaches 0.90, that second value is the lowest grid value. A label with no validation positives keeps Rule B. Labels with fewer than 10 validation contracts share one grid threshold found on their pooled decisions, each then capped by its own Rule B threshold.
  - Inputs are the existing validation predictions; the command refuses a file whose model version, label order, segment set or labels differ from the served model and current data.
  - Reported per model and operating point on validation: micro- and macro-F1, micro precision and recall, none FP rate, per-label achieved recall and the labels below 0.90. Descriptive and optimistic (tuned on the same set); no claims.
  - Alternatives considered: the highest threshold reaching 0.90 even above Rule B; one pre-registered test look.
  - Why rejected: the first can flag less than balanced for labels where Rule B already exceeds 0.90 recall; the second is another look at a test set every model has already seen. Step 9's fresh set is the clean check.
- **Extraction quality (97 validation contracts):**
  - PDFs matched to titles by exact `title_key`, then a unique prefix, as in Step 1a; the command refuses unless all 97 match.
  - Gold text: the CUAD JSON context. Gold contract labels: kept labels with a positive span in `spans.parquet`.
  - Both texts are scored the same way: `segment_text` on the whole text, fresh predictions from the baseline and the tuned legal-BERT at Rule B thresholds, contract label set = union over segments.
  - Metrics: pooled word-multiset precision and recall of the PDF text against gold (lowercased, whitespace-split); contract-level micro-F1 of label sets against gold for each text and model, and gold minus PDF. 95% intervals from 2,000 paired contract resamples (stream `extraction`). Descriptive, no claims. DeepSeek excluded (cost).
  - OCR: forced on 10 contracts sampled with the config seed (stream `extraction_ocr`), with no page limit; per-contract values only. The CUAD PDFs are digitally generated, so this is likely optimistic against real scans.
  - The command refuses to run without Tesseract.
- **Service spend:** a separate ledger capped at the lower of $5 and $150 minus the research ledger total, fixed at app start; one uvicorn worker, so one ledger per process. A request is refused before any call if its worst-case cost, one attempt per call, exceeds $0.50 (about 65 windows, about 650 segments) or what is left of the service budget. A call whose reply does not parse is retried once, so one request can cost up to about $1.00; the service cap still holds.
  - Alternatives considered: a separate $5 cap alone.
  - Why rejected: total project spend could then pass the $150 cap.
- **Per-document input check:** the document's out-of-vocabulary rate (drift's definition) as a percentile of the 97 validation contracts' rates. Descriptive only: the calibrated Step 5 monitor works on batches of 5 contracts.
- **Step 8 note:** DeepSeek serving needs `segments.parquet` (gitignored) for retrieval, and the local models need their gitignored weights.

## 2026-09-30: Step 7, review service: high-recall thresholds, extraction quality, service check

### What we built
- Code review before the code commit (`scripts/review.sh`, four rounds; GPT-5.6 Sol was over its usage limit, so the reviewer was Cursor's Grok 4.5, overridable now via `REVIEW_MODEL`). Applied:
  - the high-recall note no longer says the target was reached; labels below target on validation are named in every high-recall response;
  - the extraction command refuses unless every validation contract matches its own PDF;
  - an OCR failure is a per-page warning, not a server error;
  - a short text layer is kept when OCR cannot run, except under forced OCR;
  - a request is refused before any call if its worst case exceeds what is left of the service budget;
  - the reported cost is the ledger spend of the request, so cache hits cost nothing;
  - tests for PDF matching, the OOV rate and percentile, the reference version guard and the below-target notes;
  - simplifications: segment index map, candidate directory read once, a shared predictor helper, one import hoisted.
- Rejected with reasons:
  - empty-password encrypted PDFs reaching OCR undecrypted: PDFium tries an empty password itself, and an OCR failure is now a warning;
  - the budget check refusing a fully cached repeat near the cap: rare, and it refuses rather than overspends;
  - `/models` on a malformed eval file: only the evaluate command writes those files;
  - reusing the baseline vectorizer for the OOV check: `Predictor` does not expose the pipeline, and it saves one load at startup;
  - reusing (system, user) inside `run_calls`: it changes `src/llm/run.py`, which the frozen research runs and cache keys depend on;
  - deriving micro precision and recall from the per-label table: `_report` already does.
- `scripts/service_check.py`: one validation contract (143) through the running service, as text and as PDF, both operating points for the local models, and one DeepSeek request. Two review rounds: the validation-only guard passed for a missing contract id (fixed); the second round had no findings.
- Commits: 11b2c75 (review loop rule), 74b8a70 (Step 7 pre-registration and code).

### Decisions made
- The pre-registered per-request cap counts one attempt per call; a retry after an unparsable reply can take one request to about $1.00. Kept, and recorded in the pre-registration before any service number existed.
  - Alternatives considered: counting two attempts per call.
  - Why rejected: it halves the document size the service accepts (about 32 windows) for a case the $5 service cap already bounds.
- The high-recall rule is kept as pre-registered despite its precision cost, which is reported below.

### Numbers measured
- High-recall operating point, validation (11,656 segments; pooled labels: Joint Ip Ownership, Most Favored Nation, No-Solicit Of Customers, Non-Disparagement, Third Party Beneficiary). Balanced, then high recall:
  - Baseline (9692b04f03fb): micro-F1 0.6307 to 0.2872, macro-F1 0.5670 to 0.3348, micro precision 0.6667 to 0.1734, micro recall 0.5985 to 0.8344, none FP rate 0.0300 to 0.2777. Thresholds lowered for 32 of 33 labels; 22 labels below 0.90 recall.
  - Tuned legal-BERT (w-lr2e-5/epoch-4|d51fe0f8601b): micro-F1 0.6763 to 0.0863, macro-F1 0.6269 to 0.2320, micro precision 0.6883 to 0.0454, micro recall 0.6647 to 0.8762, none FP rate 0.0264 to 0.1443. 32 of 33 lowered; 17 below 0.90.
  - DeepSeek: micro-F1 0.6770 to 0.5771, macro-F1 0.6455 to 0.5632, micro precision 0.6806 to 0.4724, micro recall 0.6734 to 0.7414, none FP rate 0.0398 to 0.0923. 29 of 33 lowered; 26 below 0.90.
  - Command: `python -m src.high_recall | tee data/processed/high_recall.txt`
  - File: `models/service/{baseline,transformer-tuned,fireworks-deepseek}_thresholds_high_recall.json`
- OOV reference, 97 validation contracts: min 0.0008, 25% 0.0114, median 0.0285, 75% 0.0439, 95% 0.0729, max 0.1416.
  - Command: `python -m src.service_reference | tee data/processed/service_reference.txt`
  - File: `models/service/reference.json`
- Extraction, 97 validation contracts (95%, 2,000 paired contract resamples):
  - Text layer against gold text: word precision 0.9788 [0.9757, 0.9817], recall 0.9819 [0.9797, 0.9839]; 1,759 pages, 15 pages in 7 contracts sent to OCR.
  - Contract-level micro-F1, gold text then PDF text, gold minus PDF: baseline 0.8245 [0.8078, 0.8409], 0.8122 [0.7945, 0.8292], +0.0123 [+0.0037, +0.0209], label set changed for 47 contracts; tuned legal-BERT 0.8354 [0.8168, 0.8534], 0.8377 [0.8204, 0.8539], -0.0023 [-0.0123, +0.0079], 51 contracts.
  - Forced OCR on 10 seeded contracts (20, 53, 140, 143, 151, 287, 291, 335, 399, 407; 1 to 53 pages): word precision 0.9702 to 0.9918, recall 0.9619 to 0.9878.
  - Command: `python -m src.extraction_eval | tee data/processed/extraction_eval.txt`
  - File: `data/eval/extraction.json`
- Service check, contract 143 (4 gold labels): every model found 3 of 4 at the balanced point (extras: baseline 1, tuned legal-BERT 0, DeepSeek 1); at high recall the baseline found 4 of 4 with 9 extras and the tuned legal-BERT 4 of 4 with 23 extras. Text and PDF gave the same labels. OOV rate 0.0408, validation percentile 72.2. 12 requests, all HTTP 200.
  - Command: `python -m scripts.service_check --deepseek | tee data/processed/service_check.txt`, server log `data/processed/service_run.txt`
- Spend: research ledger $55.8089 before and after; service ledger $0.0079 (one DeepSeek request, 5 windows). `git diff --exit-code data/eval data/predictions` clean.

### Problems hit and how we solved them
- Run together with the other setup commands, `brew install tesseract` stopped at its confirmation prompt without installing; it was rerun on its own.
- The Cursor usage limit for GPT and other third-party models was reached; the review model became an environment override, and Cursor's own Grok model was used.
- Contract 407 has none of the 33 kept labels, so its per-contract F1 is undefined; the formula prints 0. Pooled figures are unaffected.
- The tokenizer warning "547 > 512" comes from the token-count call, which does not truncate; model inputs are truncated at 512 as in Step 6.

### Surprises in the data or results
- Most labels never reach 0.90 validation recall at any threshold. Their thresholds fall to 0.01, and for the tuned legal-BERT that drops precision to 0.0454.
- DeepSeek gains little recall from lower thresholds, because a label the model does not name has a score of 0.
- A pooled threshold can meet the target on the pool while one pooled label has 0.0000 recall (baseline, No-Solicit Of Customers).
- Reading PDFs costs the tuned legal-BERT nothing measurable, even though about half the contracts' label sets change.

### Resume-worthy
- Built a FastAPI contract-review service (text or PDF with OCR fallback) around frozen models, with a separately capped LLM spend ledger, and measured on validation what PDF extraction and a high-recall mode cost before exposing them.

## 2026-09-30: Step 8, deployment pre-registered and code placed (before any deployed number exists)

### What we built
- `Dockerfile`: `python:3.14-slim` with Tesseract; the CPU torch wheel at the lock's version, then the lock with `--only-binary=:all:`; code runs from `/app` with `PYTHONPATH=/app` (no `pip install .`, since `config.ROOT_DIR` comes from `__file__`); non-root user; `SERVICE_MODELS=baseline,transformer-tuned`, `SERVICE_REQUIRE_ALL_MODELS=1`, Hugging Face offline. The frozen baseline, the selected tuned legal-BERT candidate directory, `models/service/` and the two `data/eval` files read by `/models` are baked in; `.gcloudignore` lists them, since without it Cloud Build applies `.gitignore` and drops the weights.
- `deploy/cloudrun.sh` (Cloud Build, Artifact Registry, Cloud Run by digest), `deploy/gke.sh` with `deploy/k8s/` (temporary Autopilot cluster from the same digest; `down` deletes it).
- `web/`: a static Vercel front end that lists only the models `/models` serves and renders response text through `textContent` only. `/classify/pdf` now also returns the extracted text so the page can show it.
- `service/app.py` and `src/config.py`: strict startup (`SERVICE_REQUIRE_ALL_MODELS`: a model that fails to load fails the container, since `load_predictors` otherwise leaves it out and the service still reports healthy); `SERVICE_MAX_TEXT_CHARS` (default 1,000,000; longest CUAD contract 338,211 characters) returning 413 for pasted and PDF text; CORS only for `SERVICE_CORS_ORIGINS`, GET and POST, `Content-Type`, no credentials.
- `scripts/deploy_parity.py` (below); `scripts/service_check.py --url`.
- Tests: `tests/test_deploy_parity.py`, additions to `tests/test_service.py`.
- Plan reviews: `docs/reviews/2026-09-30-8-r1.md` and `-r2.md`.

### Decisions made
- **Where it runs:** Cloud Run is the live deployment; the same image is deployed once to GKE Autopilot, checked, and the cluster deleted. Vercel serves a static front end that calls Cloud Run.
  - Alternatives considered: GKE as the live deployment; a Vercel Python function.
  - Why rejected: an idle GKE cluster costs money while Cloud Run scales to zero; PyTorch and the tuned legal-BERT exceed Vercel's function size limit.
  - Amends `docs/plan.md` Step 8 ("GKE and Vercel"). Its env-configured "model artifact location" and "rate limits" become: artifacts at the `src/config.py` paths inside the image, versioned by the image digest; rate limit `--max-instances 1 --concurrency 4` plus the text and upload caps.
- **Access:** public, DeepSeek off. No API key in the cloud and no API spend.
  - Possible later change, not built: a key-protected DeepSeek option (Fireworks key in Secret Manager, a demo access-key header, a cloud-side spend cap), only if a specific interview needs it.
- **Artifacts baked into the image**, built by Cloud Build from the local folder.
  - Alternatives considered: weights in a Cloud Storage bucket downloaded at startup.
  - Why rejected: one more moving part and slower cold starts; the image digest already pins code and models together.
- **Cost guard:** Cloud Run `--max-instances 1`, `--min-instances 0`, `--timeout 900`, 2 vCPU, 8 GiB. A billing budget alert notifies but does not stop spend; the hard bound is one instance.
- **Parity check (pre-registered):** does the deployed service reproduce the evaluated validation predictions?
  - Sample: 20 validation contracts with the config seed (stream `deploy_parity`); the command refuses a contract whose segments are not all validation. No test or shift text is sent.
  - For each contract, model (baseline, tuned legal-BERT) and operating point (balanced, high recall), the CUAD gold text goes to `/classify`. Served segments must equal the contract's `segments.parquet` rows by `(start, end)`, excluded rows included; excluded segments (never predicted) are skipped and counted.
  - Expected flags: `data/predictions/{baseline,transformer-tuned}_val.parquet` with the local threshold files, built through `infer.artifacts` and `infer._thresholds`. Rule B files are covered by the version hashes; the high-recall files are not, so a divergent one in the image shows as disagreements. The stored label order must equal the local `labels.json`.
  - The version the service reports must equal the local version (`baseline.model_version()`, `selected.json`).
  - Measured per model and point over the 20 contracts: (segment, label) pairs, flag disagreements, pairs flagged by either side, excluded segments (sums); max absolute confidence difference over pairs flagged on both sides (max); failed requests, timeouts included, with contract ids.
  - Pass rule: baseline, 0 disagreements at both points; a nonzero count is investigated, not excused (arm64 and x86_64 arithmetic can differ in the last bits). Tuned legal-BERT, at each point, disagreements at most 0.1% of all pairs and at most 1% of the pairs flagged by either side (stored predictions came from MPS float32, the container runs CPU float32). Any failed request or version mismatch fails. A failed check is reported, and the deployment is not linked from the README until the cause is found.
  - Run on Cloud Run and on GKE before teardown, same image digest.
  - Descriptive, no rule: cold start time, per-segment latency on the parity requests, image size.

## 2026-10-04: Step 8, deployment: Cloud Run live, GKE parity check, Vercel front end

### What we built
- Live deployment: Cloud Run service `clause-review-api` (us-central1) from image `us-central1-docker.pkg.dev/cuad-clause-classifier/cuad/service@sha256:fd7e1f4c4abc10a42dae0f49588fb3648eb6a56e6943ea6d0e7665c30ee0ce54` (commit 2a46a39); static front end on Vercel, https://clause-review-alpha.vercel.app, deployed from the GitHub repository (`web/`). GCP project `cuad-clause-classifier` with a $10 monthly budget alert.
- Front end rebuilt from a Claude Design mockup (commit 9709fc5): start screen, loading state, results with a flag sidebar, collapsible unflagged text, confidence badges and keyboard navigation, high-recall warning, model comparison, export, phone layout. Clause definitions are CUAD's own category descriptions (`scripts/build_clause_definitions.py`, `web/clauses.json`). The API now also returns PDF page offsets and its size limits, and `/classify/pdf` returns the extracted text.
- `deploy/gke.sh check`: creates the cluster, runs the parity check and always deletes the cluster, with the delete retried.
- `scripts/deploy_parity.py`: a fresh connection per request (no keep-alive), still no retries; progress line per request.
- Commits: 13c59ce (pre-registration and code), 9709fc5 (front end), 9ef106d, 2a46a39, 63e25b9, 1c4a3d6 (Cloud Run parity), a2b87a8 (GKE parity).

### Decisions made
- Maximum Cloud Run instances raised from the pre-registered 1 to 3, after the Cloud Run parity check.
  - Alternatives considered: keep 1; 5.
  - Why rejected: with 1 instance a second visitor gets "Rate exceeded" while a long review runs, which the deployment hit during the parity check; one ledger per process only mattered for DeepSeek, which is off. 5 raises the worst-case spend for little gain. Idle cost stays zero (minimum 0).
- GKE parity rerun after run 1 failed, with one change to the client (a fresh connection per request). Run 1 is kept and reported as a failure; no retry was added, so the pass rule is unchanged.
- Service named `clause-review-api` (the name visitors see is the front end's); the Vercel domain is `clause-review-alpha` because `clause-review` was taken.
- Cloud Run service created in the Console with the settings `deploy/cloudrun.sh` uses (2 vCPU, 8 GiB, concurrency 4, timeout 900 s, startup CPU boost, request-based billing); `SERVICE_CORS_ORIGINS` set to the Vercel origin.

### Numbers measured
- Parity, Cloud Run (20 validation contracts, 3,023 segments, 99,759 (segment, label) pairs per model and point): 0 disagreements at every model and point; flagged by either side 420 and 2,401 (baseline, balanced and high recall), 432 and 9,216 (tuned legal-BERT); max confidence difference 8.88e-16 (baseline), 2.86e-06 and 4.17e-06 (tuned); 0 failed requests; all PASS. Served versions match the frozen ones. The run spanned two revisions of the same image (the second added the CORS variable).
  - Command: `python -m scripts.deploy_parity --url https://clause-review-api-128190849177.us-central1.run.app --target cloudrun`
  - File: `data/eval/deploy_parity_cloudrun.json`, `data/processed/deploy_parity_cloudrun.txt`
- Parity, GKE run 1: one ReadTimeout (contract 508, tuned legal-BERT, balanced), so that row covers 2,970 segments and 98,010 pairs, 0 disagreements, and fails; the other three rows pass with 0 disagreements. Run 2: all four rows PASS, 0 disagreements, 0 failed requests; max confidence difference 2.44e-06 and 6.32e-06 (tuned); slowest request 121 s.
  - Command: `python -m scripts.deploy_parity --url http://104.154.49.196 --target gke`
  - File: `data/eval/deploy_parity_gke_run1.json`, `data/eval/deploy_parity_gke.json`, and the matching `data/processed/` text files
- Cold start on Cloud Run: about 72 s from instance start to application startup complete (service logs). Image 1,020,632,779 bytes; first build 5 min 26 s, rebuild 2 min 27 s.
- Cost, 1 to 4 October 2026, after credits: US$11.69 (Kubernetes Engine $8.25, Cloud Monitoring $1.84, Networking $1.55, Cloud Storage $0.03, Cloud Run $0.00, Compute Engine $0.00), from Billing reports; the budget alert reached 100%.

### Problems hit and how we solved them
- The first Cloud Build upload was 10.1 GiB in 14,898 files: `.gcloudignore`'s "ignore everything, re-include" patterns let whole re-included folders through (LLM caches, raw data, all checkpoints). Stopped before any object was stored; rewritten as an exclusion list (86 files, 462.6 MiB), checked with `gcloud meta list-files-for-upload`.
- The first revision failed to start: the strict startup check refused because `model.safetensors` is written owner-only (0600) and the non-root service user could not read it. Fixed by copying `models/` owned by that user.
- The front end hung on "Loading models…": the CORS origin had a trailing slash, and the first request after idle met a 72 s cold start (one `/models` call failed with "no available instance"). Fixed the origin; the page now retries for up to 150 s with a visible message.
- `kubectl` was installed into the gcloud SDK's own directory, not on PATH; `gke.sh` now adds it.
- GKE run 1 lost one request to a silently dropped keep-alive connection (above).
- The GKE cluster stayed up for about two and a half days after run 2, and accounts for nearly all of the $11.69. `gke.sh check` now deletes it automatically.

### Surprises in the data or results
- CPU inference reproduces the MPS-evaluated tuned legal-BERT exactly at the flag level: no flip among 99,759 pairs, even at high recall with 9,216 flagged pairs.
- The cost of the project's cloud work came from the verification cluster idling, not from the live service.

### Resume-worthy
- Deployed frozen contract-review models as one container to Cloud Run and GKE behind a static front end, and verified with a pre-registered parity check that the deployed service reproduces the evaluated validation predictions exactly (0 flag disagreements in about 400,000 label decisions).

## 2026-10-04: Step 9a pre-registration, fresh non-CUAD test set (sourcing rules, before any EDGAR request)

### What we built
- `src/fresh/`: `config.py` (frame, keyword lists, exclusion constants), `edgar.py` (EFTS and archive client, `SEC_USER_AGENT` from `.env`, at most 5 requests per second, retries with backoff), `source.py` (`list`, `draw`, `describe`, `bundle`), `text.py` (pinned HTML to text conversion), `build.py` (label exports to `fresh_segments.parquet` through `label_contract` at the frozen settings, and Rule F), `agreement.py` (span F1, presence agreement, Cohen's kappa), `guide.py` (writes `docs/fresh_labeling_guide.md` from CUAD train contracts only).
- `tools/labeler/`: one offline HTML file and `offsets.js`; a generated `bundle.js` holds the texts and is gitignored. Saved work is keyed by contract id and text hash, so a rebuilt text starts clean.
- `fresh` subcommands on `src.baseline`, `src.transformer`, `src.transformer_tuned` and `src.llm.run`, each with its own `fresh_run.json` marker and the existing version, recipe, frozen-prompt and label-order guards; `python -m src.evaluate fresh NAME`. `resample_weights` gains `stratify` (default unchanged).
- `.gitignore`: `data/fresh/text/`, `data/processed/fresh_segments.parquet`, `tools/labeler/bundle.js`.
- Plan reviews: `docs/reviews/2026-10-04-9a-r1.md` to `-r3.md`.

### Decisions made
- **Source:** SEC EDGAR EX-10 exhibits filed after the frozen LLMs' training cutoffs; about 30 contracts in the CUAD test set's contract-type mix (96 contracts; 22 of the 23 in-distribution types; Non-Compete/No-Solicit/Non-Disparagement has no test contracts; Franchise and Transportation are the shift set).
  - Alternatives considered: other public contract sources; a mix chosen for label coverage.
  - Why rejected: EX-10 exhibits are the population CUAD itself was drawn from, with filing dates that prove post-cutoff; the CUAD test mix keeps the fresh result comparable to the test result.
- **Training cutoffs and frame start**, looked up 2026-10-04:
  - claude-sonnet-5: training data cutoff Jan 2026 (https://platform.claude.com/docs/en/models/sonnet-5/overview).
  - gemini-3.8-flash: knowledge cutoff March 2026 (https://deepmind.google/models/model-cards/gemini-3-8-flash/, published September 2026).
  - deepseek-v4p1-flash: no published cutoff (Fireworks model page, DeepSeek API change log and release note of 2026-09-10, Hugging Face model card). Its fresh result carries that caveat.
  - `FRAME_START` = 2026-04-01, the day after the latest published cutoff. `FRAME_END` = the listing date, recorded in `data/fresh/list_report.json`.
- **Frame:** EFTS, one quoted-phrase query per CUAD contract type (`src/fresh/config.py`), run per calendar month; hits kept when the exhibit type starts with `EX-10`. Queries that reach EFTS's 10,000-hit cap are listed as truncated. The hit list is saved once to `data/fresh/candidates.parquet` (metadata only, committed); every draw reads that snapshot, never a live query.
- **Type assignment** by the exhibit description, lowercase phrase match: exactly one type matched gives that type; none is unclassified; more than one is ambiguous. A phrase contained in a longer matched phrase of another type does not count ("hosting services agreement" is Hosting, not also Service). Unclassified and ambiguous candidates leave the frame and their shares of all EX-10 hits are reported.
- **Allocation:** 30 slots in proportion to the CUAD test mix, largest remainder; ties by CUAD test count, then type name; a type that runs out passes each missing slot to the next type in remainder order that still has candidates.
- **Draw:** per type, a seeded permutation of its candidates sorted by accession and file name (stream `fresh_source/<type>`). Candidates are checked lazily in permutation order until the type is filled. When a type's permutation runs out, its capacity becomes its accepted count, the allocation is recomputed, and every type continues from where it stopped; no candidate is checked twice. Types are processed in name order. The draw stops at 30 accepted or when the frame cannot be filled. Every check is logged.
- **Exclusions, in order**, with reason codes:
  - `not_html`: the exhibit is not HTML (plain-text, PDF-only, image).
  - `fetch_error`: the document cannot be fetched after retries. `conversion_error`: unclosed script or style.
  - `too_short` / `too_long`: gold text under 5,000 or over 338,211 characters (CUAD's longest contract; the lower bound is a new choice, since CUAD's shortest is 645).
  - `amendment`: the description or first 500 characters match `\bamendment\b|\bwaiver\b|\bjoinder\b|side letter`, and do not contain "amended and restated".
  - `form_or_template`: 3 or more blank-party markers (`_{5,}`, `[●]`, `[Name`) in the first 3,000 characters.
  - `redacted`: more than 1 redaction marker (`[***]`, `[*]`, a run of 3 or more asterisks, `[REDACTED]`, `[Omitted]`) per 1,000 characters.
  - `cuad_overlap`: 8-word shingle containment of 0.20 or more against any of the 510 CUAD texts, in either direction (the larger).
  - `duplicate`: containment of 0.50 or more, in either direction, with a contract accepted earlier.
  - `prior_appearance` / `efts_error`: the 3 longest sentences of 15 to 40 words are each searched on EFTS for filings dated 2001-01-01 to the day before `FRAME_START`; the contract is rejected when all 3 return a hit (a contract with fewer than 3 such sentences is not rejected by this rule), and with `efts_error` when a query fails.
    - Alternatives considered: the single longest sentence, as first planned.
    - Why rejected: one long boilerplate sentence (counterparts, entire agreement) appears in thousands of earlier filings, so a single hit would reject most new contracts; a refiled earlier contract still hits on all 3.
- **Rejection log** (`data/fresh/draw_log.csv`, committed): type, accession, file name, reason code and measured numbers only, never a sentence or excerpt.
- **Gold text:** stdlib `html.parser`, fixed block and cell separators, whitespace collapsed per line, at most one blank line. UTF-8, else cp1252. SHA-256 of the text and of the raw HTML in `data/fresh/contracts.parquet`; the text hash goes into every label export and is checked in the labeling tool before tagging and again in `build`.
- **Contract ids:** integers from 1000 in draw order (CUAD's are 0 to 509), with accession, file name and archive URL beside them.
- **Labels (Step 9b):** a 36-item checklist (the 33 scored types plus the 3 rare CUAD types, so CUAD's exclusion rule applies unchanged); every occurrence marked; offsets in code points; exports carry no text. The labeling guide uses CUAD train contracts only for span lengths and examples and leaves out the Step 4a model-behavior cases.
- **Fresh evaluation rules, fixed now:** Rule F = scored labels present in at least 10 fresh contracts (`PER_LABEL_MIN_FRESH_CONTRACTS`); plain (unstratified) contract resampling, 2,000 resamples for intervals and 10,000 for paired differences, stream `fresh`. The comparison family, adjudication and the one fresh run per model are pre-registered in 9b, before any model sees a fresh contract.
- **Frame coverage after listing:** the draw runs as pre-registered on the 11 types that have candidates; the 11 empty types are a reported limitation. The fresh set gives each model a clean first look on those types and says nothing about the others.
  - Alternatives considered: an amendment typing unclassified exhibits by the title in their opening lines.
  - Why rejected: it would change a sourcing rule after seeing the frame counts, and the frame as listed still fills 30 slots.
- **Discipline:** no model sees a fresh text in 9a, no API spend, no frozen artifact changes; nobody reads a fresh contract body before labeling (commands print counts, reason codes and numbers; the snapshot holds exhibit descriptions only); the labeling tool is tried on a CUAD train contract.

### Numbers measured
- Frame listing, 2026-04-01 to 2026-10-04 (listed 2026-10-05T01:15:20 UTC): 59,982 unique documents matched the 22 phrases; 3,835 are EX-10 exhibits; by description, 393 (10.2%) name exactly one type, 3,442 (89.8%) are unclassified, 0 are ambiguous. No query reached the 10,000-hit cap.
  - In frame by type: Service 164, Agency 58, License 58, Consulting 54, Development 26, Distributor 11, Supply 11, Collaboration/Cooperation 4, Marketing 4, Manufacturing 2, Joint Venture 1. The other 11 types (Affiliate, Co-Branding, Endorsement, Hosting, IP, Maintenance, Outsourcing, Promotion, Reseller, Sponsorship, Strategic Alliance) have none; they hold 49 of the 96 CUAD test contracts.
  - Starting allocation of the 30 slots (before exclusions): License 4, Development 4, Distributor 3, Service 3, Collaboration/Cooperation 3, Marketing 3, Supply 3, Manufacturing 2, Agency 2, Consulting 2, Joint Venture 1.
  - Command: `python -m src.fresh.source list`
  - File: `data/fresh/candidates.parquet`, `data/fresh/list_report.json`
- `draw` and `describe` outputs are added when run.

### Problems hit and how we solved them
- The first `list` run stopped on its first query: EFTS answered HTTP 500 to all 5 attempts (waits of 1 to 8 s). The same request then succeeded 12 times in a row, so the errors were a transient burst on SEC's side. Retries raised to 8 attempts (waits up to 64 s) before any candidate was listed or checked. This also lowers the chance that a passing contract is rejected as `efts_error` during the draw; no exclusion rule changed.

### Surprises in the data or results
- None yet.

### Resume-worthy
none

## 2026-10-26: Overall precision and recall on test and shift (post-hoc, from saved predictions)

### What we built
- `scripts/micro_pr.py`: micro precision and recall per model for test Rule A, test all labels and shift Rule C, with 95% contract-level bootstrap intervals. It reads the saved held-out predictions through `src.evaluate`'s loaders, label sets and resamples, and never loads or reruns a model. It stops if the predictions' `model_version` differs from `data/eval/<model>.json`, or if the micro-F1 rebuilt from its counts differs from the recorded one.
- `tests/test_micro_pr.py`: 3 tests (hand-computed fixture shared with `tests/test_evaluate.py`, no predictions, a resample with no support).
- Results section "Overall precision and recall (post-hoc, 2026-10-26)" in `docs/results.md`.

### Decisions made
- Computed after every model's single held-out run, from the stored predictions: descriptive, no claims, no comparison family.
  - Alternatives considered: leave overall precision and recall unreported, since the harness records only per-label precision and recall on test.
  - Why rejected: the counts already exist in the saved predictions, and no model, prompt, threshold or test-set choice changes.
- Precision is 0 when nothing is predicted and recall is undefined without support, the conventions of `f1_metrics`.

### Numbers measured
- Test Rule A, micro precision / micro recall, point [95% CI]: baseline 0.7148 [0.6871, 0.7464] / 0.6233 [0.5962, 0.6524]; claude 0.7625 [0.7341, 0.7923] / 0.6741 [0.6495, 0.7017]; gemini 0.7690 [0.7396, 0.8019] / 0.7331 [0.7066, 0.7615]; transformer 0.5363 [0.5140, 0.5598] / 0.6213 [0.5939, 0.6524]; transformer-tuned 0.6972 [0.6679, 0.7276] / 0.6802 [0.6529, 0.7102]; fireworks-deepseek 0.7280 [0.6990, 0.7595] / 0.6999 [0.6721, 0.7321].
- Shift Rule C, micro precision / micro recall: baseline 0.6220 [0.5433, 0.7123] / 0.4217 [0.3617, 0.4931]; claude 0.5953 [0.5409, 0.6747] / 0.5445 [0.4751, 0.6148]; gemini 0.5923 [0.5410, 0.6637] / 0.5765 [0.5205, 0.6387]; transformer 0.4842 [0.4296, 0.5509] / 0.4893 [0.4461, 0.5385]; transformer-tuned 0.6553 [0.5950, 0.7205] / 0.5142 [0.4658, 0.5597]; fireworks-deepseek 0.6121 [0.5428, 0.6857] / 0.5587 [0.4879, 0.6342].
- Test all labels, counts and the remaining rows: `docs/results.md`.
- The rebuilt micro-F1 matched `data/eval/<model>.json` in all 18 rows.
  - Command: `python -m scripts.micro_pr | tee data/processed/micro_pr.txt`
  - File: `data/processed/micro_pr.txt`
- Tests: 303 passed, 7 warnings (1 starlette `BlockingPortal` deprecation, 6 "Mean of empty slice" from the toy LLM tests), before `tests/test_micro_pr.py` was added.
  - Command: `pytest tests -q`

### Problems hit and how we solved them
- Code review round 1: the script did not check the model version, and gave NaN precision when nothing was predicted; both fixed, with tests. A suggested per-row split check was not added, because `src.evaluate`, which produced every recorded figure, reads the same files the same way and the micro-F1 check ties the script to them. Round 2 asked for a test of `main()`; not added, because it reads gitignored data, and its version and micro-F1 checks stop the run on any mismatch.

### Surprises in the data or results
- The 6a transformer is the only model whose test recall exceeds its precision (0.6213 against 0.5363, Rule A): its errors are mostly false positives, with 793 false positives against 559 false negatives.
- From test Rule A to shift Rule C (different label sets), the baseline's recall falls the most, from 0.6233 to 0.4217, while its precision stays at 0.6220; it misses clauses on unseen contract types more than it raises false alarms.

### Resume-worthy
none

## 2026-10-26: Step 9a, fresh-set draw described (label-free segmentation check)

### What we built
- Nothing new. The draw outputs `data/fresh/contracts.parquet` (contract metadata and text hashes) and `data/fresh/draw_log.csv` (rejection log, reason codes and measured numbers only) were committed (23a4b2f). Their columns were checked before committing: no text, sentence or excerpt.

### Decisions made
- None. The draw ran under the Step 9a rules as pre-registered.

### Numbers measured
- Label-free segmentation, frozen settings, CUAD test against the fresh set:
  - Contracts: 96 against 30. Segments: 9,433 against 4,552.
  - Segments per contract, p10 / p25 / p50 / p75 / p90: CUAD test 13.5 / 34.5 / 52.5 / 123.5 / 221.5; fresh 59.4 / 71.0 / 98.5 / 221.8 / 262.0.
  - Segment characters, p10 / p25 / p50 / p75 / p90: CUAD test 62 / 106 / 270 / 670 / 1,274; fresh 60 / 84 / 191 / 404 / 747.
  - Contract characters, median: CUAD test 33,799.5; fresh 33,859.5.
  - Command: `python -m src.fresh.source describe`
- Draw (run 2026-10-04): 30 accepted of 54 candidates checked. Rejections: prior_appearance 11, too_short 6, amendment 6, redacted 1; no other reason code occurred.
  - Accepted / checked per type: Agency 2 / 9, Collaboration/Cooperation 3 / 3, Consulting 2 / 4, Development 4 / 5, Distributor 4 / 7, Joint Venture 1 / 1, License 4 / 7, Manufacturing 2 / 2, Marketing 2 / 4, Service 3 / 6, Supply 3 / 6.
  - Against the starting allocation, Marketing filled 2 of its 3 slots (its 4 frame candidates were all checked) and Distributor took the freed slot (4 instead of 3), as the reallocation rule provides. Every other type filled its starting allocation.
  - Source: the original `draw` printout was not saved; these counts are regenerated from the committed rejection log with the same pandas operations `cmd_draw` prints (reason value counts; accepted and checked per type).
  - File: `data/fresh/draw_log.csv`

### Problems hit and how we solved them
None.

### Surprises in the data or results
- At nearly the same median contract length (33,859.5 against 33,799.5 characters), fresh contracts split into more, shorter segments: median 98.5 segments per contract against 52.5, and median segment length 191 against 270 characters. The cause is not established. The EDGAR HTML-to-text conversion (`src/fresh/text.py`) is one candidate, since it sets the paragraph breaks `segment_text()` splits on. It matters for Step 9b because labels are assigned per segment and the models were trained on CUAD's segment lengths.

### Resume-worthy
none

## 2026-12-26: Step 6d, int8 quantized tuned legal-BERT pre-registered and code placed (before any int8 output)

### What we built
- `src/quantize.py`: PyTorch dynamic int8 quantization (`torch.ao.quantization.quantize_dynamic`, `qint8`) of every `nn.Linear` in the selected 6c model (`w-lr2e-5/epoch-4`), applied at load time to the frozen fp32 weights. Embeddings and layer norms stay fp32. Commands: `predict` (validation, test and shift, once), `bench` (latency, size, memory), `profile` (torch.profiler on one validation contract).
- `src/transformer.py`: `predict_proba` takes an optional device, so the quantized model runs on CPU on a machine that has MPS.
- `SERVICE_TUNED_PRECISION` (`fp32` default, `int8`): the service serves the int8 model under the same name `transformer-tuned`, with version `<fp32 version>|int8-dynamic`, the fp32 Rule B and high-recall thresholds, and the held-out figures of `data/eval/transformer-tuned-int8.json` in `/models`.
- `tests/test_quantize.py`.

### Decisions made
- No new trained artifact and nothing retuned: the int8 model reuses the fp32 Rule B and high-recall thresholds, so any difference is the quantization alone.
  - Alternatives considered: retuning Rule B thresholds on validation for the int8 model; saving the quantized weights as a second artifact.
  - Why rejected: retuning mixes a threshold change into the comparison; a second artifact adds a file to version and ship, while quantizing at load takes seconds and is deterministic from the frozen weights.
- Dynamic quantization only, no ONNX Runtime.
  - Alternatives considered: ONNX export with ONNX Runtime int8; static quantization with a calibration set.
  - Why rejected: ONNX Runtime is a new dependency and a second inference path to keep in parity with the evaluated one; static quantization needs calibration data and per-layer observers for a first measurement.
- Engine: the best available of `x86`, `fbgemm`, `qnnpack`. This machine (Darwin arm64, torch 2.14) offers only `qnnpack`; Cloud Run (x86) would use `x86`. The kernels differ, so every int8 number here holds for `qnnpack` on this machine, and the Step 8 parity check must pass on an int8 image before it is served.
- `torch.ao.quantization` prints a deprecation notice (migration to torchao) in torch 2.14; it is used as is, since torchao is not a declared dependency.

### Pre-registered rules (fixed before any int8 prediction, latency or size number exists)
- Runs: `python -m src.quantize predict` once, on validation, test and shift, CPU, default threads. The fp32 reference is the saved 6c prediction files (computed on MPS); the run also prints flag agreement against them per split.
- Evaluation: `python -m src.evaluate model transformer-tuned-int8` and `python -m src.evaluate compare transformer-tuned-int8 transformer-tuned` (paired, secondary rows, 95% intervals).
- Criterion A, accuracy: on each of test Rule A macro-F1, test Rule A micro-F1, shift Rule C macro-F1 and shift Rule C micro-F1, int8 minus fp32 has a point difference of at least -0.010 and a 95% paired lower bound of at least -0.020.
- Criterion B, speed: on 20 validation contracts drawn with the project seed, 2 CPU threads (Cloud Run runs `--cpu 2`), tokenization included, models loaded and warmed, 3 passes with fp32 and int8 interleaved per contract: int8 median per-document latency at most fp32's divided by 1.5.
- Criterion C, size (reported, not a gate): serialized int8 state dict against fp32.
- Criterion D, memory (reported, not a gate): resident memory after load and after scoring the 20 contracts, each precision in a fresh process.
- Decision rule: the int8 model is recommended for serving if A and B both pass. The default stays `fp32` in this step either way; switching the deployed default needs the Step 8 parity check on Cloud Run.
- Profiler (descriptive): self CPU time by operator group on the median-length contract of the 20, fp32 and int8.

### Numbers measured
None yet.

### Problems hit and how we solved them
None yet.

### Surprises in the data or results
None yet.

### Resume-worthy
none

## 2026-12-26: MCP server for AI agents

### What we built
- `clause_mcp/`: an MCP server on the official MCP Python SDK (`mcp` 2.4.1) with four read-only tools: `review_contract` (flagged segments with span, text, label, score and the label's CUAD description, plus unscored segments and the service notices), `list_clause_types`, `explain_label` and `list_models`.
- Two backends behind the same HTTP calls: the deployed service (default, `CLAUSE_REVIEW_URL`, else the Cloud Run URL in `src/config.py`) and `--local`, which runs `service.app` in process through an ASGI transport, so both return exactly what the service returns.
- Transports: stdio (default) and Streamable HTTP (`--transport streamable-http`, 127.0.0.1:8765).
- `pyproject.toml`: an `mcp` extra and a `clause-review-mcp` console script; `requirements.txt` regenerated with `mcp` and its 9 new dependencies, no existing pin changed.
- `tests/test_mcp_server.py`: the HTTP service mocked with `httpx.MockTransport`, tools called through the SDK's in-process client, and local mode run against the stub service from `tests/test_service.py`.

### Decisions made
- Call the service's JSON API rather than import the models.
  - Alternatives considered: loading the predictors in the MCP process always.
  - Why rejected: it needs the trained artifacts and torch on every agent's machine; calling the service needs only `mcp` and `httpx`. Local mode stays available for text that must not leave the machine.
- Local mode goes through the service app itself.
  - Alternatives considered: calling `src.infer` directly.
  - Why rejected: it would copy the service's validation, thresholds and notices, which could then drift from what the deployed service returns.
- Label meanings come from `web/clauses.json` (CUAD's category descriptions), the file the front end already uses.
  - Alternatives considered: writing plain-English summaries.
  - Why rejected: new wording would be unchecked text describing what a clause type means; CUAD's own descriptions are the labeling standard.
- HTTP timeout 150 s, the front end's wake limit, since Cloud Run takes about a minute to start after a quiet spell.
- In local mode, service startup writes to stderr, since stdout carries the stdio protocol.

### Numbers measured
- Test suite: 271 passed, 43 skipped.
  - Command: `pytest tests -q`
- Smoke test over stdio against the live service: a two-paragraph governing-law and assignment text came back with Governing Law on characters 0 to 70 and Anti-Assignment on 72 to 165, model version `w-lr2e-5/epoch-4|d51fe0f8601b`.

### Problems hit and how we solved them
None.

### Surprises in the data or results
None.

### Resume-worthy
MCP server that lets AI agents run the contract clause classifier, against the live service or fully local.

## 2026-12-26: Step 4c, validation error analysis for the 6a transformer, the 6c successor and DeepSeek (post-hoc, from saved predictions)

### What we built
- `scripts/error_analysis.py`: error totals (false positives split by whether the segment has any true label; false negatives split by whether the model predicted nothing), confused pairs counted for all six models, per-label validation precision, recall and F1, Rule B thresholds, and worked examples from the seeded samples `src.evaluate` saved. It stops if a recorded confused pair differs from the saved predictions.
- `docs/results.md`: the error analysis section for the three models without one, with a six-model comparison. `docs/plan.md`: 4c.
- `tests/test_error_analysis.py`.

### Decisions made
- Built from the saved validation predictions and `error_analysis_val` in `data/eval/*.json`, with no model loaded and no API call; the DeepSeek predictions were complete, so nothing had to be regenerated.
  - Alternatives considered: rerunning `src.evaluate model NAME`, which rewrites `data/eval/NAME.json`.
  - Why rejected: the recorded files already hold the validation error analysis; rewriting them would change committed evaluation outputs for no new information.
- Validation only, as in Step 4a; test errors are not examined.

### Numbers measured
- Error totals on validation (false positives, share on segments with no true label; false negatives, share where the model predicted nothing; failing labels):
  - transformer (6a): 933, 0.262; 714, 0.737; 11.
  - transformer-tuned (6c): 518, 0.573; 577, 0.731; 2.
  - fireworks-deepseek (6b): 544, 0.798; 562, 0.701; 2.
  - baseline 515, 0.643; 691, 0.832; 4. claude 445, 0.746; 599, 0.730; 3. gemini 464, 0.787; 514, 0.696; 1.
- Rule B threshold median: 6a 0.190, 6c 0.750, DeepSeek 0.500.
- Largest confused pairs: 6a License Grant also predicted Exclusivity 47, Expiration Date also predicted Change Of Control 35; 6c License Grant also predicted Affiliate License 48, Non-Transferable License also predicted Affiliate License 33; DeepSeek License Grant also predicted Affiliate License 9, Cap On Liability also predicted Uncapped Liability 8.
  - Command: `python -m scripts.error_analysis | tee data/processed/error_analysis.txt`
  - File: `data/processed/error_analysis.txt`
  - Claude-run on 2026-12-26, not owner-pasted.

### Problems hit and how we solved them
None.

### Surprises in the data or results
- The 6a transformer's false positives are mostly on segments that already carry a label (74%), unlike every other model (20% to 43%): term and renewal clauses also flagged with rare labels whose Rule B thresholds are 0.020 to 0.070. One validation term clause carries 8 predicted labels against 1 true.
- DeepSeek on Gemini's frozen prompt reproduces Gemini's error profile almost exactly (false positives on unlabeled segments 0.798 against 0.787; false negatives with no prediction 0.701 against 0.696).
- One 6c false positive (53_114, No-Solicit Of Customers on a clause about soliciting a company's customers, labeled Non-Compete only) may be a label-overlap case; it is not relabeled and not added to `docs/labeling_schema.md` without review.

### Resume-worthy
none

## 2026-12-26: Contract search (Elasticsearch)

### What we built
- `src/search.py`: index mapping and settings in code, document builders for CUAD contracts (predicted clauses, lawyer labels kept alongside) and for reviewed contracts, bulk indexing, and the search query (full text, clause-type and metadata filters, results grouped by contract with highlighted matches and facet counts).
- `scripts/search_index.py`: indexes the val, test and shift contracts of one model's saved held-out predictions (`--model`, default `gemini`; `--recreate`).
- Service: `GET /search`, `GET /search/status`, `GET /search/page` (minimal form), and an opt-in `"index": true` on `POST /classify` that indexes the reviewed contract with its flags.
- `docker-compose.yml`: single-node Elasticsearch 9.2.4 on 127.0.0.1:9200, security off, for local use only.
- `tests/test_search.py` (14 tests, client mocked) and `tests/test_search_integration.py` (4 tests, skipped unless `SEARCH_TEST_URL` points at a local Elasticsearch).
- New dependency `elasticsearch>=9,<10`; lock file regenerated. New settings: `SEARCH_URL`, `SEARCH_INDEX`, `SEARCH_API_KEY`, `SEARCH_INDEX_REVIEWS`.

### Decisions made
- One document per segment, grouped by contract at query time (collapse on `contract_id`).
  - Alternatives considered: one document per contract with clause types as a list.
  - Why rejected: "an Uncapped Liability clause mentioning indemnify" needs the clause type and the words in the same segment; a contract-level document would match a contract that mentions indemnify anywhere and has the clause elsewhere.
- CUAD contracts are indexed only from saved held-out predictions (val, test, shift), at the balanced operating point.
  - Alternatives considered: scoring train contracts with a served model at index time.
  - Why rejected: train predictions would be in-sample, and the indexer would need model weights; it reads only committed predictions and the local segments file.
- Indexing a reviewed contract needs both `"index": true` on the request and `SEARCH_INDEX_REVIEWS=1` on the server.
  - Alternatives considered: index every review when search is on.
  - Why rejected: it stores contract text, and the public demo would let any visitor write to the index.
- Text uses the English analyzer, with a standard-analyzer subfield for quoted phrases (`quote_field_suffix`); terms are ANDed.
- Search is off when `SEARCH_URL` is unset, and an unreachable cluster gives 503 on search without affecting classification.

### Numbers measured
- Indexed 25,618 segments from 221 contracts (gemini, val/test/shift), about 3 seconds against a local single node.
  - Command: `SEARCH_URL=http://localhost:9201 python -m scripts.search_index --model gemini --recreate`
- Example queries on that index (contracts / segments): `q=indemnify`, label Uncapped Liability: 10 / 10; `q="most favored"`, label Most Favored Nation: 2 / 2; `q=terminate change of control`, label Change Of Control, type License: 3 / 3; label Non-Compete, split shift: 11 / 26.
  - Command: `src.search.search` against the same index.
- Tests: 277 passed, 47 skipped; integration 4 passed against Elasticsearch 9.2.4 in a container.
  - Command: `pytest tests -q`; `SEARCH_TEST_URL=http://localhost:9201 pytest tests/test_search_integration.py -q`

### Problems hit and how we solved them
- Bulk indexing with a refresh per chunk took about 54 seconds for the full index; one refresh after the bulk load brought it to about 3.

### Surprises in the data or results
- Some CUAD segments start with EDGAR page furniture ("-22-", "Source: ... S-1/A"), which shows up in highlight fragments.

### Resume-worthy
Elasticsearch search across contracts by predicted clause type and full text, with highlighted matches, behind the review service.

## 2026-12-26: React front end replaces the static page

### What we built
- `web/` is now a Vite, React and TypeScript app with the same screens, copy and stylesheet as the static page it replaces (`web/app.js`, `web/config.js`, removed): start screen with PDF upload or pasted text, cold-start notice while the scaled-to-zero service wakes, loading state with cancel, the contract as a document with flags in place and collapsible unflagged text, flag sidebar, keyboard navigation (J, K, U, C), high-recall warning, model comparison, CSV and JSON export, copy, phone layout.
- State lives in one store (`web/src/review.ts`) read through `useSyncExternalStore`; pure helpers (`web/src/text.ts`) hold the slicing, grouping and export logic. The API contract is unchanged: `GET /models`, `POST /classify`, `POST /classify/pdf`.
- `web/clauses.json` stays where `scripts/build_clause_definitions.py` writes it and `src/fresh/build.py` reads it; the app imports it at build time instead of fetching it.
- `web/vercel.json` sets the Vercel build (`npm ci`, `npm run build`, output `dist/`), so a push deploys as before with `web` as the root directory. The Vercel Web Analytics snippet and `/_vercel/insights/script.js` stay in `web/index.html` and pass through the build unchanged.
- Component and unit tests with Vitest and Testing Library (`web/src/App.test.tsx`, `web/src/text.test.ts`), fetch mocked, no network.
- Phone layout fix: the flags column kept the desktop `align-self: start`, so on narrow screens it sized to its widest row and the page scrolled sideways (961 px wide at a 390 px viewport, measured in headless Chrome, same on the old page). It now stretches to the screen width.

### Decisions made
- Vite over Next.js.
  - Alternatives considered: Next.js on Vercel.
  - Why rejected: the page is a client-only tool over a separate Cloud Run API, with no server rendering, routes or server code to host. Vite builds the same kind of static files Vercel already served, keeps the Python image untouched (`web/` stays out of `.gcloudignore`'s upload), and adds no server runtime.
- An external store with plain functions, mirroring the old page's actions, instead of component state spread across hooks.
  - Alternatives considered: `useReducer`, or `useState` with refs.
  - Why rejected: several actions chain requests (compare fetches the missing model, then opens), and each needs the latest state after an await; a store read synchronously avoids stale closures.
- `VITE_API_URL` and a dev proxy (`API_PROXY_TARGET`) for running against a deployed service locally; the default URL logic is the old `config.js`'s.

### Numbers measured
- Claude-run on 2026-12-26: 20 tests passed in 2 files.
  - Command: `cd web && npm test`
- Claude-run on 2026-12-26: production bundle 268.01 kB JavaScript (83.63 kB gzip), 17.98 kB CSS (4.58 kB gzip).
  - Command: `cd web && npm run build`

### Problems hit and how we solved them
- Checked in headless Chrome against the live Cloud Run API through the dev proxy: pasted text and an uploaded PDF reviewed with the baseline, high recall, comparison with the tuned legal-BERT, and the phone layout.
- The code review script (`scripts/review.sh`) was not run, since it calls a paid model.

### Surprises in the data or results
None.

### Resume-worthy
Rebuilt the review UI in React and TypeScript (Vite) with component tests, deployed as static files on Vercel against a Cloud Run model API.

## 2026-12-26: Prediction log in PostgreSQL, and LLM serving in shadow and llm modes

### What we built
- `src/predlog.py`, `src/predlog_schema.sql`: every review request (`/classify`, `/classify/pdf`, `/review`) is logged to PostgreSQL when `DATABASE_URL` is set. Tables: `prediction_request` (id, time, endpoint, mode, requested and served model, operating point, input SHA-256, characters or PDF bytes, HTTP status, error, fallback reason, latency, vocabulary percentile), `model_run` (role served, shadow or llm_attempt; model and version; status; latency; cost; segment counts) and `flagged_clause` (segment, span, label, score). One background thread writes through a bounded queue; after a failed connection it waits 30 s before reconnecting. Off when `DATABASE_URL` is unset.
- `src/serving.py` and `service/app.py`: `SERVICE_MODE` `local` (unchanged), `shadow` (local answers, the LLM runs in the background and is logged) or `llm` (the LLM answers, with a timeout, falling back to the local model). It applies to requests for `SERVICE_PRIMARY_MODEL` (`transformer-tuned`); other models are served as before.
- `src/infer.py`: the DeepSeek predictor generalized to any frozen LLM (`llm_predictor`), so Gemini is served through the same frozen prompt, batch size, Rule B thresholds, service ledger and cache as the evaluated runs. One service ledger per process is shared by every LLM.
- `scripts/predlog_report.py` (volume, latency percentiles, label rates, label drift against validation, vocabulary percentile) and `scripts/shadow_agreement.py` (shadow outcomes, latency, cost, per-label positive agreement and kappa).
- The image now carries `models/gemini/`, CUAD's JSON (label definitions for the prompt) and the processed segments (v3 retrieval examples), and a writable `data/llm_cache/`. `deploy/cloudrun.sh` passes `SERVICE_MODE`, `SERVICE_LLM_TIMEOUT_S` and optional Secret Manager secrets.
- Tests: `tests/test_predlog.py`, `tests/test_serving.py`, `tests/test_service_modes.py`, `tests/test_predlog_report.py`, and `tests/test_predlog_postgres.py` (runs only with `PREDLOG_TEST_DATABASE_URL`).

### Decisions made
- Contract text is not stored; only its SHA-256 and length (`PREDLOG_STORE_TEXT=1` keeps it).
  - Alternatives considered: storing the text for error analysis.
  - Why rejected: contracts are confidential; the hash still finds repeated documents.
- A schema SQL file applied idempotently on first connection, not a migration tool.
  - Alternatives considered: Alembic.
  - Why rejected: three tables and no ORM; a migration tool adds SQLAlchemy for no current need.
- `llm` mode falls back for the whole document when any segment has no parsable answer, or the operating point is missing for the LLM (Gemini has no high-recall thresholds).
  - Alternatives considered: mixing LLM and local answers per segment.
  - Why rejected: the two models' thresholds and errors differ; a mixed document matches neither evaluated model.
- Shadow runs need `DATABASE_URL`; without it the LLM is not called.
- Gemini is the default LLM: its recorded test Rule A micro-F1 is 0.7506 against 0.6886 for the tuned legal-BERT (`data/eval/gemini.json`, `data/eval/transformer-tuned.json`). No new evaluation was run; agreement in shadow mode is descriptive, not a held-out result.
- The drift reference is the served version's validation predictions at Rule B, never test.

### Numbers measured
- Tests (Claude-run on 2026-12-26): 298 passed, 43 skipped, with `PREDLOG_TEST_DATABASE_URL` set to a local PostgreSQL 18.3; 296 passed, 45 skipped without it.
  - Command: `PREDLOG_TEST_DATABASE_URL=postgresql://... pytest tests -q`
- Gemini predictor loaded offline from the frozen artifacts (Claude-run on 2026-12-26) with version `gemini-3.8-flash|prompt v3 8ec29d0ea6ca|thresholds 9cf165579892`, the same as `data/predictions/gemini_val.parquet`. No API call was made.

### Problems hit and how we solved them
- The prompt reads CUAD's JSON and the v3 examples read the processed segments, neither of which was in the image; both are now copied in.
- Cloud Run throttles CPU outside requests, which would stall background log writes and shadow calls; the deploy script adds `--no-cpu-throttling` when the mode is not `local`.

### Surprises in the data or results
None.

### Resume-worthy
Prediction logging in PostgreSQL with shadow-mode LLM serving, timeout fallback to a local model, and drift and agreement reports.

## 2026-12-26: Step 6d, int8 quantized tuned legal-BERT measured once (Step 6d complete; not recommended for serving)

All figures in this entry are Claude-run on 2026-12-26, not owner-pasted.

### What we built
- Nothing new. The pre-registered runs used the code committed with the Step 6d pre-registration.

### Decisions made
- The int8 model is not recommended for serving: criteria A and B both fail. `SERVICE_TUNED_PRECISION` stays `fp32` by default; the switch is kept so a later x86 measurement can reuse it.
  - Alternatives considered: retuning thresholds for the int8 model on validation; measuring on x86 under emulation.
  - Why rejected: retuning was ruled out before the run; emulated x86 timing does not represent Cloud Run's CPUs.

### Numbers measured
- Held-out run, int8 against the saved fp32 predictions (same Rule B thresholds), CPU, `qnnpack`, Darwin arm64, torch 2.14.0:
  - Validation: 11,656 segments; flags agree on 97.2804% of segments and 99.9038% of segment-label pairs; 130 flags on, 240 off; max |p difference| 0.9413.
  - Test: 9,378 segments; 97.2169% and 99.9008%; 150 on, 157 off; max |p difference| 0.8076.
  - Shift: 4,584 segments; 96.9895% and 99.8982%; 63 on, 91 off; max |p difference| 0.9064.
  - Command: `python -m src.quantize predict`
  - File: `data/processed/quantize_predict.txt`
- Int8 held-out scores: test Rule A macro-F1 0.6572 [0.6274, 0.6836], micro-F1 0.6837 [0.6585, 0.7103]; shift Rule C macro-F1 0.5116 [0.4639, 0.5683], micro-F1 0.5510 [0.5067, 0.5963]; pooled ECE on test 0.0100 [0.0090, 0.0115].
  - Command: `python -m src.evaluate model transformer-tuned-int8 | tee data/processed/eval_transformer-tuned-int8.txt`
  - File: `data/eval/transformer-tuned-int8.json`
- Criterion A, int8 minus fp32, paired, point [95% CI]: test Rule A macro-F1 -0.0123 [-0.0280, +0.0021] (fails: point below -0.010 and lower bound below -0.020); test Rule A micro-F1 -0.0049 [-0.0150, +0.0050] (passes); shift Rule C macro-F1 -0.0333 [-0.0571, -0.0096] (fails); shift Rule C micro-F1 -0.0253 [-0.0442, -0.0046] (fails). None false-positive rate: test -0.0048 [-0.0068, -0.0031], shift -0.0058 [-0.0103, -0.0004]. **A fails.**
  - Command: `python -m src.evaluate compare transformer-tuned-int8 transformer-tuned | tee data/processed/eval_compare_transformer-tuned-int8_transformer-tuned.txt`
  - File: `data/eval/compare_transformer-tuned-int8_vs_transformer-tuned.json`
- Criterion B, 20 validation contracts (1,721 segments a pass), 3 passes, 2 CPU threads: per-document latency fp32 p50 2,411.0 ms, p95 6,155.4 ms (30.31 ms a segment); int8 p50 13,479.8 ms, p95 30,425.2 ms (156.28 ms a segment). Int8 speed-up 0.179x at p50 (5.6 times slower). Single segment (200 validation segments): fp32 median 30.77 ms, p95 64.62 ms; int8 median 59.89 ms, p95 259.73 ms. **B fails.**
- Criterion C, size: serialized state dict 438.1 MB fp32 (safetensors 438.1 MB) against 181.5 MB int8, ratio 0.414.
- Criterion D, memory, fresh process each: RSS after load 817.1 MB fp32 against 984.3 MB int8 (int8 is quantized from the loaded fp32 weights); after scoring the 20 contracts 1,311.7 against 921.9 MB; peak 1,901.4 against 1,782.6 MB.
  - Command: `python -m src.quantize bench | tee data/processed/quantize_bench.txt`
  - File: `data/eval/quantize_bench.json`
- Profiler, contract 57 (60 validation segments), 2 threads, self CPU time: fp32 3,276.2 ms, of which linear layers 41.1%, attention 29.7%, GELU 13.6%, other 12.0%, layer norm 3.5%, tokenization 0.1%. Int8 18,307.9 ms, of which `quantized::linear_dynamic` 88.8% (16,260.5 ms against 1,347.7 ms for fp32 `aten::addmm`), attention 4.3%.
  - Command: `python -m src.quantize profile | tee data/processed/quantize_profile.txt`
  - File: `data/processed/quantize_profile.txt`

### Problems hit and how we solved them
- The first `predict` run printed nothing while running (its output went through a buffered filter), and a process check that matched `python` but not the macOS process name `Python` reported it as dead. Its marker was deleted and a second run started; both ran in parallel for about six minutes until the second was stopped. Only the first run wrote prediction files, and the marker was restored to the first run's start time (06:24:37 UTC). The test and shift sets were predicted by one complete run.

### Surprises in the data or results
- On this Apple Silicon CPU, dynamic int8 is 5.6 times slower than fp32: the `qnnpack` dynamic linear kernel takes 12 times the time of the fp32 matrix multiply, so linear layers grow from 41% to 89% of the time. fp32 gains nothing from int8 here because its matrix multiplies are already fast; on x86 with `fbgemm` or `x86` kernels the result may differ, and it is not measured.
- Accuracy loss is concentrated on the shift set (macro-F1 -0.0333) rather than test (-0.0123), though 97% of segments keep identical flags; a few probabilities move by up to 0.94, so some segments near a threshold change label set entirely.
- Int8 makes fewer none false positives on both sets, and loses more true flags than it adds on validation (240 off against 130 on).

### Resume-worthy
Quantized the served legal-BERT to int8 with pre-registered accuracy and latency gates; it shrank the weights 59% but failed both gates on ARM CPU (5.6x slower, shift macro-F1 -0.033), so the fp32 model stays served.

## 2026-12-26: Integration of the five 2026-12-26 branches

All figures in this entry are Claude-run on 2026-12-26, not owner-pasted. The tests and merges here were run by Claude rather than by the owner, a departure from `CLAUDE.md` (Execution) that the owner accepted for this integration.

### What we built
- Branch `integrate/ccc-2026-12-26` from `main` (ae061c5), with merge commits of `feat/ccc-int8-erran`, `feat/ccc-mcp`, `feat/ccc-predlog`, `feat/es-search` and `feat/ccc-react`, in that order.
- `service/app.py`: prediction logging and serving modes (predlog) and search (es-search) in one app. `create_app` takes both sets of arguments; `POST /classify` runs inside the request trace, so a request refused for indexing (403) or failing to index (503) is logged too.
- `src/config.py`: `SERVICE_TUNED_PRECISION` (int8), the serving-mode and prediction-log settings (predlog) and the MCP settings, side by side.
- `deploy/cloudrun.sh`: one `--set-env-vars` (`SERVICE_CORS_ORIGINS`, `SERVICE_MODE`, `SERVICE_LLM_TIMEOUT_S`, and the search settings when `SEARCH_URL` is set) and one `--set-secrets` (`DATABASE_URL`, `GEMINI_API_KEY`, `SEARCH_API_KEY`, each when its secret is named). Direct VPC egress is added only when `SEARCH_URL` is set; `--no-cpu-throttling` when the mode is not `local`.
- `web/src/constants.ts`: the Gemini entry the predlog branch added to the static page's model names (`web/app.js`, removed by the React branch), so `llm` mode answers show a model name.
- `pyproject.toml`, `requirements.txt`, `.env.example`, `README.md`: both sides kept.

### Decisions made
- Merge commits, no rebase, so each branch's commits stay as they were reviewed.

### Numbers measured
- Python tests: 374 passed, 4 skipped, 7 warnings, with `PREDLOG_TEST_DATABASE_URL` pointing at a throwaway local PostgreSQL 18.3 database (dropped afterwards). The 4 skips are `tests/test_search_integration.py`, which needs a local Elasticsearch (`SEARCH_TEST_URL`).
  - Command: `PREDLOG_TEST_DATABASE_URL=postgresql:///ccc_integrate_test python -m pytest -q tests`, with `elasticsearch`, `psycopg` and `mcp` at their `requirements.txt` pins on `PYTHONPATH`, since the project virtual environment does not have them installed.
- Front end: 20 tests passed in 2 files (`cd web && npm test`); `npm run lint` clean; production bundle 268.09 kB JavaScript (83.66 kB gzip), 17.98 kB CSS (4.58 kB gzip) (`npm run build`).

### Problems hit and how we solved them
- Every branch appended to this file; the entries are kept in commit-time order.

### Surprises in the data or results
None.

### Resume-worthy
none
