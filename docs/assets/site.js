// Static explorer: fills chart templates (built in Python, see viz/site.py) with Plotly.js.
(async function () {
  const D = await (await fetch("assets/data.json")).json();
  const ISSUERS = [["canada", "Canada"], ["us", "US"], ["uk", "UK"]];
  const CONFIG = { displayModeBar: false, responsive: true, scrollZoom: false };
  const copy = (o) => JSON.parse(JSON.stringify(o));
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = (v, nd = 2) => (v === null || v === undefined ? "-" : Number(v).toFixed(nd));
  const signed = (v) => (v === null || v === undefined ? "-" : (v > 0 ? "+" : "") + Number(v).toFixed(2));

  // ---------------------------------------------------------------- theme
  const themeSel = $("theme");
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  themeSel.value = localStorage.getItem("theme") || "auto";
  function applyTheme() {
    const v = themeSel.value;
    if (v === "auto") delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = v;
  }
  const mode = () => {
    const v = themeSel.value;
    return v === "auto" ? (media.matches ? "dark" : "light") : v;
  };
  const T = () => D.templates[mode()];
  themeSel.addEventListener("change", () => { localStorage.setItem("theme", themeSel.value); applyTheme(); render(); });
  media.addEventListener("change", () => { if (themeSel.value === "auto") render(); });
  applyTheme();

  // ---------------------------------------------------------------- tabs + routing
  let tab = "findings";
  let iso = "THA";
  function readHash() {
    const m = location.hash.match(/^#(findings|country|divergence|archetypes|about)(?:\/([A-Z]{3}))?$/);
    if (m) { tab = m[1]; if (m[2] && D.countries[m[2]]) iso = m[2]; }
  }
  function show(t, push = true) {
    tab = t;
    document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === t)));
    document.querySelectorAll(".panel").forEach((p) => { p.hidden = p.id !== t; });
    if (push) history.replaceState(null, "", "#" + t + (t === "country" ? "/" + iso : ""));
    render();
  }
  document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => show(b.dataset.tab)));
  window.addEventListener("hashchange", () => { readHash(); show(tab, false); });

  function plot(id, fig) {
    const el = $(id);
    Plotly.react(el, fig.data, fig.layout, CONFIG);
  }

  // ---------------------------------------------------------------- findings
  $("findings").innerHTML = D.findings_html;

  // ---------------------------------------------------------------- country explorer
  const sel = $("country-select");
  D.order.forEach(([code, name]) => sel.add(new Option(name, code)));
  sel.addEventListener("change", () => { iso = sel.value; history.replaceState(null, "", "#country/" + iso); render(); });

  function renderCountry() {
    const c = D.countries[iso];
    const t = T();
    sel.value = iso;
    $("c-name").textContent = c.name;
    $("c-meta").innerHTML = `${esc(c.region)} &middot; ${esc(c.income)} &middot; archetype: <strong>${esc(c.archetype)}</strong>` +
      (c.uncertain ? " (uncertain assignment)" : "");
    $("c-tiles").innerHTML = ISSUERS.map(([k, name]) => {
      const lv = c.levels[k];
      const reg = c.regional[k] ? " &middot; plus regional warnings" : "";
      return `<div class="tile"><div class="who">${name}</div><div class="lvl">${lv === null ? "-" : lv + " / 3"}</div>` +
        `<div class="txt">${esc(c.level_text[k])}${reg}</div></div>`;
    }).join("");
    $("c-tags").textContent = c.tags ? "US risk tags: " + c.tags : "";

    // two axes: base scatter + highlighted place
    const ax = copy(t.axes_base);
    if (c.axes) {
      const h = copy(t.axes_hl_trace);
      const lv = ISSUERS.map(([k]) => (c.levels[k] === null ? "-" : c.levels[k])).join(" / ");
      Object.assign(h, { x: [c.axes[0]], y: [c.axes[1]], text: [c.name], name: c.name, customdata: [[c.name, c.archetype, lv]] });
      ax.data.push(h);
    }
    plot("ch-axes", ax);

    // measured profile (template rows are bottom-up)
    const pr = copy(t.profile);
    const rows = c.profile.slice().reverse();
    Object.assign(pr.data[0], {
      y: rows.map((r) => r[0]), x: rows.map((r) => (r[1] === null ? 0 : r[1])),
      text: rows.map((r) => r[2]), customdata: rows.map((r) => [r[2]]),
    });
    plot("ch-profile", pr);

    // rating vs expected
    const ex = copy(t.expected);
    const shapeTpl = (ex.layout.shapes || [])[0];
    const keys = ["harm", "full", "actual"];
    ex.data.forEach((tr, i) => { tr.x = ISSUERS.map(([k]) => (c.expected[k] ? c.expected[k][keys[i]] : null)); });
    ex.layout.shapes = [];
    ISSUERS.forEach(([k, name]) => {
      const e = c.expected[k];
      if (shapeTpl && e && e.actual !== null && e.harm !== null)
        ex.layout.shapes.push(Object.assign(copy(shapeTpl), { x0: e.harm, x1: e.actual, y0: name, y1: name }));
    });
    plot("ch-expected", ex);
    $("c-labels").innerHTML = ISSUERS.map(([k, name]) => {
      const e = c.expected[k];
      if (!e) return "";
      const dep = e.xgb_agrees === "False" && e.label !== "in line" ? " <em>(depends on the model: the tree model disagrees)</em>" : "";
      return `<p><strong>${name}:</strong> ${esc(e.label)}${dep}. ${esc(D.help[e.label] || "")}</p>`;
    }).join("");

    // deaths vs text mix
    const mixEl = $("ch-mix");
    if (c.mix) {
      $("c-nomix").hidden = true; mixEl.hidden = false;
      const mx = copy(t.mix);
      const cats = Object.keys(D.category_text);
      mx.data.forEach((tr, i) => {
        const m = c.mix.cats[cats[i]];
        tr.y = c.mix.rows;
        tr.x = m.x;
        tr.text = m.x.map((v) => (v !== null && v >= 0.08 ? Math.round(v * 100) + "%" : ""));
        tr.customdata = c.mix.rows.map((r, j) => [m.n[j], r === "US deaths" ? "deaths" : "text chunks"]);
      });
      plot("ch-mix", mx);
    } else {
      Plotly.purge(mixEl); mixEl.hidden = true; $("c-nomix").hidden = false;
    }

    // table view
    const exRows = ISSUERS.map(([k, name]) => {
      const e = c.expected[k] || {};
      return `<tr><td>${name}</td><td class="num">${fmt(e.actual, 0)}</td><td class="num">${fmt(e.harm)}</td>` +
        `<td class="num">${fmt(e.full)}</td><td>${esc(e.label || "")}</td></tr>`;
    }).join("");
    const prRows = c.profile.map((r) => `<tr><td>${esc(r[0])}</td><td class="num">${esc(r[2])}</td><td class="num">${fmt(r[1], 0)}</td></tr>`).join("");
    $("c-table").innerHTML =
      `<div class="table-wrap"><table><tr><th>Issuer</th><th class="num">Actual</th><th class="num">Harm supports</th><th class="num">+ stability</th><th>Verdict</th></tr>${exRows}</table></div>` +
      `<div class="table-wrap"><table><tr><th>Measure</th><th class="num">Value</th><th class="num">Danger percentile</th></tr>${prRows}</table></div>`;
  }

  // ---------------------------------------------------------------- divergence
  let filter = "all";
  document.querySelectorAll(".filters button").forEach((b) => b.addEventListener("click", () => {
    filter = b.dataset.filter;
    document.querySelectorAll(".filters button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    renderDivTable();
  }));
  function renderDivTable() {
    let rows = D.consensus.filter((r) => r.resid !== null);
    if (filter === "above") rows = rows.filter((r) => r.resid > 0).sort((a, b) => b.resid - a.resid);
    if (filter === "below") rows = rows.filter((r) => r.resid < 0).sort((a, b) => a.resid - b.resid);
    const head = `<tr><th>Place</th><th class="num">Mean residual</th><th class="num">Trees</th>` +
      `<th class="num">Canada</th><th class="num">US</th><th class="num">UK (2 = 2-3)</th><th>Flags</th></tr>`;
    $("div-table").innerHTML = head + rows.map((r) => {
      const flags = [r.above ? `${r.above} above` : "", r.below ? `${r.below} below` : ""].filter(Boolean).join(", ");
      return `<tr><td><a href="#country/${r.iso3}">${esc(r.name)}</a></td><td class="num">${signed(r.resid)}</td>` +
        `<td class="num">${signed(r.resid_xgb)}</td>` + r.levels.map((v) => `<td class="num">${v === null ? "-" : v}</td>`).join("") +
        `<td>${flags}</td></tr>`;
    }).join("");
  }

  // ---------------------------------------------------------------- archetypes
  const archSel = $("arch-select");
  Object.keys(D.templates.light.archmaps).forEach((n) => archSel.add(new Option(n, n)));
  archSel.addEventListener("change", () => plot("ch-archmap", copy(T().archmaps[archSel.value])));
  $("arch-table").innerHTML = `<tr><th>Archetype</th><th class="num">Canada mean level</th><th class="num">US</th><th class="num">UK</th><th class="num">Places</th></tr>` +
    D.archetype_table.map((r) => `<tr><td>${esc(r[0])}</td>${r.slice(1, 4).map((v) => `<td class="num">${fmt(v)}</td>`).join("")}<td class="num">${r[4]}</td></tr>`).join("");

  // ---------------------------------------------------------------- render the visible tab
  function render() {
    if (tab === "country") renderCountry();
    if (tab === "divergence") { plot("ch-divmap", copy(T().divmap)); renderDivTable(); }
    if (tab === "archetypes") {
      plot("ch-archmulti", copy(T().archmulti));
      plot("ch-archmap", copy(T().archmaps[archSel.value]));
    }
  }

  readHash();
  show(tab, false);
})();
