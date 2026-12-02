"""Hard rule 1 on outputs: no committed in-sample report may carry a date after 2014-12-31.

Scans every Markdown report under reports/ (real and synthetic). reports/oos_result.md is the
sealed runner's own output and is the one file allowed past the seal.
"""
import re

import pandas as pd
import pytest

from podseven import OOS_START, ROOT

ALLOWED_PAST_SEAL = {"oos_result.md"}
PATTERNS = [r"\b((?:19|20)\d{2})-(\d{2})-(\d{2})\b",            # 2014-12-31
            r"\b((?:19|20)\d{2})(\d{2})(\d{2})\b",              # 20141231
            r"\b((?:19|20)\d{2})-(\d{2})\b(?!-\d)"]             # 2014-12


def dates_in(text):
    out = []
    for pat in PATTERNS:
        for m in re.finditer(pat, text):
            y, mo, *d = (int(g) for g in m.groups())
            try:
                out.append(pd.Timestamp(y, mo, d[0] if d else 1))
            except ValueError:
                pass  # not a calendar date (e.g. a long number)
    return out


def reports():
    return [f for f in (ROOT / "reports").rglob("*.md") if f.name not in ALLOWED_PAST_SEAL]


def test_scanner_catches_sealed_dates():
    assert max(dates_in("window 2003-01-03 to 2015-01-02")) >= OOS_START
    assert max(dates_in("cache 20150105.npz")) >= OOS_START
    assert max(dates_in("as of 2015-06")) >= OOS_START
    assert all(d < OOS_START for d in dates_in("2014-12-31, 20141231, 2014-12, 1997"))


@pytest.mark.parametrize("path", reports(), ids=lambda f: str(f.relative_to(ROOT)))
def test_report_has_no_date_after_2014(path):
    bad = [d.date() for d in dates_in(path.read_text()) if d >= OOS_START]
    assert not bad, f"{path.name} mentions sealed dates {bad}"
