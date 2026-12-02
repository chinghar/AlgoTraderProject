# In-sample structure, 2003-01-01 to 2014-12-26

In-sample only. No return, signal or estimate dated after 2014-12-31 was computed for this report.

## Band estimates (PDF eq. 5, rolling 156-week pooled OLS, re-estimated weekly)

| band | mean_lambda | mean_a | mean_beta | mean_beta_first_order | underdamped_share | weeks |
|---|---|---|---|---|---|---|
| 0 | 0.0878 | 0.1142 | 0.2893 | 0.2573 | 0.0000 | 626.0000 |
| 1 | 0.5203 | 0.1213 | 0.2895 | 0.2557 | 0.0000 | 626.0000 |
| 2 | 0.8392 | 0.1228 | 0.2885 | 0.2547 | 0.0000 | 626.0000 |
| 3 | 0.9695 | 0.1280 | 0.2889 | 0.2537 | 0.0000 | 626.0000 |
| 4 | 1.0258 | 0.1106 | 0.2987 | 0.2665 | 0.0000 | 626.0000 |
| 5 | 1.0794 | 0.1277 | 0.2983 | 0.2625 | 0.0000 | 626.0000 |
| 6 | 1.1400 | 0.1004 | 0.2963 | 0.2665 | 0.0000 | 626.0000 |
| 7 | 1.2275 | 0.1166 | 0.3004 | 0.2667 | 0.0000 | 626.0000 |
| 8 | 1.3791 | 0.1215 | 0.3011 | 0.2663 | 0.0000 | 626.0000 |
| 9 | 1.7489 | 0.1204 | 0.3145 | 0.2798 | 0.0000 | 626.0000 |

## β on λ̄ slope

Weekly cross-band OLS slope of β_j on λ̄_j, averaged over 626 weeks:
mean slope **0.0150**, Newey–West t-stat **5.12** (156 lags).
The PDF §2.8 structural bar (t ≥ 2.0) is judged out-of-sample; this in-sample number is diagnostic only.

## Sign of â

â > 0 (mean over bands and weeks: 0.1183). The underdamped share by band is in the table; the model predicts it rises with λ.

![beta vs lambda](insample_beta_vs_lambda.png)

## Data notes

Graph nodes per week: min 424, median 440, max 452. Nodes dropped for missing u: 538 node-weeks. u_(t+1) filled with u_t (D15): 186 node-weeks.
