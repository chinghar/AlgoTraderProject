# In-sample structure, 2003-01-01 to 2014-12-26

In-sample only. No return, signal or estimate dated after 2014-12-31 was computed for this report.

## Band estimates (PDF eq. 5, rolling 156-week pooled OLS, re-estimated weekly)

| band | mean_lambda | mean_a | mean_beta | mean_beta_first_order | underdamped_share | weeks |
|---|---|---|---|---|---|---|
| 0 | 0.1288 | 0.2737 | 0.3412 | 0.2635 | 1.0000 | 313.0000 |
| 1 | 0.3407 | 0.3331 | 0.3745 | 0.2762 | 1.0000 | 313.0000 |
| 2 | 0.5348 | 0.3331 | 0.3910 | 0.2886 | 1.0000 | 313.0000 |
| 3 | 0.7396 | 0.2839 | 0.4058 | 0.3139 | 1.0000 | 313.0000 |
| 4 | 0.9382 | 0.3000 | 0.4256 | 0.3254 | 1.0000 | 313.0000 |
| 5 | 1.0980 | 0.2787 | 0.4206 | 0.3256 | 1.0000 | 313.0000 |
| 6 | 1.2999 | 0.3165 | 0.4565 | 0.3429 | 1.0000 | 313.0000 |
| 7 | 1.4883 | 0.2459 | 0.4395 | 0.3501 | 1.0000 | 313.0000 |
| 8 | 1.6603 | 0.2305 | 0.4633 | 0.3745 | 1.0000 | 313.0000 |
| 9 | 1.8147 | 0.2146 | 0.4710 | 0.3853 | 1.0000 | 313.0000 |

## β on λ̄ slope

Weekly cross-band OLS slope of β_j on λ̄_j, averaged over 313 weeks:
mean slope **0.0707**, Newey–West t-stat **25.06** (156 lags).
The PDF §2.8 structural bar (t ≥ 2.0) is judged out-of-sample; this in-sample number is diagnostic only.

## Sign of â

â > 0 (mean over bands and weeks: 0.2810). The underdamped share by band is in the table; the model predicts it rises with λ.

![beta vs lambda](insample_beta_vs_lambda.png)

## Data notes

**SYNTHETIC DATA.** Graph nodes per week: min 139, median 156, max 175. Nodes dropped for missing u: 20874 node-weeks. u_(t+1) filled with u_t (D15): 402 node-weeks.
