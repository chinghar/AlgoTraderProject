# Paper 2: literature notes

Written 2026-12-02 for the authors, as input to the paper 2 design. Every entry states how much of the
paper was actually read. Nothing here comes from memory. Claims I am not sure of are marked [uncertain].
Sources were restricted to arXiv, SSRN, NBER and publisher pages. "Fetched text" means the page was read
through an automated fetch; "read in full" means I read the extracted full text myself.

## Access summary

| # | Paper | Source used | Access |
|---|---|---|---|
| 1 | Pu, Roberts, Dong & Zohren (2023), arXiv 2308.11294 | arXiv HTML v1 | Sections 1–5.3 fetched text; 5.4, 6 and appendix only as a machine summary [uncertain] |
| 2 | Chi, Gao & Wang, arXiv 2410.22706 | arXiv HTML v3 | Full text, fetched (figures not visible) |
| 3 | Rabani & Schulman, arXiv 1602.07628 | arXiv HTML v1 + PDF text | Sections 1–7 fetched text; introduction checked in the PDF text; Section 8 only as a summary [uncertain] |
| 4 | Negrete & Ramos, arXiv 2604.12197 | arXiv HTML v2 | Full text, fetched |
| 5 | Hoberg & Phillips (2018), JFQA | Cambridge University Press PDF | Read in full (the online supplement was not read) |
| 6 | Ali & Hirshleifer (2020), JFE | NBER WP 25201 (rev. Feb 2019) PDF | Working-paper full text, relevant sections read; the published JFE version was not read, and its numbers may differ [uncertain] |
| 7 | Lee, Sun, Wang & Zhang (2019), JFE | Publisher abstract as reproduced on RePEc | **Abstract only.** ScienceDirect and SSRN returned HTTP 403 |
| 8a | NBER w3297 | NBER page | Abstract only. **It is Nelson & Kim, not Kim, Nelson & Startz** (see 8) |
| 8b | Kim, Nelson & Startz, NBER w2795 | NBER page | Abstract only |
| 8c | Richardson & Stock (1989), NBER w3335 | NBER page | Abstract only; the Elsevier page returned no text |
| 8d | Britten-Jones, Neuberger & Nolte (2011), JBFA | Wiley | **Not accessed** (HTTP 403). Not summarized |
| 8e | Valkanov (2003), JFE | — | **Not accessed** (no verified DOI or SSRN page found). Not summarized |

Before paper 2 cites 7, 8a–8e for anything beyond their abstracts, someone with library access must read them.

---

## 1. Pu et al., "Network Momentum across Asset Classes" (arXiv 2308.11294)

**Setup.** 64 continuous futures in four classes (commodities, equity indices, fixed income, FX), daily
data 1990–2022, out of sample 2000–2022 (§2.1, §4.1).

**Graph.** Learned, not given. Each asset has eight momentum features: volatility-scaled returns over 1, 21,
63, 126 and 252 days and three normalised MACD signals (§2.2). A graph is learned every day by minimising
tr(Vᵀ(D−A)V) − α·1ᵀlog(A1) + β‖A‖²_F (Eq. 4). The trace term is a Laplacian smoothness penalty: it picks
edges between assets whose momentum features are similar. Five lookbacks (1–5 years) are averaged
(Eq. 5), and the result is symmetrically normalised (Eq. 6).

**Signal.** Network momentum is the one-hop weighted average of neighbours' features,
ũᵢ = Σⱼ Ãᵢⱼ uⱼ (Eq. 7). This is a low-pass graph filter with response h(λ) = 1 − λ on the normalized
Laplacian. A pooled linear regression maps the eight propagated features to next-day volatility-scaled
returns (Eq. 8), and positions are sign(ŷ) (Eq. 9).

**Validation.** Expanding window, refit every 5 years; α and β are tuned on the last 10% of each training
window (§4.1). There is no separate untouched holdout.

**Results.** Sharpe 1.36 raw and 1.51 after portfolio volatility scaling, 2000–2022, **gross of costs**
(Table 1). With a pseudo-cost on turnover, Sharpe stays positive up to 3 bps, is above 0.5 only up to
2 bps, and is −0.67 at 5 bps (§4.4). Correlation with the individual-momentum regression is about 65%
(§4.3). I saw no random-graph comparison in the parts read.

