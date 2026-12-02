"""POD 7: do peer return gaps on the TNIC Laplacian ring or fade?"""
from contextlib import contextmanager
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
OOS_START = pd.Timestamp("2015-01-01")


def load_params(path=None, synthetic=False):
    """Config; synthetic=True redirects every path to the synthetic tree so real and synthetic never mix."""
    with open(path or ROOT / "config" / "params.yaml") as f:
        p = yaml.safe_load(f)
    if synthetic:
        p["paths"] = p["paths_synthetic"]
    p["is_synthetic"] = synthetic
    return p


_SEAL = {"open_until": None}  # set only inside unsealed(); only sealed_runner calls it (D42)


def assert_in_sample(end):
    """Hard rule 1: refuse any end date in the sealed out-of-sample period (unless inside unsealed())."""
    end = pd.Timestamp(end)
    lim = _SEAL["open_until"]
    if end >= OOS_START and (lim is None or end > lim):
        raise ValueError(f"end={end.date()} is on/after {OOS_START.date()}: the out-of-sample period is sealed")
    return end


@contextmanager
def unsealed(lock_path, until):
    """Lift the seal up to `until` while the sealed runner's one-time lock file exists (D42)."""
    if not Path(lock_path).exists():
        raise PermissionError(f"no out-of-sample lock at {lock_path}: only sealed_runner may unseal")
    _SEAL["open_until"] = pd.Timestamp(until)
    try:
        yield
    finally:
        _SEAL["open_until"] = None


def week_of(date):
    """Integer key of the Saturday-to-Friday week containing `date`."""
    return pd.Period(pd.Timestamp(date), freq="W-FRI").ordinal
