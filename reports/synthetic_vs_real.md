# Synthetic vs real, in-sample 2003–2014

**Preview, not a verdict.** The PDF judges §2.8 out-of-sample (2015 onward), which is still sealed.
Every number below is dated 2014-12-31 or earlier. SYNTHETIC columns come from the seeded synthetic
market (D28: 300 firms, true a = 0.3, b = 0.5, data from 2005, so its estimates start in 2009).
REAL IN-SAMPLE columns come from CRSP + CCM + TNIC-3, 2003-01-03 to 2014-12-26 signal dates. Both use
the same code and parameters. Numbers come from `data/{,synthetic/}processed/{band_estimates,
backtest_summary,null_sharpes,fitcheck}.parquet` and `passfail_insample.json`.

## Band estimates (eq. 5, rolling 156-week pooled OLS, averaged over weeks)

| Band | mean λ̄ SYN | mean λ̄ REAL | a_j SYN | a_j REAL | β_j SYN | β_j REAL | underdamped SYN | underdamped REAL |
|---|---|---|---|---|---|---|---|---|
| 0 | 0.129 | 0.088 | 0.274 | 0.114 | 0.341 | 0.289 | 1.00 | 0.00 |
| 1 | 0.341 | 0.520 | 0.333 | 0.121 | 0.374 | 0.290 | 1.00 | 0.00 |
| 2 | 0.535 | 0.839 | 0.333 | 0.123 | 0.391 | 0.289 | 1.00 | 0.00 |
| 3 | 0.740 | 0.969 | 0.284 | 0.128 | 0.406 | 0.289 | 1.00 | 0.00 |
| 4 | 0.938 | 1.026 | 0.300 | 0.111 | 0.426 | 0.299 | 1.00 | 0.00 |
| 5 | 1.098 | 1.079 | 0.279 | 0.128 | 0.421 | 0.298 | 1.00 | 0.00 |
| 6 | 1.300 | 1.140 | 0.316 | 0.100 | 0.456 | 0.296 | 1.00 | 0.00 |
| 7 | 1.488 | 1.228 | 0.246 | 0.117 | 0.440 | 0.300 | 1.00 | 0.00 |
| 8 | 1.660 | 1.379 | 0.230 | 0.121 | 0.463 | 0.301 | 1.00 | 0.00 |
| 9 | 1.815 | 1.749 | 0.215 | 0.120 | 0.471 | 0.314 | 1.00 | 0.00 |

Reference: if returns were i.i.d. noise with **no** predictability, eq. (5) estimated on a trailing
4-week cumulative u would still give **a = 1/7 ≈ 0.143 and β = 2/7 ≈ 0.286 in every band**, and
the a = 0 model would give β = 1/4. The reason is that u_t and u_{t+1} share three of their four
weekly returns (derivation: with unit-variance weekly residuals, cov(Δu_{t+1}, Δu_t) = 0,
cov(Δu_{t+1}, u_t) = −1, var(Δu_t) = 2, var(u_t) = 4, cov(Δu_t, u_t) = 1). The REAL bands sit at
a ≈ 0.10–0.13 and β ≈ 0.29–0.31, close to these no-predictability values.

## Everything else

| Quantity | SYNTHETIC | REAL IN-SAMPLE |
|---|---|---|
| Weeks estimated (first estimate date) | 313 (2009-01-02) | 626 (2003-01-03) |
| β-on-λ̄ slope (NW t) | 0.0707 (25.06) | 0.0150 (5.12) |
| â (mean over bands, weeks); sign | 0.2810; + | 0.1183; + |
| Wasserstein oscillator / a=0, mean over bands | 0.02818 / 0.03219 | 0.02299 / 0.02361 |
| Bands where oscillator fits closer | 10/10 | 10/10 |
| Gross Sharpe (0 bps) | 15.42 | 0.12 |
| Net Sharpe 10 bps / 20 bps | 14.21 / 13.00 | -0.61 / -1.35 |
| Mean weekly turnover ($ traded per $1 per leg) | 1.65 | 1.30 |
| Breakeven cost (bps one-way) | 129.1 | -3.0 |
| Net alpha per week, FF5+MOM+ST_Rev (NW t) | 0.0196 (33.48) | -0.0017 (-3.92) |
| b1_first_order net Sharpe 10 bps | 13.58 | -0.56 |
| b2_panel net Sharpe 10 bps | 13.50 | -0.52 |
| b3_own_reversal net Sharpe 10 bps | -2.17 | -1.12 |
| b4_sector_reversal net Sharpe 10 bps | -1.36 | -0.53 |
| b5_correlation_graph net Sharpe 10 bps | 13.13 | -0.55 |
| strategy_skip_day net Sharpe 10 bps | 13.95 | -0.75 |
| strategy_signal_weighted net Sharpe 10 bps | 16.32 | -0.67 |
| maslov_sneppen null: median / 95th pct net Sharpe (100 / 100 draws) | 13.22 / 13.62 | -0.59 / -0.54 |
| erdos_renyi null: median / 95th pct net Sharpe (100 / 100 draws) | 13.13 / 13.48 | -0.60 / -0.55 |
| §2.8 test 1 structure (preview) | not on track | not on track |
| §2.8 test 2 beats baselines 1–3 (preview) | on track | not on track |
| §2.8 test 3 network (preview) | on track | not on track |
| §2.8 test 4 economic (preview) | on track | not on track |