**Why it is positive and paper 1 is not.**

1. *Momentum, not reversal.* The signal propagates trend features from 1 day to 12 months. Paper 1 used
   4-week residual gaps and traded their reversal at a weekly horizon. Pu et al. exploit spillover of
   persistent trends, a much better-documented effect.
2. *Low-pass, not high-pass.* Eq. 7 averages neighbours, keeping what is smooth on the graph. Paper 1's
   hypothesis loaded on high-λ modes (linked firms moving apart) and asked them to revert.
3. *The graph is fit to the signal.* The smoothness objective chooses edges where the momentum features
   are already similar, so the graph and the signal agree by construction. TNIC is fixed by 10-K text and
   is never fit to returns.
4. *Asset class and costs.* Futures are cheap to trade, and the reported 1.5 is gross. At 5 bps it is
   negative. Paper 1's net Sharpe of 0.04 is at 10 bps on single stocks. The two numbers are not
   comparable, and Pu et al.'s result does not show that the effect survives realistic stock-trading
   costs.
5. *Weaker protocol.* Hyperparameters are re-tuned inside each window and there is no sealed holdout, so
   the 1.5 carries more selection risk than paper 1's single pre-registered run.

**What carries over to paper 2:** use a momentum-style, low-pass (neighbour-averaging) signal. What does
not: a learned graph on ~3,000 stocks re-solved by convex optimisation each period, with tuned penalties,
adds many degrees of freedom and no holdout precedent. I do not recommend it as a candidate.

## 2. Chi, Gao & Wang, "Graph Signal Processing for Global Stock Market Realized Volatility Forecasting" (arXiv 2410.22706)

**Setup.** Daily realized volatility of 24 stock indices (Oxford-Man library), May 2002–June 2022; first
70% in sample, last 30% out of sample (§4.2). Some numbers render garbled in the HTML ("2424",
"35003500"); I read them as 24 indices and about 3,500 days [uncertain].

**Graph and transform.** Graphs from Pearson correlation, graphical lasso, and Diebold–Yilmaz spillovers
(§3.1). They use the normalized Laplacian and, for directed spillover graphs, a Hermitian *magnetic*
Laplacian (Eqs. 6–9). The graph Fourier transform is the eigenbasis of that Laplacian (Eqs. 10–12). A
HAR-type regression is fitted to each spectral component (Eq. 14), transformed back, and passed through
a small neural network (Eqs. 15–16). No frequency band is cut or selected.

**Graph signal energy (GSE).** E(x) = xᵀLx (Eq. 2): the sum over edges of weighted squared differences.
Low GSE means the signal is smooth on the graph. For each one-year window they compute the GSE of the
window's mean RV vector, normalised to [0, 1] by its all-time maximum (§3.1, Eq. 5). A graph is judged
"good" if GSE rises in crises and falls in calm periods. That judgement is **visual only**: no numbers, no
test, and the graph is built on the same window it is judged on.

**Results.** Out-of-sample MSE gains over HAR are small (for AEX about 2–4%, my calculation from Tables
1–3). Significance is judged only by Model Confidence Set membership. The four graph constructions give
very similar errors (Tables 4–6).

**Use for paper 2.** Two ideas carry over. (a) The GFT/low-pass framing makes explicit that a peer
average is a graph filter, so a filter choice is a modelling choice. (b) GSE gives a cheap,
pre-registrable diagnostic of whether a graph fits the data: if past returns are *not* smoother on TNIC
than on a node-permuted copy of TNIC, a TNIC-based signal has little to work with. Paper 2 should run this
test with a null distribution, which Chi et al. do not.

## 3. Rabani & Schulman, "The Invisible Hand of Laplace" (arXiv 1602.07628; J. Math. Econ. 2021)

**Model.** An exchange economy: n participants, each endowed with one good, with CES utilities. The
network is the matrix of preference weights cᵢⱼ (§2). Prices follow continuous-time proportional
tâtonnement, ṗⱼ = (dⱼ − 1)pⱼ (Eq. 3.1). This is a **first-order** adjustment rule.

