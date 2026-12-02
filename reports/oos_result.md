# Out-of-sample result, 2015-01-01 to 2024-12-31

Frozen pipeline, run once. Net of 10 bps one-way. 520 weeks.

1. Structure: β-on-λ̄ slope -0.0029, NW t -2.16; â 0.1308 (no-predictability value 0.1429); underdamped-share slope -0.001: **FAIL**
2. Beats baselines 1–3: b1_first_order mean diff 0.00009 (NW t 0.31); b2_panel mean diff 0.00060 (NW t 1.82); b3_own_reversal mean diff 0.00267 (NW t 2.95): **FAIL**
3. Network matters: net Sharpe 0.038 vs 95th pct maslov_sneppen 0.126 (100 draws), erdos_renyi 0.108 (100 draws): **FAIL**
4. Economically real: net Sharpe 0.038, alpha -0.00027 (NW t -0.52): **FAIL**

**Overall: FAIL.** Supplementary HLZ alpha t ≥ 3: False.