b-diffs real: {'b1_first_order': [-0.00011386493256034761, -0.4592659241205767], 'b2_panel': [-0.0004217933811662305, -1.4494269261559771], 'b3_own_reversal': [0.0006042114186965919, 0.8528743807474685]}
b-diffs syn: {'b1_first_order': [0.0013887908352628276, 2.8731715581617707], 'b2_panel': [0.000967756472466885, 2.2015206176318554], 'b3_own_reversal': [0.02285643105593537, 34.97052075068189]}

Test 2 detail, weekly net return difference strategy − baseline, mean (NW t). REAL IN-SAMPLE:
b1 −0.00011 (−0.46), b2 −0.00042 (−1.45), b3 +0.00060 (0.85). SYNTHETIC: b1 +0.00139 (2.87),
b2 +0.00097 (2.20), b3 +0.02286 (34.97).

## Plain-language read

**SYNTHETIC.** The synthetic market is an easy, partly unrealistic benchmark. Sharpe ratios near 14
come from a generator whose u is dominated by mean reversion. That signal is mostly the stock's own,
not the graph's: random graphs reach Sharpe ≈ 13.5 against 14.2 for TNIC. The generator also puts
eq. (4) on the gap *level*, while the pipeline measures u as a 4-week sum of residual returns, so
the true b = 0.5 shows up as a β-on-λ̄ slope of only 0.07. It confirms the plumbing works end to end,
but it is not a useful yardstick for the size of real effects.

**REAL IN-SAMPLE, test by test (net 10 bps):**

1. **Structure: not on track.** The β-on-λ̄ slope is positive with NW t 5.1, which clears the t ≥ 2
   bar. But â ≈ +0.12 > 0, so the PDF also requires the underdamped share to rise with λ. It is 0 in
   every band: (1 + a − β)² ≈ 0.69 against 4a ≈ 0.47, so no band oscillates. More important, the
   levels of a and β are close to what overlapping 4-week windows produce from pure noise (1/7 and
   2/7). So "â > 0" here is largely mechanical, not evidence of a second-order term. The slope
   (β rising from 0.289 to 0.314 across λ̄ from 0.09 to 1.75) is the only part not explained by
   the overlap, and it is small: κ ≈ 0.015.
2. **Beats simpler models: not on track.** No difference against baselines 1–3 is close to t = 2.
   Against the first-order and panel models the strategy is slightly *worse*.
3. **Network matters: not on track.** Net Sharpe −0.61 is below the 95th percentile of both
   random-graph nulls (−0.54, −0.55), and about at their medians. The TNIC graph adds nothing over a
   random graph with the same degrees or edge count, and the correlation graph does as well (−0.55).
4. **Economically real: not on track.** Gross Sharpe is 0.12, and net Sharpe is −0.61 at 10 bps and
   −1.35 at 20 bps. Net alpha on FF5 + MOM + ST_Rev is negative (t −3.9). Breakeven cost is −3 bps:
   alpha is already negative before costs once short-term reversal is controlled for.

**â < 0?** No. â is positive in every band (0.10–0.13). The PDF's â < 0 case (heat-like or
alternating behaviour) does not apply. As noted, the positive sign is close to the
no-predictability value and should not be read as support for oscillation.

**Overall.** In-sample, the real data show a small positive β–λ̄ slope and nothing tradeable. If
this pattern holds out-of-sample, the expected §2.8 outcome is the PDF's fallback: at most a weak
structural finding without a trading edge, and on the current test 1 definition not even that,
because no band is underdamped while â > 0. This preview cannot change any parameter (hard rule 4).
`reports/freeze_checklist.md` lists what the authors may want to decide before the freeze.
