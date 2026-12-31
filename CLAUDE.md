# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Informative S&P 500 forecasting system for horizons h ∈ {1, 5, 20, 60} trading sessions. For each horizon it outputs:
- P(up), where a return of exactly 0 counts as "not up";
- the expected return;
- risk: future volatility, an 80 % return range and the probability of a large drop.

Every claim of improvement must come from walk-forward out-of-sample results versus simple baselines. The main
conclusions so far (see `docs/IMPROVEMENT_EXPERIMENTS.md`):
- Direction at h=1 beats the historical base rate only thanks to a **nowcast**: the Asian session that closes after the NY close.
- Direction at 5/20/60 does not beat the base rate. Round 5 (pre-registered; 186 features, Optuna model zoo, regimes, online mixture) confirmed this; see `docs/ROUND5_REPORT.md`.
- Round 6 (pre-registered research, `docs/ROUND6_REPORT.md`) confirmed it again and found method defects: unconstrained Platt inverts most series (the r5 AUC of 0.698 at 60 was an inversion artefact), regime effects flip sign between decades, and ALFRED first releases mix base years. Only magnitude targets at 5 sessions (mostly volatility) pass the rule for new informative outputs.
- Round 7 (`docs/ROUND7_REPORT.md`): at h=5 the post-close Asian session, orthogonalised to the NY return of t and used as a one-parameter shift of the base rate, beats production (−0.36 % log loss 2010-2020, Holm p 0.0001, −0.34 % in test). **In production since 2026-12-02** as `asia_shift` (`src/models/asia_shift.py`), so the h=5 P(up) is now a nowcast like h=1 (every horizon was already deferred until the Asian session because the risk models use it). 20/60 still show no gain.
- Round 8 (`docs/ROUND8_REPORT.md`, pre-registered): 60-day volatility is predictable once the decision window is 1990-2020 (protocol L, training from 1955). A realised-vol HAR (`r8_har_rv_L`: `log_rv_5/20/60/250`, Ridge α=100) beats persistence by 32.1 % MSE (Holm p < 0.0001) and production (`hist_mean`) by 13.0 % in test. **In production since 2026-12-03** as risk candidate `har_long` (`block_a.har_long`, pinned by `block_a.adopted` because the block A rule, which only uses 2010-2020, has no power at 60; confidence Moderada). The scaled 80 % range at 60 fails (coverage 86 %); a rolling base rate at 60 and the Asian nowcast on the h=20 logistic do not improve. Direction at 20/60 is closed with free data.
- Round 9 (`docs/ROUND9_REPORT.md`, pre-registered, h=60 with protocol L on the `har_long` σ̂): no adoption. A quantile-regression 80 % range improves pinball 2.8 % in 1990-2020 but is not significant (p 0.19); a crash logistic on log σ̂ and a structural P(up) = 1 − F̂(−μ/σ̂) fail the tuning filter.
- Risk outputs are reliably predictable.

The code, docs and user-facing text are in Spanish.

Live app: https://predictor-sp500.streamlit.app (public repo `rubensanle/predictor_SP500`).

## Environment and commands

Windows + Python 3.12 in `.venv` (created with `--system-site-packages`). Run everything from the repo root as modules:

```powershell
.\.venv\Scripts\python.exe -m pytest                                   # all tests (pytest.ini sets -q, testpaths=tests)
.\.venv\Scripts\python.exe -m pytest tests/test_blocks.py::test_holm_adjustment   # single test
$env:RUN_NETWORK_TESTS=1; .\.venv\Scripts\python.exe -m pytest tests/test_ingestion.py   # includes live download test
.\.venv\Scripts\python.exe -m scripts.run_ingestion [--mode full] [--providers yahoo cboe fred ...]
.\.venv\Scripts\python.exe -m scripts.build_dataset                    # clean/validate + features + regenerates quality/features docs
.\.venv\Scripts\python.exe -m scripts.run_experiments --stage all      # or a single stage (see below)
.\.venv\Scripts\python.exe -m scripts.train_production                 # trains + versions production models
.\.venv\Scripts\python.exe -m scripts.run_daily [--force] [--skip-ingestion]
.\.venv\Scripts\python.exe -m scripts.scheduled_daily                  # run_daily + publish_artifacts (what the Windows task runs)
.\.venv\Scripts\python.exe -m scripts.bootstrap                        # everything from scratch
.\.venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --port 8000
.\.venv\Scripts\python.exe -m src.evaluation.prediction_reliability   # assistant: reliability categories
.\.venv\Scripts\python.exe -m src.simulation.market_model             # assistant: simulator market model (~10 s)
.\.venv\Scripts\python.exe -m scripts.run_lab_experiment --list       # lab experiments (--id N runs one)
```

