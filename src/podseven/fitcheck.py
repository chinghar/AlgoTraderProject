"""PDF §2.1 fit check: per band, Wasserstein distance between predicted and realized weekly mode changes.

Predictions are out-of-window: the row at T uses estimates fit on weeks before T (signal.run_strategy).
D29: the predicted distribution is the distribution of the model's point forecasts. (Adding in-window
residual noise would give every OLS model the realized variance by construction, so it cannot tell
the models apart.)
"""
import pandas as pd
from scipy.stats import wasserstein_distance


def fit_check(modes):
    """modes: run_strategy(..., collect_modes=True)[2]. Returns band, w_osc, w_fo, n."""
    return pd.DataFrame([{"band": b, "w_osc": wasserstein_distance(g.osc, g.realized),
                          "w_fo": wasserstein_distance(g.fo, g.realized), "n": len(g)}
                         for b, g in modes.groupby("band")])
