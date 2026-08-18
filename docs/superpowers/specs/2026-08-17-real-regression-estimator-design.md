# Real Regression Estimator — Design Spec

**Date:** 2026-08-17
**Author:** Sabir
**Target repo:** `Adam-K-dot/ICNA-designs` (LI Housing Market static site)
**Status:** Approved for implementation planning

---

## Problem

The site's homepage ships a "What's your home worth?" estimator that produces a
number by hashing whatever text the user types:

```js
const variance = (h % 480000) - 220000;
const confidence = 52 + (h % 33);   // "52-84%, purely cosmetic"
```

The value, the range, the confidence percentage, and the "comparable towns" are all
fabricated. The widget carries a disclaimer saying so. Meanwhile the site's real data
(`data.js`) is county-level only — 13 sampled years for Nassau and Suffolk — so there
is no town-level data behind the town pages either.

This feature replaces the fabricated estimator with a real regression model trained on
real town-level data, served by a small backend that runs inference live.

## Goals

1. Every number the estimator shows is derived from real observed data.
2. The confidence figure reflects actual model uncertainty, not a hash.
3. Town-level granularity — the site currently has none.
4. Reproducible by a reviewer without API keys or credentials.
5. The backend is independently demonstrable, so the feature can be reviewed even
   without the frontend changes.

## Non-goals

- Property-level valuation (beds/baths/sqft). ZHVI is a town-level index, not a
  record of individual properties; modeling per-property values from it would
  reintroduce exactly the fabrication this change removes.
- Replacing the site's existing county-level charts. Those stay as they are.
- Any redesign of the site's visual language.

---

## Data

**Source:** Zillow Home Value Index (ZHVI), city-level, all homes, smoothed and
seasonally adjusted.

```
https://files.zillowstatic.com/research/public_csvs/zhvi/City_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv
```

Free, no API key, no scraping, no terms-of-service concern. Verified 2026-08-17:
93 MB, last modified 2026-07-16.

**Coverage after filtering** to `State == "NY"` and `CountyName in {Nassau County,
Suffolk County}`: 188 town rows, monthly columns from `2000-01-31` through
`2026-06-30` (318 months).

**Pipeline:**

1. `refresh_data.py` downloads the full CSV, filters to Long Island rows, and writes
   `backend/data/li_zhvi.csv` (~188 rows, well under 1 MB).
2. The trimmed CSV is committed. A reviewer clones and runs without a 93 MB download,
   and the PR diff shows exactly what data the model was trained on.
3. `data_loader.py` melts wide to long form (`town, county, date, value`), dropping
   empty cells.

**Data hazards found during exploration — each must be handled and tested:**

- The `Metro` column contains a quoted comma
  (`"New York-Newark-Jersey City, NY-NJ-PA"`). Naive `split(",")` misaligns every
  column after it. Use a real CSV parser.
- Town names are not unique across states. `Garden City` exists in both NY (Nassau)
  and KS (Finney County). Filter on state **and** county, never name alone.
- Coverage is uneven. `Huntington` (Suffolk) has only 32 observations beginning
  `2023-11-30`, while `Garden City` has 318. Some towns have leading empty cells
  (e.g. `Hempstead`).

---

## Model

Per town, ordinary least squares:

```
log(value) ~ years_since_2000
```

fit on observations from **2012 onward only**.

**Why log:** home prices compound by percentage, not by fixed dollar amounts. Logging
turns exponential growth into a straight line and makes the slope directly
interpretable — `exp(slope) - 1` is the annual appreciation rate.

**Why the 2012+ window:** a line fit through the full 2000–2026 span is dragged down
by the 2008 crash and cannot keep up with the post-2020 surge. Measured:

| Town | Actual (2026-06) | Fit 2000+ | R² | Fit 2012+ | R² |
|---|---|---|---|---|---|
| Garden City | $1,405,479 | $1,195,056 | 0.802 | $1,257,579 | **0.960** |
| Levittown | $740,175 | $649,446 | 0.781 | $733,380 | **0.995** |

The full-window fit is off by roughly $200K. Restricting to the post-crash era
produces a regime the linear-in-log assumption actually holds for.

**Rejected — polynomial terms.** A quadratic in log-space scored comparably in-sample
but extrapolated absurdly: for Huntington (32 observations) it projected values
*falling* to $535,224 by 2031. Classic overfitting; the added flexibility buys nothing
outside the observed range.

**Rejected — ARIMA/Prophet.** Heavy dependency, slow to fit, materially harder for a
reviewer to verify, and unlikely to beat a trend line on smooth annual-horizon
forecasts.

**Minimum data threshold:** a town needs **≥ 36 observations** in the 2012+ window to
receive a model. Below that, the API reports insufficient history rather than
returning a number the data cannot support.

**Outputs per town:**

