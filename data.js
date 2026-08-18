/* ============================================================
   Long Island Housing Market — shared dataset
   Sources: FHFA All-Transactions House Price Index (county-level,
   annual, base 2000=100); Realtor.com Housing Inventory Core Metrics
   (median listing price, monthly, via FRED); U.S. Census Bureau
   ACS 5-Year Estimates. Full citations on the Sources page.
   ============================================================ */

const LI_DATA = {
  years: [1986, 1990, 1995, 2000, 2005, 2008, 2010, 2015, 2020, 2022, 2024, 2025, 2026],

  // FHFA All-Transactions House Price Index, county level, 2000 = 100
  hpi: {
    nassau:  [60.70, 71.72, 71.15, 100.00, 175.51, 176.85, 158.67, 165.25, 207.51, 247.17, 280.41, 299.95, null],
    suffolk: [62.13, 74.82, 70.26, 100.00, 193.66, 191.72, 169.02, 164.14, 204.37, 256.14, 299.41, 315.65, null],
  },

  // Estimated median sale price ($), derived by scaling the FHFA index to a
  // real anchor point (Realtor.com June 2025 median listing price for each
  // county). 2026 uses the actual Realtor.com June 2026 figure directly.
  // Treat pre-2016 values as index-derived estimates, not verified medians.
  priceEstimate: {
    nassau:  [181900, 215000, 213200, 299700, 526000, 530000, 475600, 495300, 621900, 740800, 840400, 899000, 959250],
    suffolk: [177000, 213100, 200100, 284800, 551600, 546000, 481400, 467500, 582100, 729500, 852700, 899000, 937000],
  },

  anchor: {
    nassau:  { year: 2025, price: 899000, source: "Realtor.com median listing price, June 2025" },
    suffolk: { year: 2025, price: 899000, source: "Realtor.com median listing price, June 2025" },
  },

  acsMedianValue: {
    nassau: 684700,
    suffolk: 578400,
    period: "2020–2024 ACS 5-Year Estimate",
  },

  // Nassau price minus Suffolk price, by year (positive = Nassau costlier)
  gap: [4900, 1900, 13100, 14900, -25600, -16000, -5800, 27800, 39800, 11300, -12300, 0, 22250],
};

/* ============================================================
   Site-wide search index — pages + towns, used by the header
   search box, the homepage hero search, and each county page's
   town filter. This is what makes the site feel like one
   searchable application rather than five separate reports.
   ============================================================ */

const SEARCH_INDEX = [
  { name: "Nassau County", type: "County overview", county: "nassau", href: "nassau.html" },
  { name: "Suffolk County", type: "County overview", county: "suffolk", href: "suffolk.html" },
  { name: "Compare Nassau vs. Suffolk", type: "Comparison", county: "", href: "comparison.html" },
  { name: "Sources & Methodology", type: "Reference", county: "", href: "sources.html" },

  { name: "Hempstead (Town)", type: "Town · Nassau", county: "nassau", href: "nassau.html#hempstead" },
  { name: "Garden City", type: "Village · Nassau", county: "nassau", href: "nassau.html#garden-city" },
  { name: "Great Neck", type: "Village · Nassau", county: "nassau", href: "nassau.html#great-neck" },
  { name: "Levittown", type: "Community · Nassau", county: "nassau", href: "nassau.html#levittown" },
  { name: "Long Beach", type: "City · Nassau", county: "nassau", href: "nassau.html#long-beach" },
  { name: "The Gold Coast", type: "Region · Nassau", county: "nassau", href: "nassau.html#gold-coast" },

  { name: "Huntington", type: "Town · Suffolk", county: "suffolk", href: "suffolk.html#huntington" },
  { name: "Southampton (The Hamptons)", type: "Town · Suffolk", county: "suffolk", href: "suffolk.html#southampton" },
  { name: "Riverhead & the North Fork", type: "Town · Suffolk", county: "suffolk", href: "suffolk.html#riverhead" },
  { name: "Babylon & Islip", type: "Towns · Suffolk", county: "suffolk", href: "suffolk.html#babylon-islip" },
  { name: "Brookhaven", type: "Town · Suffolk", county: "suffolk", href: "suffolk.html#brookhaven" },
];

