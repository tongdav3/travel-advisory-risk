// Travel warnings vs. measured risk: static site (data and chart templates built by
// travel_risk.viz.site; charts drawn with Plotly.js).
(async function () {
  const D = await (await fetch("assets/data.json?v=" + (window.DATA_VERSION || ""))).json();
  const O = D.overview;
  const ISSUERS = [["canada", "Canada"], ["us", "US"], ["uk", "UK"]];
  const CATS = ["road", "violence", "terrorism_conflict", "drowning", "disaster"];
  const CAT_TEXT = D.category_text;
  const PAL = {
    light: { series: ["#3f6fb5", "#c4683a", "#23907a", "#c19a2a", "#a8579a"], inside: ["#fff", "#fff", "#fff", "#1f2328", "#fff"],
             text: "#1f2328", muted: "#6a6f76", grid: "#ecebe7", axis: "#c9c6bf", surface: "#ffffff", bg: "#f7f6f3",
             ocean: "#eef0f1", land: "#c9c5bd", border: "#ffffff", graticule: "#dfe3e6",
             less: "#2f5d99", more: "#b0473a", mid: "#ebe8e2", lv: ["#e7e3da", "#dcc3a5", "#c58a62", "#9b4434"] },
    dark: { series: ["#5f8fd8", "#d4773f", "#2ea386", "#b8942e", "#bb69ad"], inside: ["#fff", "#fff", "#fff", "#1a1d21", "#fff"],
            text: "#e6e6e3", muted: "#9aa0a6", grid: "#2a2e33", axis: "#3d4248", surface: "#1a1d21", bg: "#121416",
            ocean: "#161a1f", land: "#0d0f11", border: "#121416", graticule: "#22272d",
            less: "#6f9bd6", more: "#d6705e", mid: "#2c2f33", lv: ["#3a3e44", "#6e5a45", "#a5673f", "#c95b45"] },
  };
  const LEVEL_GENERIC = ["Normal precautions", "Extra caution or partial warnings", "Avoid non-essential travel / reconsider", "Do not travel"];
  const FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif';
  const CONFIG = { displayModeBar: false, responsive: true, scrollZoom: false };
  const REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const copy = (o) => JSON.parse(JSON.stringify(o));
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = (v) => Math.round(v * 100) + "%";
  const fmt = (v, nd = 2) => (v === null || v === undefined ? "-" : Number(v).toFixed(nd));
  const signed = (v) => (v === null || v === undefined ? "-" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(Number(v)).toFixed(2));
  const C = D.countries;
  const NAME = Object.fromEntries(D.order.map(([c, n]) => [c, n]));
  const ISO = Object.fromEntries(D.order.map(([c, n]) => [n.toLowerCase(), c]));
  const GAP = {};                                   // issuer -> iso -> [gap, agrees, flagged]
  for (const [k, rows] of Object.entries(D.leaderboards)) GAP[k] = Object.fromEntries(rows.map((r) => [r[0], r.slice(1)]));
  const CAV = D.caveats;

  // ------------------------------------------------------------------ theme
  const themeSel = $("theme");
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  themeSel.value = localStorage.getItem("theme") || "auto";
  const mode = () => (themeSel.value === "auto" ? (media.matches ? "dark" : "light") : themeSel.value);
  const P = () => PAL[mode()];
  const T = () => D.templates[mode()];
  function applyTheme() {
    if (themeSel.value === "auto") delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = themeSel.value;
  }
  themeSel.addEventListener("change", () => { localStorage.setItem("theme", themeSel.value); applyTheme(); render(true); });
  media.addEventListener("change", () => { if (themeSel.value === "auto") render(true); });
  applyTheme();

  function layout(extra = {}) {
    const p = P();
    const axis = { gridcolor: p.grid, linecolor: p.axis, zerolinecolor: p.axis, tickfont: { color: p.muted, size: 12 }, automargin: true };
    return Object.assign({
      paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { family: FONT, color: p.text, size: 13 },
      margin: { l: 10, r: 20, t: 10, b: 30 }, showlegend: false, hoverlabel: { font: { family: FONT, color: p.text }, bgcolor: p.surface, bordercolor: p.axis },
      xaxis: Object.assign({}, axis), yaxis: Object.assign({}, axis),
    }, extra);
  }
  const plot = (id, fig) => Plotly.react($(id), fig.data, fig.layout, CONFIG);
  function surfaceTemplate(fig) {           // templates from Python carry a white/dark card surface
    fig.layout.paper_bgcolor = "rgba(0,0,0,0)"; fig.layout.plot_bgcolor = "rgba(0,0,0,0)";
    return fig;
  }
  const badge = (lv) => `<span class="badge ${lv === null || lv === undefined ? "lna" : "l" + lv}">${lv === null || lv === undefined ? "–" : lv}</span>`;

  // ------------------------------------------------------------------ routing
  const PAGES = ["home", "profile", "leaderboard", "kinds", "methodology", "sources"];
  let page = "home";
  let iso = "VNM";
  function route() {
    const [p, code] = location.hash.replace(/^#/, "").split("/");
    if (p === "explore" || p === "country") page = "profile";
    else page = PAGES.includes(p) ? p : "home";
    if (code && C[code]) iso = code;
    document.querySelectorAll(".page").forEach((s) => { s.hidden = s.id !== page; });
    document.querySelectorAll(".links a").forEach((a) => (a.dataset.tab === page ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    window.scrollTo(0, 0);
    render();
  }
  window.addEventListener("hashchange", route);
  const openProfile = (code) => { location.hash = "#profile/" + code; };

  // ------------------------------------------------------------------ search
  $("country-list").innerHTML = D.order.map(([, n]) => `<option value="${esc(n)}">`).join("");
  const lookup = (input) => ISO[input.value.trim().toLowerCase()];

  // ================================================================== GLOBE
  const gEl = $("globe");
  let gMode = "gap";
  let selected = null;
  let rot = { lon: -20, lat: 18 };
  let spinning = !REDUCED, paused = false, timer = null;

  function globeFigure() {
    const p = P();
    const isos = D.order.map(([c]) => c);
    let z, scale, zmin, zmax;
    if (gMode === "gap") {
      z = isos.map((c) => (GAP.all[c] ? Math.max(-2, Math.min(2, GAP.all[c][0])) : null));
      scale = [[0, p.less], [0.5, p.mid], [1, p.more]]; zmin = -2; zmax = 2;
    } else {
      z = isos.map((c) => C[c].levels[gMode]);
      const l = p.lv;
      scale = [[0, l[0]], [0.25, l[0]], [0.25, l[1]], [0.5, l[1]], [0.5, l[2]], [0.75, l[2]], [0.75, l[3]], [1, l[3]]]; zmin = -0.5; zmax = 3.5;
    }
    const keep = isos.map((c, i) => z[i] !== null && z[i] !== undefined);
    const loc = isos.filter((_, i) => keep[i]);
    const cd = loc.map((c) => {
      const lv = ISSUERS.map(([k]) => (C[c].levels[k] ?? "–")).join(" / ");
      const g = GAP.all[c] ? `Gap vs. data: ${signed(GAP.all[c][0])}` : "Not enough data to judge the gap";
      return [C[c].name, lv, g];
    });
    return {
      data: [{
        type: "choropleth", locations: loc, z: z.filter((_, i) => keep[i]), customdata: cd,
        colorscale: scale, zmin, zmax, showscale: false, marker: { line: { color: p.border, width: 0.5 } },
        hovertemplate: "<b>%{customdata[0]}</b><br>Levels, Canada / US / UK: %{customdata[1]}<br>%{customdata[2]}<extra></extra>",
      }],
      layout: {
        paper_bgcolor: "rgba(0,0,0,0)", margin: { l: 0, r: 0, t: 0, b: 0 }, dragmode: "pan",
        font: { family: FONT, color: p.text }, hoverlabel: { font: { family: FONT, color: p.text }, bgcolor: p.surface, bordercolor: p.axis },
        geo: {
          projection: { type: "orthographic", rotation: { lon: rot.lon, lat: rot.lat } },
          showocean: true, oceancolor: p.ocean, showland: true, landcolor: p.land, showcountries: true,
          countrycolor: p.border, countrywidth: 0.5, showcoastlines: false, showframe: false, bgcolor: "rgba(0,0,0,0)",
          lonaxis: { showgrid: true, gridcolor: p.graticule, gridwidth: 0.5, dtick: 30 },
          lataxis: { showgrid: true, gridcolor: p.graticule, gridwidth: 0.5, dtick: 30 },
        },
      },
    };
  }
  function drawGlobe() {
    return plot("globe", globeFigure()).then(() => {
      gEl.removeAllListeners?.("plotly_hover"); gEl.removeAllListeners?.("plotly_unhover");
      gEl.removeAllListeners?.("plotly_click"); gEl.removeAllListeners?.("plotly_relayout");
      gEl.on("plotly_hover", (e) => panel(e.points[0].location));
      gEl.on("plotly_unhover", () => panel(selected));
      gEl.on("plotly_click", (e) => { if (!dragged) select(e.points[0].location, false); });
      gEl.on("plotly_relayout", (e) => {
        if (e["geo.projection.rotation.lon"] !== undefined) rot.lon = e["geo.projection.rotation.lon"];
        if (e["geo.projection.rotation.lat"] !== undefined) rot.lat = e["geo.projection.rotation.lat"];
        if (e["geo.projection.rotation"]) { rot = Object.assign(rot, e["geo.projection.rotation"]); }
      });
    });
  }
  function legend() {
    const p = P();
    if (gMode === "gap") {
      $("globe-legend").innerHTML = `<span>Warned less</span><span class="ramp" style="background:linear-gradient(90deg, ${p.less}, ${p.mid}, ${p.more})"></span><span>Warned more than the data suggest</span><span><i class="sw" style="background:${p.land}"></i>not rated by all three, or too little data</span>`;
    } else {
      $("globe-legend").innerHTML = [0, 1, 2, 3].map((l) => `<span><i class="sw" style="background:${p.lv[l]}"></i>${l} ${esc(LEVEL_GENERIC[l])}</span>`).join("")
        + `<span><i class="sw" style="background:${p.land}"></i>not rated by all three</span>`;
    }
  }
  function spinStep() {
    if (!spinning || paused || page !== "home") return;
    rot.lon = ((rot.lon + 180 + 0.35) % 360) - 180;
    Plotly.relayout(gEl, { "geo.projection.rotation.lon": rot.lon });
  }
  function startSpin() { if (!timer && spinning) timer = setInterval(spinStep, 60); }
  function stopSpin() { spinning = false; clearInterval(timer); timer = null; }
  gEl.addEventListener("mouseenter", () => { paused = true; });
  gEl.addEventListener("mouseleave", () => { paused = false; });
  let downAt = null, dragged = false;
  gEl.addEventListener("pointerdown", (e) => { stopSpin(); downAt = [e.clientX, e.clientY]; dragged = false; });
  gEl.addEventListener("pointermove", (e) => { if (downAt && Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 5) dragged = true; });
  gEl.addEventListener("pointerup", () => { downAt = null; setTimeout(() => { dragged = false; }, 50); });
  new IntersectionObserver((es) => { paused = !es[0].isIntersecting; }, { threshold: 0.1 }).observe(gEl);

  function flyTo(code) {
    const ll = D.coords[code];
    if (!ll) return;
    const from = { ...rot }, to = { lon: ll[1], lat: Math.max(-50, Math.min(50, ll[0])) };
    let dLon = ((to.lon - from.lon + 540) % 360) - 180;
    const t0 = performance.now(), dur = REDUCED ? 0 : 900;
    const step = (t) => {
      const k = dur ? Math.min(1, (t - t0) / dur) : 1, e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      rot = { lon: from.lon + dLon * e, lat: from.lat + (to.lat - from.lat) * e };
      Plotly.relayout(gEl, { "geo.projection.rotation.lon": rot.lon, "geo.projection.rotation.lat": rot.lat });
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  function select(code, fly = true) {
    if (!C[code]) return;
    selected = code; stopSpin(); panel(code);
    if (fly) flyTo(code);
  }
  $("globe-search").addEventListener("change", (e) => { const c = lookup(e.target); if (c) { select(c); e.target.value = ""; } });
  document.querySelectorAll("#globe-mode button").forEach((b) => b.addEventListener("click", () => {
    gMode = b.dataset.mode;
    document.querySelectorAll("#globe-mode button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    drawGlobe(); legend();
  }));

  // The panel shows one line: for over-warning, the outside risk that may explain it; for
  // under-warning, what the measured data show (the profile lists every caveat).
  function firstCaveat(code) {
    const cv = CAV[code];
    if (!cv) return "";
    const over = cv.gaps.some((g) => g.dir === "more");
    const line = over ? (cv.outside[0] || cv.context[0]) : (cv.context[0] || cv.outside[0]);
    return line ? (line.startsWith("<b>") ? line : esc(line)) : "";
  }
  function panel(code) {
    const el = $("panel");
    if (!code || !C[code]) {
      el.innerHTML = `<p class="eyebrow">Select a country</p><h2>Turn the globe</h2>
        <p class="sub">Hover over a country to see its three warning levels and how they compare with
        the measured dangers. Click to keep it here.</p>
        <p class="empty">Try ${["VNM", "BLR", "MEX", "KWT"].map((c) => `<a href="#home" data-sel="${c}">${esc(NAME[c])}</a>`).join(", ")}.</p>`;
      el.querySelectorAll("[data-sel]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); select(a.dataset.sel); }));
      return;
    }
    const c = C[code];
    const rows = ISSUERS.map(([k, n]) => `<div class="lv-row"><span class="who">${n}</span>${badge(c.levels[k])}<span>${esc(c.level_text[k])}</span></div>`).join("");
    const gaps = ISSUERS.map(([k, n]) => {
      const g = GAP[k][code];
      return g ? `${n} <b style="color:var(--${g[0] > 0 ? "more" : "less"})">${signed(g[0])}</b>` : `${n} –`;
    }).join(" · ");
    const why = firstCaveat(code);
    el.innerHTML = `<p class="eyebrow">${code === selected ? "Selected" : "Country"}</p><h2>${esc(c.name)}</h2>
      <p class="sub">${esc(c.region || "")}${c.archetype ? " · " + esc(c.archetype) : ""}</p>
      <div class="levels">${rows}</div>
      <p class="gap-line">Gap vs. data: ${gaps}</p>
      ${why ? `<p class="why">${why}</p>` : ""}
      <p><a href="#profile/${code}">Open the full profile</a></p>`;
  }

  // ================================================================== HOME: findings
  $("n-everyday").textContent = pct(O.everyday_deaths);
  $("n-terror").textContent = pct(O.terror_deaths);
  $("n-match").textContent = O.lineup.find((r) => r.label === "Political instability").mean.toFixed(2);
  $("n-agree").textContent = pct(O.agree.canada_us);
  $("f1-text").textContent = `In the ${O.n_places_mix} countries all three governments cover, road crashes and drowning account for ${pct(O.everyday_deaths)} of US citizens' deaths abroad from the five causes compared, yet only ${pct(O.everyday_text.canada)} of Canada's warning text, ${pct(O.everyday_text.uk)} of the UK's and ${pct(O.everyday_text.us)} of the US's. Terrorism and conflict, ${pct(O.terror_deaths)} of those deaths, fill ${pct(Math.min(...Object.values(O.terror_text)))} to ${pct(Math.max(...Object.values(O.terror_text)))} of the text.`;
  $("f4-text").textContent = `Canada and the US give the same level in ${pct(O.agree.canada_us)} of places; Canada and the UK in ${pct(O.agree.canada_uk)}; the US and the UK in ${pct(O.agree.us_uk)}. All three agree in ${pct(O.agree.all_three)}. When the UK differs it is almost always lower, partly because its scale has no general "extra caution" level and counts any partial warning as level 1.`;

  function spotlight(el, k) {
    Plotly.restyle(el, { opacity: el.data.map((_, i) => (k === null || i === k ? 1 : 0.2)) });
  }
  function drawFindings() {
    const p = P();
    const rows = [["How Americans died", O.deaths], ["Canada's warnings", O.text.canada], ["US warnings", O.text.us], ["UK warnings", O.text.uk]];
    const mix = {
      data: CATS.map((cat, i) => ({
        type: "bar", orientation: "h", name: CAT_TEXT[cat], y: rows.map((r) => r[0]), x: rows.map((r) => r[1][cat] ?? 0),
        marker: { color: p.series[i], line: { width: 1.5, color: p.bg } },
        text: rows.map((r) => ((r[1][cat] ?? 0) >= 0.06 ? pct(r[1][cat]) : "")), textposition: "inside", insidetextanchor: "middle",
        textfont: { color: p.inside[i], size: 12 }, hovertemplate: `<b>%{y}</b><br>${CAT_TEXT[cat]}: %{x:.0%}<extra></extra>`,
      })),
      layout: layout({ barmode: "stack", bargap: 0.38, xaxis: Object.assign(layout().xaxis, { range: [0, 1], tickformat: ".0%", showgrid: false }),
        yaxis: Object.assign(layout().yaxis, { autorange: "reversed", showline: false }) }),
    };
    const mixEl = $("ov-mix");
    plot("ov-mix", mix).then(() => {
      mixEl.removeAllListeners?.("plotly_hover"); mixEl.removeAllListeners?.("plotly_unhover");
      mixEl.on("plotly_hover", (e) => spotlight(mixEl, e.points[0].curveNumber));
      mixEl.on("plotly_unhover", () => spotlight(mixEl, null));
    });
    $("mix-keys").innerHTML = CATS.map((c, i) => `<button class="key" data-i="${i}" style="--c:${p.series[i]}"><i></i>${esc(CAT_TEXT[c])}</button>`).join("");
    $("mix-keys").querySelectorAll(".key").forEach((b) => {
      ["mouseenter", "focus"].forEach((ev) => b.addEventListener(ev, () => spotlight(mixEl, +b.dataset.i)));
      ["mouseleave", "blur"].forEach((ev) => b.addEventListener(ev, () => spotlight(mixEl, null)));
    });

    const L = O.lineup.slice().sort((a, b) => b.mean - a.mean);
    const politics = new Set(["Political instability", "Authoritarian rule", "War and conflict deaths"]);
    const lineup = {
      data: [{ type: "bar", orientation: "h", y: L.map((r) => r.label), x: L.map((r) => r.mean),
               marker: { color: L.map((r) => (politics.has(r.label) ? p.series[0] : p.axis)) },
               text: L.map((r) => r.mean.toFixed(2)), textposition: "outside", cliponaxis: false, textfont: { color: p.text, size: 13 },
               customdata: L.map((r) => [r.canada.toFixed(2), r.us.toFixed(2), r.uk.toFixed(2)]),
               hovertemplate: "<b>%{y}</b><br>Canada %{customdata[0]} · US %{customdata[1]} · UK %{customdata[2]}<extra></extra>" }],
      layout: layout({ bargap: 0.45, xaxis: Object.assign(layout().xaxis, { range: [0, 0.85], showgrid: false, showticklabels: false, zeroline: false }),
        yaxis: Object.assign(layout().yaxis, { autorange: "reversed", showline: false, tickfont: { color: p.text, size: 13 } }), margin: { l: 10, r: 40, t: 10, b: 10 } }),
    };
    const luEl = $("ov-lineup");
    plot("ov-lineup", lineup).then(() => {
      luEl.removeAllListeners?.("plotly_hover"); luEl.removeAllListeners?.("plotly_unhover");
      luEl.on("plotly_hover", (e) => Plotly.restyle(luEl, { "marker.opacity": [L.map((_, i) => (i === e.points[0].pointIndex ? 1 : 0.35))] }));
      luEl.on("plotly_unhover", () => Plotly.restyle(luEl, { "marker.opacity": 1 }));
    });

    const order = ["Low risk", "Middling", "Road danger + high perceived", "Violent crime + high perceived", "Armed conflict + high perceived"];
    const short = { "Low risk": "Low risk", "Middling": "Middling", "Road danger + high perceived": "Road danger", "Violent crime + high perceived": "Violent crime", "Armed conflict + high perceived": "Armed conflict" };
    const at = Object.fromEntries(D.archetype_table.map((r) => [r[0], r]));
    plot("ov-kinds", {
      data: ISSUERS.map(([, name], j) => ({ type: "bar", name, x: order.map((a) => short[a]), y: order.map((a) => at[a][1 + j]),
        marker: { color: p.series[j], line: { width: 1.5, color: p.bg } },
        hovertemplate: `<b>${name}</b> · %{x}<br>average level %{y:.2f}<extra></extra>` })),
      layout: layout({ barmode: "group", bargap: 0.3, bargroupgap: 0.05, showlegend: true,
        legend: { orientation: "h", x: 0, y: 1.1, font: { color: p.muted } }, margin: { l: 10, r: 10, t: 30, b: 30 },
        yaxis: Object.assign(layout().yaxis, { range: [0, 3], tickvals: [0, 1, 2, 3], showgrid: true, title: { text: "Average level (0-3)", font: { color: p.muted, size: 12 } } }),
        xaxis: Object.assign(layout().xaxis, { showgrid: false }) }),
    });

    plot("ov-agree", {
      data: [{ type: "bar", orientation: "h", y: ISSUERS.map(([, n]) => n), x: ISSUERS.map(([k]) => O.mean_level[k]),
               marker: { color: ISSUERS.map((_, j) => p.series[j]) }, text: ISSUERS.map(([k]) => O.mean_level[k].toFixed(2)),
               textposition: "outside", cliponaxis: false, textfont: { color: p.text }, hovertemplate: "<b>%{y}</b><br>average level %{x:.2f}<extra></extra>" }],
      layout: layout({ bargap: 0.45, xaxis: Object.assign(layout().xaxis, { range: [0, 1.2], showgrid: false, title: { text: "Average warning level across 209 places (0-3)", font: { color: p.muted, size: 12 } } }),
        yaxis: Object.assign(layout().yaxis, { autorange: "reversed", showline: false, tickfont: { color: p.text, size: 13 } }), margin: { l: 10, r: 40, t: 10, b: 40 } }),
    });
  }

  // ================================================================== leaderboards
  function boardHtml(issuer, n, link = true) {
    const rows = D.leaderboards[issuer];
    const list = (items, dir) => items.map((r, i) => {
      const [code, gap, agrees, flag] = r;
      const cv = CAV[code] && (CAV[code].outside.length > 0);
      const marks = (cv ? `<i class="mk caveat" title="${esc((CAV[code].outside[0] || "").replace(/<[^>]+>/g, ""))}">i</i>` : "")
        + (!agrees ? '<i class="mk unsure" title="A second model disagrees">?</i>' : "")
        + ((issuer === "all" ? flag > 0 : flag) ? '<i class="mk flag" title="Statistically flagged">!</i>' : "");
      const w = Math.min(Math.abs(gap) / 2.4, 1) * 100;
      return `<li><a href="#profile/${code}"><span class="rk">${i + 1}</span><span class="nm">${esc(NAME[code])}${marks}</span>` +
        `<span><span class="bar" style="display:block;width:${w}%;background:var(--${dir})"></span></span><span class="gv ${dir}">${signed(gap)}</span></a></li>`;
    }).join("");
    const more = rows.filter((r) => r[1] > 0).slice(0, n);
    const less = rows.filter((r) => r[1] < 0).slice(-n).reverse();
    return `<div><h3 class="more">Warned more than the data suggest</h3><ol>${list(more, "more")}</ol></div>` +
           `<div><h3 class="less">Warned less than the data suggest</h3><ol>${list(less, "less")}</ol></div>`;
  }
  let bIssuer = "all", bN = 15;
  function drawBoard() { $("board").innerHTML = boardHtml(bIssuer, bN); }
  document.querySelectorAll("#board-issuer button").forEach((b) => b.addEventListener("click", () => {
    bIssuer = b.dataset.issuer; document.querySelectorAll("#board-issuer button").forEach((x) => x.setAttribute("aria-pressed", String(x === b))); drawBoard();
  }));
  document.querySelectorAll("#board-n button").forEach((b) => b.addEventListener("click", () => {
    bN = +b.dataset.n; document.querySelectorAll("#board-n button").forEach((x) => x.setAttribute("aria-pressed", String(x === b))); drawBoard();
  }));
  let sortKey = "all", sortDir = -1;
  function drawTable() {
    const q = $("table-search").value.trim().toLowerCase();
    const rows = D.leaderboards.all.map((r) => r[0]).filter((c) => !q || NAME[c].toLowerCase().includes(q));
    const val = (c, k) => (k === "name" ? NAME[c] : (GAP[k][c] ? GAP[k][c][0] : -99));
    rows.sort((a, b) => (sortKey === "name" ? NAME[a].localeCompare(NAME[b]) * -sortDir : (val(a, sortKey) - val(b, sortKey)) * sortDir));
    const cell = (c, k) => { const g = GAP[k][c]; return g ? `<td class="num ${g[0] > 0.5 ? "more" : g[0] < -0.5 ? "less" : ""}">${signed(g[0])}</td>` : '<td class="num">–</td>'; };
    const head = [["name", "Place"], ["canada", "Canada gap"], ["us", "US gap"], ["uk", "UK gap"], ["all", "Average"]]
      .map(([k, t]) => `<th class="sortable ${k === "name" ? "" : "num"}" data-k="${k}">${t}${sortKey === k ? (sortDir < 0 ? " ↓" : " ↑") : ""}</th>`).join("");
    $("all-table").innerHTML = `<thead><tr>${head}<th class="num">Levels CA / US / UK</th><th>Notes</th></tr></thead><tbody>` + rows.map((c) => {
      const lv = ISSUERS.map(([k]) => C[c].levels[k] ?? "–").join(" / ");
      const n = CAV[c] ? CAV[c].outside.length : 0;
      return `<tr><td><a href="#profile/${c}">${esc(NAME[c])}</a></td>${cell(c, "canada")}${cell(c, "us")}${cell(c, "uk")}${cell(c, "all")}<td class="num">${lv}</td>` +
        `<td>${n ? `${n} possible explanation${n > 1 ? "s" : ""}` : ""}</td></tr>`;
    }).join("") + "</tbody>";
    $("all-table").querySelectorAll("th.sortable").forEach((th) => th.addEventListener("click", () => {
      if (sortKey === th.dataset.k) sortDir = -sortDir; else { sortKey = th.dataset.k; sortDir = th.dataset.k === "name" ? 1 : -1; }
      drawTable();
    }));
  }
  $("table-search").addEventListener("input", drawTable);

  // ================================================================== profile
  const sel = $("country-select");
  D.order.forEach(([code, name]) => sel.add(new Option(name, code)));
  sel.addEventListener("change", () => openProfile(sel.value));
  $("profile-search").addEventListener("change", (e) => { const c = lookup(e.target); if (c) { e.target.value = ""; openProfile(c); } });
  const TRANSITION = REDUCED ? undefined : { duration: 450, easing: "cubic-in-out" };

  function drawWhy(code) {
    const cv = CAV[code];
    const el = $("why");
    if (!cv) {
      el.innerHTML = `<h2>Is there a gap?</h2><p>Each government's level is within half a level of what the measured dangers support${GAP.all[code] ? "" : " (or there is too little data to judge)"}.</p>`;
      return;
    }
    const chips = cv.gaps.map((g) => `<span class="gapchip ${g.dir}">${{ canada: "Canada", us: "US", uk: "UK" }[g.issuer]}: warned ${g.dir} (${signed(g.resid)} levels)</span>`).join("");
    el.innerHTML = `<h2>Why the gap may exist</h2><div class="gapchips">${chips}</div>` +
      (cv.outside.length ? `<h3>Risks or factors outside this analysis</h3><ul>${cv.outside.map((x) => `<li>${x}</li>`).join("")}</ul>`
                         : `<p class="note">No risk outside this analysis clearly explains the gap.</p>`) +
      (cv.context.length ? `<h3>What the measured data show</h3><ul>${cv.context.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "") +
      `<p class="note">These notes are drawn from the data (US risk tags, World Bank governance scores, regional advisories, model checks). They explain a gap; they do not judge whether a warning is right.</p>`;
  }

  function renderProfile() {
    const c = C[iso];
    const t = T();
    sel.value = iso;
    document.title = `${c.name} · Travel warnings vs. measured risk`;
    $("c-name").textContent = c.name;
    $("c-meta").innerHTML = [c.region, c.income, c.archetype ? `kind of danger: ${esc(c.archetype)}` : ""].filter(Boolean).map((x, i) => (i < 2 ? esc(x) : x)).join(" · ");
    $("c-tiles").innerHTML = ISSUERS.map(([k, name]) => `<div class="tile">${badge(c.levels[k])}<div><div class="who">${name}</div>` +
      `<div class="txt">${esc(c.level_text[k])}</div>${c.regional[k] ? '<div class="reg">plus warnings for some regions</div>' : ""}</div></div>`).join("");
    $("c-tags").textContent = c.tags ? "Risks the US flags: " + c.tags + "." : "";

    const ex = surfaceTemplate(copy(t.expected));
    const shapeTpl = (ex.layout.shapes || [])[0];
    const keys = ["harm", "full", "actual"];
    ex.data.forEach((tr, i) => { tr.x = ISSUERS.map(([k]) => (c.expected[k] ? c.expected[k][keys[i]] : null)); });
    ex.layout.shapes = [];
    ISSUERS.forEach(([k, name]) => {
      const e = c.expected[k];
      if (shapeTpl && e && e.actual !== null && e.harm !== null) ex.layout.shapes.push(Object.assign(copy(shapeTpl), { x0: e.harm, x1: e.actual, y0: name, y1: name }));
    });
    plot("ch-expected", ex);          // no transition: shapes (the connectors) do not animate
    drawWhy(iso);

    const ax = surfaceTemplate(copy(t.axes_base));
    if (c.axes) {
      const hl = copy(t.axes_hl_trace);
      const lv = ISSUERS.map(([k]) => (c.levels[k] ?? "–")).join(" / ");
      Object.assign(hl, { x: [c.axes[0]], y: [c.axes[1]], text: [c.name], name: c.name, customdata: [[c.name, c.archetype, lv]] });
      ax.data.push(hl);
    }
    plot("ch-axes", ax).then(() => {
      const el = $("ch-axes");
      el.removeAllListeners?.("plotly_click");
      el.on("plotly_click", (e) => { const code = ISO[String(e.points[0].customdata?.[0]).toLowerCase()]; if (code) openProfile(code); });
    });

    const pr = surfaceTemplate(copy(t.profile));
    const rows = c.profile.slice().reverse();
    Object.assign(pr.data[0], { y: rows.map((r) => r[0]), x: rows.map((r) => (r[1] === null ? 0 : r[1])), text: rows.map((r) => r[2]), customdata: rows.map((r) => [r[2]]) });
    pr.layout.transition = TRANSITION;
    plot("ch-profile", pr);

    const mixEl = $("ch-mix");
    if (c.mix) {
      $("c-nomix").hidden = true; mixEl.hidden = false;
      const mx = surfaceTemplate(copy(t.mix));
      mx.data.forEach((tr, i) => {
        const m = c.mix.cats[CATS[i]];
        tr.y = c.mix.rows; tr.x = m.x;
        tr.text = m.x.map((v) => (v !== null && v >= 0.08 ? Math.round(v * 100) + "%" : ""));
        tr.customdata = c.mix.rows.map((r, j) => [m.n[j], r === "US deaths" ? "deaths" : "text passages"]);
      });
      mx.layout.transition = TRANSITION;
      plot("ch-mix", mx).then(() => {
        mixEl.removeAllListeners?.("plotly_hover"); mixEl.removeAllListeners?.("plotly_unhover");
        mixEl.on("plotly_hover", (e) => spotlight(mixEl, e.points[0].curveNumber));
        mixEl.on("plotly_unhover", () => spotlight(mixEl, null));
      });
    } else { Plotly.purge(mixEl); mixEl.hidden = true; $("c-nomix").hidden = false; }

    const exRows = ISSUERS.map(([k, name]) => { const e = c.expected[k] || {};
      return `<tr><td>${name}</td><td class="num">${fmt(e.actual, 0)}</td><td class="num">${fmt(e.harm)}</td><td class="num">${fmt(e.full)}</td><td>${esc(e.label || "")}</td></tr>`; }).join("");
    const prRows = c.profile.map((r) => `<tr><td>${esc(r[0])}</td><td class="num">${esc(r[2])}</td><td class="num">${fmt(r[1], 0)}</td></tr>`).join("");
    $("c-table").innerHTML = `<div class="table-wrap"><table><thead><tr><th>Government</th><th class="num">Actual level</th><th class="num">Supported by harm</th><th class="num">+ stability</th><th>Model verdict</th></tr></thead><tbody>${exRows}</tbody></table></div>` +
      `<div class="table-wrap"><table><thead><tr><th>Measure</th><th class="num">Value</th><th class="num">Danger percentile</th></tr></thead><tbody>${prRows}</tbody></table></div>`;
  }

  // ================================================================== kinds
  const archSel = $("arch-select");
  Object.keys(D.templates.light.archmaps).forEach((n) => archSel.add(new Option(n, n)));
  archSel.value = "Road danger + high perceived";
  archSel.addEventListener("change", () => plot("ch-archmap", surfaceTemplate(copy(T().archmaps[archSel.value]))));
  $("arch-table").innerHTML = `<thead><tr><th>Kind of danger</th><th class="num">Canada average level</th><th class="num">US</th><th class="num">UK</th><th class="num">Places</th></tr></thead><tbody>` +
    D.archetype_table.map((r) => `<tr><td>${esc(r[0])}</td>${r.slice(1, 4).map((v) => `<td class="num">${fmt(v)}</td>`).join("")}<td class="num">${r[4]}</td></tr>`).join("") + "</tbody>";

  // ================================================================== methodology
  $("toc").innerHTML = "<p>Contents</p>" + D.methodology.toc.map(([id, t]) => `<a href="#methodology" data-goto="${id}">${esc(t)}</a>`).join("");
  $("methodology-body").innerHTML = D.methodology.html;
  $("toc").querySelectorAll("a").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault(); document.getElementById(a.dataset.goto)?.scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "start" });
  }));
  // highlight the section at the top of the viewport
  const mSections = [...$("methodology-body").querySelectorAll("section[id]")];
  let tocTick = false;
  window.addEventListener("scroll", () => {
    if (page !== "methodology" || tocTick) return;
    tocTick = true;
    requestAnimationFrame(() => {
      tocTick = false;
      let cur = mSections[0];
      for (const sec of mSections) { if (sec.getBoundingClientRect().top < 130) cur = sec; else break; }
      $("toc").querySelectorAll("a").forEach((a) => a.classList.toggle("on", a.dataset.goto === cur.id));
    });
  }, { passive: true });

  // ================================================================== sources
  const groups = [...new Set(D.sources.map((s) => s.group))];
  $("sources-body").innerHTML = groups.map((g) => `<h2 class="src-group">${esc(g)}</h2>` + D.sources.filter((s) => s.group === g).map((s) => {
    const meta = [`<span>Format: <b>${esc(s.format)}</b></span>`,
      s.records ? `<span>${s.records.toLocaleString()} ${s.urls.length > 2 ? "rows in the latest file" : "records"}</span>` : "",
      s.updated ? `<span>Source dated ${esc(s.updated)}</span>` : "", s.fetched ? `<span>Downloaded ${esc(s.fetched)}</span>` : "",
      `<span>${esc(s.terms)}</span>`].filter(Boolean).join("");
    const urls = s.urls.map((u) => (u.includes("{") ? `<li><code>${esc(u)}</code></li>` : `<li><a href="${esc(u)}" target="_blank" rel="noopener">${esc(u)}</a></li>`)).join("");
    return `<div class="src"><h4>${esc(s.name)}</h4><p class="pub">${esc(s.publisher)}</p><p class="what">${esc(s.what)}</p><ul>${urls}</ul><div class="meta">${meta}</div></div>`;
  }).join("")).join("");

  // ================================================================== render
  let drawnTheme = null;
  function render(themeChanged = false) {
    if (page === "home") {
      if (themeChanged || drawnTheme !== mode()) { drawGlobe(); legend(); drawFindings(); $("teaser-board").innerHTML = boardHtml("all", 5); drawnTheme = mode(); }
      panel(selected);
      startSpin();
    }
    if (page !== "home") drawnTheme = themeChanged ? null : drawnTheme;
    if (page === "profile") renderProfile();
    if (page === "leaderboard") { drawBoard(); drawTable(); }
    if (page === "kinds") { plot("ch-archmulti", surfaceTemplate(copy(T().archmulti))); plot("ch-archmap", surfaceTemplate(copy(T().archmaps[archSel.value]))); }
  }
  route();
})();
