# Paper 2: development results (1997–2014 only)

Written 2026-12-02 for the authors. All numbers come from `paper2/work/monthly_results.json` and
`paper2/work/v1_results.json`, produced by the two logged runs in `attempt_log.md`. The registry is
`candidates.md` (unchanged since its hash was recorded). No data after 2014-12-31 was read.

## Verdict

**No variant meets the carry-forward rule.** Under the registry, paper 2's monthly peer-momentum
candidates do not go to the sealed test as they stand. The UMID 2015–2024 test has **not** been run and
remains sealed.

## Trading variants (monthly, signals 1997-12 to 2014-11, 203 months)

Net figures are at the universe's main cost (U500 10 bps, UMID 25 bps). Alphas are per month, with
Newey–West t in parentheses. The 7-factor model is FF5 + MOM + ST_Rev.

| Variant | Universe | Signal | Turnover | Mean gross | Sharpe gross | Sharpe net | 7-factor α gross | 7-factor α net | FF3 α net | Break-even (bps) | Null p95 (net SR) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V2 | U500 | TNIC 12-mo peer return | 1.08 | 0.65% | 0.28 | 0.23 | 0.30% (1.03) | 0.20% (0.66) | 0.71% (1.57) | 28 | −0.09 |
| V3 | U500 | TNIC 1-mo peer return | 2.97 | 0.44% | 0.21 | 0.07 | 1.22% (**3.15**) | 0.92% (2.37) | 0.29% (0.70) | 41 | −0.10 |
| V5 | U500 | two-hop low-pass, 12-mo | 1.05 | 0.68% | 0.28 | 0.24 | 0.32% (1.00) | 0.22% (0.67) | 0.77% (1.60) | 31 | −0.03 |
| V6 | U500 | non-SIC-3 TNIC peers, 12-mo | 1.10 | 0.64% | 0.29 | 0.24 | 0.28% (0.91) | 0.17% (0.56) | 0.65% (1.50) | 26 | −0.13 |
| V4 | UMID | TNIC 12-mo peer return | 1.15 | 0.92% | 0.41 | 0.28 | 0.51% (1.80) | 0.23% (0.81) | 0.79% (1.68) | 46 | −1.01 |

**Carry-forward rule** (all three required):

| Variant | 1. gross α t ≥ 3.0 | 2. net SR ≥ 0.5 | 3. net SR > null p95 | Eligible |
|---|---|---|---|---|
| V2 | no (1.03) | no (0.23) | yes | no |
| V3 | **yes (3.15)** | no (0.07) | yes | no |
| V4 | no (1.80) | no (0.28) | yes | no |
| V5 | no (1.00) | no (0.24) | yes | no |
| V6 | no (0.91) | no (0.24) | yes | no |

## Diagnostics

