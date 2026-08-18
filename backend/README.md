# LI Housing Estimator API

A small FastAPI service that estimates Long Island home values from real
Zillow ZHVI data, replacing the site's previous hash-based placeholder.

## Run it

```bash
python -m venv .venv

# Windows
.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
.venv/Scripts/python.exe -m uvicorn backend.app:app --reload --port 8000

# macOS / Linux
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.app:app --reload --port 8000
```

Interactive API docs: <http://127.0.0.1:8000/docs>

Then open `index.html` in a browser. The estimator card calls this API. If the
API is not running, the card says so rather than showing a number.

## Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /api/towns` | All towns, with observation counts and a `modelable` flag |
| `GET /api/estimate?town=Garden+City&year=2028` | Estimate with a 95% prediction interval |
| `GET /api/town/{town}/history` | The observed ZHVI series |
| `GET /api/health` | Liveness check and town count |

## The model

For each town we fit `log(value) ~ years_since_2000` by ordinary least
squares, using observations from **2012 onward**.

Prices compound by percentage, not by fixed dollar amounts, so logging turns
exponential growth into a straight line — and the slope becomes directly
interpretable: `exp(slope) - 1` is the annual appreciation rate.

**Why 2012+?** A line through the full 2000–2026 span is dragged down by the
2008 crash and cannot keep up with the post-2020 surge. Figures below are as
of the committed dataset (through July 2026):

| Town | Actual (2026-07) | Fit, Jan 2026 (from 2000) | R² | Fit, Jan 2026 (from 2012) | R² |
|---|---|---|---|---|---|
| Garden City | $1,401,920 | $1,182,841 | 0.804 | $1,245,064 | **0.959** |
| Levittown | $739,573 | $647,248 | 0.783 | $729,603 | **0.995** |

Prediction intervals come from the residual standard error via the standard
OLS prediction-interval formula, so they widen with distance from the data.

**Towns with fewer than 36 observations get no model.** Huntington, for
example, has only 33 months of data starting in late 2023 (2023-11). The API
returns `409 insufficient history` rather than a number the data cannot
support. As of the committed dataset, 14 of 188 towns fall below the
36-observation threshold, because Zillow only began publishing town-level
rows for them in late 2023: Babylon, Brookhaven, East Hampton, Fire Island
Pines, Hempstead, Huntington, Oyster Bay, Riverhead, Shelter Island,
Smithtown, Southampton, Southold, Speonk, Wheatly Heights.

## Limitations

The model assumes the post-2012 trend continues. It does not model interest
rates, inventory, or regime changes, and it will not anticipate a crash.
Long-horizon forecasts should be read as trend extension, not prediction.

## Refreshing the data

`backend/data/li_zhvi.csv` is committed so the project runs without a 93 MB
download. To regenerate it from Zillow:

```bash
.venv/Scripts/python.exe -m backend.refresh_data   # Windows
.venv/bin/python -m backend.refresh_data           # macOS / Linux
```

## Tests

```bash
.venv/Scripts/python.exe -m pytest backend/tests/ -v   # Windows
.venv/bin/python -m pytest backend/tests/ -v           # macOS / Linux
```
