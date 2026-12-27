# Airtel Care and Retention Desk

Educational reference implementation — synthetic data, fictional policies and offline stand-ins only. This draft and code were prepared with AI assistance; review, understand and adapt them independently before submitting if the course permits it.

## How to run

Python 3.12 or later; install dependencies before the offline run. From the repository root:

```bash
python -m pip install -r requirements.txt
python generate_data.py
python part_a_ingest.py
python part_a_clean.py
python build_db.py
python run_queries.py
python part_b_reconcile.py
python part_c_stats.py
python -m pytest -q tests/test_charts.py > outputs/pytest_charts.txt
python part_d_model.py
python part_e_extract.py
python rag.py
python guards.py
python -m pytest -q tests/test_app.py > outputs/pytest_app.txt
python part_e_queue.py
```

Optional local console: `python -m streamlit run app.py`. No hosting is required.

## A — Ingest and clean

### A-1. Data quality
In audit_report.csv, 30 exact duplicates and 20 stale key duplicates would overweight repeated customers and bias model estimates. The 90 missing tenures and 60 missing charges would distort important predictors or cause avoidable deletion. The 13 raw contract variants for three legitimate categories would split identical contracts into artificial groups. Validation reports 1,255 violating raw rows and zero clean rows with violations.

### A-2. Imputation
Plan median MAE is INR 50.25, global median INR 187.15 and global mean INR 194.38 (imputation_experiment.csv). Plan median is the preferred choice; global mean would add INR 144.13 and global median INR 136.90 error per subscriber. A global median is a reasonable fallback when individual plan groups have too few valid observations.

## B — SQL and reconciliation

### B-1. Engines
The small-table timing results (engine_comparison.csv) are SQLite q07: 0.0150 s; pandas q07: 0.0115 s; DuckDB q07: 0.0921 s; SQLite q08: 0.0488 s; pandas q08: 0.6256 s; DuckDB q08: 0.0760 s. DuckDB is the proposed nightly engine for 100 million rows because its columnar vectorized execution is suited to analytics, not because these small timings establish its large-scale advantage. Benchmark on representative hardware and data before committing. UNION ALL gives 1,501 rows and UNION 1,261 distinct subscribers (sql_q05_set_operations.csv); the former preserves occurrences and the latter is appropriate for unique customers.

### B-2. Constraints
- fk_unknown_plan rejects invalid plan P99; otherwise plan joins lose customer records.
- pk_duplicate rejects a second S0001; otherwise customer counts inflate.
- unique_phone rejects a reused phone; otherwise different subscribers share an identifier.
- not_null_name rejects missing names; otherwise customer lookup is incomplete.
- fk_unknown_subscriber rejects an orphan ticket; otherwise ticket aggregates cannot be assigned to valid subscribers.

## C — Statistical evidence

### C-1. Hypotheses and tests
- T1: H0 mean = 24 hours; H1 mean differs. One-sample t-test compares a population estimate to a fixed target; reject H0: average resolution exceeds 24 hours.
- T2: H0 weekday mean equals weekend mean; H1 differs. Independent samples use a two-sample t statistic with the specified simplified degrees of freedom; fail to reject: insufficient evidence of a difference.
- T3: H0 mean paired before-minus-after difference = 0; H1 nonzero. Paired t-test preserves matched agents; reject H0: resolution improved after training (not proof of causation).
- T4: H0 four metro means equal; H1 at least one differs. ANOVA compares multiple means; reject H0: city averages differ.
- T5: H0 channel and city independent; H1 associated. Chi-square tests a count table; reject H0: channel mix varies by city.

### C-2. Error rates
At n=40 the measured Type I error is 6.85% and at n=160 it is 5.55%. At true mean 28 hours, power rises from 26.00% to 89.15%. The additional review cost is 120 tickets per study (error_rates.csv).

### C-3. Chart messages
- Operations managers: the Hyderabad average is approximately 30.13 hours; a zero-based bar chart supports direct city comparisons.
- Quality team: median resolution is 21.9 hours; a histogram displays the skewed distribution and long tail.
- Analysts: usage_change_pct has correlation -0.304 with churn among the numeric columns after excluding the explicit leakage indicator; a heatmap shows simultaneous numeric relationships. Correlation is not causation, and post-cancellation fields are not valid predictors.

### C-4. Outliers
IQR multiplier 1.5 flags 160 tickets for review; 1.0 flags 254 (94 more reviews), and 3.0 flags 34 (126 fewer, potentially missing slow tickets). Z-score 3 flags 64, but the right-skewed distribution makes IQR preferable (outliers.csv).

## D — Churn model

### D-1. Leakage
Cancellation reason and retention offer declined are recorded during cancellation, after the intended prediction time. Their direction-free single-feature AUCs are 1.000 and 0.923. Check that every production feature timestamp precedes the prediction cutoff.

### D-2. Model comparison
lr: AUC 0.878 (mean ± 2 SD 0.823–0.934), train accuracy 0.902, CV accuracy 0.898; rf_100: AUC 0.851 (mean ± 2 SD 0.775–0.927), train accuracy 1.000, CV accuracy 0.891; dt_entropy: AUC 0.671 (mean ± 2 SD 0.649–0.692), train accuracy 1.000, CV accuracy 0.842. Choose logistic regression for strong discrimination and transparent standardized coefficients; reject the unlimited entropy tree and 100-tree forest because training accuracy greatly exceeds validation accuracy. Logistic regression can miss nonlinear interactions; forest and boosting have higher fitting cost and lower interpretability here (model_comparison.csv).