Notes:
- **Experiment stages, in order:** `tune → tune_b → tune_c → ablation → risk → final → round4 → round7 → report` (`final` rewrites the OOS table, so `round4` and `round7` must run after it). `round8` (not in `all`) adds `har_long` to an existing `risk_oos.parquet` and re-evaluates risk without re-tuning; `risk` already includes it. They are restartable because each persists its outputs in `reports/experiments/*.json` and `data/processed/backtest/*.parquet`. `report` alone takes about 10 minutes because of the block bootstrap.
- **Round 5 (h=5/20/60, `src/models/blocke.py`):** `r5_tune → r5_oos → r5_calmix → r5_evaluate` (or `--stage round5`; `--only <substring>` restricts tune/oos to matching candidate keys). Tuning keys live in `reports/experiments/round5_tuning.json` (delete a key to re-tune it); OOS in `data/processed/backtest/round5_oos.parquet` and `round5_final.parquet`. `r5_evaluate` applies the pre-registered rule of `docs/ROUND5_PREREGISTRATION.md`, then regenerates `reports/reliability_summary.json` and `docs/ROUND5_REPORT.md`.
- **Round 6 (research only, `src/research/`, never imported by production):** `.\.venv\Scripts\python.exe -m scripts.run_round6 --stage <stage>` with stages `audit → pit → calib_tune → calib_eval → tune → lines_tune → decide → lines_eval → posthoc → figures → tracker`. Outputs go to `reports/experiments/round6/` (incl. `registry.jsonl`, exported to `docs/ROUND6_EXPERIMENT_TRACKER.csv`), `data/processed/backtest/round6_*.parquet` and `docs/figures/round6/`. `decide` verifies the SHA-256 of the frozen `finalists.json` recorded in `docs/ROUND6_PREREGISTRATION.md` Annex A; do not edit that file after decisions. ROUND6_* docs are hand-written from those JSONs.
- **Round 7 (research only, `src/research/r7_nowcast.py`):** `.\.venv\Scripts\python.exe -m scripts.run_round7 --stage tune` then `--stage decide`. Tests whether the Asian-session nowcast, as a one-parameter shift of the base rate, improves h=5/20/60 (rules in `docs/ROUND7_PREREGISTRATION.md`; frozen `reports/experiments/round7/finalists.json` with its SHA-256 in Annex A).
- **Round 9 (research only, `src/research/r9.py`):** `.\.venv\Scripts\python.exe -m scripts.run_round9 --stage tune`, then `--stage decide`, then `--stage posthoc`. Rules in `docs/ROUND9_PREREGISTRATION.md`; frozen `reports/experiments/round9/finalists.json` with its SHA-256 in Annex A.
- **Round 8 (research only, `src/research/r8.py`):** `.\.venv\Scripts\python.exe -m scripts.run_round8 --stage tune`, then `--stage decide`, then `--stage posthoc` (post hoc checks never decide). Lines: 60-day vol with protocol L (+ range H8-1b), rolling/EWM base rate at 60, Asian nowcast on the production logistic at 20. Rules in `docs/ROUND8_PREREGISTRATION.md`; frozen `reports/experiments/round8/finalists.json` with its SHA-256 in Annex A; decision in `reports/experiments/round8/decision.json` and `data/processed/backtest/round8_eval.parquet`.
- **Console encoding:** when printing from ad-hoc `python -c` scripts, set `PYTHONIOENCODING=utf-8`, otherwise the Windows console crashes on non-ASCII characters.
- **Secrets:** `.env` holds `FRED_API_KEY` and `SP500_PUBLISH=1`. It is loaded by `src/utils/config.py` and must never be printed or committed.
- **Windows task:** `SP500-Predictor-Daily` runs Mon–Fri at 11:30 Madrid (pythonw.exe, no console window) with WakeToRun. Re-register it with `scripts/register_windows_task.ps1`.