**Laplacian.** Linearised around equilibrium, the dynamics are α̇ = Dα (Eq. 3.3). D is similar to a
symmetric matrix and equals a quadratic q(δ, L_C) = −(1+2δ)L_C + δL_C² of a symmetric normalized
"market Laplacian" (Proposition 1, Eqs. 3.5, 5.1–5.3). The convergence rate is bounded on both sides by
q(δ, λ₂(L_C)) (Theorem 3).

**When does it predict oscillation?** In the linearised model, **never**. The paper states that the
eigenvalues of D are real and nonpositive (§3.2, §6.2), so every mode decays monotonically. The
"oscillation" in the title refers to prices fluctuating around equilibrium under external shocks: the
introduction says prices "oscillate with mild amplitude within a near-equilibrium zone" and asks whether
"oscillations are due to stimulation or are long-lived modes". Section 8 adds a noise model with
stationary Gaussian fluctuations (Theorem 6, read only in summary [uncertain]). Intrinsic ringing would
need something outside this model: second-order dynamics (inertia), asymmetric or directed coupling (a
non-symmetric operator with complex eigenvalues), or delays. The paper analyses none of these.

**Consequence for paper 1.** Paper 1's damped-oscillator hypothesis has no support in this theory. A
first-order adjustment on a symmetric Laplacian predicts that gaps fade, with speed governed by λ. That is
exactly what paper 1 observed: no band was ever underdamped. The Laplacian ordering of *decay speeds* is
the part of the theory that could be tested, and paper 1's β–λ slope was that test. It did not survive
out of sample. Paper 2 should not revive the oscillator.

## 4. Negrete & Ramos, "Emergence of Statistical Financial Factors by a Diffusion Process" (arXiv 2604.12197)

**Model.** Coupled iterated maps: r_{t+1} = (1−ε)g(r_t) + (ε/N)Cg(r_t) (Eq. 2), where g is a chaotic
Bernoulli-type map transformed to a sech return density (Eqs. 4–8). The coupling C = QLQᵀ (Eq. 12), where
L is block-diagonal with blocks equal to the negative combinatorial Laplacian of a complete graph (M
disjoint cliques of size N; Eq. 11), and Q is a **random** orthogonal rotation (Eq. 13). So the coupling is
derived from a Laplacian, but the rotation destroys any link to a real network.

**Results.** The number of statistical factors tracks the nullity of C (≈ M) over 0.36 < ε ≤ 0.58
(§III.2). Calibration is an in-sample grid search to one stock (NFLX, 2022–23) and a spectral comparison
for 10 tickers in two one-year windows (§III.5). The paper itself says formal empirical validation "is
beyond the scope". There is no out-of-sample or trading test.

**Testable prediction for weekly or monthly cross-sections:** none. Map iterations are not tied to
calendar time. The fetch flagged internal inconsistencies: the synchronisation window implied by Eq. 18
looks much narrower than the stated factor window, and Eq. 24 appears to have a sign error
[uncertain; reviewer's derivation, not the paper's]. **Not a basis for a paper 2 candidate.**

## 5. Hoberg & Phillips (2018), "Text-Based Industry Momentum", JFQA 53(6): 2355–2388

**Data.** CRSP monthly returns, July 1997–December 2012, price ≥ $1, firms with a 10-K link (805,090
firm-months; §III, Table 1). TNIC-3 peers, calibrated to SIC-3 granularity.

**Signal.** The **equal-weighted** average return of a firm's TNIC-3 peers (excluding the firm) over months
t−12 to t−1 (§III.B.1). Equal weighting is deliberate: shocks to small, less visible peers are the
hypothesised driver. Industry momentum does not need the one-month skip, since it shows no 1-month
reversal; results are robust to t−12 to t−2 (§III, Table 5 Panel A). The comparison is value-weighted
FF-48 industry momentum.

**Main results.**
- Fama–MacBeth with standardised regressors, full sample: TNIC-3 12-month peer return coefficient 0.008
  (t = 3.07) alone, and 0.008 (t = 4.36) with FF-48, own momentum and the 1-month reversal; FF-48 is
  insignificant alongside it (Table 3 Panel A).
