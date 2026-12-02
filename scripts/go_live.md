# Go live: the real-data run, in order

Run from the repo root. Each command takes `--synthetic`, which uses the seeded synthetic market
in `data/synthetic/` and writes reports to `reports/synthetic/`. Real and synthetic files never
mix. Run the synthetic version of a step first to check the code path is healthy.

```zsh
export PYTHONPATH=src
PY=.venv/bin/python
```

## 0. Once: WRDS login (you, not the code)

1. `export WRDS_USERNAME=<your WRDS username>` in `~/.zshrc`.
2. `$PY -c "import wrds; wrds.Connection()"`. Approve the Duo push and answer `y` to create `~/.pgpass`.

The code reads only `WRDS_USERNAME` and `~/.pgpass`. It never stores a password.

## 1. Data, 1997–2014 (in-sample only)

```zsh
$PY -m podseven.data            # real: WRDS CRSP daily + delistings + CCM links, TNIC, Ken French
$PY -m podseven.data --synthetic
```

Every SQL query is date-bounded at `sample.data_end` (2014-12-31). CRSP is cached one parquet per
year in `data/raw/`, and a re-run skips cached files. Delete a cached file to force a re-pull.
Output goes to `data/processed/{daily_total,weekly,universe,edges,universe_diag,factors_daily}.parquet`,
and the command prints rows per year, universe size and the zero-peer share.

## 2. Structure, 2003–2014

```zsh
$PY -m podseven.estimate
$PY -m podseven.estimate --synthetic
```

Output: `reports/insample_structure.md` and `reports/insample_beta_vs_lambda.png`.

## 3. Backtest, costs, baselines, §2.8 preview, 2003–2014

```zsh
$PY -m podseven.backtest
$PY -m podseven.backtest --synthetic
```

Output: `reports/insample_backtest.md`. It covers the strategy and baselines 1–5, skip-day and
signal-weighted variants, Sharpe at 0/10/20 bps, turnover, alpha with NW t, breakeven cost,
100 + 100 random-graph nulls, the Wasserstein fit check, and an in-sample preview of the four §2.8 tests.

## 4. Freeze (team step, after review; run once)

Commit everything first: the real freeze refuses uncommitted config, decisions or source files.

```zsh
$PY -m podseven.freeze          # writes freeze/frozen_config.json; never overwrites
```

## 5. Sealed out-of-sample run, 2015–2024 (team step, run once)

```zsh
$PY -m podseven.freeze --synthetic && $PY -m podseven.sealed_runner --synthetic   # rehearsal: own freeze + lock under data/synthetic/
$PY -m podseven.sealed_runner               # the real run: once, ever
```

The runner first verifies the freeze record and refuses if any frozen file changed. It then creates
`freeze/oos_run.lock`, which is never deleted, so a second run refuses. Only while that lock exists
does it lift the seal to 2024-12-31. It pulls CRSP/CCM for 1997–2024 (delisting and CCM caches for
this run get `_to2024` file names), runs the frozen pipeline, and writes the §2.8 verdict to
`reports/oos_result.md` (D42).
