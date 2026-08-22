# Deployment Guide — ICNA Housing (Long Island)

Goal: a public URL, everything hosted free.

| Piece | Host | Cost | URL |
|---|---|---|---|
| Static site (5 HTML pages) | GitHub Pages | Free forever | `https://adam-k-dot.github.io/ICNA-designs/` |
| Estimator API (FastAPI) | Render free tier | Free (512MB, 750 hrs/mo) | `https://icna-housing-api.onrender.com` |

Total time: ~15 minutes. Do Part 1 first — it gets you a live URL immediately.

---

## Part 1 — Put the site online (GitHub Pages)

`index.html` is already at your repo root, so there is nothing to build.

1. Go to **https://github.com/Adam-K-dot/ICNA-designs/settings/pages**
2. Under **Source**, choose **Deploy from a branch**
3. Set branch to **`main`** and folder to **`/ (root)`** — *not* `/docs`, that folder holds your spec files
4. Click **Save**

Wait 1–2 minutes, then open:

**https://adam-k-dot.github.io/ICNA-designs/**

Nassau, Suffolk, Comparison and Sources all work immediately. The estimator will
say the API isn't running until you finish Part 2.

> Every future `git push` to `main` redeploys the site automatically.

---

## Part 2 — Put the API online (Render)

1. Copy **`render.yaml`** (included alongside this guide) into your repo root, commit and push:
   ```bash
   git add render.yaml Dockerfile .nojekyll DEPLOYMENT.md
   git commit -m "Add free hosting config for GitHub Pages + Render"
   git push
   ```
2. Go to **https://render.com** → **Sign up with GitHub**, and choose the **Free** instance type
3. Dashboard → **New +** → **Blueprint**
4. Select the **ICNA-designs** repo → Render reads `render.yaml` → **Apply**
5. First build takes ~5 minutes (it is compiling pandas and numpy). When it finishes you get a URL like:
   ```
   https://icna-housing-api.onrender.com
   ```
6. Confirm it works — open this in your browser:
   ```
   https://icna-housing-api.onrender.com/api/health
   ```
   You should see JSON with a status and a town count.

**Copy your actual Render URL.** If Render appended random characters
(e.g. `icna-housing-api-x7k2`), use that exact URL in Part 3.

---

## Part 3 — Connect the two (2 small edits)

The browser blocks a page on `github.io` from calling a different domain unless
that server explicitly allows it. So you need one edit on each side.

### Edit 1 — allow cross-origin requests, in `backend/app.py`

Add this immediately **after** the line where `app = FastAPI(...)` is created:

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # read-only public GET API, no cookies or auth
    allow_methods=["GET"],
    allow_headers=["*"],
)
```

*(Stricter alternative if you prefer: replace `["*"]` with
`["https://adam-k-dot.github.io", "http://127.0.0.1:8000", "null"]`.)*

### Edit 2 — point the frontend at the live API, in `estimator.js`

Find this line near the top:

```javascript
const API_BASE = "http://127.0.0.1:8000";
```

Replace it with this, substituting **your** Render URL:

```javascript
// Use the local backend during development, the deployed one in production.
const IS_LOCAL =
  location.protocol === "file:" ||
  location.hostname === "localhost" ||
  location.hostname === "127.0.0.1";

const API_BASE = IS_LOCAL
  ? "http://127.0.0.1:8000"
  : "https://icna-housing-api.onrender.com";   // <-- your Render URL here

// Free tiers sleep when idle. Nudge the API awake as soon as the page loads
// so it is usually ready by the time someone submits the form.
fetch(API_BASE + "/api/health").catch(() => {});
```

This keeps your local workflow working exactly as before while making the
deployed site hit the deployed API.

Then push:

```bash
git add backend/app.py estimator.js
git commit -m "Enable CORS and point estimator at deployed API"
git push
```

---

## Part 4 — Verify

Open **https://adam-k-dot.github.io/ICNA-designs/** in a private/incognito
window and try the estimator.

- **First request after a quiet period takes about a minute.** Render spins a
  free service down after 15 minutes with no traffic, then cold-starts it on the
  next request. Subsequent requests are fast. The warm-up ping in Edit 2 starts
  that clock as soon as someone opens the page, so it is usually ready by the
  time they submit the form.
- If it fails, press `F12` → **Console** tab and read the error. See below.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Page loads but is unstyled | Pages set to `/docs` instead of `/ (root)` | Redo Part 1 step 3 |
| 404 on the Pages URL | Build not finished, or repo is private | Wait 2 min; Settings → General → make repo **public** |
| `blocked by CORS policy` in console | Edit 1 missing or not deployed | Confirm CORS block is in `app.py`, pushed, and Render redeployed |
| `Mixed Content ... blocked` | API URL starts with `http://` | Must be `https://` — Render provides this automatically |
| Estimator hangs ~1 min then works | Free-tier cold start | Expected. Keep the warm-up ping |
| Render build fails on pandas/numpy | Python version mismatch | `render.yaml` pins 3.12.7; confirm it applied in Render → Environment |
| Render build succeeds, app crashes | Wrong start path | Start command must be `uvicorn backend.app:app --host 0.0.0.0 --port $PORT` |

---

## Render free tier — the limits that actually matter

Confirmed against Render's current docs:

- **512 MB RAM, 0.1 CPU.** Fine here: `li_zhvi.csv` is pre-filtered to Nassau and
  Suffolk, and the fitted registry keeps only six floats per town.
- **Spins down after 15 minutes of no traffic**, ~1 minute to wake.
- **750 free instance-hours per month, per workspace.** One always-on service uses
  about 720, so keep this as your only free service or they will suspend together.
- **Ephemeral filesystem** — anything written at runtime is lost on restart. Not a
  problem: this API only reads a file committed to the repo.

## Plan B — Hugging Face Spaces instead of Render

Use this if Render's cold starts bother you (Spaces has 16GB RAM and stays warm longer).

1. Create a free account at **https://huggingface.co**
2. **New Space** → SDK: **Docker** → Blank → make it **Public**
3. Push this repo to the Space (the included `Dockerfile` handles the rest):
   ```bash
   git remote add space https://huggingface.co/spaces/<your-username>/icna-housing-api
   git push space main
   ```
4. Your API base becomes:
   ```
   https://<your-username>-icna-housing-api.hf.space
   ```
5. Use that URL in Edit 2 instead of the Render one.

---

## Note on a custom domain

`adam-k-dot.github.io/ICNA-designs` is free permanently and satisfies the
"publicly available URL" requirement. A true custom domain
(`icnahousing.com`) cannot be free — registrars charge roughly $10–15/year.
If you buy one, GitHub Pages hosts it at no extra cost: add a `CNAME` file
containing your domain to the repo root, then point these DNS records at GitHub:

```
A     @    185.199.108.153
A     @    185.199.109.153
A     @    185.199.110.153
A     @    185.199.111.153
CNAME www  adam-k-dot.github.io
```

Then Settings → Pages → **Custom domain** → enter it → tick **Enforce HTTPS**.

---

## What is public once you deploy

GitHub Pages serves everything in the repo root, so these become publicly
readable: `CLAUDE.md`, the `.zip` snapshots, and `docs/superpowers/specs/`.
Nothing there is secret, but delete the `.zip` files if you would rather they
not be downloadable:

```bash
git rm li-housing-site*.zip && git commit -m "Remove zip snapshots" && git push
```