### D-3. Imbalance
No correction accuracy 0.885, precision 0.657, recall 0.348; balanced weights accuracy 0.791, precision 0.373, recall 0.758; SMOTE recall 0.742. For a recall-first list, use balanced weights, accepting additional false positives and contact workload. For the cost-optimized queue below, use the specified plain logistic regression and tuned threshold (imbalance_comparison.csv).

### D-4. Threshold by money
The value-maximizing threshold 0.30 yields INR 27,160; F1-optimal 0.25 yields INR 26,700, losing INR 460. Recomputing each tested threshold at INR 1,000 contact cost gives maximum INR 8,880 at 0.70. The tested grid stops at 0.70, so a higher cutoff beyond the grid is not ruled out (threshold_table.csv, chosen_threshold.json).

### D-5. Business actions
Monthly charges coefficient +0.90: offer a plan-fit review to expensive-plan customers. Usage change coefficient -0.94: investigate service issues for customers whose usage declines. These coefficients are associations, not proof of causal effects (lr_coefficients.csv).

## E — Care assistant

### E-1. Extraction
One attempt accepts 230 tickets; two accept 293 at mean 1.2333 calls; three accept 293 at mean 1.2567. Prompt character costs are 158,969, 200,664, 204,890. Choose 2 attempts; third adds calls without benefit. The seven remaining parse failures must be escalated, not repaired or guessed. Cleaning reduces input length 7.41% (extraction_tradeoff.csv, prompt_cleaning.json).

### E-2. Retrieval
Higher similarity thresholds reduce wrong answers but increase over-refusals. With article k=3, threshold .15 gives 21 correct, 3 wrong, 8 over-refusals; .30 gives 19 correct, 0 wrong, 11 over-refusals. Window k=3 at .15 gives 9 wrong; limited overlapping windows may carry incomplete or competing facts. Choose article, k=3, .30, giving 19 correct answers and 10 correct refusals; the zero-wrong preference sacrifices two correct answers versus the 21-answer configuration and leaves 11 answerable questions unanswered. Hashed word vectors match shared vocabulary, not meaning: article hit@1 is 0.70, so rephrasing and semantic questions may fail (retrieval_eval.csv, rag_choice.json).

### E-3. Guard rails
Empty input blocks blank requests but not gibberish. Length limit blocks oversized text but not short attacks. Blocked phrases catch literal injection attempts but not paraphrases. Repeated characters block spam runs but not all noisy input. The customer-data rule limits instruction overrides but is not a proof of safety against novel attacks. Prompt ablation reduces hallucinations 16 to 0 and injections obeyed 4 to 0 (prompt_ablation.csv).

### E-4. Priority queue
Urgency-only churn rate 12.00%; risk-aware rate 60.87%, lift 4.39 against base 13.86%. Risk-aware prioritization pushes down 17 low-band tickets from the urgency-only list. Prefer urgency-only when SLA commitments or fairness require serving tickets solely by urgency and age (queue_evaluation.json).

## Trade-off ledger

| Alternatives compared | Measured numbers and file | Choice | What it costs |
|---|---|---|---|
| A-2 Global mean, median, plan median | 194.38, 187.15, 50.25 INR MAE; imputation_experiment.csv | Plan median | Needs valid within-plan records |
| B-1 SQLite, pandas, DuckDB | SQLite q07: 0.0150 s; pandas q07: 0.0115 s; DuckDB q07: 0.0921 s; SQLite q08: 0.0488 s; pandas q08: 0.6256 s; DuckDB q08: 0.0760 s; engine_comparison.csv | DuckDB for big nightly analytics | Benchmark and migration effort |
| C-2 40 vs 160 tickets | 26% vs 89.15% power; error_rates.csv | 160 | 120 extra reviews |
| C-4 IQR 1, 1.5, 3 | 254, 160, 34; outliers.csv | IQR 1.5 | Manual reviews; misses some slow tickets |
| D-2 LR, RF, tree | AUC 0.878, 0.851, 0.671; model_comparison.csv | LR | May miss nonlinear effects |
| D-3 None, balanced, SMOTE | Recall 0.348, 0.758, 0.742; imbalance_comparison.csv | Balanced for recall; plain LR for economic list | Lower precision when balanced |
| D-4 F1 vs net value | INR 26,700 vs 27,160; chosen_threshold.json | 0.30 | Some churners missed |
| E-1 1, 2, 3 attempts | 230, 293, 293 accepted; extraction_tradeoff.csv | 2 attempts | 70 additional model calls vs one |
| E-2 Lower vs higher threshold | 21 correct, 3 wrong vs 19 correct, 0 wrong; retrieval_eval.csv | Article k=3, threshold 0.30 | 11 over-refusals |
| E-4 Urgency vs risk aware | 12.00% vs 60.87%; queue_evaluation.json | Risk aware | Low-risk tickets wait longer |

## Decision memo
Pilot the plain Logistic Regression with the 0.30 outreach threshold, which delivers INR 27,160 on the test data. Use a risk-aware queue (lift 4.39) within urgency and enforce service deadlines independently. Choose max_attempts=2 for extraction (293 of 300 accepted) and article retrieval, k=3, threshold 0.30 (19 correct, zero wrong, 11 over-refusals). Escalate malformed responses and unknown policies to a human.

Three main risks are synthetic data that may not generalize to real customers; rule-based language and hashed embedding stand-ins that cannot reflect real semantic and safety failures; and biased prioritization or inaccurate cost assumptions that may disadvantage lower-risk subscribers. Validate on realistic prospective data, audit SLA and fairness outcomes, and keep human oversight before deployment.
