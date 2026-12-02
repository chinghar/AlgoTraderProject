"""Seal and sealed runner: the seal lifts only under the one-time lock, after a valid freeze, exactly once."""
import copy

import pandas as pd
import pytest

from podseven import assert_in_sample, freeze, load_params, sealed_runner, unsealed


@pytest.fixture
def ps(tmp_path):
    p = copy.deepcopy(load_params(synthetic=True))
    p["paths"] = {k: str(tmp_path / k) for k in ("raw", "raw_oos", "processed", "reports")}
    p["paths"].update(freeze=str(tmp_path / "frozen.json"), lock=str(tmp_path / "oos.lock"))
    return p


def test_unseal_needs_the_lock_and_always_reseals(tmp_path):
    with pytest.raises(PermissionError):
        with unsealed(tmp_path / "missing.lock", "2024-12-31"):
            pass
    lock = tmp_path / "oos.lock"
    lock.write_text("{}")
    with pytest.raises(RuntimeError):
        with unsealed(lock, "2016-12-31"):
            assert assert_in_sample("2016-12-30") == pd.Timestamp("2016-12-30")
            with pytest.raises(ValueError, match="sealed"):
                assert_in_sample("2017-01-02")  # never past `until`
            raise RuntimeError("crash inside the run")
    with pytest.raises(ValueError, match="sealed"):
        assert_in_sample("2015-01-02")  # sealed again after the crash


@pytest.mark.parametrize("synthetic", [True, False])
def test_runner_refuses_without_freeze_and_takes_no_lock(ps, synthetic):
    ps["is_synthetic"] = synthetic
    with pytest.raises(FileNotFoundError, match="freeze"):
        sealed_runner.run(ps)
    assert not (pd.io.common.Path(ps["paths"]["lock"])).exists()


def test_synthetic_rehearsal_runs_once(ps):
    ps["synthetic"]["n_firms"] = 80
    ps["pass_fail"]["sample_end"] = "2017-12-29"
    freeze.create(ps)
    v = sealed_runner.run(ps, n_draws=2)
    assert v["window"][0] == pd.Timestamp("2015-01-01") and v["weeks"] > 100
    assert isinstance(v["pass"], bool)
    md = (pd.io.common.Path(ps["paths"]["reports"]) / "oos_result.md").read_text()
    assert "SYNTHETIC" in md and "Overall" in md
    with pytest.raises(FileExistsError, match="runs once"):
        sealed_runner.run(ps, n_draws=2)
    with pytest.raises(ValueError, match="sealed"):
        assert_in_sample("2015-01-02")
