/* ============================================================
   Home-value estimator — talks to the local FastAPI backend.

   Replaces the previous widget, which hashed whatever text you
   typed into an arbitrary number. Every figure shown here comes
   from a regression fit to real Zillow ZHVI data; when the data
   can't support an estimate, we say so instead of inventing one.
   ============================================================ */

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

const OFFLINE_MESSAGE =
  "Live estimates require the local API. Start it with " +
  "<code>uvicorn backend.app:app --port 8000</code> — see " +
  "<code>backend/README.md</code>.";

async function fetchJSON(path) {
  const response = await fetch(API_BASE + path);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(body.detail || body.error || "Request failed");
    error.status = response.status;
    error.body = body;
    throw error;
  }
  return body;
}

/* Minimal HTML-escaping for API-supplied values interpolated into a string
   that is later assigned via innerHTML. Nothing here is reachable through the
   UI today (values come from a committed CSV and a <select>), but escaping
   keeps that true even if the data changes. */
function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/* Human-readable message for each documented API error. */
function messageForError(err) {
  if (err.status === 409) {
    // Unreachable through the UI: towns below the observation threshold are
    // rendered as disabled <option>s, so the form can never submit one. Kept
    // as defense-in-depth in case that ever changes.
    return (
      "<strong>Not enough data.</strong> " +
      escapeHtml(err.body.town) +
      " has only " +
      escapeHtml(err.body.observations) +
      " months of recorded values; " +
      escapeHtml(err.body.required) +
      " are needed to fit a model. Rather than show you a number the data " +
      "can't support, we show you this."
    );
  }
  if (err.status === 404) {
    const hints = (err.body.suggestions || []).map(escapeHtml).join(", ");
    return "Town not found." + (hints ? " Did you mean: " + hints + "?" : "");
  }
  if (err.status === 400) {
    return err.body.detail || "That year is outside the supported range.";
  }
  if (err.status !== undefined) {
    // A recognized HTTP response, but not one of the documented error
    // shapes above (e.g. a 500 from a missing dataset file). The API is
    // clearly reachable, so don't tell the user it's offline.
    return (
      "The API responded with an error (" +
      err.status +
      "). Check the terminal running uvicorn."
    );
  }
  return null; // fetch itself failed (no response at all) — genuinely offline
}

function initEstimator(config) {
  const townSelect = document.getElementById(config.townSelect);
  const yearInput = document.getElementById(config.yearInput);
  const button = document.getElementById(config.button);
  const loading = document.getElementById(config.loading);
  const errorBox = document.getElementById(config.error);
  const result = document.getElementById(config.result);
  if (!townSelect || !button || !result) return;

  let townsLoaded = false;
  let requestToken = 0;

  function showError(html) {
    result.hidden = true;
    loading.hidden = true;
    errorBox.innerHTML = html;
    errorBox.hidden = false;
  }

  /* Populate the dropdown. Towns without enough data are listed but
     disabled, so the site is honest about its coverage instead of
     pretending they don't exist. */
  async function loadTowns() {
    try {
      const data = await fetchJSON("/api/towns");
      data.towns.forEach((t) => {
        const option = document.createElement("option");
        option.value = t.town;
        option.textContent = t.town + " (" + t.county + ")";
        if (!t.modelable) {
          option.disabled = true;
          option.textContent += " — Zillow coverage began 2023";
        }
        townSelect.appendChild(option);
      });
      townsLoaded = true;
    } catch (err) {
      button.disabled = true;
      showError(OFFLINE_MESSAGE);
    }
  }

  async function run() {
    const town = townSelect.value;
    if (!town) {
      showError("Pick a town first.");
      return;
    }
    if (!yearInput.value) {
      showError("Enter a year between 2012 and 2035.");
      return;
    }
    result.hidden = true;
    errorBox.hidden = true;
    loading.hidden = false;

    // Request token so a late response can't overwrite a newer one if the
    // user changes the town/year and re-submits before this one resolves.
    const token = ++requestToken;
    button.disabled = true;

    try {
      const data = await fetchJSON(
        "/api/estimate?town=" +
          encodeURIComponent(town) +
          "&year=" +
          encodeURIComponent(yearInput.value)
      );
      if (token !== requestToken) return; // superseded by a newer request
      render(data);
    } catch (err) {
      if (token !== requestToken) return; // superseded by a newer request
      showError(messageForError(err) || OFFLINE_MESSAGE);
    } finally {
      // Only re-enable if this is still the latest request, and only if the
      // town list actually loaded — if it never loaded, the button should
      // stay disabled (loadTowns() already disabled it for that reason).
      if (token === requestToken && townsLoaded) {
        button.disabled = false;
      }
    }
  }

  function render(data) {
    loading.hidden = true;
    errorBox.hidden = true;
    result.hidden = false;

    document.getElementById("estValue").textContent = fmtUSD(data.estimate);
    document.getElementById("estRange").textContent =
      "95% prediction interval: " +
      fmtUSD(data.interval.low) +
      " – " +
      fmtUSD(data.interval.high);

    // The meter now means something: it's the model's R² for this town.
    const fitPercent = Math.round(data.r_squared * 100);
    document.getElementById("estMeterFill").style.width = fitPercent + "%";
    document.getElementById("estConfidenceText").textContent =
      "R² = " + data.r_squared.toFixed(3);

    const facts = [
      (data.annual_appreciation * 100).toFixed(2) + "%/yr appreciation",
      data.observations + " monthly observations",
      data.data_range,
      data.extrapolated ? "Forecast — beyond observed data" : "Within observed range",
    ];
    document.getElementById("estComps").innerHTML = facts
      .map((f) => '<span class="comp-chip">' + f + "</span>")
      .join("");
  }

  button.addEventListener("click", run);
  yearInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") run();
  });

  loadTowns();
}
