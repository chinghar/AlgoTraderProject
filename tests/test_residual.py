"""residual_u matches a direct statsmodels OLS, with u_{t-1}, u_t, u_{t+1} all under the betas at t."""
import numpy as np
import pandas as pd
import statsmodels.api as sm

from podseven import load_params, week_of
from podseven.data import residual_u


def test_residual_u_matches_direct_ols():
    p = load_params()
    rng = np.random.default_rng(0)
    dates = pd.date_range("2001-01-05", periods=90, freq="W-FRI")
    mx, sx = rng.normal(0, 0.02, len(dates)), rng.normal(0, 0.02, len(dates))
    rows = []
    for permno, (al, bm, bs) in {1: (0.002, 0.9, 0.4), 2: (-0.001, 1.3, -0.2)}.items():
        rx = al + bm * mx + bs * sx + rng.normal(0, 0.01, len(dates))
        rows.append(pd.DataFrame({"permno": permno, "wdate": dates, "week": [week_of(t) for t in dates],
                                  "rx": rx, "mx": mx, "sx": sx + rng.normal(0, 1e-3, len(dates))}))
    ri = pd.concat(rows, ignore_index=True)
    out = residual_u(ri, [1, 2], p, dates[-1]).set_index(["wdate", "permno"])
    assert out.index.get_level_values(0).max() == dates[-2]  # last week has no t+1 target
    assert out.index.get_level_values(0).min() == dates[51]  # first full 52-week window

    win, k = p["residual"]["window_weeks"], p["residual"]["cum_weeks"]
    for i in (51, 70, 88):
        for permno in (1, 2):
            g = ri[ri.permno == permno].reset_index(drop=True)
            X = sm.add_constant(g[["mx", "sx"]].to_numpy())
            fit = sm.OLS(g.rx.to_numpy()[i - win + 1:i + 1], X[i - win + 1:i + 1]).fit()
            e = g.rx.to_numpy() - X @ fit.params
            row = out.loc[(dates[i], permno)]
            np.testing.assert_allclose(row.u_now, e[i - k + 1:i + 1].sum(), atol=1e-10)
            np.testing.assert_allclose(row.u_prev, e[i - k:i].sum(), atol=1e-10)
            np.testing.assert_allclose(row.u_next, e[i - k + 2:i + 2].sum(), atol=1e-10)
