First assignment related to Housing prices in Long Island, honed in on Nassau County and Suffolk County.

The homepage's home-value estimator is now backed by a real per-town
least-squares regression on Zillow Home Value Index data, served by a small
FastAPI app in `backend/`. It replaces a placeholder widget that generated
numbers from the text you typed.

## Running it

```bash
pip install -r backend/requirements.txt
uvicorn backend.app:app --port 8000
```

Then open `index.html`. See `backend/README.md` for the model details and the
API reference.

The other four pages — `nassau.html`, `suffolk.html`, `comparison.html`, and
`sources.html` — are static and work without the backend. If the API is not
running, the homepage's estimator card says so rather than showing a number.

The `.zip` snapshots and the `v1/`–`v3/` folders are the project's earlier
form, superseded by the tracked source at the repo root.
