import pytest

from tools.benchmark_phase2 import validate_checkpoints


def test_phase2_benchmark_requires_ordered_unique_positive_checkpoints():
    assert validate_checkpoints([1, 7, 30, 90]) == [1, 7, 30, 90]
    for invalid in ([], [0], [7, 1], [1, 1]):
        with pytest.raises(ValueError):
            validate_checkpoints(invalid)
