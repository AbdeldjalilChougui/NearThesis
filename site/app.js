/* NEAR on the Evidence — dashboard renderer. Reads window.NT_DATA (written by
   `python3 -m nearthesis build` from out/analysis.json). No network calls. */
(function () {
  "use strict";
  const D = window.NT_DATA;
  const $ = (s, el = document) => el.querySelector(s);
  const h = (tag, attrs = {}, ...kids) => {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") el.className = v;
      else if (k === "html") el.innerHTML = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v);
    }
    for (const kid of kids.flat()) if (kid != null) el.append(kid.nodeType ? kid : document.createTextNode(kid));
    return el;
  };

  // ------------------------------------------------------------ formatting
  const usd = (v) => {
    if (v == null || !isFinite(v)) return "n/a";
    if (v === 0) return "$0";
    const a = Math.abs(v);
    for (const [d, s] of [[1e12, "T"], [1e9, "B"], [1e6, "M"], [1e3, "K"]])
      if (a >= d) return "$" + (v / d).toFixed(a < 10 * d ? 2 : 1) + s;
    return "$" + v.toFixed(2);
  };
  const num = (v) => {
    if (v == null || !isFinite(v)) return "n/a";
    const a = Math.abs(v);
    if (a >= 1e9) return (v / 1e9).toFixed(2) + "B";
    if (a >= 1e6) return (v / 1e6).toFixed(2) + "M";
    if (a >= 1e4) return (v / 1e3).toFixed(1) + "K";
    return v.toLocaleString("en-US", { maximumFractionDigits: 2 });
  };
  const pct = (v, d = 1, sign = false) => v == null || !isFinite(v) ? "n/a"
    : (sign && v > 0 ? "+" : "") + (v * 100).toFixed(d) + "%";
  const times = (v) => v == null ? "n/a" : v.toLocaleString("en-US", { maximumFractionDigits: 1 }) + "x";
  const fmtv = (v) => v == null ? "n/a" : Math.abs(v) >= 1000 ? num(v) : (+v.toPrecision(4)).toString();

  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  // ------------------------------------------------------------ theme
  const charts = [];
  function setTheme(t) {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem("nt-theme", t); } catch (e) {}
    redrawAll();
  }
  $("#theme").addEventListener("click", () => {
    const cur = document.documentElement.dataset.theme ||
      (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    setTheme(cur === "dark" ? "light" : "dark");
  });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => redrawAll());

  // ------------------------------------------------------------ chart plumbing
  function baseOptions(extra = {}) {
    const grid = css("--grid"), muted = css("--muted"), ink2 = css("--ink-2");
    return Chart.helpers.merge({
      responsive: true, maintainAspectRatio: false, animation: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { labels: { color: ink2, boxWidth: 12, boxHeight: 12, usePointStyle: true, pointStyle: "rectRounded" } },
        tooltip: { backgroundColor: css("--surface"), titleColor: css("--ink"), bodyColor: ink2,
          borderColor: css("--axis"), borderWidth: 1, padding: 10, displayColors: true, boxPadding: 4 },
      },
      scales: {
        x: { grid: { display: false }, border: { color: css("--axis") },
          ticks: { color: muted, autoSkip: true, maxTicksLimit: 8, maxRotation: 0 } },
        y: { grid: { color: grid }, border: { display: false }, ticks: { color: muted, maxTicksLimit: 6 } },
      },
      elements: { line: { borderWidth: 2, tension: 0.15 }, point: { radius: 0, hoverRadius: 4, hitRadius: 8 },
        bar: { borderRadius: 4, borderSkipped: "start" } },
    }, extra);
  }
  function mount(canvas, build) {
    const entry = { canvas, build, chart: null };
    entry.chart = new Chart(canvas, build());
    charts.push(entry);
  }
  function redrawAll() {
    for (const e of charts) { e.chart.destroy(); e.chart = new Chart(e.canvas, e.build()); }
  }
  const tick = (fn) => ({ callback: function (v) { return fn(this.getLabelForValue ? v : v); } });

  // ------------------------------------------------------------ chart registry
  const C = D.charts;
  const S = D.sections;
  const line1 = (key, label, fmt, color = "--s1") => () => ({
    type: "line",
    data: { labels: C[key].labels, datasets: [{ label, data: C[key].values, borderColor: css(color),
      backgroundColor: css(color) }] },
    options: baseOptions({ plugins: { legend: { display: false },
      tooltip: { callbacks: { label: (c) => `${label}: ${fmt(c.parsed.y)}` } } },
      scales: { y: { ticks: { callback: (v) => fmt(v) } } } }),
  });
  const seriesTable = (key, label, fmt) => ({ cols: ["Week", label],
    rows: C[key].labels.map((l, i) => [l, fmt(C[key].values[i])]).reverse() });

  const REG = {
    active_accounts: { cap: "Weekly average of daily active accounts on NEAR since 2022 (NearBlocks).",
      chart: line1("active_accounts", "Active accounts / day", num), table: () => seriesTable("active_accounts", "Active accounts / day", num) },
    txns: { cap: "Weekly average of daily transactions since 2022 (NearBlocks).",
      chart: line1("txns", "Transactions / day", num), table: () => seriesTable("txns", "Transactions / day", num) },
    new_accounts: { cap: "Weekly average of new accounts created per day (NearBlocks).",
      chart: line1("new_accounts", "New accounts / day", num, "--s3"), table: () => seriesTable("new_accounts", "New accounts / day", num) },
    intents_volume: { cap: "Weekly NEAR Intents swap volume in USD since launch (DefiLlama near-intents adapter).",
      chart: () => ({ type: "bar", data: { labels: C.intents_volume.labels, datasets: [{ label: "Intents volume / week",
        data: C.intents_volume.values, backgroundColor: css("--s1"), maxBarThickness: 14 }] },
        options: baseOptions({ plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => "Volume: " + usd(c.parsed.y) } } },
          scales: { y: { ticks: { callback: (v) => usd(v) } } } }) }),
      table: () => seriesTable("intents_volume", "Volume (USD)", usd) },
    net_supply_growth: { cap: "Net NEAR supply growth, rolling 30 days, annualised. The step down is the inflation cut from 5% to 2.5% (protocol v81).",
      chart: line1("net_supply_growth", "Net supply growth (annualised, %)", (v) => v.toFixed(2) + "%"),
      table: () => seriesTable("net_supply_growth", "Net supply growth (%/yr)", (v) => v.toFixed(3) + "%") },
    accrual_monthly: { cap: "Per month, in USD: value of new NEAR issued to stakers vs NEAR burned (gas) and bought back (Intents revenue). The last month is partial.",
      chart: () => ({ type: "bar", data: { labels: C.accrual_monthly.labels, datasets: [
        { label: "Issued (dilution)", data: C.accrual_monthly.issuance, backgroundColor: css("--s2"), maxBarThickness: 18 },
        { label: "Burned (gas)", data: C.accrual_monthly.burn, backgroundColor: css("--s1"), maxBarThickness: 18 },
        { label: "Bought back (Intents)", data: C.accrual_monthly.buyback, backgroundColor: css("--s3"), maxBarThickness: 18 }] },
        options: baseOptions({ plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${usd(c.parsed.y)}` } } },
          scales: { y: { ticks: { callback: (v) => usd(v) } } } }) }),
      table: () => ({ cols: ["Month", "Issued", "Burned", "Bought back", "Coverage"], rows: C.accrual_monthly.labels.map((m, i) => {
        const a = C.accrual_monthly; return [m, usd(a.issuance[i]), usd(a.burn[i]), usd(a.buyback[i]),
          pct((a.burn[i] + a.buyback[i]) / a.issuance[i])]; }).reverse() }) },
    pf: { cap: "Market cap / trailing-year fees (log scale; lower = cheaper per dollar of fees). NEAR shown on gas alone and with Intents fees.",
      chart: () => {
        const rows = C.pf.labels.map((l, i) => ({ l: l === "Near" ? "NEAR (gas only)" : l, v: C.pf.values[i], near: l === "Near" }))
          .concat(C.pf.extra.map((e) => ({ l: e.label, v: e.value, near: true }))).sort((a, b) => a.v - b.v);
        return { type: "bar", data: { labels: rows.map((r) => r.l), datasets: [{ label: "P/F", data: rows.map((r) => r.v),
          backgroundColor: rows.map((r) => css(r.near ? "--s1" : "--peer")), maxBarThickness: 18 }] },
          options: baseOptions({ indexAxis: "y", interaction: { mode: "nearest", axis: "y", intersect: false },
            plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => "P/F: " + times(c.parsed.x) } } },
            scales: { x: { type: "logarithmic", grid: { display: true, color: css("--grid") }, ticks: { callback: (v) => [10, 100, 1000, 10000].includes(v) ? times(v) : "" } },
              y: { grid: { display: false }, ticks: { color: css("--ink-2"), autoSkip: false } } } }) };
      },
      table: () => ({ cols: ["Chain", "Market cap", "Fees (1y)", "P/F"], rows: S.valuation.rows.map((r) => [r.chain, usd(r.market_cap), usd(r.fees_1y), times(r.p_f)])
        .concat([["NEAR incl. Intents fees", usd(S.valuation.near_market_cap), usd(S.valuation.near_market_cap / S.valuation.pf_near_gas_plus_intents_fees), times(S.valuation.pf_near_gas_plus_intents_fees)]]) }) },
    leadlag: { cap: "Correlation of weekly % change in Intents volume (or price) with active-account changes N weeks later. Bars inside the grey band are noise.",
      chart: () => ({ type: "bar", data: { labels: C.leadlag.lags.map((l) => l + "w"), datasets: [
        { label: "Intents volume leads", data: C.leadlag.intents, backgroundColor: css("--s1"), maxBarThickness: 16, order: 2 },
        { label: "Price leads", data: C.leadlag.price, backgroundColor: css("--s2"), maxBarThickness: 16, order: 2 },
        { type: "line", label: "Noise band (+2/sqrt n)", data: C.leadlag.lags.map(() => C.leadlag.threshold), borderColor: css("--muted"), borderWidth: 1, order: 1 },
        { type: "line", label: "Noise band (-2/sqrt n)", data: C.leadlag.lags.map(() => -C.leadlag.threshold), borderColor: css("--muted"), borderWidth: 1, order: 1 }] },
        options: baseOptions({ plugins: { legend: { labels: { filter: (i) => i.datasetIndex < 3 } },
          tooltip: { callbacks: { label: (c) => `${c.dataset.label}: r = ${c.parsed.y.toFixed(2)}` } } },
          scales: { x: { title: { display: true, text: "lag (weeks)", color: css("--muted") } }, y: { min: -0.5, max: 0.5 } } }) }),
      table: () => ({ cols: ["Lag", "r (Intents)", "r (price)"], rows: C.leadlag.lags.map((l, i) => [l + "w", C.leadlag.intents[i]?.toFixed(3), C.leadlag.price[i]?.toFixed(3)]) }) },
    price: { cap: "NEAR price in USD, weekly average (NearBlocks daily price).", chart: line1("price", "Price", (v) => "$" + (+v).toFixed(2), "--s2"),
      table: () => seriesTable("price", "Price (USD)", (v) => "$" + (+v).toFixed(2)) },
    tvl: { cap: "DeFi TVL on NEAR in USD, weekly average (DefiLlama).", chart: line1("tvl", "TVL", usd, "--s3"), table: () => seriesTable("tvl", "TVL", usd) },
    stablecoins: { cap: "Stablecoin supply on NEAR in USD, weekly average (DefiLlama).", chart: line1("stablecoins", "Stablecoins", usd), table: () => seriesTable("stablecoins", "Stablecoins", usd) },
    stake: { cap: "Share of total stake held by the 20 largest validators (NEAR RPC, current epoch).",
      chart: () => ({ type: "bar", data: { labels: C.stake.labels, datasets: [{ label: "Share of stake", data: C.stake.values,
        backgroundColor: css("--s1"), maxBarThickness: 12 }] },
        options: baseOptions({ indexAxis: "y", interaction: { mode: "nearest", axis: "y", intersect: false },
          plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => c.parsed.x.toFixed(2) + "% of stake" } } },
          scales: { x: { grid: { display: true, color: css("--grid") }, ticks: { callback: (v) => v + "%" } },
            y: { ticks: { autoSkip: false, font: { size: 10 }, color: css("--ink-2") } } } }) }),
      table: () => ({ cols: ["Validator", "Stake (NEAR)", "Share"], rows: S.top_validators.map((v) => [v.account_id, num(v.stake), pct(v.share, 2)]) }) },
    commits: { cap: "Weekly commits across tracked repos, stacked by GitHub org (near vs nearai), last 52 weeks.",
      chart: () => ({ type: "bar", data: { labels: C.commits.labels, datasets: [
        { label: "near", data: C.commits.near, backgroundColor: css("--s1"), stack: "c" },
        { label: "nearai", data: C.commits.nearai, backgroundColor: css("--s2"), stack: "c" }] },
        options: baseOptions({ scales: { x: { stacked: true }, y: { stacked: true } } }) }),
      table: () => ({ cols: ["Repo", "Commits 52w", "Last 13w", "Prior 13w"], rows: Object.entries(S.dev.per_repo || {})
        .map(([r, v]) => [r, v.commits_52w, v.commits_last_13w, v.commits_prev_13w]) }) },
  };

  function tableEl(t) {
    return h("table", {}, h("thead", {}, h("tr", {}, t.cols.map((c, i) => h("th", { class: i ? "num" : "" }, c)))),
      h("tbody", {}, t.rows.map((r) => h("tr", {}, r.map((c, i) => h("td", { class: i ? "num" : "" }, String(c ?? "n/a")))))));
  }
  function chartBlock(id) {
    const def = REG[id];
    if (!def || !C[id]) return h("p", { class: "srcs" }, `Chart "${id}" unavailable in this snapshot.`);
    const canvas = h("canvas", { role: "img", "aria-label": def.cap });
    const det = h("details", {}, h("summary", {}, "Show data table"));
    det.addEventListener("toggle", () => { if (det.open && !det.dataset.done) { det.append(h("div", { class: "tablewrap" }, tableEl(def.table()))); det.dataset.done = 1; } }, { once: false });
    const block = h("div", { class: "chart", id: "chart-" + id }, h("p", { class: "cap" }, def.cap), h("div", { class: "box" }, canvas), det);
    queueMicrotask(() => mount(canvas, def.chart));
    return block;
  }

  // ------------------------------------------------------------ header
  const files = Object.values(D.sources);
  const ok = files.filter((f) => f.status === "ok").length;
  $("#fresh").append(
    h("span", {}, "Snapshot ", h("b", {}, D.snapshot)),
    h("span", {}, "Chain data through ", h("b", {}, D.as_of)),
    h("span", {}, "Analysis generated ", h("b", {}, D.generated_at.replace("T", " ").replace("Z", " UTC"))),
    h("span", {}, "Sources ", h("b", {}, `${ok}/${files.length} ok`)));

  const it = S.intents, mon = S.monetary, acc = S.accrual, us = S.usage, val = S.valuation;
  const kpi = (v, l, s) => h("div", { class: "kpi" }, h("div", { class: "v" }, v), h("div", { class: "l" }, l), s ? h("div", { class: "s" }, s) : null);
  $("#kpis").append(
    kpi(usd(it.intents_volume_365d), "NEAR Intents volume, last 365 days", `${pct(it.intents_volume_90d_change, 0, true)} quarter over quarter`),
    kpi(times(it.intents_fees_vs_gas_fees), "Intents fees vs L1 gas fees (1y)", `${usd(it.intents_fees_365d)} vs ${usd(it.gas_fees_usd_365d_defillama)}`),
    kpi(pct(mon.max_inflation_rate, 1) + " / " + pct(mon.burn_share, 0), "Max inflation / gas burned", "read from live protocol config"),
    kpi(pct(acc.coverage_90d, 1), "Issuance offset by burn + buyback (90d)", `${usd(acc.burn_usd_90d + acc.buyback_usd_90d)} of ${usd(acc.issuance_usd_90d)}`),
    kpi(pct(us.active_accounts.yoy_90d, 0, true), "Daily active accounts, YoY (90d avg)", `${num(us.active_accounts.avg_90d)} per day now`));

  $("#verdict-list").append(...D.verdict.map((l) => h("li", {}, l)));

  // ------------------------------------------------------------ scorecard + claims
  const badge = (v) => h("span", { class: "badge " + v.replace(" ", "_") }, v);
  $("#scoregrid").append(...D.claims.map((c) => h("a", { class: "card score", href: "#" + c.id.toLowerCase() },
    h("div", { class: "id" }, c.id, h("span", { class: "stance" }, c.stance)), h("div", { class: "t" }, c.title), badge(c.verdict))));

  const srcLink = (s) => D.sources[s] ? h("a", { href: D.sources[s].url.split(" ")[0], target: "_blank", rel: "noopener" }, s) : s;
  const condRow = (c, kill) => h("tr", {}, h("td", {}, c.label), h("td", { class: "num" }, fmtv(c.actual)),
    h("td", { class: "num" }, `${c.op} ${fmtv(c.target)}`),
    h("td", { class: c.holds ? (kill ? "kill-yes" : "yes") : "no" }, c.holds == null ? "no data" : c.holds ? (kill ? "TRIGGERED" : "holds") : (kill ? "not triggered" : "fails")));

  const claimsEl = $("#claims");
  claimsEl.append(h("h2", {}, "Claims, evidence and kill criteria"));
  for (const c of D.claims) {
    const ev = h("ul", { class: "evidence" }, c.evidence.map((e) => h("li", {}, e.text, " ",
      h("span", { class: "srcs" }, "(", ...e.src.flatMap((s, i) => i ? [", ", srcLink(s)] : [srcLink(s)]), ")"))));
    const tests = h("table", { class: "tests" },
      h("thead", {}, h("tr", {}, h("th", {}, "Test"), h("th", { class: "num" }, "Actual"), h("th", { class: "num" }, "Threshold"), h("th", {}, "Result"))),
      h("tbody", {}, h("tr", {}, h("td", { colspan: 4 }, h("b", {}, "Support"))), c.support.map((x) => condRow(x, false)),
        h("tr", {}, h("td", { colspan: 4 }, h("b", {}, "What would prove us wrong"))), c.kill.map((x) => condRow(x, true))));
    claimsEl.append(h("div", { class: "card claim", id: c.id.toLowerCase() },
      h("div", { class: "head" }, h("h2", {}, `${c.id}. ${c.title}`), badge(c.verdict), h("span", { class: "stance" }, c.stance)),
      h("p", { class: "hyp" }, c.hypothesis),
      h("div", { class: "grid2" },
        h("div", {}, h("h3", { style: "margin-top:0" }, "Evidence"), ev, h("h3", {}, "Tests"), h("div", { class: "overflow" }, tests),
          h("h3", {}, "Risks"), h("ul", { class: "risks" }, c.risks.map((r) => h("li", {}, r)))),
        h("div", {}, (c.charts || []).map(chartBlock)))));
  }

  // ------------------------------------------------------------ scenario model
  const base = D.scenarios.baseline;
  const cfg = D.scenarios.config;
  const resolve = (spec) => {
    const a = { ...base };
    for (const [k, v] of Object.entries(spec)) {
      if (k.startsWith("_") || v === "baseline") continue;
      a[k] = (v && typeof v === "object" && "x_baseline" in v) ? base[k] * v.x_baseline : v;
    }
    return a;
  };
  const presets = Object.keys(cfg).filter((k) => !k.startsWith("_"));
  const state = resolve(cfg.base || {});
  const CTL = [
    ["intents_volume_growth", "Intents volume growth / yr", -0.75, 3, 0.05, (v) => pct(v, 0, true)],
    ["gas_fee_growth", "Gas fee growth / yr", -0.5, 2, 0.05, (v) => pct(v, 0, true)],
    ["price_usd", "NEAR price (USD)", 0.5, 30, 0.1, (v) => "$" + v.toFixed(2)],
    ["price_growth", "Price growth / yr", -0.5, 1, 0.05, (v) => pct(v, 0, true)],
    ["buyback_rate", "Buyback rate (% of Intents volume)", 0, 0.004, 0.00001, (v) => pct(v, 3)],
    ["inflation_rate", "Gross issuance / yr", 0, 0.05, 0.0005, (v) => pct(v, 2)],
    ["years", "Horizon (years)", 1, 10, 1, (v) => String(v)],
  ];
  const inputs = {};
  for (const [k, label, min, max, step, f] of CTL) {
    const out = h("b", {}, f(state[k]));
    const inp = h("input", { type: "range", min, max, step, value: state[k], "aria-label": label });
    inp.addEventListener("input", () => { state[k] = +inp.value; out.textContent = f(state[k]); markPreset(null); updateModel(); });
    inputs[k] = { inp, out, f };
    $("#controls").append(h("div", { class: "ctl" }, h("label", {}, label, out), inp));
  }
  const presetBtns = {};
  function markPreset(name) { for (const [n, b] of Object.entries(presetBtns)) b.setAttribute("aria-pressed", String(n === name)); }
  for (const p of presets) {
    const b = h("button", { type: "button", "aria-pressed": "false", title: cfg[p]._why || "" }, cfg[p]._label || p);
    b.addEventListener("click", () => {
      Object.assign(state, resolve(cfg[p]));
      for (const [k, o] of Object.entries(inputs)) { o.inp.value = state[k]; o.out.textContent = o.f(state[k]); }
      markPreset(p); updateModel();
    });
    presetBtns[p] = b;
    $("#presets").append(b);
  }
  markPreset("base");
  const reset = h("button", { type: "button" }, "Reset to measured baseline");
  reset.addEventListener("click", () => presetBtns.base ? presetBtns.base.click() : null);
  $("#presets").append(reset);

  function updateModel() {
    const r = NTModel.project(state);
    $("#model-kpis").replaceChildren(
      kpi(r.breakeven_year ? "Year " + r.breakeven_year : "Not within " + state.years + "y", "Burn + buyback >= issuance"),
      kpi(pct(r.final_coverage, 1), `Coverage in year ${state.years}`),
      kpi(pct(r.cumulative_net_dilution, 2), "Cumulative net dilution", "share of today's supply"),
      kpi(usd(r.year1_intents_volume_for_breakeven_usd), "Intents volume needed in year 1", `trailing year: ${usd(base.intents_volume_usd)}`));
    if (modelEntry) { modelEntry.chart.destroy(); modelEntry.chart = new Chart(modelEntry.canvas, modelEntry.build()); }
  }
  let modelEntry = null;
  const modelChart = () => {
    const maxY = Math.max(state.years, 5);
    const labels = Array.from({ length: maxY }, (_, i) => "Year " + (i + 1));
    const ds = presets.map((p, i) => {
      const r = NTModel.project({ ...resolve(cfg[p]), years: maxY });
      const col = ["--s2", "--peer", "--s3"][i] || "--muted";
      return { label: cfg[p]._label || p, data: r.years.map((y) => y.coverage * 100), borderColor: css(col), backgroundColor: css(col) };
    });
    const mine = NTModel.project({ ...state, years: maxY });
    ds.unshift({ label: "Your assumptions", data: mine.years.map((y) => y.coverage * 100), borderColor: css("--s1"), backgroundColor: css("--s1"), borderWidth: 3 });
    ds.push({ label: "100% (no dilution)", data: labels.map(() => 100), borderColor: css("--muted"), borderWidth: 1, pointRadius: 0 });
    return { type: "line", data: { labels, datasets: ds }, options: baseOptions({
      elements: { point: { radius: 3 } },
      plugins: { tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${c.parsed.y.toFixed(1)}%` } } },
      scales: { y: { type: "logarithmic", ticks: { callback: (v) => [0.1, 1, 10, 100, 1000, 10000].includes(v) ? v + "%" : "" } } } }) };
  };
  const mc = $("#c-model");
  modelEntry = { canvas: mc, build: modelChart, chart: new Chart(mc, modelChart()) };
  charts.push(modelEntry);
  updateModel();

  const sens = D.scenarios.sensitivity;
  $("#heat").append(h("thead", {}, h("tr", {}, h("th", {}, "Intents growth / yr"), sens.price_multiple.map((m) => h("th", {}, m + "x price")))),
    h("tbody", {}, sens.intents_growth.map((g, i) => h("tr", {}, h("td", {}, pct(g, 0, true)),
      sens.coverage[i].map((v) => h("td", { class: v >= 1 ? "hit" : "" }, pct(v, 0)))))));

  // ------------------------------------------------------------ sources
  $("#src-table").append(h("thead", {}, h("tr", {}, ["Source", "Provider", "Endpoint", "Fetched (UTC)", "Status"].map((c) => h("th", {}, c)))),
    h("tbody", {}, Object.entries(D.sources).map(([n, m]) => h("tr", {}, h("td", {}, h("code", {}, n)), h("td", {}, m.provider),
      h("td", {}, h("a", { href: m.url.split(" ")[0], target: "_blank", rel: "noopener" }, m.url)),
      h("td", {}, (m.fetched_at || m.attempted_at || "").replace("T", " ").replace("Z", "")),
      h("td", { class: m.status === "ok" ? "yes" : "kill-yes" }, m.status)))));
  if (D.not_used?.length) $("#not-used").append(h("h3", {}, "Evaluated, not used"),
    h("ul", { class: "risks" }, D.not_used.map((x) => h("li", {}, h("a", { href: x.url, target: "_blank", rel: "noopener" }, x.name), ": " + x.why))));
})();