- TNIC momentum persists into months t−7 to t−12; FF-48 and own momentum matter only for the first six
  months (Table 4).
- Calendar-time, equal-weighted quintile long–short, full sample: TNIC-3 alpha 1.7%/month (t = 3.30) on
  MKT, HML and SMB; 1.1% (t = 3.73) after adding UMD; raw annualised Sharpe 0.78 (Table 11 Panel B).
  High-disparity quintile: 2.3% (t = 6.18), Sharpe 1.43 (Panel A).
- Mechanism: the effect is stronger where TNIC and SIC peers disagree (Tables 9–10), and for TNIC peers
  that are not SIC peers. SIC-peer momentum is small and short-lived.
- Random-peer placebo: actual peers predict much more strongly than random peer sets of the same size, at
  the 1% level (§VIII).
- Size: the effect is robust in above-median-cap firms and in the largest size tercile (Supplementary
  Table A5, which I did not read; quoted from the main text). Value-weighted portfolios remain significant
  only in high-disparity industries, with t-stats "generally above 3.0" and Sharpe above 0.81
  (Supplementary Table A6, not read).
- No transaction-cost analysis.

**Relevance.**
- Paper 1 tested the wrong horizon and the wrong sign for this network: weekly reversal of 4-week gaps,
  where HP document monthly continuation over 12 months.
- **HP's sample (1997–2012) lies inside paper 1's development window (1997–2014).** Re-estimating HP on
  those years can only check our pipeline. It is a replication, not evidence.
- HP argue the effect comes from TNIC being *invisible* during their sample, and cite McLean & Pontiff on
  post-publication decay. TNIC data became public with HP (2010/2016) and this paper (2018). The clean
  ex-ante prediction for a post-2014 period is therefore **attenuation**. Any sealed test should treat a
  smaller effect as the expected outcome, not a failure of the code.

## 6. Ali & Hirshleifer (2020), "Shared Analyst Coverage: Unifying Momentum Spillover Effects", JFE 136(3)

Read: NBER WP 25201, February 2019 revision. The published version may differ [uncertain].

**Data.** CRSP common stocks, 1983:12–2015:12, price ≥ $5. Two stocks are linked if at least one analyst
issued an FY1/FY2 forecast for both over the past 12 months (I/B/E/S detail file). The average stock has
86 links, about half overlapping with previously studied links. The sample covers 98% of market cap and
77% of stocks (§2).

**Signal.** CS RET: the past **one-month** return of connected stocks, weighted by the number of shared
analysts nᵢⱼ (eq. in §3).

**Results.**
- Value-weighted quintile long–short five-factor alpha (with short-term reversal) 1.19%/month
  (t = 6.71); equal-weighted 2.10% (t = 11.88); drift continues for 12 months with no reversal (§3,
  Table 3).
- Spanning tests: the CS factor alpha is 1.68% (t = 9.67). Industry, geographic, customer, customer and
  supplier industry, segment and technology momentum alphas become insignificant or negative after
  controlling for it.
- **TNIC:** with similarity-weighted TNIC peer one-month return, TNIC momentum has alpha −0.08%/month
  after controlling for CS, while CS keeps 0.58% after controlling for TNIC (Table 13).
- **Large caps:** above the NYSE median, the one-month CS coefficient stays large and significant, but
  *longer lags of CS, industry and geographic returns are all insignificant*; long-lag predictability is
  confined to smaller stocks.
- Second half of the sample (2000–2015): CS alpha 1.13% (t = 4.48), lower than the first half.

**Is it a better network than TNIC?** On their evidence, yes, for one-month spillovers: co-coverage
subsumes TNIC momentum and not the reverse. Caveats: (a) co-coverage is endogenous to firm size and
attention, and covers only 77% of stocks; (b) their TNIC comparison is a one-month, similarity-weighted
version, not HP's equal-weighted 12-month signal, so it does not test HP's long-horizon claim; (c) it
needs I/B/E/S, which this project has not pulled; (d) its large-cap result implies that for a
top-500 universe a short lookback (1 month) is better motivated than HP's 12 months.

## 7. Lee, Sun, Wang & Zhang (2019), "Technological links and predictable returns", JFE 132(3): 76–96

