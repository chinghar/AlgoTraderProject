"""PDF §2.6 costs and performance statistics on backtest periods (output of backtest.run_backtest)."""
import numpy as np
import pandas as pd
import statsmodels.api as sm


def net(periods, bps):
    """Weekly net return: gross minus `bps` one-way on actual turnover (dollars traded per $1 per leg)."""
    return periods.gross - bps * 1e-4 * periods.turnover.to_numpy()  # keeps the gross index and name


def sharpe(r, periods_per_year):
    r = pd.Series(r).dropna()
    return float(r.mean() / r.std(ddof=1) * np.sqrt(periods_per_year))


def nw_lags(n):
    """D34: Newey-West (1994) rule of thumb floor(4 (T/100)^(2/9)) for non-overlapping weekly returns."""
    return int(np.floor(4 * (n / 100) ** (2 / 9)))


def hac_fit(y, X=None):
    y = np.asarray(y, float)
    X = np.ones((len(y), 1)) if X is None else sm.add_constant(np.asarray(X, float), has_constant="add")
    return sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": nw_lags(len(y))})


def mean_nw(x):
    """Mean and its Newey-West t-stat (used for return differences vs baselines)."""
    fit = hac_fit(x)
    return float(fit.params[0]), float(fit.tvalues[0])


def period_factors(periods, ff, cols):
    """Factor returns compounded over each holding window (exec, exit], matching the portfolio's timing."""
    lw = np.log1p(ff[cols]).cumsum()
    idx = lw.index
    at = lambda d: lw.iloc[idx.searchsorted(pd.DatetimeIndex(d), side="right") - 1].to_numpy()  # noqa: E731
    return pd.DataFrame(np.expm1(at(periods.exit) - at(periods["exec"])), columns=cols, index=periods.index)


def alpha(r, F):
    """Intercept and its Newey-West t-stat from r on factors F (FF5 + MOM + ST_Rev)."""
    fit = hac_fit(r, F)
    return float(fit.params[0]), float(fit.tvalues[0])


def breakeven_bps(periods, F):
    """One-way cost (bps) at which net alpha is zero. OLS is linear in y, so
    alpha(gross - c·turnover) = alpha(gross) - c·alpha(turnover) and c* = alpha(gross) / alpha(turnover)."""
    a_g, a_t = alpha(periods.gross, F)[0], alpha(periods.turnover, F)[0]
    return a_g / a_t * 1e4 if a_t > 0 else np.nan


def summary(periods, ff, p):
    """Gross/net Sharpe at each cost level, mean turnover, net alpha at the main cost, breakeven cost."""
    b = p["backtest"]
    F = period_factors(periods, ff, b["factors"])
    out = {"weeks": len(periods), "turnover": float(periods.turnover.mean())}
    for c in b["cost_bps"]:
        out[f"sharpe_{c}bps"] = sharpe(net(periods, c), b["periods_per_year"])
    out["alpha"], out["alpha_t"] = alpha(net(periods, b["main_cost_bps"]), F)
    out["breakeven_bps"] = breakeven_bps(periods, F)
    return out
