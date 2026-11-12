# POD 7: do peer return gaps ring or fade?

Research code for `POD_7_Proposal.pdf`. This repo covers Phases 0–2: the data layer, the spectral
core and the in-sample estimation. The out-of-sample period (2015 onward) is sealed: every analysis
function refuses an end date on or after 2015-01-01.

## Setup (once)

```zsh
uv python install 3.11
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

WRDS login comes only from the environment, never from this repo:

1. Add `export WRDS_USERNAME=<your WRDS username>` to `~/.zshrc`.
2. Run `.venv/bin/python -c "import wrds; wrds.Connection()"` once, approve the Duo push, and answer `y` to create `~/.pgpass`.

## Rebuild from raw: one command per phase

| Phase | Command | Output |
|---|---|---|
| 1 data | `PYTHONPATH=src .venv/bin/python -m podseven.data` | `data/raw/*` cached pulls; `data/processed/{weekly,universe,edges,universe_diag,factors_daily}.parquet` |
| 2 estimation | `PYTHONPATH=src .venv/bin/python -m podseven.estimate` | `data/processed/{mode_stats,band_estimates,snapshot_log}.parquet`, `data/processed/eig/`, `reports/insample_structure.md`, `reports/insample_beta_vs_lambda.png` |
| tests | `.venv/bin/python -m pytest` | PIT, spectral, residual, synthetic recovery gate |

Phase 1 pulls CRSP daily data for 1997–2014 and the CCM links from WRDS. It also downloads
`tnic3_data.zip` (151 MB) from the Hoberg–Phillips library and three daily factor files from Ken
French's library. Those zips contain years after 2014; the loaders drop them before anything is
cached (DECISIONS.md D23). Delete a cached file in `data/raw/` to force it to be pulled again.

## Layout

- `src/podseven/data.py`: WRDS pulls, delisting returns, CCM links, TNIC, factors, weekly panel, residual u
- `src/podseven/universe.py`: weekly point-in-time universe and TNIC peer edges
- `src/podseven/graph.py`: in-force TNIC year, W_t, L_t
- `src/podseven/spectral.py`: eigendecomposition with cache, λ-bands, same-basis projections
- `src/podseven/estimate.py`: per-band rolling pooled OLS, β-on-λ̄ slope, report
- `src/podseven/signal.py`: forecast of eq. (6)
- `config/params.yaml`: every parameter; `DECISIONS.md` explains each open choice
