# In-sample backtest, 2003-01-01 to 2014-12-31

**SYNTHETIC DATA. These numbers say nothing about real markets.**

In-sample only; nothing dated after 2014-12-31 was computed. Costs one-way on actual turnover.

## Strategy and baselines

                          weeks  turnover  sharpe_0bps  sharpe_10bps  sharpe_20bps   alpha  alpha_t  breakeven_bps
strategy                  311.0    1.6472      15.4221       14.2123       12.9992  0.0196  33.4785       129.1461
b1_first_order            311.0    1.9073      15.0378       13.5763       12.1162  0.0182  35.5852       105.5354
b2_panel                  311.0    1.7448      14.7796       13.5011       12.2185  0.0187  31.8290       117.2672
b3_own_reversal           311.0    3.1155      -0.1331       -2.1746       -4.2150 -0.0032  -5.3106        -0.3665
b4_sector_reversal        467.0    3.1874       1.0781       -1.3628       -3.7967 -0.0018  -4.2401         4.2998
b5_correlation_graph      311.0    1.6460      14.3284       13.1326       11.9334  0.0183  28.9145       121.4763
strategy_skip_day         311.0    1.6454      15.2235       13.9504       12.6735  0.0183  32.7161       120.8953
strategy_signal_weighted  311.0    1.4059      17.6321       16.3189       15.0031  0.0176  37.8447       135.3237

## Random-graph nulls (net 10 bps Sharpe, 100 draws each)

- maslov_sneppen: median 13.221, 95th pct 13.618
- erdos_renyi: median 13.130, 95th pct 13.481

## Fit check (Wasserstein, §2.1)

 band   w_osc    w_fo    n
    0 0.02974 0.03404 5000
    1 0.02769 0.03331 4848
    2 0.02759 0.03319 4874
    3 0.02826 0.03245 4848
    4 0.02766 0.03216 4823
    5 0.02903 0.03274 4914
    6 0.02717 0.03196 4866
    7 0.02875 0.03157 4856
    8 0.02721 0.02964 4866
    9 0.02864 0.03079 4729

## §2.8 tests on the in-sample window (PREVIEW, not the verdict)

1. Structure: β-on-λ̄ slope 0.0707, NW t 24.96; â 0.2809; underdamped-share slope on λ̄ -0.000: not on track
2. Beats simpler models: b1_first_order mean diff 0.00139 (NW t 2.87); b2_panel mean diff 0.00097 (NW t 2.20); b3_own_reversal mean diff 0.02286 (NW t 34.97): on track
3. Network matters: net Sharpe 14.212 vs null 95th pct maslov_sneppen 13.618, erdos_renyi 13.481: on track
4. Economically real: net Sharpe 14.212, alpha 0.01963 (NW t 33.48): on track

All four: not on track. HLZ alpha t >= 3: True.
