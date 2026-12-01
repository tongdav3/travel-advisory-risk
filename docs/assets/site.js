// Travel Warnings vs Reality: static site. Data and chart templates come from
// assets/data.json (built by travel_risk.viz.site); charts are drawn with Plotly.js.
(async function () {
  const D = await (await fetch("assets/data.json?v=" + (window.DATA_VERSION || ""))).json();
  const O = D.overview;
  const ISSUERS = [["canada", "Canada"], ["us", "US"], ["uk", "UK"]];
  const CATS = ["road", "violence", "terrorism_conflict", "drowning", "disaster"];
  const CAT_TEXT = D.category_text;
  const SERIES = { light: ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"],
                   dark: ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"] };
  const INSIDE = ["#ffffff", "#ffffff", "#ffffff", "#0b0b0b", "#ffffff"];
  const INK = { light: { text: "#191919", muted: "#5f6470", grid: "#e7e7e7", axis: "#c2c2c2", surface: "#ffffff", mid: "#efefef" },
                dark: { text: "#efefef", muted: "#a1a6b0", grid: "#303030", axis: "#474747", surface: "#191919", mid: "#383838" } };
  const LEVEL = { 0: ["#0aac23", "Normal"], 1: ["#fbb315", "Caution"], 2: ["#f18a59", "Avoid / reconsider"], 3: ["#dc3c3d", "Do not travel"] };
  const FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif';
  const CONFIG = { displayModeBar: false, responsive: true, scrollZoom: false };
  const REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const copy = (o) => JSON.parse(JSON.stringify(o));
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = (v) => Math.round(v * 100) + "%";
  const fmt = (v, nd = 2) => (v === null || v === undefined ? "-" : Number(v).toFixed(nd));
  const signed = (v) => (v === null || v === undefined ? "-" : (v > 0 ? "+" : "") + Number(v).toFixed(2));
  const NAME = Object.fromEntries(D.order.map(([c, n]) => [c, n]));
  const ISO = Object.fromEntries(D.order.map(([c, n]) => [n.toLowerCase(), c]));
  const QUICK = ["THA", "MEX", "FRA", "BLR", "KWT", "VNM", "UKR", "JAM", "EGY", "ISL"].filter((c) => NAME[c]);

  // ------------------------------------------------------------------ theme
  const themeSel = $("theme");
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  themeSel.value = localStorage.getItem("theme") || "auto";
  const mode = () => (themeSel.value === "auto" ? (media.matches ? "dark" : "light") : themeSel.value);
  function applyTheme() {
    if (themeSel.value === "auto") delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = themeSel.value;
  }
  const T = () => D.templates[mode()];
  const K = () => INK[mode()];
  const S = () => SERIES[mode()];
  themeSel.addEventListener("change", () => { localStorage.setItem("theme", themeSel.value); applyTheme(); drawn.clear(); render(); });
  media.addEventListener("change", () => { if (themeSel.value === "auto") { drawn.clear(); render(); } });
  applyTheme();

  function baseLayout(extra = {}) {
    const k = K();
    return Object.assign({
      paper_bgcolor: k.surface, plot_bgcolor: k.surface, font: { family: FONT, color: k.text, size: 13 },
      margin: { l: 20, r: 20, t: 10, b: 30 }, showlegend: false, hoverlabel: { font: { family: FONT } },
      xaxis: { gridcolor: k.grid, linecolor: k.axis, zerolinecolor: k.axis, tickfont: { color: k.muted }, automargin: true },
      yaxis: { gridcolor: k.grid, linecolor: k.axis, zerolinecolor: k.axis, tickfont: { color: k.muted, size: 13 }, automargin: true },
    }, extra);
  }
  function plot(id, fig) { return Plotly.react($(id), fig.data, fig.layout, CONFIG); }

  // Grow a bar chart from zero the first time it scrolls into view.
  function growIn(id, fig, axis = "x") {
    const el = $(id);
    const start = copy(fig);
    start.data.forEach((t) => { t[axis] = t[axis].map(() => 0); if (Array.isArray(t.text)) t.text = t.text.map(() => ""); });
    if (REDUCED) return plot(id, fig);
    return Plotly.react(el, start.data, start.layout, CONFIG).then(() => onVisible(el, () =>
      Plotly.animate(el, { data: fig.data.map((t) => ({ [axis]: t[axis] })), traces: fig.data.map((_, i) => i) },
        { transition: { duration: 900, easing: "cubic-in-out" }, frame: { duration: 900, redraw: false } })
        .then(() => Plotly.react(el, fig.data, fig.layout, CONFIG))));
  }
  function onVisible(el, fn) {
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { io.disconnect(); fn(); } }, { threshold: 0.25 });
    io.observe(el);
  }

  // ------------------------------------------------------------------ routing
  const PAGES = ["overview", "explore", "map", "kinds", "methodology", "sources"];
  let page = "overview";
  let iso = "THA";
  const drawn = new Set();
  function route() {
    const h = location.hash.replace(/^#/, "");
    const [p, code] = h.split("/");
    if (p === "country") { page = "explore"; }          // old links
    else if (PAGES.includes(p)) page = p;
    else if (!h || p === "story") page = "overview";
    if (code && D.countries[code]) iso = code;
    document.querySelectorAll(".page").forEach((s) => { s.hidden = s.id !== page; });
    document.querySelectorAll(".links a").forEach((a) => { if (a.dataset.tab === page) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
    if (p !== "story") window.scrollTo({ top: 0, behavior: "instant" });
    render();
  }
  window.addEventListener("hashchange", route);
  document.querySelectorAll("a[data-scroll]").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault(); document.querySelector(a.getAttribute("href")).scrollIntoView({ behavior: REDUCED ? "auto" : "smooth" });
  }));
  const goCountry = (code) => { location.hash = "#explore/" + code; };

  // ------------------------------------------------------------------ overview: numbers
  $("s-everyday").textContent = `Yet they fill ${pct(O.everyday_text.canada)} of Canada's and ${pct(O.everyday_text.uk)} of the UK's warning text, and ${pct(O.everyday_text.us)} of the US's.`;
  const tt = Object.values(O.terror_text);
  $("s-terror").textContent = `Yet they fill ${pct(Math.min(...tt))} to ${pct(Math.max(...tt))} of the warning text.`;
  $("s-agree").textContent = `The UK gives a lower level than Canada in ${pct(O.agree.uk_lower_than_canada)} of places.`;
  $("n-mix").textContent = O.n_places_mix;
  const COUNT = { everyday_deaths: O.everyday_deaths, terror_deaths: O.terror_deaths, agree_canada_us: O.agree.canada_us };
  document.querySelectorAll("[data-count]").forEach((el) => {
    const target = COUNT[el.dataset.count] * 100;
    const show = (v) => { el.textContent = Math.round(v) + "%"; };
    if (REDUCED) return show(target);
    onVisible(el, () => {
      const t0 = performance.now();
      const step = (t) => { const p = Math.min(1, (t - t0) / 1300); show(target * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(step); };
      requestAnimationFrame(step);
    });
  });
  const reveal = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); reveal.unobserve(e.target); } }), { threshold: 0.12 });
  document.querySelectorAll(".reveal").forEach((el) => (REDUCED ? el.classList.add("in") : reveal.observe(el)));

  // ------------------------------------------------------------------ overview: charts
  function mixFigure(rows) {
    const s = S();
    return {
      data: CATS.map((cat, i) => ({
        type: "bar", orientation: "h", name: CAT_TEXT[cat], y: rows.map((r) => r[0]), x: rows.map((r) => r[1][cat] ?? 0),
        marker: { color: s[i], line: { width: 2, color: K().surface } },
        text: rows.map((r) => ((r[1][cat] ?? 0) >= 0.06 ? pct(r[1][cat]) : "")), textposition: "inside",
        insidetextanchor: "middle", textfont: { color: INSIDE[i], size: 13 },
        hovertemplate: `<b>%{y}</b><br>${CAT_TEXT[cat]}: %{x:.0%}<extra></extra>`,
      })),
      layout: baseLayout({ barmode: "stack", bargap: 0.32, xaxis: Object.assign(baseLayout().xaxis, { range: [0, 1], tickformat: ".0%", showgrid: false }),
        yaxis: Object.assign(baseLayout().yaxis, { autorange: "reversed" }) }),
    };
  }
  function spotlight(el, k) {
    const n = el.data.length;
    Plotly.restyle(el, { opacity: Array.from({ length: n }, (_, i) => (k === null || i === k ? 1 : 0.18)) });
  }
  function drawOverview() {
    // 1. mix
    const rows = [["How Americans died", O.deaths], ["Canada's warnings", O.text.canada],
                  ["US warnings", O.text.us], ["UK warnings", O.text.uk]];
    const mixEl = $("ov-mix");
    Promise.resolve(growIn("ov-mix", mixFigure(rows))).then(() => {
      mixEl.removeAllListeners?.("plotly_hover"); mixEl.removeAllListeners?.("plotly_unhover");
      mixEl.on("plotly_hover", (e) => spotlight(mixEl, e.points[0].curveNumber));
      mixEl.on("plotly_unhover", () => spotlight(mixEl, null));
    });
    $("mix-chips").innerHTML = CATS.map((c, i) => `<button class="chip" data-i="${i}" style="--c:${S()[i]}"><span class="sw"></span>${esc(CAT_TEXT[c])}</button>`).join("");
    $("mix-chips").querySelectorAll(".chip").forEach((b) => {
      b.addEventListener("mouseenter", () => spotlight(mixEl, +b.dataset.i));
      b.addEventListener("focus", () => spotlight(mixEl, +b.dataset.i));
      b.addEventListener("mouseleave", () => spotlight(mixEl, null));
      b.addEventListener("blur", () => spotlight(mixEl, null));
    });

    // 2. what the levels move with
    const L = O.lineup.slice().sort((a, b) => b.mean - a.mean);
    const politics = new Set(["Political instability", "Authoritarian rule", "War and conflict deaths"]);
    const s = S();
    const colors = L.map((r) => (politics.has(r.label) ? s[0] : s[1]));
    const lineup = {
      data: [{ type: "bar", orientation: "h", y: L.map((r) => r.label), x: L.map((r) => r.mean),
               marker: { color: colors }, text: L.map((r) => r.mean.toFixed(2)), textposition: "outside",
               textfont: { color: K().text, size: 14 }, cliponaxis: false,
               customdata: L.map((r) => [r.canada.toFixed(2), r.us.toFixed(2), r.uk.toFixed(2)]),
               hovertemplate: "<b>%{y}</b><br>Canada %{customdata[0]} · US %{customdata[1]} · UK %{customdata[2]}<extra></extra>" }],
      layout: baseLayout({ bargap: 0.35, xaxis: Object.assign(baseLayout().xaxis, { range: [0, 0.9], showgrid: true, title: { text: "How closely the warning level moves with it", font: { color: K().muted } } }),
        yaxis: Object.assign(baseLayout().yaxis, { autorange: "reversed" }),
        annotations: [{ xref: "paper", yref: "paper", x: 1, y: 1.08, xanchor: "right", showarrow: false,
          text: `<span style="color:${s[0]}">■</span> politics and war   <span style="color:${s[1]}">■</span> everyday dangers`, font: { color: K().muted, size: 12 } }],
        margin: { l: 20, r: 30, t: 30, b: 40 } }),
    };
    const luEl = $("ov-lineup");
    Promise.resolve(growIn("ov-lineup", lineup)).then(() => {
      luEl.removeAllListeners?.("plotly_hover"); luEl.removeAllListeners?.("plotly_unhover");
      luEl.on("plotly_hover", (e) => Plotly.restyle(luEl, { "marker.opacity": [L.map((_, i) => (i === e.points[0].pointIndex ? 1 : 0.3))] }));
      luEl.on("plotly_unhover", () => Plotly.restyle(luEl, { "marker.opacity": 1 }));
    });

    // 3. map
    drawDivMap("ov-map");
    const item = (r, k) => `<li><a href="#explore/${r.iso3}" style="--k: var(--${k})"><span class="nm">${esc(r.name)}</span>` +
      `<span class="why">${esc(r.why)} · levels ${r.levels.map((v) => (v === null ? "-" : v)).join(" / ")}</span><span class="gap">${signed(r.gap)}</span></a></li>`;
    $("list-more").innerHTML = O.examples.more.map((r) => item(r, "more")).join("");
    $("list-less").innerHTML = O.examples.less.map((r) => item(r, "less")).join("");

    // 4. kinds of danger
    const order = ["Low risk", "Middling", "Road danger + high perceived", "Violent crime + high perceived", "Armed conflict + high perceived"];
    const short = { "Low risk": "Low risk", "Middling": "Middling", "Road danger + high perceived": "Road danger",
                    "Violent crime + high perceived": "Violent crime", "Armed conflict + high perceived": "Armed conflict" };
    const at = Object.fromEntries(D.archetype_table.map((r) => [r[0], r]));
    const kinds = {
      data: ISSUERS.map(([k, name], j) => ({
        type: "bar", name, x: order.map((a) => short[a]), y: order.map((a) => at[a][1 + j]),
        marker: { color: s[j], line: { width: 2, color: K().surface } },
        hovertemplate: `<b>${name}</b> · %{x}<br>average level %{y:.2f}<extra></extra>` })),
      layout: baseLayout({ barmode: "group", bargap: 0.28, bargroupgap: 0.06, showlegend: true,
        legend: { orientation: "h", x: 0, y: 1.12, font: { color: K().muted } },
        yaxis: Object.assign(baseLayout().yaxis, { range: [0, 3], tickvals: [0, 1, 2, 3], title: { text: "Average warning level (0-3)", font: { color: K().muted } } }),
        margin: { l: 20, r: 20, t: 40, b: 40 } }),
    };
    growIn("ov-kinds", kinds, "y");

    // 5. agreement
    $("gauges").innerHTML = ISSUERS.map(([k, name], j) =>
      `<div class="gauge" style="--c:${s[j]}"><div class="who">${name}</div><div class="val">${O.mean_level[k].toFixed(2)}</div>` +
      `<div class="track"><div class="fill" data-w="${(O.mean_level[k] / 3) * 100}"></div></div></div>`).join("");
    $("gauges").querySelectorAll(".fill").forEach((f) => onVisible(f, () => { f.style.width = f.dataset.w + "%"; }));
    $("pairs").innerHTML = [["Canada and US", O.agree.canada_us], ["Canada and UK", O.agree.canada_uk],
      ["US and UK", O.agree.us_uk], ["All three", O.agree.all_three]]
      .map(([n, v]) => `<span class="pair">${n} give the same level in <b>${pct(v)}</b> of places</span>`).join("");
  }

  function drawDivMap(id) {
    const fig = copy(T().divmap);
    const cb = fig.data[0].colorbar;
    cb.title = { text: "" };
    cb.ticktext = ["Warned less", "", "In line", "", "Warned more"];
    const el = $(id);
    plot(id, fig).then(() => {
      el.removeAllListeners?.("plotly_click");
      el.on("plotly_click", (e) => { const c = e.points[0].location; if (D.countries[c]) goCountry(c); });
    });
  }

  // ------------------------------------------------------------------ search + quick picks
  $("country-list").innerHTML = D.order.map(([, n]) => `<option value="${esc(n)}">`).join("");
  const sel = $("country-select");
  D.order.forEach(([code, name]) => sel.add(new Option(name, code)));
  sel.addEventListener("change", () => goCountry(sel.value));
  const tryOpen = (input) => { const c = ISO[input.value.trim().toLowerCase()]; if (c) { input.value = ""; goCountry(c); } };
  ["ov-search", "ex-search"].forEach((id) => {
    $(id).addEventListener("change", () => tryOpen($(id)));
    $(id).addEventListener("keydown", (e) => { if (e.key === "Enter") tryOpen($(id)); });
  });
  $("ov-go").addEventListener("click", () => tryOpen($("ov-search")));
  const chipsHtml = QUICK.map((c) => `<a class="chip" href="#explore/${c}">${esc(NAME[c])}</a>`).join("");
  $("quick").innerHTML = chipsHtml;
  $("quick2").innerHTML = chipsHtml;

  // ------------------------------------------------------------------ explore
  const TRANSITION = REDUCED ? undefined : { duration: 550, easing: "cubic-in-out" };
  function renderCountry() {
    const c = D.countries[iso];
    const t = T();
    sel.value = iso;
    document.title = `${c.name} - Travel Warnings vs Reality`;
    const h = $("c-name"); h.textContent = c.name; h.style.animation = "none"; void h.offsetWidth; h.style.animation = "";
    $("c-meta").innerHTML = [c.region, c.income, c.archetype ? `kind of danger: <strong>${esc(c.archetype)}</strong>` : ""]
      .filter(Boolean).map((x, i) => (i < 2 ? esc(x) : x)).join(" · ") + (c.uncertain ? " (uncertain)" : "");
    $("c-tiles").innerHTML = ISSUERS.map(([k, name], i) => {
      const lv = c.levels[k];
      const [col] = lv === null ? ["#9aa0a6"] : LEVEL[lv];
      return `<div class="tile" style="animation-delay:${i * 70}ms"><div class="who">${name}</div><div class="row">` +
        `<span class="badge l${lv}" style="--lv:${col}">${lv === null ? "-" : lv}</span>` +
        `<div><div class="txt">${esc(c.level_text[k])}</div>${c.regional[k] ? '<div class="reg">plus warnings for some regions</div>' : ""}</div></div></div>`;
    }).join("");
    $("c-tags").textContent = c.tags ? "US risk tags: " + c.tags : "";

    const ax = copy(t.axes_base);
    if (c.axes) {
      const hl = copy(t.axes_hl_trace);
      const lv = ISSUERS.map(([k]) => (c.levels[k] === null ? "-" : c.levels[k])).join(" / ");
      Object.assign(hl, { x: [c.axes[0]], y: [c.axes[1]], text: [c.name], name: c.name, customdata: [[c.name, c.archetype, lv]] });
      ax.data.push(hl);
    }
    plot("ch-axes", ax).then(() => {
      const el = $("ch-axes");
      el.removeAllListeners?.("plotly_click");
      el.on("plotly_click", (e) => { const n = e.points[0].customdata?.[0]; const code = ISO[String(n).toLowerCase()]; if (code) goCountry(code); });
    });

    const pr = copy(t.profile);
    const rows = c.profile.slice().reverse();
    Object.assign(pr.data[0], { y: rows.map((r) => r[0]), x: rows.map((r) => (r[1] === null ? 0 : r[1])), text: rows.map((r) => r[2]), customdata: rows.map((r) => [r[2]]) });
    pr.layout.transition = TRANSITION;
    plot("ch-profile", pr);

    const ex = copy(t.expected);
    const shapeTpl = (ex.layout.shapes || [])[0];
    const keys = ["harm", "full", "actual"];
    ex.data.forEach((tr, i) => { tr.x = ISSUERS.map(([k]) => (c.expected[k] ? c.expected[k][keys[i]] : null)); });
    ex.layout.shapes = [];
    ISSUERS.forEach(([k, name]) => {
      const e = c.expected[k];
      if (shapeTpl && e && e.actual !== null && e.harm !== null) ex.layout.shapes.push(Object.assign(copy(shapeTpl), { x0: e.harm, x1: e.actual, y0: name, y1: name }));
    });
    ex.layout.transition = TRANSITION;
    plot("ch-expected", ex);
    $("c-labels").innerHTML = ISSUERS.map(([k, name]) => {
      const e = c.expected[k];
      if (!e) return "";
      const dep = e.xgb_agrees === "False" && e.label !== "in line" ? " <em>(uncertain: a second model disagrees)</em>" : "";
      return `<p><strong>${name}:</strong> ${esc(D.help[e.label] || e.label)}${dep}</p>`;
    }).join("");

    const mixEl = $("ch-mix");
    if (c.mix) {
      $("c-nomix").hidden = true; mixEl.hidden = false;
      const mx = copy(t.mix);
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
    }

    const exRows = ISSUERS.map(([k, name]) => {
      const e = c.expected[k] || {};
      return `<tr><td>${name}</td><td class="num">${fmt(e.actual, 0)}</td><td class="num">${fmt(e.harm)}</td><td class="num">${fmt(e.full)}</td><td>${esc(e.label || "")}</td></tr>`;
    }).join("");
    const prRows = c.profile.map((r) => `<tr><td>${esc(r[0])}</td><td class="num">${esc(r[2])}</td><td class="num">${fmt(r[1], 0)}</td></tr>`).join("");
    $("c-table").innerHTML =
      `<div class="table-wrap"><table><tr><th>Government</th><th class="num">Actual level</th><th class="num">Supported by harm</th><th class="num">+ stability</th><th>Verdict</th></tr>${exRows}</table></div><br>` +
      `<div class="table-wrap"><table><tr><th>Measure</th><th class="num">Value</th><th class="num">Danger percentile</th></tr>${prRows}</table></div>`;
  }

  // ------------------------------------------------------------------ map page
  let filter = "all";
  document.querySelectorAll(".filters button").forEach((b) => b.addEventListener("click", () => {
    filter = b.dataset.filter;
    document.querySelectorAll(".filters button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    renderDivTable();
  }));
  $("div-search").addEventListener("input", () => renderDivTable());
  function renderDivTable() {
    const q = $("div-search").value.trim().toLowerCase();
    let rows = D.consensus.filter((r) => r.resid !== null && (!q || r.name.toLowerCase().includes(q)));
    if (filter === "above") rows = rows.filter((r) => r.resid > 0).sort((a, b) => b.resid - a.resid);
    if (filter === "below") rows = rows.filter((r) => r.resid < 0).sort((a, b) => a.resid - b.resid);
    const head = `<thead><tr><th>Place</th><th>Gap (levels)</th><th class="num">Check</th><th class="num">Canada</th><th class="num">US</th><th class="num">UK</th><th>Flagged by</th></tr></thead>`;
    $("div-table").innerHTML = head + "<tbody>" + rows.map((r) => {
      const k = r.resid > 0 ? "more" : "less";
      const w = Math.min(Math.abs(r.resid) / 2.3, 1) * 90;
      const flags = [r.above ? `<span class="pill more">${r.above} above</span>` : "", r.below ? `<span class="pill less">${r.below} below</span>` : ""].join(" ");
      return `<tr><td><a href="#explore/${r.iso3}">${esc(r.name)}</a></td>` +
        `<td><span class="gapbar" style="width:${w}px;background:var(--${k})"></span><b>${signed(r.resid)}</b></td>` +
        `<td class="num">${signed(r.resid_xgb)}</td>` + r.levels.map((v) => `<td class="num">${v === null ? "-" : v}</td>`).join("") + `<td>${flags}</td></tr>`;
    }).join("") + "</tbody>";
  }

  // ------------------------------------------------------------------ kinds page
  const archSel = $("arch-select");
  Object.keys(D.templates.light.archmaps).forEach((n) => archSel.add(new Option(n, n)));
  archSel.value = "Road danger + high perceived";
  archSel.addEventListener("change", () => plot("ch-archmap", copy(T().archmaps[archSel.value])));
  $("arch-table").innerHTML = `<thead><tr><th>Kind of danger</th><th class="num">Canada average level</th><th class="num">US</th><th class="num">UK</th><th class="num">Places</th></tr></thead><tbody>` +
    D.archetype_table.map((r) => `<tr><td>${esc(r[0])}</td>${r.slice(1, 4).map((v) => `<td class="num">${fmt(v)}</td>`).join("")}<td class="num">${r[4]}</td></tr>`).join("") + "</tbody>";

  // ------------------------------------------------------------------ methodology + sources
  $("methodology-body").innerHTML = D.methodology_html;
  const groups = [...new Set(D.sources.map((s) => s.group))];
  $("sources-body").innerHTML = groups.map((g) => `<h3 class="src-group">${esc(g)}</h3>` + D.sources.filter((s) => s.group === g).map((s) => {
    const meta = [`<span class="fmt">${esc(s.format)}</span>`,
      s.records ? `<span>${s.records.toLocaleString()} ${s.urls.length > 2 ? "rows in the latest file" : "records"}</span>` : "",
      s.updated ? `<span>source dated ${esc(s.updated)}</span>` : "",
      s.fetched ? `<span>downloaded ${esc(s.fetched)}</span>` : "",
      `<span>${esc(s.terms)}</span>`].filter(Boolean).join("");
    const urls = s.urls.map((u) => (u.includes("{") ? `<li><code>${esc(u)}</code></li>` : `<li><a href="${esc(u)}" target="_blank" rel="noopener">${esc(u)}</a></li>`)).join("");
    return `<div class="src"><h4>${esc(s.name)}</h4><p class="pub">${esc(s.publisher)}</p><p class="what">${esc(s.what)}</p><ul class="urls">${urls}</ul><div class="meta">${meta}</div></div>`;
  }).join("")).join("");

  // ------------------------------------------------------------------ render
  function render() {
    if (page === "overview" && !drawn.has("overview")) { drawn.add("overview"); drawOverview(); }
    if (page === "explore") renderCountry();
    if (page === "map") { drawDivMap("ch-divmap"); renderDivTable(); }
    if (page === "kinds") { plot("ch-archmulti", copy(T().archmulti)); plot("ch-archmap", copy(T().archmaps[archSel.value])); }
    if (page !== "overview") drawn.delete("overview");
  }
  route();
})();