## Architecture (big picture)

Configuration is the source of truth: `configs/config.yaml` (paths, windows, thresholds), `configs/sources.yaml` (providers/series),
`configs/models.yaml` (feature sets, grids, block configs). Access via `src.utils.config` (`get_config`, `path(key)`).

**Data layers.**
- `data/raw` holds immutable snapshots plus `manifest.jsonl`, written by `src/ingestion/base.RawStore`.
- `data/interim/<provider>/<series>.parquet` holds consolidated data; revisions are logged to `data/raw/source_changes.jsonl`.
- `data/processed/` is built by `src/preprocessing/clean.build_processed`:
  - `market_panel.parquet` is aligned to ^GSPC sessions with bounded forward-fill;
  - `macro_pit`, `positioning`, `sentiment` and `asia_overnight` are point-in-time panels;
  - `dataset.parquet` holds features + targets.
- Point-in-time rule: `clean.pit_align` makes an observation usable only from the session **after** its release date. Macro uses ALFRED first releases (`output_type=4`).

**Features.**
- Functions in `src/features/engineering.py` call `catalog.register(...)` as a side effect. The catalog (metadata, Spanish labels) is therefore only populated after `compute_features` runs; `experiments.load_dataset()` does this.
- Feature sets in `models.yaml` are lists of *families* or `{features: [...]}`.
- Leakage tests (`tests/test_leakage.py`) recompute features with the future tampered or truncated.

**Validation.**
- `src/validation/splits.py`: yearly folds with an expanding window and a purge `i + h + embargo < first_test_pos`.
- `walkforward.run_walk_forward` is the single engine; `target_col` and `train_start` overrides are used by risk and long-history work.
- Windows: tuning OOS 2000–2009, validation 2010–2020 (all decisions), test 2021+ (report only, never used for selection).
- `long_study.py` uses its own windows (1975–1989 / 1990–2020) to gain statistical power at 20/60.

**Experiments → one long OOS table.**
- `data/processed/backtest/oos_predictions.parquet` has columns `date, horizon, task (clf|reg), model, pred, pred_{none,sigmoid,isotonic}, y, end_date, fold`.
- Candidates come from several modules:
  - `experiments.stage_final`: baselines + XGBoost/LightGBM with the ablation-chosen feature set;
  - `blockb.py`: combo, shrink, parsi_*, long_*, panel_*, hist_mean_long;
  - `blockc.py`: asia_*, dist, stack;
  - `blockd.py`: nowcast_dist, opinion_*;
  - `asia_shift.py` (round 7, stage `round7`): asia_shift, h=5 clf only, `pred_none` only (no Platt). Production reimplementation of the r7 `orth_vol` variant; `tests/test_asia_shift.py` checks it matches `src/research/r7_nowcast.py`;
  - `blocke.py` (round 5, separate OOS file): r5_* finalists, zoo_* models (`src/models/zoo.py`), r5_zoo, r5_mix.
- Candidate names in comparisons are `model` or `model+calibration`.
- **Baselines** are `factory.BASELINES` (zero, hist_mean, hist_mean_long, logistic, linear). Linear baselines get the same data/feature sets as advanced models.

**Selection** (`src/evaluation/compare.select_production`).
- On the validation window, start from the best baseline.
- An advanced candidate replaces it only if its loss is lower **and** its Diebold-Mariano p-value, Holm-adjusted across all advanced candidates, is below `evaluation.selection_max_dm_pvalue` (0.10).
- Feature-set ablation uses a parsimony rule: a richer set must beat `core` by more than 0.25 % relative.
- `reports.build_all_reports` writes `reports/metrics_summary.json` (consumed by the app), the confidence labels and `models/selection.json`.

