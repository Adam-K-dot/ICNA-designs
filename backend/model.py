"""Per-town log-linear regression.

We fit log(value) ~ t, where t is fractional years since 2000. Home prices
compound by percentage rather than by fixed dollar amounts, so logging turns
exponential growth into a straight line and makes the slope directly
interpretable: exp(slope) - 1 is the annual appreciation rate.

The model is fit on 2012+ data only. A line through the full 2000-2026 span is
dragged down by the 2008 crash and cannot keep up with the post-2020 surge
(R^2 ~0.78-0.80, roughly $200K of error); restricting to the post-crash era
gives R^2 of 0.96-0.99. See the design spec for the measurements.
"""
from dataclasses import dataclass

import numpy as np

from backend.data_loader import TownSeries

Z_95 = 1.96  # normal quantile for a 95% interval. This is a normal
# approximation rather than the exact Student-t quantile; with n >= 36 (our
# minimum observation threshold) the t correction is under 2%, so it is
# immaterial here.


@dataclass(frozen=True)
class TownModel:
    """A fitted regression for one town, plus the statistics needed to
    produce honest prediction intervals."""

    town: str
    county: str
    intercept: float
    slope: float
    r_squared: float
    residual_se: float
    n: int
    mean_t: float
    sxx: float
    first_date: str
    last_date: str

    @property
    def annual_appreciation(self) -> float:
        """Fractional growth per year, e.g. 0.038 for 3.8%/yr."""
        return float(np.exp(self.slope) - 1)

    @property
    def last_year(self) -> int:
        return int(self.last_date[:4])


@dataclass(frozen=True)
class Prediction:
    estimate: float
    low: float
    high: float
    extrapolated: bool


def fit_town(series: TownSeries) -> TownModel:
    """Fit log(value) ~ t by ordinary least squares."""
    t = np.asarray(series.times, dtype=float)
    y = np.log(np.asarray(series.values, dtype=float))
    n = t.size

    mean_t = float(t.mean())
    mean_y = float(y.mean())
    sxx = float(((t - mean_t) ** 2).sum())
    sxy = float(((t - mean_t) * (y - mean_y)).sum())

    slope = sxy / sxx
    intercept = mean_y - slope * mean_t

    residuals = y - (intercept + slope * t)
    sse = float((residuals**2).sum())
    sst = float(((y - mean_y) ** 2).sum())

    # A constant series has no variance to explain; report a perfect fit
    # rather than dividing by zero.
    r_squared = 1.0 if sst == 0 else 1 - sse / sst
    residual_se = float(np.sqrt(sse / (n - 2))) if n > 2 else 0.0

    return TownModel(
        town=series.town,
        county=series.county,
        intercept=intercept,
        slope=slope,
        r_squared=r_squared,
        residual_se=residual_se,
        n=n,
        mean_t=mean_t,
        sxx=sxx,
        first_date=series.first_date,
        last_date=series.last_date,
    )


def predict(model: TownModel, year: int) -> Prediction:
    """Predict a town's value for a year, with a 95% prediction interval.

    The interval uses the standard OLS prediction-interval formula, so it
    widens with distance from the centre of the observed data. That widening
    is the point: a 2035 forecast should not look as certain as a 2020 fit.
    """
    t = float(year - 2000)
    fitted = model.intercept + model.slope * t

    margin = (
        Z_95
        * model.residual_se
        * float(np.sqrt(1 + 1 / model.n + (t - model.mean_t) ** 2 / model.sxx))
    )

    return Prediction(
        estimate=float(np.exp(fitted)),
        low=float(np.exp(fitted - margin)),
        high=float(np.exp(fitted + margin)),
        extrapolated=year > model.last_year,
    )
