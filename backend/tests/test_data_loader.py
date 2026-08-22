from pathlib import Path

import pytest

from backend.data_loader import TownSeries, load_town_series

FIXTURE = Path(__file__).parent / "fixtures" / "sample_zhvi.csv"


@pytest.fixture
def series():
    return load_town_series(path=FIXTURE, min_year=2012)


def test_quoted_comma_in_metro_does_not_misalign_columns(series):
    # "New York-Newark-Jersey City, NY-NJ-PA" contains a comma. Naive
    # splitting would shift CountyName into the Metro slot.
    assert series["Garden City"].county == "Nassau"


def test_kansas_garden_city_is_excluded(series):
    # Same town name, different state. Filtering on name alone would
    # merge two unrelated price series.
    values = series["Garden City"].values
    assert min(values) >= 500000


def test_observations_before_min_year_are_dropped(series):
    # The 2011-12 column must not appear in a 2012+ window.
    assert series["Garden City"].first_date == "2012-01-31"
    assert len(series["Garden City"].values) == 3


def test_empty_cells_are_dropped_not_read_as_zero(series):
    hempstead = series["Hempstead"]
    assert 0.0 not in hempstead.values
    assert hempstead.values == [300000.0, 310000.0]
    assert hempstead.first_date == "2012-02-29"


def test_time_is_fractional_years_since_2000(series):
    # 2012-01 -> t = 12.0, 2012-02 -> t = 12 + 1/12
    times = series["Garden City"].times
    assert times[0] == pytest.approx(12.0)
    assert times[1] == pytest.approx(12 + 1 / 12)


def test_returns_town_series_instances(series):
    assert isinstance(series["Garden City"], TownSeries)
    assert series["Garden City"].last_date == "2012-03-31"
