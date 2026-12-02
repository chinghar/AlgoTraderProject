# Do Peer Return Gaps Ring or Fade? A Pre-Registered Null Result on the TNIC Laplacian

*Draft. Authors: [to fill]. All numbers come from `reports/` and `DECISIONS.md` in this repository.*

## Abstract

We test whether return gaps between a firm and its product-market peers behave like a damped oscillator on the peer network. The network is the Hoberg–Phillips TNIC-3 graph, and gaps are decomposed into the eigenmodes of its normalized Laplacian. The model predicts that mean reversion strengthens with a mode's eigenvalue, and that some modes overshoot ("ring") rather than decay ("fade"). Every rule was fixed and hashed on 1997–2014 data before the 2015–2024 sample was opened, and the out-of-sample test was run once. The pre-registered verdict is negative on all four criteria. (1) The in-sample link between mean reversion and eigenvalue (Newey–West t = 5.1) reverses out of sample (t = −2.16). (2) The strategy does not beat two of three simpler forecasts. (3) Randomly rewired graphs do at least as well as the real network. (4) The net Sharpe ratio is 0.04 and the factor alpha is zero. We also show that a common construction, a trailing multi-week cumulative residual, fixes the regression coefficients at a = 1/(2k−1) and β = 2/(2k−1) under pure noise. With k = 4 that is 1/7 and 2/7, close to the estimates. Coefficient levels in this design therefore say little about peer dynamics.

## 1. Question

Product-market peers share demand and cost shocks, so a firm whose stock pulls away from its peers might be pulled back. If the pull acts along the peer network, the network's Laplacian gives a natural basis. Each eigenmode is a pattern of gaps across firms. Its eigenvalue λ measures how strongly the pattern cuts across peer links. A damped-oscillator model per mode, c_{t+1} − c_t = a(c_t − c_{t−1}) − bλ c_t + ε, predicts two things. Reversion is faster in high-λ modes. And modes with (1 + a − bλ)² < 4a are underdamped: their gaps overshoot before closing.

## 2. Design

**Data.**
- CRSP daily returns and delisting returns, 1997–2024. Common shares (SHRCD 10/11) on NYSE, AMEX and Nasdaq.
- CCM links, and TNIC-3, where fiscal year y is used only from July 1 of y+1.
- Fama–French five factors plus momentum and short-term reversal.

Each week, the universe is the 500 largest eligible stocks, minus those with no TNIC peer among them. That leaves 425–453 stocks per week. All inputs are point-in-time; the one known exception is the CCM link table, which is the current vintage (§6).

**Gaps.**
- Each stock's weekly excess return is regressed on the market and its Fama–French 12 sector over a rolling 52 weeks.
- u is the trailing 4-week sum of the residuals.
- u is projected onto the eigenvectors of L = I − D^{−1/2} W D^{−1/2}, where W holds the TNIC similarity scores.
- Modes are split into 10 equal-count bands by eigenvalue.

**Estimation.** Per band j, a pooled OLS of Δc_{t+1} on Δc_t and c_t gives a_j and β_j. It is re-estimated weekly on a rolling 156-week window.

**Strategy.** The model forecasts each stock's next-week gap change. The book goes long the top quintile of forecasts and short the bottom, equal-weighted at $1 per leg. The signal is set at Friday's close and executed at the next trading day's close. Costs are 10 bps one-way on actual turnover, with 0 and 20 bps reported for comparison.

**Pre-registered tests (proposal §2.8), all four required:**
1. Structure: the weekly cross-band slope of β_j on mean λ_j is positive with Newey–West t ≥ 2. If â exceeds its no-predictability value, the share of underdamped modes must also rise with λ.
2. The strategy beats three simpler forecasts: first-order reversion, a pooled panel model and own-stock reversal. Each net return difference needs NW t ≥ 2.
3. The strategy's net Sharpe ratio exceeds the 95th percentile of 100 Maslov–Sneppen rewirings and of 100 Erdős–Rényi graphs.
4. Net Sharpe ≥ 0.5 and positive alpha on FF5 + momentum + short-term reversal.

**Protocol.**
- Development used only 1997–2014; any analysis function refused a later date.
- Before the test, `config/params.yaml`, `DECISIONS.md` (48 documented choices), the proposal and all source files were SHA-256 hashed into a freeze record.
- The out-of-sample runner checks those hashes and creates a lock file that is never deleted, so the test cannot be run twice.
- A first attempt failed on a network error before any post-2014 data was downloaded. Its lock was removed with the authors' approval, and the attempt is logged in `freeze/oos_attempts.md`. The second attempt is the result reported here.

