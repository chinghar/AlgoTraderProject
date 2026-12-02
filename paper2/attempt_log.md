# Paper 2: attempt log

Every development run of every candidate and variant, including failures, in the order run. Rows below
the table header are appended automatically by `paper2/code/devrun.py` (success or failure). Manual
entries (decisions, amendments, bug fixes) are added as dated notes between rows.

## Pre-run record (2026-12-02, before any paper 2 run)

- Registry `paper2/candidates.md` SHA-256 `002bb76c6445d236f7e11f8450678c21ad15b28386e0b9dc06060d4cbdef9cdd`
  (variants V1–V7, m = 7; carry-forward rule; sealed-test choice already recorded in it).
- Runner `paper2/code/devrun.py` SHA-256 `8f2daf92cbdec98fe081cb137654825e7c68cf9f704890628f43c01867f9c50b`.
- Git HEAD `f7770f0` (paper 1 final). Paper 2 files are not yet committed.
- Sealed-test choice made by the authors before any development result existed: UMID 2015–2024
  confirmatory, 2025+ forward replication.
- Benchmark check for V1: simulated i.i.d. noise with k = 1 gives (a, β) = (−0.001, 1.001), matching the
  analytic (0, 1).
- Data: only `data/processed/*` (max date 2014-12-31) and in-sample raw caches (`ccm_lnkhist.parquet`,
  `tnic3_upto2013.parquet`). The `_to2024` caches and 2015–2024 CRSP files are never opened.

## Runs

| When | Command | Status | Versions (git, short SHA-256) | Output / note |
|---|---|---|---|---|
| 2026-12-02 13:18 | `devrun.py monthly` | completed | HEAD f7770f0, devrun 8f2daf92cbdec98f, candidates 002bb76c6445d236 | paper2/work/monthly_results.json, 190 s |
| 2026-12-02 13:19 | `devrun.py v1` | completed | HEAD f7770f0, devrun 8f2daf92cbdec98f, candidates 002bb76c6445d236 | paper2/work/v1_results.json, 26 s |

### Notes after the runs (2026-12-02, manual)

- Both registered parts ran once each, with no failures and no reruns. Every registered variant (V1–V7)
  was evaluated exactly once. C5 was not run (needs I/B/E/S; see `candidates.md`).
- Engine check: the monthly fast backtest reproduced paper 1's `backtest.run_backtest` on V2 with
  max gap 0.0 (gross and turnover).
- Outcome: no variant met the carry-forward rule. Full results and the multiple-testing table are in
  `dev_results.md`.
- Problems found after the results, disclosed and **not** fixed (fixing them now would be a post-result
  change): (1) the net-Sharpe permutation null is lopsided, likely through turnover [unverified];
  (2) no check that the signal reproduces Hoberg–Phillips in their own universe; (3) V1's underdamped
  share is uninformative at k = 1, because the noise point sits on the underdamped boundary.
- Raw stdout of the two runs: `work/monthly_stdout.txt`, `work/v1_stdout.txt`.

### Amendment 1 (2026-12-02, before the V8 run)

- Authors chose option (b): run a Hoberg–Phillips replication as code validation (V8). Spec and pass
  criterion were added to `candidates.md` ("Amendment 1") **before** V8 code ran. m rises from 7 to 8.
- `candidates.md` SHA-256 now `96f6789e8de9527396e494576c97eb224bdcc6a7dda453f769b01cf0944e2b50`.
- `devrun.py` SHA-256 now `e70e8734f3902ce4a51b77334461244d35a92b4c21b46534b519262c729213ec`. Change: added `run_hp` (part `hp`); loading was factored into
  `load_inputs` with no change in behaviour for `monthly` and `v1`.

| When | Command | Status | Versions (git, short SHA-256) | Output / note |
|---|---|---|---|---|
| 2026-12-02 13:23 | `devrun.py hp` | completed | HEAD f7770f0, devrun e70e8734f3902ce4, candidates 96f6789e8de95273 | paper2/work/hp_results.json, 89 s |

### Notes after the V8 run (2026-12-02, manual)

- V8 ran once, no failures: **pass**. Primary FF3 alpha 1.76%/month (NW t = 3.47) vs HP's 1.70%
  (t = 3.30). Details in `dev_results.md` and `work/hp_results.json`; stdout in `work/hp_stdout.txt`.
- A pandas `RuntimeWarning: divide by zero encountered in log1p` came from paper 1's `holding_returns`
  on a −100% daily return (log1p(−1) = −inf). No traded position got a missing return: `fast_bt` raises
  on any NaN, and it did not. Paper 1's code was left unchanged.
- Development problem 2 (no HP replication check) is resolved. Problems 1 and 3 stand.
