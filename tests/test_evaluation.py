from app.services.evaluation_service import WEIGHTS, calculate_overall


def test_score_calculation_uses_exact_rubric():
    ratings = {name: {"rating": 5} for name in WEIGHTS}
    assert calculate_overall(ratings) == 100.0


def test_zero_ratings_score_zero():
    ratings = {name: {"rating": 0} for name in WEIGHTS}
    assert calculate_overall(ratings) == 0.0
