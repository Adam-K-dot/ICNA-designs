import pytest

from backend.data_loader import TownSeries
from backend.registry import (
    InsufficientHistory,
    ModelRegistry,
    TownInfo,
    UnknownTown,
    build_registry,
)


def make_series(town, count, county="Nassau"):
    times = [12.0 + i / 12 for i in range(count)]
    values = [500000 * (1.003**i) for i in range(count)]
    return TownSeries(
        town=town,
        county=county,
        times=times,
        values=values,
        first_date="2012-01-31",
        last_date="2026-06-30",
    )


@pytest.fixture
def registry():
    return ModelRegistry(
        {
            "Garden City": make_series("Garden City", 174),
            "Levittown": make_series("Levittown", 100),
            "Huntington": make_series("Huntington", 32, county="Suffolk"),
        }
    )


def test_towns_with_enough_data_are_modelable(registry):
    by_name = {t.town: t for t in registry.towns()}
    assert by_name["Garden City"].modelable is True
    assert by_name["Garden City"].observations == 174


def test_thin_town_is_listed_but_not_modelable(registry):
    # This fixture gives Huntington 32 observations (a deliberately
    # below-threshold test value). In the live data Huntington actually has
    # 33; Hempstead and Oyster Bay are the towns with 32.
    by_name = {t.town: t for t in registry.towns()}
    assert by_name["Huntington"].modelable is False
    assert by_name["Huntington"].county == "Suffolk"


def test_thin_town_raises_rather_than_returning_a_number(registry):
    with pytest.raises(InsufficientHistory) as info:
        registry.get("Huntington")
    assert info.value.observations == 32
    assert info.value.town == "Huntington"


def test_unknown_town_raises_with_suggestions(registry):
    with pytest.raises(UnknownTown) as info:
        registry.get("Garden Citty")
    assert "Garden City" in info.value.suggestions


def test_unknown_town_with_no_close_match_has_empty_suggestions(registry):
    with pytest.raises(UnknownTown) as info:
        registry.get("zzzzzzzz")
    assert info.value.suggestions == []


def test_get_returns_a_fitted_model(registry):
    model = registry.get("Garden City")
    assert model.town == "Garden City"
    assert model.n == 174
    assert model.annual_appreciation > 0


def test_towns_are_sorted_and_typed(registry):
    towns = registry.towns()
    assert all(isinstance(t, TownInfo) for t in towns)
    assert [t.town for t in towns] == sorted(t.town for t in towns)


def test_series_for_returns_observed_history(registry):
    series = registry.series_for("Garden City")
    assert len(series.values) == 174


def test_series_for_unknown_town_raises(registry):
    with pytest.raises(UnknownTown):
        registry.series_for("Nowhere")


def test_real_dataset_composes():
    """Pins the figures quoted in backend/README.md and sources.html.

    Every other test runs on synthetic fixtures, so without this a truncated
    or re-columned dataset would leave the whole suite green.
    """
    registry = build_registry()
    towns = registry.towns()
    assert len(towns) == 188
    assert sum(1 for t in towns if not t.modelable) == 14
    assert registry.get("Garden City").n == 175
    with pytest.raises(InsufficientHistory):
        registry.get("Huntington")
