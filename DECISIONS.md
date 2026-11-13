# Decisions

Open choices the PDF leaves to us, one line each. Values live in `config/params.yaml`.

## Data (Phase 1)

- **D1 CRSP tables:** legacy SIZ tables `crsp.dsf`, `crsp.dsenames`, `crsp.dsedelist`. They cover the full 1997–2014 pull, and the SHRCD/EXCHCD/SICCD/DLRET fields match the PDF's names one to one.
- **D2 Delisting returns:** DLRET is compounded with that day's RET. A delisting with no trading row on DLSTDT gets its own row. Missing DLRET with DLSTCD 500–599 is set to −30% (Shumway 1997). Any other missing DLRET is set to 0.
- **D3 Rebalance date:** the last trading day of each Saturday-to-Friday week (Thursday when Friday is a holiday). A week whose Friday falls after the data end date is a stub and is dropped.
- **D4 Weekly return:** the sum of daily log total returns. The week is missing if any daily return in it is missing.
- **D5 Week-end values:** price, shares and codes are the last non-missing values inside the week. Price is |PRC|; market cap = |PRC| × SHROUT.
- **D6 "≥ 52 weeks of returns":** at least 52 non-missing weekly returns observed up to and including t (PDF literal, authors' choice 2026-11-12). Stocks that pass this but lack a full 52-week residual window at t are dropped by D27 that week.
- **D7 Universe order:** rank eligible stocks by market cap at t (ties go to the lower PERMNO), keep the top 500, then drop those with no TNIC peer among those 500. N ≤ 500. There is no backfilling below rank 500, because "a peer inside the universe" would otherwise be circular.
- **D8 CCM:** a link is valid when LINKDT ≤ t ≤ LINKENDDT, with LINKTYPE LC/LU and LINKPRIM P/C. A missing LINKENDDT means the link is still active. When one gvkey maps to several PERMNOs, keep P over C, then the lowest PERMNO; one PERMNO with several gvkeys is handled the same way. Known limit: the link table is today's version, not an as-of vintage.
- **D9 TNIC file:** TNIC-3 (`tnic3_data.zip`), the library's standard network. "From July of y+1" is read as from July 1 of y+1, inclusive.
- **D10 W:** the weight is the library's `score`, which per Readme_tnic3 is the amount by which the cosine similarity exceeds the TNIC-3 threshold (it starts near 0), not the raw similarity. The PDF says "TNIC similarity scores", so the file's field is used as delivered. Self-pair records (gvkey1 = gvkey2, score missing) are dropped. W_ij = max(score_ij, score_ji). Self-pairs, and pairs where either gvkey has no valid link at t, are dropped.
- **D11 Sector:** the Fama–French 12 industries from CRSP SICCD as of t (ranges transcribed from Siccodes12). A missing SIC goes to "Other".
- **D12 Residual factors:** the market is FF Mkt-RF+RF. The sector return is the value-weighted return (prior-week market cap) of all CRSP common stocks on NYSE/AMEX/Nasdaq in the stock's FF12 sector, leaving the stock itself out. All returns are log, in excess of the log RF.
- **D23 Downloads contain post-2014 rows:** the Ken French and TNIC zips are whole-history files that include post-2014 rows. Loaders drop rows after 2014 (factors) and fiscal years after 2013 (TNIC) in memory, before anything is returned or cached. Raw zips are kept for reproducibility and never read otherwise. Running the downloads needs the authors' go-ahead (stop condition).
- **D24 Tooling:** Python 3.11 via uv. matplotlib was added, with approval, only for the report PNG. `DataFrame.to_markdown` is avoided because it needs `tabulate`, which is not in the stack.
- **D26 DSF filter:** SQL filters on SHRCD 10/11 only. EXCHCD is filtered in Python, so rows on delisting days survive exchange-code changes.

## Spectral core and estimation (Phase 2)

- **D13 Residual regression:** a 52-week rolling OLS of the stock's excess return on an intercept, the market and the sector, ending at t. All 52 weeks are required. The intercept is removed from the residual.
- **D14 u triplet:** for a regression row at t, u_{t−1}, u_t and u_{t+1} are all computed with the betas estimated at t. This keeps one residual model across the row, the same idea as the same-basis rule.
- **D15 Missing u_{t+1}:** for a node with no week-t+1 return, set u_{t+1} = u_t (Δu = 0) so the date-t basis stays intact. Counts are logged in `snapshot_log.parquet` and the report.
- **D16 Null modes:** included, following PDF eq. (6) literally (authors' choice 2026-11-12). The λ≈0 modes (one per connected component) sit in band 0 with the lowest modes. They enter eq. (5) estimation and contribute a_0·Δc to the forecast; their β·c term is 0 because λ = 0.
- **D17 Bands:** per date, the non-null modes are ranked by λ and split into 10 equal-count bands. Eigenvalues within 1e-10 of each other go to the lowest band of their group, so a degenerate eigenspace never straddles a boundary. This keeps estimates and forecasts invariant to eigenvector sign and rotation (tested).
- **D18 Rolling window:** the estimate at week W uses rows from weeks W−156 … W−1, so every target Δc_{t+1} is known at W. A full 156 weeks is required. The row for the last in-sample week is not built, because its target is out-of-sample.
- **D19 Underdamped flag:** eq. (4) with b·λ_k replaced by the band's β_j, i.e. a_j > 0 and (1 + a_j − β_j)² < 4a_j.
- **D20 β-on-λ̄ slope:** each week, an OLS of β_j on λ̄_j across the 10 bands. The reported t-stat is the mean slope over its Newey–West standard error with 156 lags, because the estimation windows overlap by 155 weeks.
- **D21 Synthetic gate classification:** the a = 0 check classifies each band using its time-averaged rolling estimates. Week-by-week flags from single windows are noisy: with a = 0, the top band is flagged in about 17% of weeks, because se(â) ≈ 0.018 with 3,120 rows per window. That share is printed, not asserted. The same noise applies to "underdamped share" in the real report.
- **D22 Synthetic graph:** Erdős–Rényi with 200 nodes, p = 0.1, edge weights U(0.1, 1), ε ~ N(0, 1) per mode, 1,200 weeks after a 200-week burn-in, dated from 1980 so it is far from the sealed period.
- **D25 Eigen cache:** `data/processed/eig/YYYYMMDD.npz` holds λ, V and the node list, reused only if the node list matches. Only the TNIC graph uses the cache; correlation and random-graph baselines run with no cache, because their L differs on the same nodes.
- **D27 Nodes without u:** a universe stock with no residual u_t or u_{t−1} at t is removed before W_t is built, and is logged.

## Synthetic market (session 2, step A)

- **D28 Synthetic generator:** `synthetic.make_market` is seeded and deterministic. It has 300 firms over 2005-01-03..2014-12-31 (business days, no holidays), in 10 industries mapped to one SIC per FF12 group 1–10. The latent graph is dense within an industry (p = 0.2), sparse across (p = 0.005), with weights U(0.01, 0.3) and ~5% of firms isolated (zero TNIC peers). Gaps follow eq. (4) per mode of the latent Laplacian with ε ~ N(0, 0.03²); null modes carry no gap, because u is a residual. Daily log return = log(1+RF) + β_m·Mkt + β_s·sector + weekly gap change spread evenly over the week's days + N(0, 0.012²). Lifecycle: 25% of firms enter late and 20% exit, half as performance delistings (DLSTCD 5xx, 30% with missing DLRET) and half as mergers (233). 8% start below $5, and 2% of prices are negative (CRSP convention). CCM: 10% of links start mid-sample (LU) and 10% end mid-sample, plus decoy LS / C / J links. TNIC files run for fiscal years start−2 .. end−1, among firms listed that year, with 5% of latent edges dropped each year and self-pairs carrying a missing score, like the real file. `write_raw` writes the exact files the real loaders read, so the synthetic path differs from the real path only in the files' contents.

## Fit check (session 2, step B)

- **D29 Fit check (§2.1):** per band, `scipy.stats.wasserstein_distance` between the out-of-window point forecasts of Δc_{t+1} (estimates fit on weeks before t) and the realized Δc_{t+1}, for the oscillator and the a = 0 model. The first design added N(0, in-window residual σ²) to the forecasts. It failed the gate: for any OLS fit, explained plus residual variance equals the realized variance, so both models' predictive marginals match the realized distribution by construction and Wasserstein cannot tell them apart (both ≈ 0.01, against sd ≈ 1). That was a design flaw, not a tuned parameter, so it was replaced.
- **D30 Fit check tolerance:** with a true a = 0, the two models' distances must agree within 5% (relative) in every band. Reason: the oscillator differs only by â·Δc with â ≈ 0 ± 0.02 (se at ~3,000 rows per window). That changes the forecast sd by well under 1% of the realized sd, so a model-driven gap above 5% would signal a bug. The tolerance was set before the first run; the observed maximum is 0.1%.
- **D31 One-pass engine:** `signal.run_strategy` fits each band at T on rows from weeks T−156 … T−1, forecasts, and only then adds T's own row. Tested equal (1e-9) to `rolling_estimates`, and the forecast at T is tested unchanged when every u after T is scrambled.
