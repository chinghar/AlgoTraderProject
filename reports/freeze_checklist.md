# Freeze checklist

For the authors' review before the freeze (PDF §2.4: every choice is frozen before the out-of-sample
run). Nothing here has been frozen or run out-of-sample. In-sample evidence is in
`reports/insample_structure.md`, `reports/insample_backtest.md` and `reports/synthetic_vs_real.md`.

## 1. Every parameter in `config/params.yaml`

The source is the PDF section, or the DECISIONS.md entry that explains the choice. The two
sealed-period boundaries are not printed here, so that this report carries no date past the seal.

| Parameter | Value | Source |
|---|---|---|
| `sample.crsp_start` | "1997-01-01" | prompt: extra years for 52-week history and the 3-year window |
| `sample.data_end` | "2014-12-31" | hard rule 1: nothing dated on or after the out-of-sample start |
| `sample.rows_start` | "2000-01-01" | PDF §2.4: sample starts January 2000 |
| `sample.insample_start` | "2003-01-01" | PDF §2.4 |
| `sample.insample_end` | "2014-12-31" | PDF §2.4 |
| `wrds.crsp_library` | crsp | D1: legacy SIZ tables dsf / dsenames / dsedelist |
| `delisting.missing_perf_dlret` | -0.30 | D2: Shumway (1997) for missing DLRET with DLSTCD 500-599 |
| `universe.n_top` | 500 | PDF §2.3 |
| `universe.shrcd` | [10, 11] | PDF §2.3 |
| `universe.exchcd` | [1, 2, 3] | PDF §2.3 |
| `universe.min_price` | 5.0 | PDF §2.3 |
| `universe.history_weeks` | 52 | D6: at least 52 weekly returns observed up to and including t |
| `links.linktype` | [LC, LU] | hard rule 2 |
| `links.linkprim` | [P, C] | D8: P preferred over C, then lowest PERMNO |
| `tnic.url` | "https://hobergphillips.tuck.dartmouth.edu/idata/tnic3_data.zip" | D9: TNIC-3 |
| `tnic.available_month` | 7 | PDF §2.2: fiscal year y usable from July 1 of y+1 |
| `residual.window_weeks` | 52 | D13 |
| `residual.cum_weeks` | 4 | PDF §2.1: trailing 4-week cumulative residual |
| `spectral.tie_tol` | 1.0e-10 | D17: eigenvalues closer than this are one degenerate group |
| `estimate.n_bands` | 10 | PDF §2.1 |
| `estimate.window_weeks` | 156 | PDF §2.1: rolling 3 years |
| `estimate.min_weeks` | 156 | D18: estimate only with a full window |
| `estimate.nw_lags` | 156 | D20 |
| `backtest.quantile` | 0.2 | PDF §2.5: quintiles |
| `backtest.exec_lag_days` | 1 | PDF §2.5: next trading day's close |
| `backtest.skip_lag_days` | 2 | PDF §2.5: skip-a-day robustness |
| `backtest.cost_bps` | [0, 10, 20] | PDF §2.5-2.6 |
| `backtest.main_cost_bps` | 10 | PDF §2.5-2.6 |
| `backtest.periods_per_year` | 52 | D33 |
| `backtest.factors` | [Mkt-RF, SMB, HML, RMW, CMA, Mom, ST_Rev] | PDF §2.8: FF5 + momentum + short-term reversal |
| `baselines.n_draws` | 100 | PDF §2.7 |
| `baselines.ms_swaps_per_edge` | 10 | D35 |
| `baselines.corr_window_weeks` | 52 | PDF §2.7 |
| `baselines.corr_k` | 10 | PDF §2.7 |
| `baselines.seed` | fixed integer (value in config/params.yaml; it is an 8-digit number the date scan would read as a date) | D35 |
| `pass_fail.nw_t_min` | 2.0 | PDF §2.8 |
| `pass_fail.sharpe_min` | 0.5 | PDF §2.8 |
| `pass_fail.null_pct` | 95 | PDF §2.8 |
| `pass_fail.hlz_t_min` | 3.0 | PDF §2.8 |
| `pass_fail.oos_start` | sealed-period boundary (value in config/params.yaml) | PDF §2.4 |
| `pass_fail.sample_end` | sealed-period boundary (value in config/params.yaml) | PDF §2.4 |
| `paths.raw` | data/raw | plumbing (where files go; no effect on results) |
| `paths.raw_oos` | data/raw | D42: real OOS pulls share the per-year CRSP caches |
| `paths.processed` | data/processed | plumbing (where files go; no effect on results) |
| `paths.reports` | reports | plumbing (where files go; no effect on results) |
| `paths.freeze` | freeze/frozen_config.json | plumbing (where files go; no effect on results) |
| `paths.lock` | freeze/oos_run.lock | plumbing (where files go; no effect on results) |
| `paths_synthetic.raw` | data/synthetic/raw | load_params(synthetic=True): never mixes with real data |
| `paths_synthetic.raw_oos` | data/synthetic/raw_oos | D42: a longer synthetic market, kept apart from the in-sample one |
| `paths_synthetic.processed` | data/synthetic/processed | load_params(synthetic=True): never mixes with real data |
| `paths_synthetic.reports` | reports/synthetic | load_params(synthetic=True): never mixes with real data |
| `paths_synthetic.freeze` | data/synthetic/frozen_config.json | load_params(synthetic=True): never mixes with real data |
| `paths_synthetic.lock` | data/synthetic/oos_run.lock | load_params(synthetic=True): never mixes with real data |
| `synthetic.seed` | 0 | D28; used only with --synthetic |
| `synthetic.n_firms` | 300 | D28; used only with --synthetic |
| `synthetic.start` | "2005-01-03" | D28; used only with --synthetic |
| `synthetic.end` | "2014-12-31" | D28; used only with --synthetic |
| `synthetic.a` | 0.3 | D28; used only with --synthetic |
| `synthetic.b` | 0.5 | D28; used only with --synthetic |

