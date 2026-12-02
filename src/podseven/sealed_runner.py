"""PDF §2.4 out-of-sample run, once, after the freeze (team step; nothing calls this automatically).

Order (D42): verify the freeze record -> take the one-time lock (never released) -> lift the seal to
sample_end -> pull/load 1997..sample_end -> run the frozen pipeline -> §2.8 verdict on
[oos_start, sample_end] -> reports/oos_result.md. A second run refuses because the lock exists.
"""
import json
from datetime import datetime, timezone

import pandas as pd

from . import ROOT, load_params, unsealed


def take_lock(p, rec):
    path = ROOT / p["paths"]["lock"]
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "x") as f:  # "x": exactly one run, even under a race
            json.dump({"started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                       "freeze_created_utc": rec["created_utc"], "git_head": rec["git_head"]}, f)
    except FileExistsError:
        raise FileExistsError(f"the out-of-sample run already happened (lock {path}); it runs once") from None
    return path


def load_raw(p, end):
    """Raw inputs to `end` from the OOS raw tree: WRDS for real, the seeded long synthetic market otherwise."""
    from . import data, synthetic as sy
    from .graph import tnic_year_in_force

    q = dict(p, paths=dict(p["paths"], raw=p["paths"]["raw_oos"]))
    raw = ROOT / q["paths"]["raw"]
    db = None
    if p["is_synthetic"]:
        if not (raw / f"ccm_lnkhist{data.cache_suffix(end)}.parquet").exists():
            s = p["synthetic"]
            m = sy.make_market(seed=s["seed"], n_firms=s["n_firms"], start=s["start"], end=str(end.date()),
                               a=s["a"], b=s["b"])
            sy.write_raw(m, raw, pd.Timestamp(p["sample"]["crsp_start"]).year)
    else:
        db = data.connect()
    try:
        out = (data.pull_crsp_daily(db, q, end), data.pull_delist(db, q, end), data.pull_ccm(db, q, end),
               data.load_tnic(q, tnic_year_in_force(end, q)), data.load_factors(q, end))
    finally:
        if db is not None:
            db.close()
    return out


def report_md(v, p, label):
    s, bs, n, e = v["structure"], v["beats_simpler"], v["network"], v["economic"]
    ok = lambda x: "PASS" if x else "FAIL"  # noqa: E731
    start, end = v["window"]
    return (f"# Out-of-sample result, {start.date()} to {end.date()}\n\n{label}"
            f"Frozen pipeline, run once. Net of {p['backtest']['main_cost_bps']} bps one-way. {v['weeks']} weeks.\n\n"
            f"1. Structure: β-on-λ̄ slope {s['slope']:.4f}, NW t {s['slope_t']:.2f}; â {s['a_hat']:.4f} (no-predictability value {s['a_ref']:.4f}); "
            f"underdamped-share slope {s['underdamped_slope']:.3f}: **{ok(s['pass'])}**\n"
            "2. Beats baselines 1–3: " + "; ".join(f"{k} mean diff {m:.5f} (NW t {t:.2f})"
                                                   for k, (m, t) in bs["diffs"].items()) + f": **{ok(bs['pass'])}**\n"
            f"3. Network matters: net Sharpe {n['sharpe']:.3f} vs {p['pass_fail']['null_pct']}th pct "
            + ", ".join(f"{k} {x:.3f} ({n['n_draws'][k]} draws)" for k, x in n["null_pct"].items())
            + f": **{ok(n['pass'])}**\n"
            f"4. Economically real: net Sharpe {e['sharpe']:.3f}, alpha {e['alpha']:.5f} (NW t {e['alpha_t']:.2f}): "
            f"**{ok(e['pass'])}**\n\n**Overall: {ok(v['pass'])}.** Supplementary HLZ alpha t ≥ 3: {v['hlz_alpha_t3']}.\n"
            + ("\nStructure passes but a trading test fails: a structural finding without a trading edge (§2.8).\n"
               if s["pass"] and not v["pass"] else ""))


def run(p, n_draws=None):
    from . import freeze
    from .backtest import run_all
    from .estimate import make_inputs, prepare
    from .passfail import evaluate

    rec = freeze.verify(p)  # refuses before anything else if there is no valid freeze record
    lock = take_lock(p, rec)
    pf = p["pass_fail"]
    start, end = pd.Timestamp(pf["oos_start"]), pd.Timestamp(pf["sample_end"])
    with unsealed(lock, end):
        inp = make_inputs(prepare(*load_raw(p, end), p, end), p, end)
        res = run_all(inp, p, end, cache_dir=ROOT / p["paths"]["processed"] / "eig", n_draws=n_draws)
        v = evaluate(res, inp["ff"], p, start, end)
    out = ROOT / p["paths"]["reports"]
    out.mkdir(parents=True, exist_ok=True)
    label = "**SYNTHETIC DATA. These numbers say nothing about real markets.**\n\n" if p["is_synthetic"] else ""
    (out / "oos_result.md").write_text(report_md(v, p, label))
    proc = ROOT / p["paths"]["processed"]
    proc.mkdir(parents=True, exist_ok=True)
    res["periods"]["strategy"].to_parquet(proc / "oos_strategy_periods.parquet")
    print(("SYNTHETIC\n" if p["is_synthetic"] else "") + f"overall: {'PASS' if v['pass'] else 'FAIL'}")
    return v


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(description="The one out-of-sample run (team step, after the freeze)")
    ap.add_argument("--synthetic", action="store_true", help="rehearse on the synthetic tree")
    args = ap.parse_args(argv)
    run(load_params(synthetic=args.synthetic))


if __name__ == "__main__":
    main()