## 3. Results

| | In-sample 2003–2014 (preview) | Out-of-sample 2015–2024 (verdict) |
|---|---|---|
| β-on-λ̄ slope (NW t) | +0.0150 (5.12) | −0.0029 (−2.16) |
| Mean â | 0.118 | 0.131 |
| Underdamped share | 0 in every band | test condition not met (â < 1/7) |
| Net Sharpe, 10 bps | −0.61 | 0.04 |
| Random-graph 95th pct (MS / ER) | −0.54 / −0.55 | 0.13 / 0.11 |
| Alpha t-stat | −3.92 | −0.52 |
| NW t vs first-order / panel / own reversal | −0.46 / −1.45 / 0.85 | 0.31 / 1.82 / 2.95 |
| §2.8 verdict | all four not on track | **all four FAIL** |

Note on the underdamped row: the test applies only when â exceeds its no-predictability value of 1/7 (D45). It does not apply out of sample (â = 0.131).

**Structure.**
- In sample, β rose with λ in a strongly significant way.
- Out of sample the sign reversed, and the reversal is itself significant at conventional levels. The in-sample pattern did not survive.
- No band was ever underdamped: the gaps fade and never ring.

**Trading.** The strategy beats only own-stock reversal out of sample. It earns no alpha and sits below the random-graph nulls. Gross of costs it was weak even in sample (Sharpe 0.12), with a breakeven cost of −3 bps.

**Network.** Rewired and random graphs with the same nodes and edge counts match or beat the TNIC graph in both periods. Whatever predictability exists does not come from which firms are linked to which.

## 4. A mechanical trap: overlapping cumulative residuals

Let u_t be a k-week sum of i.i.d. unit-variance shocks. Then u_t and u_{t+1} share k−1 shocks, and:
- Var(u) = k and Var(Δu) = 2.
- Cov(Δu_t, u_t) = 1.
- Cov(Δu_{t+1}, Δu_t) = 0 and Cov(Δu_{t+1}, u_t) = −1.

Solving the normal equations of Δu_{t+1} = aΔu_t − βu_t gives a = 1/(2k−1) and β = 2/(2k−1). A first-order fit without the Δu_t term gives β = 1/k. The same algebra holds per eigenmode, because the projection is linear.

For k = 4 these are a = 0.143, β = 0.286 and first-order β = 0.25. The in-sample estimates in every band sit close to them: a ≈ 0.10–0.13, β ≈ 0.29–0.31 and first-order β ≈ 0.25–0.28. Out of sample, mean â is 0.131. A simulation test in the repository reproduces the values.

**Implication.** In this design, "â > 0" is not evidence of a second-order term. "β > 0" is not evidence of peer-driven reversion. Both hold by construction. Only differences across bands are informative, because overlap shifts every band equally. Even that cross-band slope did not survive out of sample. We adopted this reading before the test (D45). The pass/fail threshold for â was moved from 0 to 1/7 without re-running the in-sample preview, and the change made no difference to the out-of-sample verdict.

## 5. What we conclude

On the TNIC Laplacian, for large US stocks, we find no evidence that peer return gaps ring, and no evidence that mean reversion depends on network structure in a stable way. The network does not improve on random graphs as a trading signal. The in-sample structural result (t = 5.1) is a cautionary example: it was strongly significant by conventional standards and still reversed. Researchers who use rolling multi-week returns as the state variable in autoregressive models should benchmark coefficient levels against 1/(2k−1) and 2/(2k−1), not against zero.

## 6. Limitations

- The CCM link table is today's version, not an as-of vintage (D8).
- About 6% of TNIC firm-years have no valid PERMNO link, and 9–15% of the top 500 stocks drop out each week for lack of a peer (D44, D48).
- The universe is large caps only, and results may differ among smaller firms. The 4-week horizon, 10 bands and quintile book were fixed in advance, and other choices are untested. Testing them on 2015–2024 now would not be a clean test.
- The synthetic market used to check the code did not exercise the graph well (D47). It verifies code paths, not power.
- One test period gives one draw. The negative verdict is clean but says little about statistical power against small effects.

## Reproducibility

Code, configuration, all 48 decisions, the freeze record (`freeze/frozen_config.json`), the run lock and the attempt log are in this repository. CRSP, Compustat-CCM and TNIC data are not included, for licensing reasons. `scripts/go_live.md` lists the commands, and every step can be rehearsed on the included synthetic generator with `--synthetic`.
