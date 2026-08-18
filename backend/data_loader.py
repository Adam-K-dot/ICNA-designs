"""Load the trimmed ZHVI dataset into per-town observation series.

The upstream CSV is wide (one column per month). We melt it to long form and
keep only observations inside the modeling window.
"""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

DATA_PATH = Path(__file__).parent / "data" / "li_zhvi.csv"
MIN_YEAR = 2012

# Columns that are metadata rather than monthly observations.
ID_COLUMNS = [
    "RegionID",
    "SizeRank",
    "RegionName",
    "RegionType",
    "StateName",
    "State",
    "Metro",
    "CountyName",
]

LI_COUNTIES = ("Nassau County", "Suffolk County")


@dataclass(frozen=True)
class TownSeries:
    """One town's observed home-value history."""

    town: str
    county: str
    times: list[float]   # fractional years since 2000
    values: list[float]  # ZHVI dollars
    first_date: str
    last_date: str

    @property
    def observations(self) -> int:
        return len(self.values)


def _to_time(date: pd.Timestamp) -> float:
    """Convert a date to fractional years since 2000."""
    return (date.year - 2000) + (date.month - 1) / 12


def load_town_series(
    path: Path = DATA_PATH, min_year: int = MIN_YEAR
) -> dict[str, TownSeries]:
    """Read the CSV and return one TownSeries per town, keyed by town name."""
    frame = pd.read_csv(path, low_memory=False)

    # Filter on state AND county. Town names are not unique across states.
    mask = (frame["State"] == "NY") & (frame["CountyName"].isin(LI_COUNTIES))
    frame = frame.loc[mask]

    month_columns = [c for c in frame.columns if c not in ID_COLUMNS]
    long = frame.melt(
        id_vars=["RegionName", "CountyName"],
        value_vars=month_columns,
        var_name="date",
        value_name="value",
    )

    # Empty cells become NaN and are dropped — never coerced to zero.
    long = long.dropna(subset=["value"])
    long["date"] = pd.to_datetime(long["date"])
    long = long[long["date"].dt.year >= min_year]
    long = long.sort_values(["RegionName", "date"])

    result: dict[str, TownSeries] = {}
    for town, group in long.groupby("RegionName", sort=False):
        if group.empty:
            continue
        county = str(group["CountyName"].iloc[0]).replace(" County", "")
        result[str(town)] = TownSeries(
            town=str(town),
            county=county,
            times=[_to_time(d) for d in group["date"]],
            values=[float(v) for v in group["value"]],
            first_date=group["date"].iloc[0].strftime("%Y-%m-%d"),
            last_date=group["date"].iloc[-1].strftime("%Y-%m-%d"),
        )
    return result