**Abstract only** (publisher and SSRN blocked automated access). Returns of technology-linked firms,
measured by "a classic measure of technological closeness", predict focal-firm returns. A long–short
strategy earns 117 bps/month alpha, distinct from industry momentum, and is stronger for firms with
specific technology focus, lower attention and higher arbitrage costs. Data, period, signal construction
and size splits were **not read**. Ali & Hirshleifer (item 6) report that technology momentum is spanned
by CS momentum. Patent-link data are not in this project. **Not used as a candidate.**

## 8. Overlapping-returns econometrics

**8a. NBER w3297 is not the Kim–Nelson–Startz paper.** It is Nelson & Kim, "Predictable Stock Returns:
Reality or Statistical Illusion?" (March 1990; published as "Predictable Stock Returns: The Role of Small
Sample Bias", JF 1993). Abstract: two small-sample biases affect predictive regressions. Regression on a
lagged dependent variable is biased in finite samples, and "multiperiod returns are positively
autocorrelated by construction, raising the possibility of spurious regression"; asymptotic standard
errors may be too small. A Monte Carlo with a constant discount rate reproduces several features of the
historical results. *This is the closest reference for paper 1's Proposition 1* and should be cited for
it.

**8b. Kim, Nelson & Startz, NBER w2795** ("Mean Reversion in Stock Prices? A Reappraisal of the Empirical
Evidence", Rev. Econ. Stud. 1991). Abstract: mean reversion is a feature of 1926–46 only; post-1946 shows
persistence; significance is assessed by stratified randomization. The abstract does not describe their
treatment of overlap. The paper 2 reference list should cite whichever of 8a/8b is meant; the prompt's
"Kim, Nelson & Startz (NBER w3297)" mixes the two.

**8c. Richardson & Stock (1989), JFE 25: 323–348 (NBER w3335).** Abstract: conventional asymptotics
describe statistics on multi-year returns poorly; they develop an alternative distribution theory that
fits better and gives inferences "much less at odds with the hypothesis of no mean reversion". The
abstract does not state the k/T asymptotics or any slope bias; I have **not** read those details.

**8d. Britten-Jones, Neuberger & Nolte (2011), JBFA 38(5–6): 657–683. Not accessed.** A search snippet
from a university repository (not an allowed source) describes a transformation that regresses a
non-overlapping one-period dependent variable on aggregated regressors [uncertain: not read]. Must be read
before it is cited.

**8e. Valkanov (2003), JFE 68. Not accessed.** Not summarized.

**What paper 2 needs from this literature.** Paper 1's Proposition 1 is a special case of a known
problem: overlapping sums induce mechanical serial correlation and spurious regression coefficients
(8a, abstract level). The clean fix is to avoid overlap in the state variable. For a monthly signal held
one month, the past 12-month peer return used as a *predictor* overlaps month to month, but the
*dependent variable* (next-month return) does not. Inference on a monthly long–short return series
therefore needs no overlap correction, and the Proposition 1 trap does not arise. Paper 2 should state
this explicitly.

---

## Synthesis: what the literature says paper 2 should test

1. **Mechanism.** Every positive peer-network result read here (HP, A&H, Pu, and Lee et al. at abstract
   level) is *continuation*: linked firms' past returns predict the focal firm's returns in the same
   direction, over one to twelve months. None supports weekly reversal or oscillation, and the one theory
   paper on Laplacian price dynamics (Rabani & Schulman) predicts monotone decay.
2. **Filter.** The working signals are low-pass: one-hop neighbour averages. Paper 1 traded the high-λ
   end.
3. **Universe.** Effects are larger in smaller and less-followed stocks (HP equal- vs value-weighted; A&H
   long lags only in small stocks). Paper 1's top-500 universe is the least favourable place to look.
4. **Network.** Co-coverage beats TNIC for one-month spillovers (A&H). TNIC's long-horizon effect rests on
   it being invisible, which publication may have removed (HP's own argument).
5. **Holdout.** HP's sample sits inside our development window, so development results on 1997–2014 are a
   replication. Any claim must rest on a sealed test, and the prior for a post-2014 test is attenuation.
