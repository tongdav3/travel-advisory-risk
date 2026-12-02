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
  const kindName = (a) => String(a).split(" + ")[0];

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
  const PAGES = ["home", "profile", "leaderboard", "governments", "kinds", "methodology", "sources"];
  const REL = D.reliability.by_country;
  const U = D.unrated;                       // places outside the comparison
  const known = (code) => Boolean(C[code] || U[code]);
  // Estimated gaps for places rated by one or two governments: shown on the globe and their
  // profiles only, never in the leaderboards or statistics.
  const OGAP = { canada: {}, us: {}, uk: {}, all: {} };
  for (const [code, u] of Object.entries(U)) {
    if (!u.gaps) continue;
    const v = Object.entries(u.gaps);
    v.forEach(([k, g]) => { OGAP[k][code] = [g]; });
    OGAP.all[code] = [v.reduce((a, [, g]) => a + g, 0) / v.length];
  }
  const gapOf = (k, code) => GAP[k][code] || OGAP[k][code];
  const placeOf = (code) => C[code] || U[code];
  const ISSUER_NAME = { canada: "Canada", us: "the US", uk: "the UK" };
  const TOUR = D.tourism.by_country;
  let page = "home";
  let iso = "VNM";
  function route() {
    const [p, code] = location.hash.replace(/^#/, "").split("/");
    if (p === "explore" || p === "country") page = "profile";
    else page = PAGES.includes(p) ? p : "home";
    if (code && known(code)) iso = code;
    document.querySelectorAll(".page").forEach((s) => { s.hidden = s.id !== page; });
    document.querySelectorAll(".links a").forEach((a) => (a.dataset.tab === page ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    window.scrollTo(0, 0);
    render();
  }
  window.addEventListener("hashchange", route);
  const openProfile = (code) => { location.hash = "#profile/" + code; };

  // ------------------------------------------------------------------ search
  Object.entries(U).forEach(([code, u]) => { ISO[u.name.toLowerCase()] = code; NAME[code] = NAME[code] || u.name; });
  $("country-list").innerHTML = [...D.order.map(([, n]) => n), ...Object.values(U).map((u) => u.name)].sort((a, b) => a.localeCompare(b))
    .map((n) => `<option value="${esc(n)}">`).join("");
  const lookup = (input) => ISO[input.value.trim().toLowerCase()];

  // ================================================================== GLOBE
  const gEl = $("globe");
  let gMode = "gap";
  let selected = null;
  let rot = { lon: -20, lat: 18 };
  // The globe spins unless something is selected, the globe is being dragged, the cursor
  // rests on a country, or it is off screen; it resumes a moment after a drag ends.
  let offscreen = false, dragging = false, idleAfter = 0, timer = null;

  function globeFigure() {
    const p = P();
    const isos = [...D.order.map(([c]) => c), ...Object.keys(U)];
    let z, scale, zmin, zmax;
    if (gMode === "gap") {
      z = isos.map((c) => { const g = gapOf("all", c); return g ? Math.max(-2, Math.min(2, g[0])) : null; });
      scale = [[0, p.less], [0.5, p.mid], [1, p.more]]; zmin = -2; zmax = 2;
    } else {
      z = isos.map((c) => placeOf(c).levels[gMode]);
      const l = p.lv;
      scale = [[0, l[0]], [0.25, l[0]], [0.25, l[1]], [0.5, l[1]], [0.5, l[2]], [0.75, l[2]], [0.75, l[3]], [1, l[3]]]; zmin = -0.5; zmax = 3.5;
    }
    const keep = isos.map((c, i) => z[i] !== null && z[i] !== undefined);
    const loc = isos.filter((_, i) => keep[i]);
    gLoc = loc;
    const cd = loc.map((c) => {
      const pl = placeOf(c), g = gapOf("all", c);
      const lv = ISSUERS.map(([k]) => (pl.levels[k] ?? "–")).join(" / ");
      const gt = g ? `Gap vs. data: ${signed(g[0])}${U[c] ? " (estimated; not rated by all three)" : ""}`
                   : (U[c] ? "Not rated by all three governments" : "Not enough data to judge the gap");
      return [pl.name, lv, gt];
    });
    // Everything else on the map (no advisory from all three, or too little data in this
    // view) is drawn as plain land but stays hoverable and selectable.
    const rest = isos.filter((_, i) => !keep[i]);
    gRest = rest;
    const why = (c) => {
      if (!U[c]) return "Not enough data to judge the gap";
      if (gMode !== "gap") return `No separate advisory from ${ISSUER_NAME[gMode]}`;
      return U[c].n_rated ? "Too little measured data to estimate the gap" : "No separate advisory from any of the three";
    };
    const rcd = rest.map((c) => [placeOf(c).name, why(c)]);
    return {
      data: [{
        type: "choropleth", locations: loc, z: z.filter((_, i) => keep[i]), customdata: cd,
        colorscale: scale, zmin, zmax, showscale: false, marker: { line: outline(loc) },
        hovertemplate: "<b>%{customdata[0]}</b><br>Levels, Canada / US / UK: %{customdata[1]}<br>%{customdata[2]}<extra></extra>",
      }, {
        type: "choropleth", locations: rest, z: rest.map(() => 0), customdata: rcd,
        colorscale: [[0, p.land], [1, p.land]], showscale: false, marker: { line: outline(rest) },
        hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]}<extra></extra>",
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
  // Outline the hovered country and, more strongly, the selected one.
  let gLoc = [], gRest = [], hovered = null;
  function outline(loc) {
    const p = P(), hi = mode() === "dark" ? "#ffffff" : "#111418";
    return { width: loc.map((c) => (c === selected ? 3 : c === hovered ? 2 : 0.5)),
             color: loc.map((c) => (c === selected || c === hovered ? hi : p.border)) };
  }
  function restyleOutline() {
    if (!gEl.data) return;
    const o = outline(gLoc), r = outline(gRest);
    Plotly.restyle(gEl, { "marker.line.width": [o.width, r.width], "marker.line.color": [o.color, r.color] }, [0, 1]);
  }
  function drawGlobe() {
    return plot("globe", globeFigure()).then(() => {
      gEl.removeAllListeners?.("plotly_hover"); gEl.removeAllListeners?.("plotly_unhover");
      gEl.removeAllListeners?.("plotly_click"); gEl.removeAllListeners?.("plotly_relayout");
      gEl.on("plotly_hover", (e) => { hovered = e.points[0].location; restyleOutline(); panel(hovered); });
      gEl.on("plotly_unhover", () => { hovered = null; restyleOutline(); panel(selected); });
      gEl.on("plotly_click", (e) => {
        if (dragged) return;
        const c = e.points[0].location;
        if (c === selected) deselect(); else select(c, false);
      });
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
      $("globe-legend").innerHTML = `<span>Warned less</span><span class="ramp" style="background:linear-gradient(90deg, ${p.less}, ${p.mid}, ${p.more})"></span><span>Warned more than the data suggest</span><span><i class="sw" style="background:${p.land}"></i>no rating, or too little data (hover or click to see why)</span>`;
    } else {
      $("globe-legend").innerHTML = [0, 1, 2, 3].map((l) => `<span><i class="sw" style="background:${p.lv[l]}"></i>${l} ${esc(LEVEL_GENERIC[l])}</span>`).join("")
        + `<span><i class="sw" style="background:${p.land}"></i>not rated by this government (hover or click to see why)</span>`;
    }
  }
  function spinStep() {
    if (REDUCED || selected || dragging || hovered || offscreen || page !== "home" || performance.now() < idleAfter) return;
    rot.lon = ((rot.lon + 180 + 0.35) % 360) - 180;
    Plotly.relayout(gEl, { "geo.projection.rotation.lon": rot.lon });
  }
  function startSpin() { if (!timer && !REDUCED) timer = setInterval(spinStep, 60); }
  const pauseBriefly = () => { idleAfter = performance.now() + 1200; };
  gEl.addEventListener("mouseleave", () => { if (hovered) { hovered = null; restyleOutline(); panel(selected); } });
  let downAt = null, dragged = false;
  gEl.addEventListener("pointerdown", (e) => { dragging = true; downAt = [e.clientX, e.clientY]; dragged = false; });
  gEl.addEventListener("pointermove", (e) => { if (downAt && Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 5) dragged = true; });
  window.addEventListener("pointerup", () => {
    if (!dragging) return;
    dragging = false; downAt = null; pauseBriefly();
    setTimeout(() => { dragged = false; }, 50);
  });
  new IntersectionObserver((es) => { offscreen = !es[0].isIntersecting; }, { threshold: 0.1 }).observe(gEl);

  function mapCentroid(code) {
    const t = window.PlotlyGeoAssets?.topojson?.world_110m;
    const g = t && t.objects.countries.geometries.find((x) => x.id === code);
    return g && g.properties && g.properties.ct ? [g.properties.ct[1], g.properties.ct[0]] : null;
  }
  function flyTo(code) {
    const ll = D.coords[code] || mapCentroid(code);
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
  function deselect() {
    selected = null; restyleOutline(); panel(hovered); pauseBriefly();
  }
  function select(code, fly = true) {
    if (!known(code)) return;
    selected = code; panel(code); restyleOutline();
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
  function relLine(code) {
    const r = REL[code];
    if (!r) return "";
    const what = r.items.map((i) => i.measure.toLowerCase()).filter((v, i, a) => a.indexOf(v) === i).slice(0, 3).join(", ");
    return `<p class="sub">Data reliability: <span class="rel-badge ${r.rating}">${r.rating}</span>${what ? ` (weaker: ${esc(what)})` : ""}</p>`;
  }
  function outsideGapLine(u) {
    if (!u.gaps) return "";
    const parts = ISSUERS.filter(([k]) => u.gaps[k] !== undefined).map(([k, n]) => {
      const g = u.gaps[k];
      return `${n} <b style="color:var(--${g > 0.5 ? "more" : g < -0.5 ? "less" : "text"})">${signed(g)}</b>`;
    }).join(" · ");
    return `<p class="gap-line">Gap vs. data (estimated): ${parts}</p>`;
  }
  function unratedLevels(u) {
    return ISSUERS.map(([k, n]) => `<div class="lv-row"><span class="who">${n}</span>${badge(u.levels[k])}<span>${esc(u.level_text[k])}</span></div>`).join("");
  }
  function panel(code) {
    const el = $("panel");
    if (code && !C[code] && U[code]) {
      const u = U[code];
      el.innerHTML = `<p class="eyebrow">${code === selected ? "Selected" : "Country"}</p><h2>${esc(u.name)}</h2>
        <p class="sub">Rated by ${u.n_rated} of the 3 governments</p>
        <div class="levels">${unratedLevels(u)}</div>
        ${outsideGapLine(u)}
        <p class="why">${esc([u.context, u.status].filter(Boolean).join(" "))}</p>
        <p><a href="#profile/${code}">Open the profile</a></p>`;
      return;
    }
    if (!code || !C[code]) {
      el.innerHTML = `<p class="eyebrow">Select a country</p><h2>Turn the globe</h2>
        <p class="sub">Hover over a country to see its three warning levels and how they compare with
        the measured dangers. Click to keep it here; click it again to let go.</p>
        <p class="empty">Try ${["VNM", "BLR", "MEX", "KWT"].map((c) => `<a href="#home" data-sel="${c}">${esc(NAME[c])}</a>`).join(", ")}.</p>`;
      el.querySelectorAll("[data-sel]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); select(a.dataset.sel); }));
      return;
    }
    const c = C[code];
    const rows = ISSUERS.map(([k, n]) => `<div class="lv-row"><span class="who">${n}</span>${badge(c.levels[k])}<span>${esc(c.level_text[k])}</span></div>`).join("");
    const gaps = ISSUERS.map(([k, n]) => {
      const g = gapOf(k, code);
      return g ? `${n} <b style="color:var(--${g[0] > 0 ? "more" : "less"})">${signed(g[0])}</b>` : `${n} –`;
    }).join(" · ");
    const why = firstCaveat(code);
    el.innerHTML = `<p class="eyebrow">${code === selected ? "Selected" : "Country"}</p><h2>${esc(c.name)}</h2>
      <p class="sub">${c.outside ? `Rated by ${U[code].n_rated} of the 3 governments · gaps estimated` : esc(c.region || "") + (c.archetype ? " · " + esc(kindName(c.archetype)) : "")}</p>
      <div class="levels">${rows}</div>
      <p class="gap-line">Gap vs. data: ${gaps}</p>
      ${why ? `<p class="why">${why}</p>` : ""}
      ${relLine(code)}
      <p><a href="#profile/${code}">Open the full profile</a></p>`;
  }

  // ================================================================== HOME: findings
  $("n-everyday").textContent = pct(O.everyday_deaths);
  $("n-terror").textContent = pct(O.terror_deaths);
  $("n-match").textContent = O.lineup.find((r) => r.label === "Political instability").mean.toFixed(2);
  $("n-agree").textContent = pct(D.governments.pairs.find((r) => r.pair === "Canada - US").same_level);
  $("f1-text").textContent = `In the ${O.n_places_mix} countries all three governments cover, road crashes and drowning account for ${pct(O.everyday_deaths)} of US citizens' deaths abroad from the five causes compared, yet only ${pct(O.everyday_text.canada)} of Canada's warning text, ${pct(O.everyday_text.uk)} of the UK's and ${pct(O.everyday_text.us)} of the US's. Terrorism and conflict, ${pct(O.terror_deaths)} of those deaths, fill ${pct(Math.min(...Object.values(O.terror_text)))} to ${pct(Math.max(...Object.values(O.terror_text)))} of the text.`;
  const GP = Object.fromEntries(D.governments.pairs.map((r) => [r.pair, r.same_level]));
  $("f4-text").textContent = `Across the 209 places all three rate, Canada and the US give the same level in ${pct(GP["Canada - US"])} of places; Canada and the UK in ${pct(GP["Canada - UK"])}; the US and the UK in ${pct(GP["US - UK"])}. All three agree in ${pct(O.agree.all_three)}. When the UK differs it is almost always lower, partly because its scale has no general "extra caution" level and counts any partial warning as level 1.`;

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

    const order = D.kinds.kinds.map((k) => k.key);
    const short = Object.fromEntries(D.kinds.kinds.map((k) => [k.key, k.name]));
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
        + ((issuer === "all" ? flag > 0 : flag) ? '<i class="mk flag" title="Statistically flagged">!</i>' : "")
        + (REL[code] && REL[code].rating === "Low" ? '<i class="mk weak" title="Low data reliability: see the profile">△</i>' : "");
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
    $("all-table").innerHTML = `<thead><tr>${head}<th class="num">Levels CA / US / UK</th><th>Data</th><th>Notes</th></tr></thead><tbody>` + rows.map((c) => {
      const lv = ISSUERS.map(([k]) => C[c].levels[k] ?? "–").join(" / ");
      const n = CAV[c] ? CAV[c].outside.length : 0;
      const rr = REL[c] ? `<span class="rel-badge ${REL[c].rating}">${REL[c].rating}</span>` : "";
      return `<tr><td><a href="#profile/${c}">${esc(NAME[c])}</a></td>${cell(c, "canada")}${cell(c, "us")}${cell(c, "uk")}${cell(c, "all")}<td class="num">${lv}</td><td>${rr}</td>` +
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
  const outsideCodes = Object.keys(C).filter((c) => C[c].outside).sort((a, b) => C[a].name.localeCompare(C[b].name));
  if (outsideCodes.length) {
    const grp = document.createElement("optgroup");
    grp.label = "Rated by one or two governments";
    outsideCodes.forEach((c) => grp.appendChild(new Option(C[c].name, c)));
    sel.appendChild(grp);
  }
  sel.addEventListener("change", () => openProfile(sel.value));
  $("profile-search").addEventListener("change", (e) => { const c = lookup(e.target); if (c) { e.target.value = ""; openProfile(c); } });
  const TRANSITION = REDUCED ? undefined : { duration: 450, easing: "cubic-in-out" };

  function drawWhy(code) {
    const cv = CAV[code];
    const el = $("why");
    if (!cv) {
      el.innerHTML = `<h2>Is there a gap?</h2><p>Each government's level is within half a level of what the measured dangers support${gapOf("all", code) ? "" : " (or there is too little data to judge)"}.</p>`
        + (C[code] && C[code].outside ? `<p class="note">Estimated with each government's model fitted on the 209 places all three rate.</p>` : "");
      return;
    }
    const chips = cv.gaps.map((g) => `<span class="gapchip ${g.dir}">${{ canada: "Canada", us: "US", uk: "UK" }[g.issuer]}: warned ${g.dir} (${signed(g.resid)} levels)</span>`).join("");
    el.innerHTML = `<h2>Why the gap may exist</h2><div class="gapchips">${chips}</div>` +
      (cv.outside.length ? `<h3>Risks or factors outside this analysis</h3><ul>${cv.outside.map((x) => `<li>${x}</li>`).join("")}</ul>`
                         : `<p class="note">No risk outside this analysis clearly explains the gap.</p>`) +
      (cv.context.length ? `<h3>What the measured data show</h3><ul>${cv.context.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "") +
      `<p class="note">These notes are drawn from the data (US risk tags, World Bank governance scores, regional advisories, model checks). They explain a gap; they do not judge whether a warning is right.</p>`;
  }

  function drawReliability(code) {
    const r = REL[code], tr = TOUR[code];
    const el = $("reliability");
    const tour = tr ? `<p class="note">Tourism (${tr[1]}): ${tr[2] ? tr[2].toLocaleString() + " international arrivals, " : ""}${tr[0] >= 1 ? tr[0].toFixed(1) : tr[0].toFixed(2)} per resident. Used only to test whether warnings follow tourism (Methodology, Phase 14).</p>` : "";
    if (!r) { el.innerHTML = tour; return; }
    const items = r.items.length
      ? `<ul class="rel-list">${r.items.map((i) => `<li><span class="sev ${i.severity}">${i.severity}</span><b>${esc(i.measure)}.</b> ${esc(i.note)}</li>`).join("")}</ul>`
      : "<p>All figures are recent, complete, and based on a population large enough for stable rates.</p>";
    el.innerHTML = `<h2>How reliable are these figures? <span class="rel-badge ${r.rating}">${r.rating}</span></h2>${items}${tour}` +
      `<p class="note">Rating rules and source quality: Methodology, Phase 12.</p>`;
  }
  const ENTRY_PLAIN = { "visa free": "visa-free entry", "eta": "travel authorisation (eTA) needed", "e-visa": "e-visa needed",
    "visa on arrival": "visa on arrival", "visa required": "visa required in advance", "no admission": "no entry", "covid ban": "no entry" };
  const PASSPORT = { canada: "Canadians", us: "Americans", uk: "Britons" };
  // Under each government's level: its strictest regional warning, when it last updated the
  // advisory, and what its citizens need to enter (Phase 2 / 13 data).
  function tileDetails(code, k, level) {
    const a = (D.advisory[code] || {})[k];
    if (!a) return "";
    const bits = [];
    if (a.worst !== null && level !== null && a.worst > level) bits.push(`strictest regional warning: level ${a.worst}`);
    if (k === "us" && D.advisory[code].us_unnamed) bits.push("says some areas carry more risk (level not named)");
    if (a.updated) bits.push(`${k === "us" ? "reissued" : "updated"} ${a.updated}${a.old ? " (over a year old)" : ""}`);
    if (a.entry) bits.push(`${PASSPORT[k]}: ${ENTRY_PLAIN[a.entry] || a.entry}`);
    return bits.map((b) => `<div class="reg">${esc(b)}</div>`).join("");
  }
  function renderUnrated(u) {
    sel.value = "";
    document.title = `${u.name} · Travel warnings vs. measured risk`;
    $("c-name").textContent = u.name;
    $("c-meta").textContent = [u.region, `rated by ${u.n_rated} of the 3 governments`].filter(Boolean).join(" · ");
    $("c-tiles").innerHTML = ISSUERS.map(([k, name]) => `<div class="tile">${badge(u.levels[k])}<div><div class="who">${name}</div>` +
      `<div class="txt">${esc(u.level_text[k])}</div></div></div>`).join("");
    $("c-tags").textContent = "";
    const figs = u.figures.length
      ? `<h3>Measured figures that do exist</h3><table class="mini"><tbody>${u.figures.map(([a, b]) => `<tr><td>${esc(a)}</td><td class="num">${esc(b)}</td></tr>`).join("")}</tbody></table>`
      : `<p class="note">None of the measures used on this site (murder, road and war deaths, political stability, perceived danger) is available here.</p>`;
    const gap = u.gaps
      ? `<h3>Warned more or less than the data suggest (estimated)</h3>${outsideGapLine(u)}
         <p class="note">Each rating government's level minus the level its model, fitted on the 209 places all three rate, expects from the measured dangers. A gap within about half a level is ordinary.</p>`
      : (u.n_rated ? `<p class="note">Too few of the measures are available here to estimate whether it is warned more or less than the data suggest.</p>` : "");
    $("c-unrated").innerHTML = `<h2>Why this place is outside the main comparison</h2>
      <p>${esc([u.context, u.status].filter(Boolean).join(" "))}</p>
      <p>The statistics, leaderboards and government comparisons on this site use the 209 places that Canada, the US and the UK all rate, so the three can be set side by side. Places with fewer ratings are shown on the globe with the ratings they have, but are left out of those figures.</p>${gap}${figs}`;
  }
  function renderProfile() {
    const unr = !C[iso] && U[iso];
    const outside = Boolean(C[iso] && C[iso].outside);
    $("c-unrated").hidden = !(unr || outside); $("c-rated").hidden = Boolean(unr);
    if (unr) return renderUnrated(U[iso]);
    const c = C[iso];
    if (outside) {
      const u = U[iso];
      $("c-unrated").innerHTML = `<h2>Outside the main comparison</h2>
        <p>${esc([u.context, u.status].filter(Boolean).join(" "))}</p>
        <p>The profile below is complete, but because not all three governments rate this place it
          is left out of the statistics, leaderboards and government comparisons. Its gaps are
          estimated with each government's model fitted on the 209 places all three rate, and its
          kind of danger and percentiles are measured against those places.</p>`;
    }
    const t = T();
    sel.value = iso;
    document.title = `${c.name} · Travel warnings vs. measured risk`;
    $("c-name").textContent = c.name;
    $("c-meta").innerHTML = [c.region, c.income, c.archetype ? `kind of danger: ${esc(kindName(c.archetype))}` : ""].filter(Boolean).map((x, i) => (i < 2 ? esc(x) : x)).join(" · ");
    $("c-tiles").innerHTML = ISSUERS.map(([k, name]) => `<div class="tile">${badge(c.levels[k])}<div><div class="who">${name}</div>` +
      `<div class="txt">${esc(c.level_text[k])}</div>${c.regional[k] ? '<div class="reg">plus warnings for some regions</div>' : ""}${tileDetails(iso, k, c.levels[k])}</div></div>`).join("");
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
    drawReliability(iso);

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
    } else {
      Plotly.purge(mixEl); mixEl.hidden = true; $("c-nomix").hidden = false;
      $("c-nomix").textContent = iso === "USA"
        ? "These records cover US citizens who died abroad, so there is no comparison for the US itself."
        : "Fewer than 10 recorded US deaths from these five causes (2002-2023), so no comparison is shown.";
    }

    const exRows = ISSUERS.map(([k, name]) => { const e = c.expected[k] || {};
      return `<tr><td>${name}</td><td class="num">${fmt(e.actual, 0)}</td><td class="num">${fmt(e.harm)}</td><td class="num">${fmt(e.full)}</td><td>${esc(e.label || "")}</td></tr>`; }).join("");
    const prRows = c.profile.map((r) => `<tr><td>${esc(r[0])}</td><td class="num">${esc(r[2])}</td><td class="num">${fmt(r[1], 0)}</td></tr>`).join("");
    $("c-table").innerHTML = `<div class="table-wrap"><table><thead><tr><th>Government</th><th class="num">Actual level</th><th class="num">Supported by harm</th><th class="num">+ stability</th><th>Model verdict</th></tr></thead><tbody>${exRows}</tbody></table></div>` +
      `<div class="table-wrap"><table><thead><tr><th>Measure</th><th class="num">Value</th><th class="num">Danger percentile</th></tr></thead><tbody>${prRows}</tbody></table></div>`;
  }

  // ================================================================== kinds
  const K = D.kinds;
  const KSHORT = Object.fromEntries(K.kinds.map((k) => [k.key, k.name]));
  const archSel = $("arch-select");
  Object.keys(D.templates.light.archmaps).forEach((n) => archSel.add(new Option(KSHORT[n] || n, n)));
  archSel.value = (K.kinds.find((k) => k.name === "Road danger") || K.kinds[0]).key;
  archSel.addEventListener("change", () => plot("ch-archmap", surfaceTemplate(copy(T().archmaps[archSel.value]))));
  const byKey = Object.fromEntries(K.kinds.map((k) => [k.name, k]));   // by short name
  const lvRange = (k) => { const v = ISSUERS.map(([i]) => k.levels[i]); return `${Math.min(...v).toFixed(1)}-${Math.max(...v).toFixed(1)}`; };
  $("kinds-numbers").innerHTML = [
    [byKey["Armed conflict"].levels.canada.toFixed(1), "average Canada level for armed-conflict places"],
    [byKey["Road danger"].levels.canada.toFixed(1), "for road-danger places"],
    [byKey["Violent crime"].levels.canada.toFixed(1), "for violent-crime places"],
    [byKey["Middling"].levels.canada.toFixed(1), "for middling places"],
  ].map(([v, t]) => `<div><b>${v}</b><span>${t}</span></div>`).join("");
  $("kinds-none").textContent = `${K.kinds.reduce((a, k) => a + k.n, 0)} of the 209 rated places have enough data to be grouped; the other ${K.n_none} miss two or more of the four measures.`;
  const DIMS = [["homicide", "Murder"], ["road", "Road deaths"], ["conflict", "War deaths"], ["perceived", "Feels unsafe"]];
  const rawOf = (k, d) => (d === "perceived" ? "survey index" : d === "conflict" ? `typical ${k.typical[d]} per 100,000 (all places: ${K.overall[d]})`
                                                : `typical ${k.typical[d]} per 100,000 (all places: ${K.overall[d]})`);
  $("kind-cards").innerHTML = K.kinds.map((k) => {
    const reg = k.regions.map(([r, v]) => `${esc(r)} ${pct(v)}`).join(", ");
    const ex = k.examples.map(([c, n]) => `<a href="#profile/${c}">${esc(n)}</a>`).join(", ");
    const defining = DIMS.filter(([d]) => k.z[d] >= 1).map(([d, n]) => `${n.toLowerCase()} ${signed(k.z[d])}`).join(", ");
    const vs = k.key === "Middling" ? "The comparison group."
      : ISSUERS.map(([i, n]) => { const v = k.vs_middling[i]; if (!v) return ""; const clear = v[1] > 0 || v[2] < 0;
          return `${n} ${signed(v[0])}${clear ? "" : " (could be chance)"}`; }).filter(Boolean).join("; ");
    return `<div class="kind-card"><h3>${esc(k.name)}</h3><p class="n">${k.n} places</p><p>${esc(k.desc)}</p>
      <dl><dt>Stands out on</dt><dd>${defining || "nothing: every measure near or below typical"}</dd>
      <dt>Typical murder rate</dt><dd>${k.typical.homicide} per 100,000 (all places: ${K.overall.homicide})</dd>
      <dt>Typical road deaths</dt><dd>${k.typical.road} per 100,000 (all places: ${K.overall.road})</dd>
      <dt>Political stability</dt><dd>${signed(k.stability)} <span class="note">(context; not used to form the group)</span></dd>
      <dt>Where</dt><dd>${reg}</dd>
      <dt>Average level</dt><dd>Canada ${k.levels.canada.toFixed(1)} · US ${k.levels.us.toFixed(1)} · UK ${k.levels.uk.toFixed(1)}</dd>
      <dt>vs. middling</dt><dd>${vs}</dd></dl>
      <p class="ex"><span class="note">Examples:</span> ${ex}</p></div>`;
  }).join("");
  {
    const ac = byKey["Armed conflict"], rd = byKey["Road danger"], vc = byKey["Violent crime"], md = byKey["Middling"];
    const clear = (v) => v && (v[1] > 0 || v[2] < 0);
    const who = (k) => ISSUERS.filter(([i]) => clear(k.vs_middling[i]) && k.vs_middling[i][0] > 0).map(([, n]) => n);
    const everyday = [...new Set([...who(rd), ...who(vc)])];
    $("kinds-takeaway").textContent = `All three governments warn far more about armed-conflict places than middling ones ` +
      `(Canada by ${ac.vs_middling.canada[0].toFixed(1)} levels, the US by ${ac.vs_middling.us[0].toFixed(1)}, the UK by ${ac.vs_middling.uk[0].toFixed(1)}). ` +
      (everyday.length ? `${everyday.map((n) => (n === "US" || n === "UK" ? "the " + n : n)).join(" and ")} also warn${everyday.length === 1 ? "s" : ""} somewhat more about road-danger and violent-crime places ` +
        `(about ${Math.max(rd.vs_middling.canada[0], vc.vs_middling.us[0]).toFixed(1)} of a level at most), a quarter of the war effect; ` : "") +
      `the UK does not distinguish them from middling places. Political stability, which the warnings follow most closely, helps explain the pattern: ` +
      `violent-crime places are about as stable as middling ones (World Bank score ${signed(vc.stability)} against ${signed(md.stability)}), ` +
      `while armed-conflict places are by far the least stable (${signed(ac.stability)}).`;
  }
  $("arch-table").innerHTML = `<thead><tr><th>Kind of danger</th><th class="num">Places</th><th class="num">Canada average level</th><th class="num">US</th><th class="num">UK</th></tr></thead><tbody>` +
    K.kinds.map((k) => `<tr><td>${esc(k.name)}</td><td class="num">${k.n}</td>${ISSUERS.map(([i]) => `<td class="num">${k.levels[i].toFixed(2)}</td>`).join("")}</tr>`).join("") + "</tbody>";
  function drawKinds() {
    const p = P();
    const ks = K.kinds;
    const HX = [...DIMS.map(([, n]) => n), "Political instability*"];
    plot("ch-kinds-heat", { data: [{ type: "heatmap", x: HX, y: ks.map((k) => k.name),
        z: ks.map((k) => [...DIMS.map(([d]) => k.z[d]), k.instability_z]), zmin: -2.5, zmax: 2.5,
        colorscale: [[0, p.less], [0.5, p.mid], [1, p.more]], showscale: false, xgap: 2, ygap: 2,
        text: ks.map((k) => [...DIMS.map(([d]) => signed(k.z[d])), signed(k.instability_z)]), texttemplate: "%{text}", textfont: { color: p.text, size: 13 },
        customdata: ks.map((k) => [...DIMS.map(([d]) => rawOf(k, d)), `World Bank stability score ${signed(k.stability)} (context only, not used to form the groups)`]),
        hovertemplate: "<b>%{y}</b> · %{x}<br>%{text} SD from typical<br>%{customdata}<extra></extra>" }],
      layout: layout({ yaxis: Object.assign(layout().yaxis, { autorange: "reversed", tickfont: { color: p.text, size: 12 }, showgrid: false }),
        xaxis: Object.assign(layout().xaxis, { side: "top", showgrid: false, tickfont: { color: p.text, size: 12 } }), margin: { l: 10, r: 10, t: 30, b: 10 } }) });
    const others = ks.filter((k) => k.key !== "Middling");
    const off = [-0.22, 0, 0.22];
    plot("ch-kinds-diff", { data: ISSUERS.map(([i, n], j) => ({ type: "scatter", mode: "markers", name: n,
        x: others.map((k) => k.vs_middling[i][0]), y: others.map((_, r) => r + off[j]),
        error_x: { type: "data", symmetric: false, array: others.map((k) => k.vs_middling[i][2] - k.vs_middling[i][0]),
                   arrayminus: others.map((k) => k.vs_middling[i][0] - k.vs_middling[i][1]), color: p.series[j], thickness: 1.2, width: 0 },
        marker: { color: p.series[j], size: 9 }, customdata: others.map((k) => [k.name, k.vs_middling[i][1], k.vs_middling[i][2]]),
        hovertemplate: `<b>${n}</b> · %{customdata[0]}<br>%{x:+.2f} levels vs. middling (%{customdata[1]:+.2f} to %{customdata[2]:+.2f})<extra></extra>` })),
      layout: layout({ showlegend: true, legend: { orientation: "h", x: 0, y: 1.1, font: { color: p.muted } },
        yaxis: Object.assign(layout().yaxis, { tickvals: others.map((_, r) => r), ticktext: others.map((k) => k.name), autorange: "reversed", showgrid: false, tickfont: { color: p.text, size: 12 } }),
        xaxis: Object.assign(layout().xaxis, { zeroline: true, zerolinecolor: p.text, title: { text: "Warning level vs. middling places (levels)", font: { color: p.muted, size: 12 } } }),
        margin: { l: 10, r: 10, t: 30, b: 40 } }) });
    plot("ch-archmulti", surfaceTemplate(copy(T().archmulti)));
    plot("ch-archmap", surfaceTemplate(copy(T().archmaps[archSel.value])));
  }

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


  // ================================================================== governments
  const G = D.governments;
  const MEASURE_PLAIN = { ind_political_stability: "Political stability", ind_voice_accountability: "Political freedom",
    ind_conflict_total_log: "War and conflict deaths", ind_conflict_nearby_log: "War deaths nearby", ind_homicide_log: "Murder rate",
    ind_road_deaths_log: "Road deaths", perceived_index: "How unsafe it feels" };
  const RISK_PLAIN = { emph_crime: "Crime", emph_terrorism: "Terrorism", emph_armed_conflict: "Armed conflict", emph_kidnapping: "Kidnapping",
    emph_arbitrary_detention: "Detention", emph_civil_unrest: "Unrest", emph_road_safety: "Roads", emph_water_safety: "Water", emph_natural_hazard: "Natural hazards" };
  const shortRegion = (r) => r.replace("Middle East, North Africa, Afghanistan & Pakistan", "Middle East & N. Africa").replace("Latin America & Caribbean", "Latin America & Carib.");
  function drawGovernments() {
    const p = P();
    const W = G.worst, pairsW = ["Canada-US", "Canada-UK", "US-UK"];
    const kv = (lev, pr) => (W.find((r) => r.levels === lev && r.pair === pr) || {}).kappa_quadratic;
    plot("gov-worst", { data: [["national", "National level", p.axis], ["strictest anywhere", "Strictest level anywhere", p.series[0]]].map(([lev, name, col]) => ({
        type: "bar", name, x: pairsW, y: pairsW.map((pr) => kv(lev, pr)), marker: { color: col },
        text: pairsW.map((pr) => kv(lev, pr).toFixed(2)), textposition: "outside", cliponaxis: false, textfont: { color: p.text },
        hovertemplate: `<b>%{x}</b><br>${name}: agreement %{y:.2f}<extra></extra>` })),
      layout: layout({ barmode: "group", bargap: 0.3, showlegend: true, legend: { orientation: "h", x: 0, y: 1.15, font: { color: p.muted } },
        yaxis: Object.assign(layout().yaxis, { range: [0, 1.05], title: { text: "Agreement score (1 = perfect)", font: { color: p.muted, size: 12 } } }),
        xaxis: Object.assign(layout().xaxis, { showgrid: false }), margin: { l: 10, r: 10, t: 36, b: 30 } }) });
    $("gov-worst-text").textContent = `On national levels the UK's agreement score with Canada is ${kv("national", "Canada-UK").toFixed(2)} and with the US ${kv("national", "US-UK").toFixed(2)} (0 = no better than chance, 1 = perfect). ` +
      `Counting each government's strictest regional warning raises both, to ${kv("strictest anywhere", "Canada-UK").toFixed(2)} and ${kv("strictest anywhere", "US-UK").toFixed(2)}: much of the UK's apparent leniency comes from folding regional warnings into one national level. ` +
      `The UK is still the most lenient, mostly because it does not flag places the others mark "extra caution".`;
    const E = G.entry, S = E.summary, ac = Object.fromEntries(E.across.map((r) => [r.issuer, r]));
    $("gov-entry-text").textContent = `At first sight, yes: places that are harder to enter on a government's own passport get higher warnings from it (Canada ${ac.canada.rho.toFixed(2)}, US ${ac.us.rho.toFixed(2)}, UK ${ac.uk.rho.toFixed(2)}). ` +
      `But these are mostly closed, authoritarian states. Once political stability is held fixed the link shrinks to ${ac.canada.rho_given_stability.toFixed(2)}, ${ac.us.rho_given_stability.toFixed(2)} and ${ac.uk.rho_given_stability.toFixed(2)}. ` +
      `The cleaner test compares governments within the same country, where the danger is identical. In the ${S.places} places that treat the three passports differently, the government facing tougher entry was stricter in ${S.stricter || 0} cases, more lenient in ${S["more lenient"] || 0} and the same in ${S["same level"] || 0}. ` +
      `So there is no sign that a government warns more because of how its own citizens are treated at the border.`;
    $("gov-entry").innerHTML = `<thead><tr><th>Place</th><th>Tougher entry for</th><th class="num">Its level</th><th>Easier entry for</th><th class="num">Its level</th></tr></thead><tbody>` +
      E.within.map((r) => `<tr><td><a href="#profile/${r.iso3}">${esc(NAME[r.iso3] || r.iso3)}</a></td><td>${esc(r.tougher_entry)}</td><td class="num">${badge(r.level_tougher)}</td><td>${esc(r.easier_entry)}</td><td class="num">${badge(r.level_easier)}</td></tr>`).join("") + "</tbody>";
    const pr = Object.fromEntries(G.pairs.map((r) => [r.pair, r]));
    $("gov-numbers").innerHTML = [[pr["Canada - US"].same_level, "Canada and the US"], [pr["Canada - UK"].same_level, "Canada and the UK"],
      [pr["US - UK"].same_level, "the US and the UK"], [G.share_all_agree, "all three"]].map(([v, t]) => `<div><b>${pct(v)}</b><span>of places get the same level from ${t}</span></div>`).join("");
    $("gov-pairs-text").textContent = `On average the US is ${Math.abs(pr["Canada - US"].mean_diff).toFixed(2)} levels stricter than Canada, while the UK is ${pr["Canada - UK"].mean_diff.toFixed(2)} levels below Canada and ${pr["US - UK"].mean_diff.toFixed(2)} below the US. The UK gap is widest in the Middle East and Sub-Saharan Africa (about 0.7 to 1 level) and narrowest in Europe and East Asia (about 0.25).`;
    const regions = Object.keys(G.levels_by_region).sort((a, b) => G.levels_by_region[a].Canada - G.levels_by_region[b].Canada);
    plot("gov-region", { data: ISSUERS.map(([k, n], j) => ({ type: "bar", orientation: "h", name: n, y: regions.map(shortRegion), x: regions.map((r) => G.levels_by_region[r][n]),
        marker: { color: p.series[j] }, hovertemplate: `<b>${n}</b> · %{y}<br>average level %{x:.2f}<extra></extra>` })),
      layout: layout({ barmode: "group", bargap: 0.25, showlegend: true, legend: { orientation: "h", x: 0, y: 1.08, font: { color: p.muted } },
        xaxis: Object.assign(layout().xaxis, { range: [0, 2.2], title: { text: "Average warning level (0-3)", font: { color: p.muted, size: 12 } } }),
        yaxis: Object.assign(layout().yaxis, { tickfont: { color: p.text, size: 12 } }), margin: { l: 10, r: 10, t: 30, b: 40 } }) });
    const ag = [...Object.entries(G.agree_by_region).map(([k, v]) => [shortRegion(k), v, "region"]),
                ...Object.entries(G.agree_by_kind).map(([k, v]) => [k.replace(" + high perceived", ""), v, "kind"])].sort((a, b) => a[1] - b[1]);
    plot("gov-agree", { data: [{ type: "bar", orientation: "h", y: ag.map((r) => (r[2] === "kind" ? "Kind: " : "") + r[0]), x: ag.map((r) => r[1]),
        marker: { color: ag.map((r) => (r[2] === "kind" ? p.series[1] : p.series[0])) }, text: ag.map((r) => pct(r[1])), textposition: "outside", cliponaxis: false,
        textfont: { color: p.text }, hovertemplate: "<b>%{y}</b><br>all three agree in %{x:.0%} of places<extra></extra>" }],
      layout: layout({ bargap: 0.35, xaxis: Object.assign(layout().xaxis, { range: [0, 0.8], tickformat: ".0%", title: { text: "Places where all three give the same level", font: { color: p.muted, size: 12 } } }),
        yaxis: Object.assign(layout().yaxis, { tickfont: { color: p.text, size: 12 } }), margin: { l: 10, r: 40, t: 10, b: 40 } }) });
    $("gov-most").innerHTML = `<thead><tr><th>Place</th><th class="num">Canada</th><th class="num">US</th><th class="num">UK</th></tr></thead><tbody>` +
      G.most.map((r) => `<tr><td><a href="#profile/${r.iso3}">${esc(NAME[r.iso3] || r.name)}</a></td>${r.levels.map((l) => `<td class="num">${badge(l)}</td>`).join("")}</tr>`).join("") + "</tbody>";
    const feats = Object.keys(MEASURE_PLAIN).filter((f) => G.weights.some((w) => w.feature === f));
    const off = [-0.22, 0, 0.22];
    plot("gov-weights", { data: ISSUERS.map(([k, n], j) => {
        const rows = feats.map((f) => G.weights.find((w) => w.feature === f && w.issuer === k));
        return { type: "scatter", mode: "markers", name: n, x: rows.map((r) => r.coef), y: feats.map((_, i) => i + off[j]),
          error_x: { type: "data", symmetric: false, array: rows.map((r) => r.ci_high - r.coef), arrayminus: rows.map((r) => r.coef - r.ci_low), color: p.series[j], thickness: 1.2, width: 0 },
          marker: { color: p.series[j], size: 9 }, customdata: feats.map((f, i) => [MEASURE_PLAIN[f], rows[i].ci_low, rows[i].ci_high]),
          hovertemplate: `<b>${n}</b> · %{customdata[0]}<br>%{x:.2f} (%{customdata[1]:.2f} to %{customdata[2]:.2f})<extra></extra>` }; }),
      layout: layout({ showlegend: true, legend: { orientation: "h", x: 0, y: 1.08, font: { color: p.muted } },
        yaxis: Object.assign(layout().yaxis, { tickvals: feats.map((_, i) => i), ticktext: feats.map((f) => MEASURE_PLAIN[f]), autorange: "reversed", showgrid: false, tickfont: { color: p.text, size: 12 } }),
        xaxis: Object.assign(layout().xaxis, { zeroline: true, zerolinecolor: p.axis, title: { text: "Effect on the warning level (per SD)", font: { color: p.muted, size: 12 } } }),
        margin: { l: 10, r: 10, t: 30, b: 40 } }) });
    const risks = Object.keys(RISK_PLAIN);
    plot("gov-text", { data: ISSUERS.map(([k, n], j) => ({ type: "bar", orientation: "h", name: n, y: risks.map((r) => RISK_PLAIN[r]), x: risks.map((r) => G.text[r][k]),
        marker: { color: p.series[j] }, hovertemplate: `<b>${n}</b> · %{y}<br>%{x:.0%} of advisory passages<extra></extra>` })),
      layout: layout({ barmode: "group", bargap: 0.25, showlegend: true, legend: { orientation: "h", x: 0, y: 1.06, font: { color: p.muted } },
        xaxis: Object.assign(layout().xaxis, { tickformat: ".0%", title: { text: "Share of each government's advisory passages", font: { color: p.muted, size: 12 } } }),
        yaxis: Object.assign(layout().yaxis, { autorange: "reversed", tickfont: { color: p.text, size: 12 } }), margin: { l: 10, r: 10, t: 30, b: 40 } }) });
    const lr = Object.keys(G.lean).sort((a, b) => G.lean[b].us - G.lean[a].us);
    plot("gov-lean", { data: ISSUERS.map(([k, n], j) => ({ type: "bar", orientation: "h", name: n, y: lr.map(shortRegion), x: lr.map((r) => G.lean[r][k]),
        marker: { color: p.series[j] }, hovertemplate: `<b>${n}</b> · %{y}<br>%{x:+.2f} levels vs. measured harm<extra></extra>` })),
      layout: layout({ barmode: "group", bargap: 0.25, showlegend: true, legend: { orientation: "h", x: 0, y: 1.08, font: { color: p.muted } },
        xaxis: Object.assign(layout().xaxis, { zeroline: true, zerolinecolor: p.text, title: { text: "Warned more (+) or less (-) than measured harm suggests", font: { color: p.muted, size: 12 } } }),
        yaxis: Object.assign(layout().yaxis, { autorange: "reversed", tickfont: { color: p.text, size: 12 } }), margin: { l: 10, r: 10, t: 30, b: 40 } }) });
  }

  function drawTourism() {
    const p = P();
    const T3 = ["fewest tourists", "middle", "most tourists"];
    const mean = (lens, ter) => { const r = D.tourism.terciles.filter((x) => x.lens === lens && x.tercile === ter); return r.reduce((s, x) => s + x.mean_resid, 0) / r.length; };
    plot("ov-tourism", { data: [["harm", "Compared with measured dangers", p.series[1]], ["full", "... plus political stability", p.axis]].map(([lens, name, col]) => ({
        type: "bar", name, x: ["Fewest tourists", "Middle", "Most tourists"], y: T3.map((t) => mean(lens, t)), marker: { color: col },
        text: T3.map((t) => { const v = mean(lens, t); return Math.abs(v) < 0.005 ? "0.00" : (v > 0 ? "+" : "−") + Math.abs(v).toFixed(2); }), textposition: "outside", cliponaxis: false, textfont: { color: p.text, size: 12 },
        hovertemplate: `<b>%{x}</b><br>${name}: %{y:+.2f} levels<extra></extra>` })),
      layout: layout({ barmode: "group", bargap: 0.35, showlegend: true, legend: { orientation: "h", x: 0, y: 1.12, font: { color: p.muted } },
        yaxis: Object.assign(layout().yaxis, { range: [-0.25, 0.25], zeroline: true, zerolinecolor: p.text, title: { text: "Warned more (+) or less (-), levels", font: { color: p.muted, size: 12 } } }),
        xaxis: Object.assign(layout().xaxis, { showgrid: false, title: { text: "Places grouped by tourists per resident (2015-2019)", font: { color: p.muted, size: 12 } } }),
        margin: { l: 10, r: 10, t: 36, b: 44 } }) });
  }

  // ================================================================== render
  let drawnTheme = null;
  function render(themeChanged = false) {
    if (page === "home") {
      if (themeChanged || drawnTheme !== mode()) { drawGlobe(); legend(); drawFindings(); drawTourism(); $("teaser-board").innerHTML = boardHtml("all", 5); drawnTheme = mode(); }
      panel(selected);
      startSpin();
    }
    if (page !== "home") drawnTheme = themeChanged ? null : drawnTheme;
    if (page === "profile") renderProfile();
    if (page === "leaderboard") { drawBoard(); drawTable(); }
    if (page === "governments") drawGovernments();
    if (page === "kinds") drawKinds();
  }
  route();
})();
