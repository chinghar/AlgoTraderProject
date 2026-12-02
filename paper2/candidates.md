# Paper 2: candidate revisions and development registry

Written 2026-12-02, **before any paper 2 code was run.** Its SHA-256 is recorded in `attempt_log.md`
ahead of the first run. Any later change to this file is logged there with a reason.

Sources: `lit_review.md` (cited as LR §n) and paper 1 (`paper/paper.tex`, cited as P1 §n).

## Ground rules

1. **2015–2024 is not used for anything.** All development code goes through `podseven.assert_in_sample`
   and reads only `data/processed/*` and the in-sample raw caches, which end 2014-12-31. Paper 1's
   out-of-sample numbers motivate nothing below; none of them concern a monthly or momentum signal.
2. **Development = 1997–2014 only.** Hoberg & Phillips' sample (1997–2012) sits inside this window
   (LR §5), so a positive development result is a *replication*, not evidence. Evidence can only come from
   a sealed test (open decision below).
3. **Every run is logged** in `attempt_log.md`, including failures and bug-fix reruns.
4. **The variant list below is closed.** Seven tests are registered, m = 7. A variant not listed here is
   not run in development. Adding one requires a logged amendment and raises m.
5. **Multiple testing.** Two thresholds are reported for every variant: Bonferroni over m = 7 at 5%
   two-sided (|t| ≥ 2.69), and Harvey–Liu–Zhu |t| ≥ 3.0. The HLZ bar governs carry-forward.

## Why monthly peer momentum, and why the decision is not a reaction to paper 1's test numbers

The decision to write a second paper *was* prompted by paper 1's failure; that is disclosed. The
*specification* is not fitted to anything paper 1 saw after 2014:

- Paper 1's out-of-sample run used only weekly, top-500, 4-week reversal signals. It contains no
  information about monthly continuation signals.
- Hoberg & Phillips (2018) was already in paper 1's literature review and named as the untested mechanism
  in its discussion (P1 §2, §10).
- The design choices below come from the literature (LR §§1–6), from Proposition 1 (P1 §8, derived and
  logged as D45 *before* the freeze), and from paper 1's development diagnostics (1997–2014: β levels at
  the noise values, random graphs matching TNIC, correlation graph matching TNIC).

## Common specification for the monthly candidates (C2–C4)

Fixed now; not tuned.

| Item | Rule | Source |
|---|---|---|
| Signal date t | Last trading day of each calendar month | standard monthly design |
| Monthly return | Compounded CRSP daily total return (delistings included, D2); missing if any trading day in the month is missing | P1 D2, D4 analogue |
| TNIC | TNIC-3, fiscal year y in force from July 1 of y+1 (P1 rule); gvkey→PERMNO by CCM links valid on t (D8) | HP2018 §III.B; P1 D8, D9 |
| Peer pool | All CRSP common stocks (SHRCD 10/11, NYSE/AMEX/Nasdaq) with \|PRC\| ≥ $1 at t and all 12 monthly returns t−11..t | HP2018 §III ($1 filter) |
| Peer weighting | Equal weight, binary TNIC link (score ignored) | HP2018 §III.B.1 |
| Universe U500 | Top 500 by market cap at t, \|PRC\| ≥ $5, ≥ 12 monthly returns, ≥ 1 peer in pool | paper 1 universe, minus the peer-inside-universe rule |
| Universe UMID | Market-cap ranks 501–2000, same filters | P1 §11 (limitations), LR §§5–6 |
| Portfolio | Top minus bottom quintile, equal weight, $1 per leg; enter at close of next trading day; hold to next month's entry | P1 D32, D33 (backtest code reused) |
| Costs | 10 bps one-way on U500, **25 bps** on UMID (main cases, fixed now); 0/10/20 and break-even always reported | P1 §5 |
| Alpha | Net monthly return on FF5 + MOM + ST_Rev, Newey–West (D34 lags) — paper 1's model. FF3 alpha also reported, for comparison with HP Table 11 | P1 §5 |
| Network null | 100 node-permutations: peer returns shuffled across the pool each month (graph kept, link–return pairing destroyed), seeds [20261202, d] | P1 §5.3 idea; HP §VIII placebo |
| Window | Signals 1997-12 … 2014-11; periods with exit after 2014-12-31 are dropped by the existing schedule | sealed boundary |

## Candidates

At most five, as required. C5 is registered but cannot run without new data.

### C1 — Paper 1's band model with a non-overlapping state (diagnostic)

