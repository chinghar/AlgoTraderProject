# In-sample backtest, 2003-01-01 to 2014-12-31

In-sample only; nothing dated after 2014-12-31 was computed. Costs one-way on actual turnover.

## Strategy and baselines

                          weeks  turnover  sharpe_0bps  sharpe_10bps  sharpe_20bps   alpha  alpha_t  breakeven_bps
strategy                  624.0    1.3016       0.1237       -0.6122       -1.3462 -0.0017  -3.9226        -3.0119
b1_first_order            624.0    1.6176       0.3784       -0.5646       -1.5041 -0.0015  -4.4770         0.4186
b2_panel                  624.0    1.4195       0.5948       -0.5170       -1.6210 -0.0011  -4.0939         2.2553
b3_own_reversal           624.0    3.1604       0.9752       -1.1178       -3.2136 -0.0018  -3.9813         4.2618
b4_sector_reversal        624.0    3.1872       1.1187       -0.5279       -2.1727 -0.0014  -2.7727         5.5139
b5_correlation_graph      624.0    1.3043       0.1916       -0.5544       -1.2987 -0.0016  -3.8042        -1.9104
strategy_skip_day         624.0    1.3014      -0.0334       -0.7547       -1.4744 -0.0020  -4.4139        -5.1744
strategy_signal_weighted  624.0    1.1812       0.0169       -0.6678       -1.3506 -0.0017  -4.3599        -4.1830

## Random-graph nulls (net 10 bps Sharpe, 100 draws each)

- maslov_sneppen: median -0.590, 95th pct -0.537
- erdos_renyi: median -0.595, 95th pct -0.554

## Fit check (Wasserstein, §2.1)

 band   w_osc    w_fo     n
    0 0.03152 0.03226 27681
    1 0.02752 0.02828 27405
    2 0.02424 0.02493 27443
    3 0.02299 0.02374 28002
    4 0.02113 0.02163 26713
    5 0.02103 0.02169 27504
    6 0.02188 0.02235 27441
    7 0.02105 0.02159 27381
    8 0.02018 0.02074 27467
    9 0.01841 0.01889 27127

## §2.8 tests on the in-sample window (PREVIEW, not the verdict)

1. Structure: β-on-λ̄ slope 0.0151, NW t 5.14; â 0.1183; underdamped-share slope on λ̄ 0.000: not on track
2. Beats simpler models: b1_first_order mean diff -0.00011 (NW t -0.46); b2_panel mean diff -0.00042 (NW t -1.45); b3_own_reversal mean diff 0.00060 (NW t 0.85): not on track
3. Network matters: net Sharpe -0.612 vs null 95th pct maslov_sneppen -0.537, erdos_renyi -0.554: not on track
4. Economically real: net Sharpe -0.612, alpha -0.00169 (NW t -3.92): not on track

All four: not on track. HLZ alpha t >= 3: False.