**Risk (block A)** lives in `src/models/risk.py`: targets, candidates, evaluation and production for vol, crash and range. `block_a.adopted` in `models.yaml` pins an output to a candidate that passed a pre-registered research rule (today vol h=60 → `har_long`); `risk_summary.json` then records `selected`, `rule_selected` and `adopted_by`.

**Production.**
- `src/models/production.train_production` writes `models/<version>/h{h}.joblib` + `metadata.json`, `models/registry.json` and `models/production.json`.
- Candidate routing for training/prediction goes through `blockd.D_NAMES`, `blockc.C_NAMES` (which also routes `asia_shift`), `blockb.B_NAMES` or the standard `ModelAdapter`. Prediction uses `blockb.predict_part`.
- When adding a new candidate type, implement both `train_*_part` and the prediction branch, otherwise production breaks only if it gets selected.
- Metadata goes through `_meta_clean`, which strips fitted objects recursively.

**Daily operation.**
- `scripts/run_daily.py` runs: calendar → incremental ingestion (re-runs if VIX/rates lag) → dataset → `monitoring.health` → `inference.predict.predict_and_register` → `registry.update_matured`.
- `health` gates predictions: a critical check produces `invalid` rows.
- Network drops after the laptop wakes are expected:
  - `pipeline.retry_failed` re-requests the Yahoo/Cboe/FRED series that failed all their attempts once more at the end of the ingestion (at most 10). Without ^GSPC the panel does not advance and health blocks the day's predictions (this happened on 2026-12-22);
  - `publish_artifacts` retries the push 5 times (about 7.5 minutes in total) and also pushes commits left over from an earlier failed push;
  - if FRED is unreachable, `market_model` reuses the previous EUR/USD parameters and marks them `reused_from`, because the EUR simulator fails without them.
- Predictions are **nowcasts**:
  - models that use `asia_*` features are `deferred` (not stored) until the Asian session is available;
  - on the last NY close of most years no Asian market opens in the feature's window (1 January), so waiting would lose the day: `market_calendar.asia_session_expected` detects it and the prediction is issued without Asia, as the backtest already does;
  - an h=1 prediction issued after the NY open of the target session is stored as `invalid`.
- The registry is SQLite at `data/predictions/predictions.db` with `UNIQUE(as_of_date, horizon, model_version)` and append-only status updates. Schema changes go in `registry.MIGRATIONS`.

**Assistant backend (`docs/ASSISTANT.md`, `docs/CONTINUOUS_LEARNING.md`).** Not part of the app since 2026-12-09: the
user removed the chat, accounts, library, journal and lab tabs (no paid Claude plan). The backend code and its tests remain.
- `src/assistant/agent.py` runs a Claude (`claude-opus-5-5`) streaming loop. The LLM only writes text; every number comes from
  the 19 tools in `src/assistant/tools.py`, plus Anthropic's server-side web search and web fetch.
- Tool inputs are validated with jsonschema before running, because eager input streaming skips server-side validation.
  Tests use a fake client (`tests/test_assistant_agent.py`); never call the real API in tests.
- Accounts, per-account memory, conversations, library, journal and lab live in one SQLAlchemy database: SQLite
  `data/assistant/assistant.db` or `ASSISTANT_DATABASE_URL`. Every query is filtered by `account_id`.
- Simulation is pure Python (`src/simulation/`); reliability categories come from `reports/assistant/reliability.json`.
- Both reports are rebuilt by `run_daily` step 10 (`src/assistant/daily.py`) and published as aggregates.
- Lab (`src/lab/`): LAB-1 rule in `configs/config.yaml` → `lab`, frozen with SHA-256. With the lab UI removed there is
  no way to adopt, revert or roll back from the app.
- Approved augmentations live in `models/adopted.json` (backups in `models/adopted_versions/`). Production applies them in
  `inference/predict.py` via `lab.apply.apply_adopted`.