- **Mechanism.** Proposition 1: overlapping k-week sums force a = 1/(2k−1) and β = 2/(2k−1) under pure
  noise, so paper 1's levels carried almost no information. With k = 1 the state is the one-week residual,
  sums do not overlap, and the noise benchmark becomes a = 0, β = 1 (same algebra with
  Cov(Δu_{t+1}, Δu_t) = −1). Now â > 0 would be genuine momentum in gap changes, and the underdamped test
  becomes meaningful.
- **Source.** P1 §8; Nelson & Kim (LR §8a, abstract). Rabani & Schulman (LR §3) predict **no** ringing on a
  symmetric Laplacian with first-order adjustment.
- **Expected sign.** â ≈ 0, no band underdamped, β–λ slope ≈ 0. This is a diagnostic and is **not
  eligible** to carry forward. It answers the referee question "was the overlap hiding something?"
- **Not a reaction to OOS numbers:** the fix was proposed (and rejected for paper 1) as D45 option (b)
  before the freeze.
- **Variant V1:** `residual.cum_weeks = 1`; everything else as paper 1; structure only (β–λ slope with
  NW t, mean â against 0, underdamped share). No trading test: every weekly model lost money at 10 bps in
  paper 1's development data (P1 Table 5).

### C2 — Monthly TNIC peer momentum in the large-cap universe

- **Mechanism.** Investors under-react to shocks to less visible product-market peers; the information
  diffuses over up to 12 months (HP2018 Hypotheses 1–2).
- **Source.** HP2018 Tables 3, 4, 11 (LR §5); A&H for the 1-month horizon in large caps (LR §6).
- **Expected sign.** Positive (high peer return → high future return). Expected *weak* in U500: A&H find
  long lags insignificant above the NYSE median; HP report robustness in the largest tercile
  (supplement, not read).
- **Not a reaction to OOS numbers:** see the section above; this is paper 1's own named untested
  mechanism.
