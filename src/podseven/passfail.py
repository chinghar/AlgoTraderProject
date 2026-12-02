"""PDF §2.8 pass/fail: the four tests, net of the main cost, on one evaluation window.

Out-of-sample this is the verdict. On the in-sample window it is a preview only (the PDF judges
§2.8 out-of-sample).
"""
import numpy as np
import pandas as pd

from .backtest import null_sharpes, window
from .costs import alpha, mean_nw, net, period_factors, sharpe
from .estimate import beta_lambda_slope

BASELINES_1_3 = ["b1_first_order", "b2_panel", "b3_own_reversal"]


def a_no_pred(k):
    """Eq. (5) â when returns are i.i.d. and u is a k-week sum: 1/(2k-1); β is then 2/(2k-1) (D45)."""
    return 1 / (2 * k - 1)


def evaluate(res, ff, p, start, end):
    """res: backtest.run_all output. Returns a dict with each test's numbers, its verdict and the overall verdict."""
    b, pf = p["backtest"], p["pass_fail"]
    c, ppy = b["main_cost_bps"], b["periods_per_year"]
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    strat = window(res["periods"]["strategy"], start, end)
    r = net(strat, c).set_axis(strat.date)

    # 1. structure: β on λ̄ slope NW t >= 2; if â exceeds its no-predictability value, the underdamped share
    #    also rises with λ (D39, D45)
    est = res["estimates"]
    e = est[(est.date >= start) & (est.date <= end)].dropna(subset=["a", "beta"])
    _, slope, slope_t, _ = beta_lambda_slope(e, p, start, end)
    a_hat = float(e.a.mean())
    a_ref = a_no_pred(p["residual"]["cum_weeks"])
    bands = e.groupby("band").agg(lam=("lam_bar", "mean"), ud=("underdamped", "mean"))
    ud_slope = float(np.polyfit(bands.lam, bands.ud, 1)[0])
    t1 = slope > 0 and slope_t >= pf["nw_t_min"] and (a_hat <= a_ref or ud_slope > 0)

    # 2. beats baselines 1-3: weekly net return difference, NW t >= 2 each (dates both traded)
    diffs = {}
    for k in BASELINES_1_3:
        bk = window(res["periods"][k], start, end)
        d = (r - net(bk, c).set_axis(bk.date)).dropna()
        diffs[k] = mean_nw(d.to_numpy())
    t2 = all(t >= pf["nw_t_min"] for _, t in diffs.values())

    # 3. network matters: net Sharpe above the null_pct percentile of both random-graph nulls (D40)
    s = sharpe(r, ppy)
    ns = null_sharpes(res["nulls"], p, start, end)
    pct = {k: float(np.percentile(v[np.isfinite(v)], pf["null_pct"])) if np.isfinite(v).any() else np.nan
           for k, v in ns.items()}
    t3 = all(np.isfinite(x) and s > x for x in pct.values())

    # 4. economically real: net Sharpe >= 0.5 and positive alpha on FF5 + MOM + ST_Rev
    a, a_t = alpha(r.to_numpy(), period_factors(strat, ff, b["factors"]))
    t4 = s >= pf["sharpe_min"] and a > 0

    return {"window": (start, end), "weeks": len(strat),
            "structure": {"slope": slope, "slope_t": slope_t, "a_hat": a_hat, "a_ref": a_ref, "underdamped_slope": ud_slope, "pass": t1},
            "beats_simpler": {"diffs": diffs, "pass": t2},
            "network": {"sharpe": s, "null_pct": pct, "n_draws": {k: int(np.isfinite(v).sum()) for k, v in ns.items()},
                        "pass": t3},
            "economic": {"sharpe": s, "alpha": a, "alpha_t": a_t, "pass": t4},
            "hlz_alpha_t3": a_t >= pf["hlz_t_min"],
            "pass": bool(t1 and t2 and t3 and t4)}
