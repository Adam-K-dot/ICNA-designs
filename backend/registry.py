"""Holds one fitted model per town and enforces the data-quality rules.

Towns with too little history do not get a model. Returning a number for a
town with 32 months of data would be exactly the fabrication this feature
exists to remove.
"""
import difflib
from dataclasses import dataclass
from pathlib import Path

from backend.data_loader import TownSeries, load_town_series
from backend.model import TownModel, fit_town

MIN_OBSERVATIONS = 36


class UnknownTown(Exception):
    """Raised when a town is not in the dataset."""

    def __init__(self, town: str, suggestions: list[str]):
        self.town = town
        self.suggestions = suggestions
        super().__init__(f"Unknown town: {town}")


class InsufficientHistory(Exception):
    """Raised when a town exists but has too few observations to model."""

    def __init__(self, town: str, observations: int):
        self.town = town
        self.observations = observations
        super().__init__(
            f"{town} has {observations} observations; "
            f"{MIN_OBSERVATIONS} are required to fit a model"
        )


@dataclass(frozen=True)
class TownInfo:
    town: str
    county: str
    observations: int
    modelable: bool


class ModelRegistry:
    def __init__(self, series: dict[str, TownSeries]):
        self._series = series
        self._models: dict[str, TownModel] = {
            name: fit_town(s)
            for name, s in series.items()
            if s.observations >= MIN_OBSERVATIONS
        }

    def towns(self) -> list[TownInfo]:
        return [
            TownInfo(
                town=name,
                county=s.county,
                observations=s.observations,
                modelable=name in self._models,
            )
            for name, s in sorted(self._series.items())
        ]

    def _require_known(self, town: str) -> TownSeries:
        if town not in self._series:
            raise UnknownTown(
                town,
                difflib.get_close_matches(town, list(self._series), n=3, cutoff=0.6),
            )
        return self._series[town]

    def series_for(self, town: str) -> TownSeries:
        return self._require_known(town)

    def get(self, town: str) -> TownModel:
        series = self._require_known(town)
        if town not in self._models:
            raise InsufficientHistory(town, series.observations)
        return self._models[town]


def build_registry(path: Path | None = None) -> ModelRegistry:
    """Load the dataset and fit every eligible town."""
    series = load_town_series() if path is None else load_town_series(path=path)
    return ModelRegistry(series)
