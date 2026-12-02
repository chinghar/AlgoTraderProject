"""Freeze record: written once, verified against every frozen file, refused on the real path when dirty."""
import copy

import pytest

from podseven import freeze, load_params


@pytest.fixture
def ps(tmp_path):
    p = copy.deepcopy(load_params(synthetic=True))
    p["paths"]["freeze"] = str(tmp_path / "frozen.json")
    return p


def test_create_then_verify(ps):
    rec = freeze.create(ps)
    assert set(rec["files"]) == set(freeze.frozen_files()) and "config/params.yaml" in rec["files"]
    assert freeze.verify(ps)["files"] == rec["files"]


def test_never_overwrites(ps):
    freeze.create(ps)
    with pytest.raises(FileExistsError):
        freeze.create(ps)


def test_any_change_breaks_verify(ps, monkeypatch):
    freeze.create(ps)
    fp = freeze.fingerprint()
    monkeypatch.setattr(freeze, "fingerprint", lambda: {**fp, "config/params.yaml": "0" * 64})
    with pytest.raises(RuntimeError, match="params.yaml"):
        freeze.verify(ps)


def test_missing_record_and_mode_mismatch(ps):
    with pytest.raises(FileNotFoundError):
        freeze.verify(ps)
    freeze.create(ps)
    real = copy.deepcopy(ps)
    real["is_synthetic"] = False
    with pytest.raises(RuntimeError, match="synthetic"):
        freeze.verify(real)


def test_real_freeze_refuses_uncommitted_files(ps, monkeypatch):
    real = copy.deepcopy(ps)
    real["is_synthetic"] = False
    monkeypatch.setattr(freeze, "git_state", lambda: ("abc123", " M config/params.yaml"))
    with pytest.raises(RuntimeError, match="commit"):
        freeze.create(real)