function searchSite(query) {
  const q = (query || "").trim().toLowerCase();
  if (!q) return [];
  return SEARCH_INDEX.filter((item) => item.name.toLowerCase().includes(q) || item.type.toLowerCase().includes(q)).slice(0, 8);
}

function countyBadgeClass(county) {
  if (county === "nassau") return "county-pill nassau";
  if (county === "suffolk") return "county-pill suffolk";
  return "badge";
}

/* Wires an <input> + a results <div> into a live search-suggest box.
   basePath lets the same index work whether the page lives at the
   site root (index.html -> "") or is itself nassau.html/suffolk.html
   etc. (still ""), kept as a hook for future subdirectory use. */
function initSiteSearch(inputId, suggestId) {
  const input = document.getElementById(inputId);
  const suggest = document.getElementById(suggestId);
  if (!input || !suggest) return;

  function render(results, query) {
    if (!results.length) {
      suggest.innerHTML = query
        ? `<div class="s-empty">No matches for "${query}". Try “Nassau”, “Huntington”, or “compare”.</div>`
        : "";
      suggest.classList.toggle("open", !!query);
      return;
    }
    suggest.innerHTML = results
      .map(
        (r) =>
          `<a href="${r.href}"><span>${r.name}</span><span class="s-county">${r.type}</span></a>`
      )
      .join("");
    suggest.classList.add("open");
  }

  input.addEventListener("input", () => {
    const results = searchSite(input.value);
    render(results, input.value.trim());
  });

  input.addEventListener("focus", () => {
    if (input.value.trim()) render(searchSite(input.value), input.value.trim());
  });

  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      const results = searchSite(input.value);
      if (results.length) window.location.href = results[0].href;
    }
    if (e.key === "Escape") {
      suggest.classList.remove("open");
      input.blur();
    }
  });

  document.addEventListener("click", (e) => {
    if (!suggest.contains(e.target) && e.target !== input) {
      suggest.classList.remove("open");
    }
  });
}

/* ---------- town-card live filter (Nassau/Suffolk pages) ---------- */

function initTownFilter(inputId, gridId, emptyId) {
  const input = document.getElementById(inputId);
  const grid = document.getElementById(gridId);
  if (!input || !grid) return;
  const cards = Array.from(grid.querySelectorAll(".town-card"));
  const emptyEl = emptyId ? document.getElementById(emptyId) : null;

  input.addEventListener("input", () => {
    const q = input.value.trim().toLowerCase();
    let visible = 0;
    cards.forEach((card) => {
      const match = card.textContent.toLowerCase().includes(q);
      card.style.display = match ? "" : "none";
      if (match) visible++;
    });
    if (emptyEl) emptyEl.style.display = visible === 0 ? "block" : "none";
  });
}

/* ---------- sortable data tables ---------- */

function initSortableTable(tableId) {
  const table = document.getElementById(tableId);
  if (!table) return;
  const ths = Array.from(table.querySelectorAll("thead th"));
  ths.forEach((th, colIndex) => {
    th.innerHTML = th.textContent + '<span class="sort-arrow">⇅</span>';
    th.addEventListener("click", () => {
      const tbody = table.querySelector("tbody");
      const rows = Array.from(tbody.querySelectorAll("tr"));
      const asc = th.dataset.dir !== "asc";
      ths.forEach((t) => { t.classList.remove("sorted"); t.dataset.dir = ""; });
      th.classList.add("sorted");
      th.dataset.dir = asc ? "asc" : "desc";
      rows.sort((r1, r2) => {
        const a = r1.children[colIndex].textContent.replace(/−/g, "-").replace(/[^0-9.\-]/g, "");
        const b = r2.children[colIndex].textContent.replace(/−/g, "-").replace(/[^0-9.\-]/g, "");
        const an = parseFloat(a), bn = parseFloat(b);
        let cmp;
        if (!isNaN(an) && !isNaN(bn) && a !== "" && b !== "") {
          cmp = an - bn;
        } else {
          cmp = r1.children[colIndex].textContent.localeCompare(r2.children[colIndex].textContent);
        }
        return asc ? cmp : -cmp;
      });
      rows.forEach((r) => tbody.appendChild(r));
    });
  });
}

