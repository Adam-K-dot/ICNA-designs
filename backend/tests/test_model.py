import math

import pytest

from backend.data_loader import TownSeries
from backend.model import Prediction, TownModel, fit_town, predict


def make_series(times, values, town="Testville", county="Nassau"):
    return TownSeries(
        town=town,
        county=county,
        times=list(times),
        values=list(values),
        first_date="2012-01-31",
        last_date="2026-06-30",
    )


@pytest.fixture
def perfect_series():
    """Exact exponential growth: 5% per year, no noise."""
    times = [12.0, 13.0, 14.0, 15.0]
    values = [100000 * math.exp(0.05 * t) for t in times]
    return make_series(times, values)


def test_slope_recovers_known_growth_rate(perfect_series):
    model = fit_town(perfect_series)
    assert model.slope == pytest.approx(0.05, abs=1e-9)


def test_intercept_recovers_known_base(perfect_series):
    model = fit_town(perfect_series)
    assert model.intercept == pytest.approx(math.log(100000), abs=1e-9)


def test_annual_appreciation_is_exp_slope_minus_one(perfect_series):
    model = fit_town(perfect_series)
    assert model.annual_appreciation == pytest.approx(math.exp(0.05) - 1, abs=1e-9)


def test_perfect_fit_has_r_squared_of_one(perfect_series):
    model = fit_town(perfect_series)
    assert model.r_squared == pytest.approx(1.0, abs=1e-9)


def test_prediction_matches_hand_computed_value(perfect_series):
    model = fit_town(perfect_series)
    result = predict(model, 2020)
    expected = 100000 * math.exp(0.05 * 20)
    assert result.estimate == pytest.approx(expected, rel=1e-6)


def test_intervals_widen_with_distance_from_data():
    # Noisy data so residual_se > 0 and intervals have width.
    times = [12.0, 13.0, 14.0, 15.0, 16.0]
    values = [500000, 540000, 560000, 610000, 630000]
    model = fit_town(make_series(times, values))

    near = predict(model, 2016)
    far = predict(model, 2030)

    near_width = near.high - near.low
    far_width = far.high - far.low
    assert far_width > near_width


def test_extrapolated_flag_reflects_data_range():
    times = [12.0, 13.0, 14.0, 15.0]
    values = [500000, 520000, 540000, 560000]
    model = fit_town(make_series(times, values))

    assert predict(model, 2014).extrapolated is False
    assert predict(model, 2030).extrapolated is True


def test_interval_brackets_the_estimate():
    times = [12.0, 13.0, 14.0, 15.0, 16.0]
    values = [500000, 540000, 560000, 610000, 630000]
    model = fit_town(make_series(times, values))
    result = predict(model, 2028)
    assert result.low < result.estimate < result.high


def test_returns_declared_types(perfect_series):
    model = fit_town(perfect_series)
    assert isinstance(model, TownModel)
    assert isinstance(predict(model, 2020), Prediction)
    assert model.n == 4
