import os

import pytest

from api.runner import run_cases


@pytest.mark.skipif(os.getenv("RUN_DOCKER") != "1", reason="requires Docker")
def test_runner():
    assert run_cases("counts", "def solve(x): return {a:x.count(a) for a in x}") == 3
    assert run_cases("mean", "def solve(x): return 5") == 0