- Predicted value: `exp(intercept + slope * t)`
- Annual appreciation rate: `exp(slope) - 1`
- 95% prediction interval from the residual standard error and the standard OLS
  prediction-interval formula, so the band widens with distance from the data
- R² and observation count, exposed so consumers can judge fit quality

**Stated limitation (documented in the API response and the Sources page):** the model
assumes the post-2012 trend continues. It does not model interest rates, inventory,
or regime changes, and it will not anticipate a crash.

---

## Backend

Python + FastAPI. Models are fit in memory at startup — 188 tiny regressions, a
fraction of a second — so there is no serialized model artifact, no database, and no
training step for a reviewer to run.

```
backend/
  app.py             FastAPI app, endpoints, CORS
  model.py           regression fitting + prediction
  data_loader.py     CSV -> long-form observations
  refresh_data.py    regenerates the trimmed CSV from Zillow
  data/li_zhvi.csv   committed, trimmed dataset
  requirements.txt
  README.md          how to run
  tests/
```

Run: `pip install -r requirements.txt` then `uvicorn app:app --reload`.
Interactive docs at `/docs` make the feature demonstrable without any frontend change.

### Endpoints

**`GET /api/towns`** — towns with county, observation count, and whether each is
modelable. Populates the frontend dropdown.

**`GET /api/estimate?town=Garden+City&year=2028`**

```json
{
  "town": "Garden City",
  "county": "Nassau",
  "year": 2028,
  "estimate": 1354941,
  "interval": { "low": 1271237, "high": 1444156, "confidence": 0.95 },
  "annual_appreciation": 0.0380,
  "r_squared": 0.960,
  "observations": 174,
  "data_range": "2012-01 to 2026-06",
  "extrapolated": true,
  "model": "log-linear OLS on Zillow ZHVI, 2012+"
}
```

**`GET /api/town/{town}/history`** — the observed series, so a client can plot real
data alongside the model.

### Error handling

| Condition | Status | Behavior |
|---|---|---|
| Town has < 36 observations | 409 | `insufficient history`; never a fabricated estimate |
| Unknown town | 404 | Includes closest-matching town names as suggestions |
| Year < 2012 or > 2035 | 400 | Beyond a defensible extrapolation range |
| Malformed/missing params | 422 | FastAPI validation default |

CORS is enabled so the static frontend can call the API when opened locally.

---

## Frontend (scope: recommendations 1, 2, 4)

No visual redesign. No new CSS. The existing estimator card keeps its markup and
styling; only its inputs, its data source, and its disclaimer change.

**1. Rewire the estimator card.** The free-text address input becomes a town dropdown
populated from `/api/towns`. The county select becomes a year input. Result fields
bind to real API values. The confidence meter maps to R², so a well-fit town fills the
bar and a thin-data town does not. The "⚠️ Not a real estimate" disclaimer is replaced
with a real methodology note linking to the Sources page.

**2. Graceful degradation.** If the backend is not running, the card shows a clear
message pointing at `backend/README.md` rather than breaking. The site is opened as
plain files first by anyone reviewing it, so this path matters.

**4. Sources page methodology section.** Documents the ZHVI source, the 2012+ window
and the measurements justifying it, the minimum-observation rule, and the model's
stated limitations. Content only, no layout change.

**Deferred to a follow-up PR (recommendation 3):** a forecast chart plotting observed
history as a solid line with the model's projection dashed beyond 2026 and a shaded
prediction band. Uses the Chart.js already vendored in the repo. Held back to keep
this PR reviewable.

---

## Testing

Test-driven, per the project workflow.

**Model:**
- OLS coefficients match hand-computed values on a small fixture
- A known town's fit reproduces expected appreciation within tolerance
- Prediction intervals widen monotonically with distance from the data
- Towns below the observation threshold are not assigned a model

**Data loading:**
- The quoted-comma `Metro` field parses without column misalignment
- `Garden City` resolves to Nassau County NY, not Finney County KS
- Empty leading cells are dropped rather than read as zeros

**API:**
- FastAPI `TestClient` coverage for each endpoint
- Each error case in the table above returns its documented status
- Response schema matches the documented shape

---

## Repository considerations

The upstream repo contains **no source tree** — only `li-housing-site.zip`,
`li-housing-site_1.zip`, and `li-housing-site_2.zip`. A zip file cannot be code
reviewed, and the assignment requires the partner to review the change.

This PR therefore unpacks the latest snapshot (`li-housing-site_2.zip`) into tracked
files at the repo root, alongside the new `backend/` directory. That produces a large
diff of files that are new to git but not new to the project. The PR description will
state this explicitly so it does not read as noise.

**To confirm with the repo owner before opening the PR:**

1. That a real regression backend is the direction he wants.
2. That unpacking the zip into tracked source files is welcome.

Work proceeds on a branch in a **fork**. Nothing is pushed to the upstream repo; the
PR opens from the fork's branch against upstream `main`.
