import glob

import pytest

from mri import compare


def test_compare_prints_career_totals(capsys):
    if not glob.glob("data/raw/career_totals_messi.csv"):
        pytest.skip("totals absent")
    compare.main(["messi", "ronaldo"])
    out = capsys.readouterr().out.lower()
    assert "assists" in out and ("career totals" in out or "career total" in out)
    assert "829" in out and "847" in out          # goal totals, Inter Miami/Al-Nassr excluded