/* ============================================================
   "What's your home worth?" estimator — a just-for-fun widget.
   It does NOT look up any real property data. It hashes whatever
   text you type into a deterministic-but-arbitrary number and
   dresses it up as a price, range, confidence %, and comps. Same
   address always gives the same fake answer; that's it.
   ============================================================ */

function hashStr(s) {
  let h = 5381;
  for (let i = 0; i < s.length; i++) {
    h = ((h << 5) + h + s.charCodeAt(i)) >>> 0;
  }
  return h;
}

function estimateHomePrice(address, countyHint) {
  const cleaned = (address || "").trim().toLowerCase() || "long island";
  const h = hashStr(cleaned);
  const county = countyHint || (h % 2 === 0 ? "nassau" : "suffolk");
  const series = LI_DATA.priceEstimate[county];
  const base = series[series.length - 1]; // latest actual figure for that county
  const variance = (h % 480000) - 220000; // roughly -220K .. +260K, deterministic per input
  const value = Math.max(240000, base + variance);
  const rounded = Math.round(value / 1000) * 1000;
  const low = Math.round((rounded * 0.88) / 1000) * 1000;
  const high = Math.round((rounded * 1.12) / 1000) * 1000;
  const confidence = 52 + (h % 33); // 52-84%, purely cosmetic

  const towns = SEARCH_INDEX.filter((t) => t.county === county && t.href.includes("#"));
  const comps = [];
  if (towns.length) {
    for (let i = 0; i < 3; i++) {
      comps.push(towns[(h + i * 7) % towns.length].name);
    }
  }

  return { value: rounded, low, high, confidence, county, comps: Array.from(new Set(comps)) };
}

function initHomeEstimator(addressId, countyId, btnId, loadingId, resultId) {
  const addressEl = document.getElementById(addressId);
  const countyEl = document.getElementById(countyId);
  const btn = document.getElementById(btnId);
  const loading = document.getElementById(loadingId);
  const result = document.getElementById(resultId);
  if (!addressEl || !btn || !result) return;

  function run() {
    result.hidden = true;
    if (loading) loading.hidden = false;
    const address = addressEl.value;
    const countyHint = countyEl ? countyEl.value : "";
    setTimeout(() => {
      const est = estimateHomePrice(address, countyHint);
      if (loading) loading.hidden = true;
      result.hidden = false;
      document.getElementById("estValue").textContent = fmtUSD(est.value);
      document.getElementById("estRange").textContent =
        "Likely range: " + fmtUSD(est.low) + " – " + fmtUSD(est.high);
      document.getElementById("estMeterFill").style.width = est.confidence + "%";
      document.getElementById("estConfidenceText").textContent = est.confidence + "% (made up)";
      const compsEl = document.getElementById("estComps");
      compsEl.innerHTML = est.comps.length
        ? est.comps.map((c) => '<span class="comp-chip">' + c + "</span>").join("")
        : '<span class="comp-chip">No comps generated</span>';
    }, 550);
  }

  btn.addEventListener("click", run);
  addressEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter") run();
  });
}

/* ---------- LI map tooltip wiring ---------- */

function initMapTooltips(mapWrapId, tooltipId) {
  const wrap = document.getElementById(mapWrapId);
  const tooltip = document.getElementById(tooltipId);
  if (!wrap || !tooltip) return;
  const dots = wrap.querySelectorAll(".town-dot, .region");
  dots.forEach((el) => {
    el.addEventListener("mousemove", (e) => {
      const title = el.dataset.title;
      if (!title) return;
      const sub = el.dataset.sub || "";
      const rect = wrap.getBoundingClientRect();
      tooltip.innerHTML = `<div class="tt-title">${title}</div>${sub ? `<div class="tt-sub">${sub}</div>` : ""}`;
      tooltip.style.left = e.clientX - rect.left + "px";
      tooltip.style.top = e.clientY - rect.top + "px";
      tooltip.classList.add("show");
    });
    el.addEventListener("mouseleave", () => tooltip.classList.remove("show"));
    if (el.dataset.href) {
      el.addEventListener("click", () => { window.location.href = el.dataset.href; });
    }
  });
}

