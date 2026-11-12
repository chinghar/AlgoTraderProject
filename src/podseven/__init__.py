"""POD 7: do peer return gaps on the TNIC Laplacian ring or fade?"""
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
OOS_START = pd.Timestamp("2015-01-01")


def load_params(path=None):
    with open(path or ROOT / "config" / "params.yaml") as f:
        return yaml.safe_load(f)


def assert_in_sample(end):
    """Hard rule 1: refuse any end date in the sealed out-of-sample period."""
    end = pd.Timestamp(end)
    if end >= OOS_START:
        raise ValueError(f"end={end.date()} is on/after {OOS_START.date()}: the out-of-sample period is sealed")
    return end


def week_of(date):
    """Integer key of the Saturday-to-Friday week containing `date`."""
    return pd.Period(pd.Timestamp(date), freq="W-FRI").ordinal
