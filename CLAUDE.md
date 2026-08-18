# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this project is

A static website about Long Island housing prices (Nassau and Suffolk counties),
plus a small Python backend that powers the homepage's home-value estimator.

The site is **vanilla HTML/CSS/JS with no build step and no framework**. Chart.js
is vendored as `chart.umd.js`. Pages are opened directly as files — there is no
dev server for the frontend.

```
index.html  nassau.html  suffolk.html  comparison.html  sources.html
style.css   data.js      estimator.js  chart.umd.js
backend/    FastAPI app serving per-town home-value regressions
```

`li-housing-site*.zip` are earlier snapshots of the site, kept as history. The
tracked files at the repo root supersede them.

## Running it

The frontend works as plain files. The estimator card additionally needs the API:

```bash
pip install -r backend/requirements.txt

# Windows
.venv/Scripts/python.exe -m uvicorn backend.app:app --port 8000
# macOS / Linux
.venv/bin/python -m uvicorn backend.app:app --port 8000
```

Then open `index.html`. API docs at <http://127.0.0.1:8000/docs>.

Tests (35 currently):

```bash
.venv/Scripts/python.exe -m pytest backend/tests/ -q   # Windows
.venv/bin/python -m pytest backend/tests/ -q           # POSIX
```

## The one rule that matters most

**No number shown to a user may be fabricated, and no claim made about those
numbers may be unsupported.**

This project exists because the estimator used to invent prices by hashing
whatever text the user typed. If the data cannot support an estimate, return an
error — never a value. This applies to prose too: a sentence on the site
asserting something the data does not show is the same defect as a fake number.

Concretely:
- A town with fewer than `MIN_OBSERVATIONS` (36) gets no model. The API returns
  409, and the UI disables it in the dropdown.
- Figures quoted in `README.md`, `backend/README.md`, and `sources.html` must
  reproduce from the committed dataset. They drift when Zillow publishes a new
  month — recompute rather than copy an older value.
- `backend/tests/test_registry.py::test_real_dataset_composes` pins those
  figures. If it fails after a data refresh, update the docs, not just the test.

## Conventions

- **Do not modify `style.css`, and do not add new CSS classes.** The repo owner
  asked that the UI not be redesigned. Reuse existing classes.
- Backend layering is one-directional: `data_loader` → `model` → `registry` →
  `app`. Keep regression math out of the HTTP layer and HTTP out of the model.
- `data.js` owns charts, search, table sorting, and `fmtUSD`. `estimator.js`
  owns the estimator widget. Don't move code between them.
- Prefer new commits over amending.

## The model, in one line

One OLS fit per town of `log(value) ~ years_since_2000`, on Zillow ZHVI data
from 2012 onward, fit in memory at startup. See `backend/README.md` for why 2012
and what was rejected.

## Data

`backend/data/li_zhvi.csv` is a committed, trimmed extract (188 towns) so the
project runs without a 93 MB download. Regenerate with
`python -m backend.refresh_data`. Parse it with a real CSV parser — the `Metro`
column contains a quoted comma — and filter on state **and** county, since town
names are not unique across states (`Garden City` exists in NY and KS).