**V7, graph fit (Chi et al.'s graph signal energy, with a null).** Demeaned 12-month returns are far
smoother on TNIC than on a node-relabelled TNIC. The mean smoothness ratio ρ is 0.89 against 1.00 under
the null. Mean z = 20.9, NW t = 12.8, and z > 0 in 205 of 205 months. **TNIC fits the cross-section of
returns.** It is a good description of which firms move together. That co-movement does not translate
into predictive alpha in these universes.

**V1, paper 1's band model with a non-overlapping state (k = 1).** Weekly, 2003–2014, 626 weeks.

| Quantity | Value | Noise benchmark (k = 1) |
|---|---|---|
| Mean â across bands | 0.009 (NW t = 2.75, 156 lags) | 0 |
| Mean β | 1.04 (bands 1.02–1.06) | 1 |
| β-on-λ̄ slope | 0.028 (NW t = 10.3) | 0 |
| Underdamped share | 0.67 | — (see below) |

How to read V1:

- Without overlap, the levels sit almost exactly at the noise benchmark (a = 0, β = 1). Proposition 1's
  diagnosis holds: paper 1's levels were mechanical.
- **The 67% underdamped share is not ringing.** At the k = 1 noise point (a = 0, β = 1), the underdamped
  condition (1 + a − β)² < 4a sits exactly on its boundary (0 < 0). Any small positive â from estimation
  noise flips a band to "underdamped". In AR(2) form the bands have φ₁ = 1 + a − β ≈ −0.02 to −0.05 and
  φ₂ = −a ≈ −0.01. The complex roots have modulus √a ≈ 0.1, so any oscillation is gone within two weeks.
  This is the known weak negative autocorrelation of weekly residual returns (short-term reversal), not
  oscillator dynamics. **The underdamped test is uninformative at k = 1.** This was not foreseen when V1
  was registered; it is disclosed here, not repaired.
- The β–λ slope (t = 10.3) restates paper 1's in-sample structure (t = 5.12 with k = 4) on the same
  years. Paper 1's version reversed out of sample (t = −2.16). V1 adds no out-of-sample evidence and was
  registered as ineligible.

## V8: Hoberg–Phillips replication (Amendment 1, code validation)

V2's signal code, unchanged, run in HP's universe: all CRSP common stocks with |PRC| ≥ $1, 12 monthly
returns and at least one TNIC peer (median 3,929 stocks a month). Equal-weighted quintile long–short,
gross, predicted months 1998-01 to 2012-12 (180 months).

| | HP Table 11 Panel B | V8, exec at signal close (primary) | V8, exec next day |
|---|---|---|---|
| FF3 alpha / month | 1.70% (t = 3.30) | **1.76% (t = 3.47)** | 1.65% (t = 3.04) |
| FF3 + UMD alpha | 1.10% (t = 3.73) | 1.02% (t = 2.88) | 0.78% (t = 2.29) |
| Raw Sharpe (gross) | 0.78 | 0.81 | 0.72 |
| 7-factor alpha | — | 1.27% (t = 3.11) | 1.09% (t = 2.93) |
| Turnover / month | — | 1.08 | 1.08 |

**Pass** (pre-set criterion: FF3 alpha ≥ 0.85% with t ≥ 2.0). The signal code reproduces HP's
headline numbers closely, despite a later TNIC vintage and a CCM-based link. Our t-stats are Newey–West;
HP's Table 11 error type is not stated [uncertain]. Exact values are in `work/hp_results.json`.

**What this settles.** Problem 2 below is resolved: the weak V2–V6 results are not a signal bug. The same
code that earns 1.76%/month in the full CRSP cross-section earns 0.30% (U500) and 0.51% (UMID) gross
7-factor alpha in the investable universes. Hoberg–Phillips' effect lives in the part of the cross-section
below rank 2,000, which is mostly small and micro-cap stocks. It was not tested net of costs, and it is
not a paper 2 candidate (see the last section).

## Multiple-testing view (m = 8 after Amendment 1)

Thresholds: Bonferroni over 8 tests at 5% two-sided, |t| ≥ 2.73; Harvey–Liu–Zhu |t| ≥ 3.0.

| Test | t | Bonferroni | HLZ |
|---|---|---|---|
| V1 β–λ slope | 10.28 | pass | pass |
| V1 mean â | 2.75 | pass | fail |
| V2 gross α | 1.03 | fail | fail |
| V3 gross α | 3.15 | pass | pass |
| V4 gross α | 1.80 | fail | fail |
| V5 gross α | 1.00 | fail | fail |
| V6 gross α | 0.91 | fail | fail |
| V7 GSE z | 12.79 | pass | pass |
| V8 FF3 α (HP replication, primary) | 3.47 | pass | pass |

V1 mean â (2.75) passes the m = 8 Bonferroni bar of 2.73 by a hair; it is economically nil (see V1).

What survives is not tradable:

- **V3** passes on gross alpha only. Its gross Sharpe is 0.21 and its turnover is nearly 3× V2's. The
  7-factor alpha is high because a 1-month peer return is correlated with the stock's own 1-month return,
  so the portfolio loads negatively on ST_Rev and the model credits that back. Its FF3 net alpha is 0.29%
  (t = 0.70). This looks like A&H's 1-month spillover partly cancelled by own-stock reversal in large caps
  [interpretation; factor loadings not yet inspected]. It fails rule 2 by a wide margin.
- **V1 and V7** are diagnostics, not strategies. Both were registered as ineligible.
- **V8** is a code-validation run in a universe no strategy here trades. It is ineligible by Amendment 1.

## Problems found in the registered design (disclosed, not fixed)

1. **The permutation null (rule 3) is too easy to beat.** Null median net Sharpes are −0.37 to −0.53 (U500)
   and −1.44 (UMID), far below zero. The likely cause [unverified]: permuted signals change completely each
   month, so their turnover, and their cost drag, is much higher than a 12-month momentum signal's. The
   real signals beat the null mostly by trading less. A sealed test should compare **gross** returns, or
   turnover-matched nets, with the null. Changing rule 3 now would be a post-result change, so it is only
   recorded here.
2. ~~No check that the signal code reproduces Hoberg–Phillips' own result.~~ **Resolved by V8**
   (Amendment 1): the code reproduces HP's FF3 alpha (1.76% vs 1.70%).
3. **V1's underdamped share** is uninformative at k = 1 (above).

## Reading of the result

The literature's mechanism is real in the data in one sense: TNIC describes co-movement very well (V7).
In the investable universes this project uses, though, TNIC peer momentum earns a gross Sharpe of
0.28–0.41, with 7-factor alphas indistinguishable from zero once momentum and reversal factors are
included. This fits A&H's finding that long-lag spillovers are confined to smaller stocks, and HP's
reliance on equal-weighted portfolios over the whole CRSP cross-section.

V8 sharpens this. The same code reproduces HP in the full cross-section (1.76%/month), so the effect is
real in 1998–2012 but concentrated below the 2,000 largest stocks.

Under the registry the candidates stop here. Options for the authors, each needing a logged decision:

- (a) Write paper 2 as a second, pre-registered negative result: TNIC fits co-movement (V7), and TNIC
  momentum replicates in HP's universe (V8), but it does not earn a tradable return in the top 2,000
  stocks (V2–V6). Add V1's clean confirmation of Proposition 1.
- (b) ~~Run the HP replication check~~ done (V8, pass).
- (c) Pull I/B/E/S and run C5 (co-coverage; m rises to 9).

Moving to smaller or micro-cap stocks to find an effect is **not** on this list. It would be a search
across universes after seeing these results.