/* ---------- formatting helpers ---------- */

function fmtUSD(n, compact) {
  if (n === null || n === undefined) return "—";
  if (compact) {
    if (n >= 1000000) return "$" + (n / 1000000).toFixed(2) + "M";
    return "$" + Math.round(n / 1000) + "K";
  }
  return "$" + n.toLocaleString("en-US");
}

function pctChange(a, b) {
  if (!a || !b) return null;
  return ((b - a) / a) * 100;
}

/* ---------- chart renderer (Chart.js) ----------
   Follows dataviz mark specs: 2px lines, >=8px markers, hairline
   gridlines, legend for 2+ series, tooltip on hover, no dual axis. */

function renderLineChart(canvasId, series, opts) {
  opts = opts || {};
  const ctx = document.getElementById(canvasId).getContext("2d");
  const datasets = series.map((s) => ({
    label: s.label,
    data: s.data,
    borderColor: s.color,
    backgroundColor: s.color,
    borderWidth: 2,
    pointRadius: 4,
    pointHoverRadius: 6,
    pointBackgroundColor: "#ffffff",
    pointBorderColor: s.color,
    pointBorderWidth: 2,
    tension: 0.15,
    spanGaps: true,
    fill: false,
  }));

  return new Chart(ctx, {
    type: "line",
    data: { labels: LI_DATA.years, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: series.length > 1, position: "top", align: "start",
          labels: { color: "#4b5d52", font: { size: 12, weight: "600" }, boxWidth: 12, boxHeight: 12, usePointStyle: true, pointStyle: "rectRounded" } },
        tooltip: {
          backgroundColor: "#12261a",
          titleColor: "#ffffff",
          bodyColor: "#e6f4ea",
          padding: 10,
          borderColor: "rgba(255,255,255,0.1)",
          borderWidth: 1,
          callbacks: {
            label: function (c) {
              return c.dataset.label + ": " + fmtUSD(c.parsed.y);
            },
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: "#7c8c81", font: { size: 11 } },
        },
        y: {
          grid: { color: "#e3eee3" },
          border: { display: false },
          ticks: {
            color: "#7c8c81",
            font: { size: 11 },
            callback: function (v) { return fmtUSD(v, true); },
          },
          beginAtZero: opts.beginAtZero !== false,
        },
      },
    },
  });
}

/* ---------- diverging bar (Nassau − Suffolk gap) ---------- */

function renderGapChart(canvasId, data, colorPos, colorNeg) {
  const ctx = document.getElementById(canvasId).getContext("2d");
  const colors = data.map((v) => (v >= 0 ? colorPos : colorNeg));
  return new Chart(ctx, {
    type: "bar",
    data: {
      labels: LI_DATA.years,
      datasets: [
        {
          label: "Nassau minus Suffolk",
          data: data,
          backgroundColor: colors,
          borderRadius: 4,
          maxBarThickness: 24,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: "#12261a",
          titleColor: "#ffffff",
          bodyColor: "#e6f4ea",
          padding: 10,
          callbacks: {
            label: function (c) {
              const v = c.parsed.y;
              const who = v >= 0 ? "Nassau costlier by " : "Suffolk costlier by ";
              return who + fmtUSD(Math.abs(v));
            },
          },
        },
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: "#7c8c81", font: { size: 11 } } },
        y: {
          grid: { color: "#e3eee3" },
          border: { display: false },
          ticks: { color: "#7c8c81", font: { size: 11 }, callback: (v) => fmtUSD(v, true) },
        },
      },
    },
  });
}

function toggleTable(id, btn) {
  const el = document.getElementById(id);
  el.classList.toggle("open");
  btn.textContent = el.classList.contains("open") ? "Hide data table" : "View data table";
}
