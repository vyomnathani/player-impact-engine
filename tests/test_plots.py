import glob
import os

import pytest

from mri import plots


def _has_data():
    return bool(glob.glob("data/raw/career_totals_messi.csv"))


def test_generate_all_writes_pngs(tmp_path):
    if not _has_data():
        pytest.skip("career data not present")
    paths = plots.generate_all(outdir=str(tmp_path))
    assert len(paths) >= 3
    for p in paths:
        assert os.path.exists(p) and os.path.getsize(p) > 1000   # real PNG, not empty