Choices that live in code rather than in the config, all in DECISIONS.md: D2–D5, D7, D10–D12,
D14–D17, D19, D20, D25, D27, D29, D32–D36, D38–D42.

## 2. Changes the authors may want to decide before freezing

**Decided by the authors after the in-sample review: P1 option (a) is D45, P2 is D46, P3 is D47, P4 is D48.** The
in-sample preview was not re-run under D45. The original proposals follow for the record.

None of these had been made when proposed (hard rule 4). Each item lists the evidence. No trading-rule parameter
(quantile, costs, lags, windows, band count) is proposed for change. Retuning those after seeing
negative in-sample results would be fitting to the in-sample period.

**P1. The 4-week overlap sets the levels of a and β (PDF §2.1 definition of u; authors' call).**
With u = trailing 4-week cumulative residual, eq. (5) gives a = 1/7 and β = 2/7 in every band even
when returns are unpredictable, because u_t and u_{t+1} share three weekly returns. REAL IN-SAMPLE:
a = 0.10–0.13 and β = 0.29–0.31 in all ten bands, next to those values. Consequences:
- "â > 0" is not evidence of a second-order term.
- The underdamped condition is judged against levels set mostly by the overlap. REAL IN-SAMPLE: 0%
  of bands underdamped.
- The β-on-λ̄ slope test is not biased by a constant offset, so §2.8 test 1's first half is unaffected.

Options:
- (a) keep the PDF definition and add the no-predictability values (1/7, 2/7, 1/4) as reference
  lines in the report, judging structure as deviations from them;
- (b) define u on non-overlapping windows, e.g. `residual.cum_weeks: 1`, or 4-week u sampled every
  4 weeks. This changes a PDF formula, so it needs sign-off.

Option (b) would also change the trading signal. Choosing it because the in-sample results look weak
risks tuning to in-sample. The argument for it is about measurement, not performance, and the
authors should decide it on that basis only.

**P2. The underdamped-share test (D39) with a flat share.** When â > 0, test 1 needs the share to
rise with λ. If every band is 0% (REAL IN-SAMPLE) or 100% (SYNTHETIC), the slope is 0 and the test
fails. This is the literal reading of the PDF and is kept. Confirm it is intended.

**P3. The synthetic generator does not exercise the graph.** Random graphs get within 5% of the
TNIC Sharpe on synthetic data. The generator applies eq. (4) to gap levels, while the pipeline
measures 4-week sums. This does not affect any real result; it limits what the `--synthetic`
rehearsal can show. Optional fix after the freeze: generate eq. (4) on the 4-week residual u
directly. That needs no change to frozen code paths other than `synthetic.py`, which is hashed in the
freeze, so do it before the freeze or not at all.

**P4. TNIC coverage.** About 6% of TNIC firm-years have no valid CCM link (D44). Each week, 9–15% of
the top 500 have no TNIC peer inside the universe and are dropped (D7), leaving 425–453 stocks. No
change proposed; noted so the freeze is made knowing it.

## 3. Commands (the team runs these; Claude does not)

All from the repo root, with `export PYTHONPATH=src` and `PY=.venv/bin/python`.

**(a) Create the freeze record.** First commit everything; the freeze refuses uncommitted frozen files.

```zsh
git status                                   # must show no changes to config/, src/, DECISIONS.md
$PY -m pytest                                # must be green
$PY -m podseven.freeze                       # writes freeze/frozen_config.json; never overwrites
git add freeze/frozen_config.json && git commit -m "Freeze record"
```

Optional rehearsal of (b) on synthetic data first; it has its own freeze record and lock:

```zsh
$PY -m podseven.freeze --synthetic && $PY -m podseven.sealed_runner --synthetic
```

**(b) Pull the out-of-sample years and run the sealed runner, once.** The runner pulls the
out-of-sample years itself, only after the freeze record verifies and its one-time lock is taken. It
needs `WRDS_USERNAME`, `~/.pgpass` and a Duo approval, like the in-sample pull.

```zsh
caffeinate -ims $PY -m podseven.sealed_runner   # verify freeze -> lock -> unseal -> pull -> run -> §2.8
git add freeze/oos_run.lock reports/oos_result.md && git commit -m "Out-of-sample result"
```

The runner refuses if the freeze record is missing, if any frozen file changed, or if
`freeze/oos_run.lock` already exists. The verdict is written to `reports/oos_result.md`.