**App/API.**
- `app/streamlit_app.py` and `src/api/main.py` read only through `src/inference/service.py`.
- Pages are chosen with a sidebar radio (`key="nav"`, synced to the `?p=` query param): Inicio, Predicciones, Simulador
  Monte Carlo (`app/simulator_ui.py`, which calls `simulate(..., n_paths=N)` for sample trajectories), Histórico and
  Rendimiento del modelo.
- Inicio also shows the published model's directional accuracy (test 2021-hoy from `metrics_summary.json`, plus the
  live record) and the current regime from `reports/current_regime.json` (close vs 200-session mean × rv_20 tercile
  over 10 years). That regime is not the split behind `by_trend_clf`/`by_vol_clf` (60-session return and VIX), so do
  not pair the two.
- After a late run the newest h=1 row is `invalid`, so its `latest_valid` belongs to an older close. Use `CURRENT`
  (`current_predictions` in `streamlit_app.py`) wherever horizons are shown together or a reference price is labelled
  as the last close; use `D["latest"]` only through `selected_prediction`, which explains the gap.
- Dark theme in `.streamlit/config.toml`; CSS, palette and chart helpers in `app/components.py`. Draw charts with
  `ui.style(fig)` and `ui.plot(fig)` (`theme=None`, so Streamlit does not restyle them).
- The app must work without `dataset.parquet` or the backtest parquet (public deployment) and falls back to aggregated metrics.
- `app/requirements.txt` is the slim dependency list used by Streamlit Cloud.

## Rules specific to this repo

- **Data licensing (public repo):**
  - never commit `data/` contents, raw provider series, daily price/VIX history or the daily backtest file;
  - `scripts/publish_artifacts.ARTIFACTS` is the allow-list of derived files pushed for the app.
- **Generated docs, do not hand-edit** (regenerated by their stage): `docs/DATA_QUALITY_REPORT.md`, `FEATURES_DOCUMENTATION.md`, `BASELINE_REPORT.md`, `MODEL_COMPARISON_REPORT.md`, `VALIDATION_REPORT.md`, `RISK_REPORT.md` and `ROUND5_REPORT.md`. Hand-written docs must quote numbers from the generated JSON reports.
- **Reproducibility:** XGBoost with subsampling gives different results with a different thread count, so `project.model_n_jobs` is fixed in config. Use it rather than ad-hoc `n_jobs`.
- **Timezones and calendar:**
  - all dates are NYSE session dates without timezone;
  - `src/utils/market_calendar.py` (exchange_calendars XNYS, range 1950 → today + 2 years) defines completed sessions as close + 45 min;
  - Yahoo returns a partial bar for the current session, which cleaning drops.
  - Yahoo sometimes also returns the last *completed* session without a close when the request runs up to today (this happened with 2026-12-15). `yahoo.refill_missing_closes` re-requests each such recent date on its own, which returns the full bar.
- **Calibration rule (round 6):** never use unconstrained Platt (it can invert a model) or temperature scaling without intercept (shrinks toward 0.5, not the base rate). If recalibrating, use a sign-constrained method such as `r6_calib` `platt_bayes`.
- **Assistant safety:**
  - the assistant database holds private user data and is never published or committed;
  - API keys come only from env vars / Streamlit secrets (`ANTHROPIC_API_KEY`; `ant auth login` locally);
  - library, web and uploaded content is untrusted: it is wrapped and cited, never executed;
  - production changes from the lab need an admin (`ASSISTANT_ADMIN_USERS`) typing «APROBAR» in the UI. No tool can adopt, revert or roll back.
- **Reliability wording:** at the user's request (2026-12-09) the app shows no reliability categories and has no
  methodology page. The Rendimiento del modelo page keeps the validation, calibration and live results, so poor
  results stay visible there. Reliability text elsewhere (e.g. `reports/assistant/reliability.json`) describes the
  model's own discrimination, calibration, stability and live record, without comparing against internal baselines.
- **Selection discipline:** never select on the test window. When adding many candidates, the Holm adjustment already accounts for them. `docs/IMPROVEMENT_EXPERIMENTS.md` records the power analysis: the minimum detectable effect at h=20/60 in the test window is ~2.9 % / ~6.8 % of log loss.