- **Variants:**
  - **V2** (primary): U500, peer return over months t−11..t (HP's t−12..t−1 relative to the predicted
    month).
  - **V3**: U500, peer return over month t only (A&H's horizon, on the TNIC network).
  - **V6**: U500, 12-month, peers restricted to TNIC peers **not** sharing the focal firm's 3-digit SIC
    (HP's "less visible" peers, Tables 9–10). Expected stronger than V2.

### C3 — The same signal in less-followed stocks

- **Mechanism.** Same as C2; under-reaction is stronger where attention is lower and arbitrage is harder.
- **Source.** HP equal- vs value-weighted results (Table 11, supplement A6); A&H: long-lag predictability
  only in smaller stocks; P1 §11 limitation.
- **Expected sign.** Positive and larger than V2, gross. Higher costs (25 bps assumed).
- **Not a reaction to OOS numbers:** stated in paper 1's limitations as an untested alternative.
- **Variant V4:** UMID (ranks 501–2000), 12-month peer return.

### C4 — Low-pass graph filter instead of per-band AR(2)

- **Mechanism.** A peer average is the graph filter h(λ) = 1 − λ (random-walk normalization). Pu et al.'s
  network momentum is exactly this one-hop filter; A&H find indirect links carry *more* information than
  direct ones. A two-term low-pass filter adds second-order neighbours without a tuned parameter.
- **Source.** Pu et al. Eq. 7 (LR §1); Chi et al. GFT framing (LR §2); A&H indirect links (LR §6).
- **Expected sign.** Positive; at least as strong as V2 if indirect links matter.
- **Not a reaction to OOS numbers:** paper 1's model loaded on the high-λ end; the literature's working
  signals are low-pass. Paper 1's development data already showed the high-λ structure was weak.
- **Variant V5:** U500, s = ½(Ã r + Ã² r), Ã the row-normalized binary TNIC adjacency on the peer pool,
  r the 12-month peer-pool return. Weights fixed at ½, ½ (no tuning).
- **Diagnostic V7 (graph fit, Chi et al.'s GSE with a null):** each month, the smoothness ratio
  ρ = rᵀ L r / rᵀ r of demeaned 12-month returns on the TNIC normalized Laplacian of the peer pool,
  compared with the same ratio under the 100 node-permutations. Test: mean over months of
  z = (ρ_null mean − ρ)/sd(ρ_null) > 0 with NW t. Expected positive (returns smoother on TNIC than on a
  relabelled TNIC). Counted in m because it is a test, though not tradable.

### C5 — Analyst co-coverage network (registered, not run)

- **Mechanism / source.** A&H: shared analyst coverage subsumes TNIC and other spillovers (LR §6).
- **Expected sign.** Positive, 1-month CS return, stronger than V3.
- **Status.** Needs I/B/E/S detail, which this project has not pulled; whether the WRDS account includes
  I/B/E/S is unknown, and a new pull needs the authors' go-ahead (D23). **Not run in this phase, not
  counted in m.** If added later, m rises to 8 and the Bonferroni bar to |t| ≥ 2.73.

### Considered and rejected

- **Learned graph (Pu et al.).** Daily futures, tuned penalties, no holdout, gross-only Sharpe; a convex
  program per period on ~3,000 stocks adds many unregistered degrees of freedom (LR §1).
- **Technology links (Lee et al.).** Abstract only; patent data not in the project; spanned by co-coverage
  per A&H (LR §7).
- **Coupled-map model (2604.12197).** No testable calendar-time prediction (LR §4).
- **Any oscillator revival.** No theoretical support (LR §3), no empirical support (P1).

## Development report, per variant (fixed now)

Monthly gross and net Sharpe (annualized ×√12), turnover, FF3 alpha, FF5+MOM+ST_Rev alpha with NW t
(gross and net), break-even cost, permutation-null 95th percentile of net Sharpe, and the share of months
with a usable portfolio. V1 and V7 report their own test statistics.

## Carry-forward rule (fixed now)

A variant (V2–V6) is eligible for a sealed test only if **all** hold on 1997–2014:

1. Gross FF5+MOM+ST_Rev alpha t ≥ 3.0 (HLZ).
2. Net Sharpe at the main cost ≥ 0.5.
3. Net Sharpe above the 95th percentile of the permutation null.

If more than two qualify, carry the two with the highest gross alpha t, and disclose the others. If none
qualifies, paper 2 is a second negative result and is written up as one. The sealed test then applies
Bonferroni over the number carried.

## Amendment 1 (2026-12-02, after the V1–V7 results; authors' decision "option b")

Added after development results were seen, as a **code-validation** test only. It cannot make any
variant eligible and changes no rule above.

**V8: Hoberg–Phillips replication in their own universe and period.**
- Universe: every stock in the peer pool (CRSP common, NYSE/AMEX/Nasdaq, |PRC| ≥ $1, 12 monthly returns)
  with at least one TNIC peer. No size filter.
- Signal: V2's code unchanged (equal-weighted TNIC-3 peer return over months t−11..t).
- Portfolio: equal-weighted top minus bottom quintile, monthly, **gross**. Primary execution at the
  signal-date close (exec lag 0), matching HP's calendar-month returns; lag 1 also reported.
- Period: predicted months 1998-01 to 2012-12 (180 months). HP use 1997-07 to 2012-12 (186); our daily
  data start in 1997-01, so the first 12-month window ends 1997-12.
- Benchmark: HP Table 11 Panel B, all months: FF3 alpha 1.7%/month (t = 3.30); FF3 + UMD alpha
  1.1% (t = 3.73); raw Sharpe 0.78.
- **Pass criterion (fixed now):** primary FF3 alpha ≥ 0.85%/month (half of HP's) with NW t ≥ 2.0.
  Pass means the signal code is taken as validated, and the V2–V6 results stand as a statement about the
  universes. Fail means the signal code is investigated before any write-up.
- Known differences that can move the number: the current TNIC-3 file is a later vintage than HP's;
  gvkey–PERMNO via CCM rather than HP's CIK mapping; 180 vs 186 months; NW lags (D34) where HP's
  Table 11 t-stats are OLS [uncertain: HP do not state the error type for Table 11].
- Multiple testing: m rises from 7 to **8**; Bonferroni bar |t| ≥ 2.73.

## Open decision for the authors: what is the sealed test?

The large-cap 2015–2024 period is used up. The options, with their problems:

1. **UMID (ranks 501–2000), 2015–2024.** Never analysed by anyone on this project; the CRSP files are on
   disk but sealed. Its time period overlaps paper 1's test, so market conditions in those years are
   partly known. Valid only for C3-type variants.
2. **Forward test, 2025 onward.** Fully clean, but a monthly signal needs years to have power (about
   24 months gives a Sharpe standard error near 0.7).
3. **Both:** UMID 2015–2024 as the confirmatory test, the forward period as a later replication.

Pre-1997 data is not an option: TNIC starts with fiscal 1996 (HP §III). The choice must be made before
the development results below are read, or it is itself a fitted choice.

**Decided 2026-12-02 by the authors, before any development run: option 3.** UMID 2015–2024 is the
confirmatory sealed test; 2025 onward is a later forward replication. Consequence: only a UMID variant
(V4) can be confirmed on 2015–2024. A U500 variant that qualifies goes to the forward test only.
