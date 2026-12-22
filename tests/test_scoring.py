import math

import pytest

from pixi_matrix import scoring

IDLE = {"Q1": 0, "Q2": 0, "Q3": 0, "Q4": 0}


@pytest.mark.parametrize(("quadrant", "expected"), [("Q1", 300), ("Q2", 700), ("Q3", 0), ("Q4", -300)])
def test_readme_table(quadrant, expected):
    assert scoring.score(quadrant, 2, IDLE) == expected


def test_q2_is_halved_while_q1_is_open():
    assert scoring.score("Q2", 2, {**IDLE, "Q1": 1}) == 350


@pytest.mark.parametrize("busy", ["Q1", "Q2", "Q3"])
def test_q4_penalty_doubles_while_other_work_is_open(busy):
    assert scoring.score("Q4", 2, {**IDLE, busy: 1}) == -600


@pytest.mark.parametrize("value", [-1, math.nan, math.inf, -math.inf])
@pytest.mark.parametrize("quadrant", ["Q1", "Q2", "Q4"])
def test_bad_values_are_rejected(quadrant, value):
    with pytest.raises(ValueError):
        scoring.score(quadrant, value, IDLE)


def test_zero_is_an_error_only_for_q1():
    with pytest.raises(ValueError):
        scoring.score("Q1", 0, IDLE)
    assert scoring.score("Q2", 0, IDLE) == 0


def test_overflow_is_rejected():
    with pytest.raises(ValueError):
        scoring.score("Q1", 1e-308, IDLE)
