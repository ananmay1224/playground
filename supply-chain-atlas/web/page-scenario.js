// The scenario page: the backtest read the other way round.
//
// "If a price moves" (?view=price&series=<id>&move=<percent>): every listed company
// the graph links to that price, with the share move its measured loading implies.
// "What a company depends on" (?view=company&company=<id>): every price one company
// is linked to, sized for a 10% rise.
//
// Exposures come from atlas/scenarios.py (ATLAS_BACKTEST.scenarios); this page only
// multiplies them by the move. share move = exp(loading * ln(1 + price move)) - 1,
// the same arithmetic as `scenarios.share_move`. See docs/model/scenarios.md.
(function () {
  "use strict";
  const { P, $, el, countryName } = AT;
  const info = AT.info;
  const B = window.ATLAS_BACKTEST, L = B && B.links, SC = B && B.scenarios;
  const S = L ? L.series : {};
  const CO = L ? L.companies || {} : {};
  const EX = SC ? SC.exposures : [];
  const LINKED = EX.filter((e) => e.basis !== "unexplained");
  const OTHER = EX.filter((e) => e.basis === "unexplained");

  const params = new URLSearchParams(location.search);
  const ui = {
    view: params.get("view") === "company" ? "company" : "price",
    series: params.get("series"),
    move: Number(params.get("move")),
    company: params.get("company"),
  };
  if (!S[ui.series]) ui.series = S["wb-copper"] ? "wb-copper" : Object.keys(S)[0];
  if (!isFinite(ui.move) || !params.get("move")) ui.move = 20;
  ui.move = Math.max(-50, Math.min(50, Math.round(ui.move)));
  const linkedCos = [...new Set(LINKED.map((e) => e.company))];
  if (!linkedCos.includes(ui.company)) ui.company = linkedCos.includes("freeport-mcmoran") ? "freeport-mcmoran" : linkedCos[0];

  function syncURL() {
    const q = new URLSearchParams();
    q.set("view", ui.view);
    if (ui.view === "price") { q.set("series", ui.series); q.set("move", String(ui.move)); }
    else q.set("company", ui.company);
    history.replaceState(null, "", location.pathname + "?" + q);
    AT.drawNav();
  }

  // ------------------------------------------------------------ words
  const name = (c) => AT.coName(c).replace(/\s*\(.*\)$/, "");
  const poss = (c) => name(c) + (/s$/.test(name(c)) ? "'" : "'s");
  const matWord = (m) => (P[m] ? P[m].name : m).replace(/ \(.*\)$/, "").toLowerCase();
  // "Natural gas, Europe" -> "Natural gas (Europe)"; the World Bank spells it "Aluminum".
  const sName = (id) => { const n = ((S[id] || {}).name || id).replace(/\bAluminum\b/, "Aluminium"); const i = n.indexOf(", ");
    return i > 0 ? n.slice(0, i) + " (" + n.slice(i + 2) + ")" : n; };
  const sWord = (id) => { const n = sName(id); return n[0].toLowerCase() + n.slice(1); };
  const list = (xs) => xs.length <= 1 ? xs.join("") : xs.slice(0, -1).join(", ") + " and " + xs[xs.length - 1];
  const THE = ["US", "GB", "NL", "AE", "PH", "CZ"];
  const the = (cc) => (THE.includes(cc) ? "the " : "") + countryName(cc);
  const signed = (x, d) => { const t = Math.abs(x * 100).toFixed(d == null ? 1 : d);
    return (Number(t) === 0 ? "" : x > 0 ? "+" : "−") + t + "%"; };
  const ticker = (e) => (e.listing || "").split(":")[1] || "";
  const shareMove = (b, m) => (b == null ? null : Math.exp(b * Math.log1p(Math.max(-0.95, Math.min(1, m)))) - 1);
  // The industry a row belongs to: the material it's linked through, else what the company makes.
  const industryOfRow = (e) => (e.via && e.via.length ? AT.industryOf(e.via[e.via.length - 1]) : industryOfCompany(e.company));
  const industryOfCompany = (c) => { const mk = (CO[c] || {}).makes || []; return mk.length ? AT.industryOf(mk[0]) : "Other"; };

  const VERDICT = {
    confirmed: { label: "Clear match", tone: "good",
      why: "The graph's direction held up: the shares moved this way with the price, by more than chance explains." },
    unclear: { label: "Too close to call", tone: "meh",
      why: "The graph expects this direction, but the measured effect is small or noisy. The range includes no effect at all." },
    contradicted: { label: "Clear miss", tone: "bad",
      why: "The shares moved the opposite way to what the graph expects. The size shown is what the shares actually did." },
    graph_only: { label: "Not sized", tone: "meh",
      why: "The graph links them, but there isn't enough share-price history to measure how strongly." },
    spurious: { label: "No link in the atlas", tone: "warn",
      why: "The shares moved with this price, but nothing in the atlas connects them. Usually a shared commodity cycle (#49)." },
  };
  const verdictOf = (e) => (e.basis === "graph_only" ? "graph_only" : e.verdict);
  function pill(v) {
    const d = VERDICT[v] || VERDICT.unclear;
    const p = el("span", { class: "vpill " + d.tone });
    p.appendChild(el("b", {}, { good: "✓", bad: "✗", warn: "!", meh: "○" }[d.tone]));
    p.appendChild(document.createTextNode(d.label));
    return p;
  }

  function pathText(e) {
    const v = (e.via || []).map(matWord), s = S[e.series] || {};
    const where = (e.countries || []).length ? " in " + list(e.countries.map(the)) : "";
    const price = sWord(e.series);
    if (e.basis === "unexplained")
      return "Nothing in the atlas connects " + name(e.company) + " to " + matWord(s.material) +
        ". The shares moved with it anyway.";
    if (e.role === "sells") {
      const at = s.proxy ? ", or close to it" : "";
      return v.length > 1
        ? "Makes " + v[0] + where + ", which sells at the " + price + " price" + at + ". Higher price, higher revenue."
        : "Makes " + v[0] + where + ", sold at the " + price + " price" + at + ". Higher price, higher revenue.";
    }
    if (e.role === "buys") {
      const made = v[v.length - 1];
      return v.length > 2
        ? "Makes " + made + where + " from " + list(v.slice(1, -1)) + ", made from " + v[0] + ". A cost two steps up."
        : "Makes " + made + where + " from " + v[0] + ". Higher price, higher costs.";
    }
    return "Both makes and buys " + matWord(s.material) + ", so the graph doesn't call a direction.";
  }
  const missText = (e) => e.verdict === "contradicted"
    ? " But its shares " + (e.loading > 0 ? "rose" : "fell") + " with this price: the graph is missing something here."
    : "";
  const chainText = (e) => (e.via || []).map(matWord).join(" → ");

  const TEXT = {
    move: "A move here means the monthly average price is this much higher (or lower) than the month before.\n\n" +
      "The share move is how far the company's shares moved beyond their home market index over that month and " +
      "the next, on average, for a move like this since 2005.",
    series: "World Bank and BLS monthly prices, the same ones the backtest uses. Urea stands in for ammonia. " +
      "European gas prices only reach companies with plants in Europe.",
    rows: "Each row is a company the supply chain links to this price. The bar is the expected share move; the " +
      "thin line is the range the data allows (about 95%). A striped bar means the range includes zero: the graph " +
      "expects that direction, but the size can't be told apart from no effect.\n\nHover a row for the numbers; " +
      "click it to see everything that company depends on.",
    other: "These companies have no link to this price in the atlas, but their shares moved with it anyway. Most are " +
      "other commodity producers riding the same cycle: when metals rise, aluminium smelters rise with copper.\n\n" +
      "In the backtest " + (L ? Math.round(L.summary.spurious_rate * 100) + "% of " + L.summary.placebos : "18% of") +
      " unlinked pairs do this, against about 5% from chance alone, so some rows here are noise and most of the rest " +
      "is the shared cycle (#49). It's real shared risk, but not a supply-chain effect, so it's kept apart.",
    company: "Each row is a price the graph links this company to, sized for a 10% rise. Rows are separate: " +
      "prices that move together (copper and aluminium, wheat and maize) can't be added up, because each size " +
      "already includes some of the others. Click a row to run that price as a scenario.",
  };

  // ------------------------------------------------------------ bars
  // Axis from the smallest to the largest value shown (always including 0), in round steps,
  // so a list where everything rises doesn't waste half its width on losses.
  function niceStep(v) {
    const p = Math.pow(10, Math.floor(Math.log10(v)));
    return [1, 2, 2.5, 5, 10].map((m) => m * p).find((x) => x >= v);
  }
  function scale(rows, move) {
    let lo = 0, hi = 0;
    for (const e of rows) for (const b of [e.loading, e.low, e.high]) {
      const v = shareMove(b, move);
      if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    }
    if (hi - lo < 0.02) { hi = Math.max(hi, 0.01); lo = Math.min(lo, -0.01); }
    const step = niceStep((hi - lo) / 4);
    lo = Math.floor(lo / step + 1e-9) * step; hi = Math.ceil(hi / step - 1e-9) * step;
    return { lo, hi, step, x: (v) => 100 * (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) };
  }

  function axis(sc) {
    const a = el("div", { class: "sc-row sc-axis", "aria-hidden": "true" });
    a.appendChild(el("span", { class: "sc-who" }));
    const t = el("div", { class: "sc-track" });
    const d = sc.step < 0.01 ? 1 : 0;
    for (let v = sc.lo; v <= sc.hi + 1e-9; v += sc.step) {
      const s = el("span", { class: "sc-tick" }, Math.abs(v) < 1e-9 ? "0" : signed(v, d));
      s.style.left = sc.x(v) + "%";
      t.appendChild(s);
    }
    a.appendChild(t);
    a.appendChild(el("span", { class: "sc-val" }));
    return a;
  }

  // One row: who, bar, value, then how they're linked. `head` is what names the row
  // (a company in the price view, a price in the company view).
  function row(e, move, sc, head, onClick) {
    const v = verdictOf(e);
    const m = shareMove(e.loading, move);
    const lo = shareMove(e.low, move), hi = shareMove(e.high, move);
    const r = el("div", { class: "sc-row" + (e.basis === "unexplained" ? " dim" : ""), tabindex: "0", role: "button" });
    const who = el("div", { class: "sc-who" });
    who.appendChild(el("b", {}, head[0]));
    if (head[1]) who.appendChild(el("small", {}, head[1]));
    r.appendChild(who);

    const t = el("div", { class: "sc-track" });
    const x = sc.x, z = x(0);
    const zero = el("span", { class: "zero" });
    zero.style.left = z + "%";
    t.appendChild(zero);
    if (m != null) {
      const unsure = lo != null && lo < 0 && hi > 0;
      const bar = el("span", { class: "bar " + (m >= 0 ? "gain" : "loss") + (unsure ? " unsure" : "") });
      bar.style.left = Math.min(z, x(m)) + "%";
      bar.style.width = Math.abs(x(m) - z) + "%";
      t.appendChild(bar);
      if (lo != null) {
        const w = el("span", { class: "whisker" + (x(lo) <= 0 ? " cut-left" : "") + (x(hi) >= 100 ? " cut-right" : "") });
        w.style.left = x(lo) + "%";
        w.style.width = x(hi) - x(lo) + "%";
        t.appendChild(w);
      }
    } else {
      const dir = el("span", { class: "sc-dir " + (e.sign * move >= 0 ? "gain" : "loss") },
        (e.sign * move >= 0 ? "▲ rises" : "▼ falls") + ", size not measured");
      if (z > 70) dir.style.right = 100 - z + "%"; else dir.style.left = z + "%";
      t.appendChild(dir);
    }
    r.appendChild(t);
    r.appendChild(el("span", { class: "sc-val" }, m == null ? "?" : signed(m)));

    const path = el("div", { class: "sc-path" });
    path.appendChild(pill(v));
    path.appendChild(el("span", {}, pathText(e) + missText(e)));
    r.appendChild(path);

    const tipRows = [
      ["Expected", m == null ? "direction only" : signed(m) + " beyond the market"],
      ["Range", lo == null ? "" : signed(Math.min(lo, hi)) + " to " + signed(Math.max(lo, hi))],
      ["Loading", e.loading == null ? "" : (e.loading < 0 ? "−" : "") + Math.abs(e.loading).toFixed(2) +
        " (share move per unit of log price move)"],
      ["Measured over", e.n ? e.n + " months" : ""],
      ["Through", e.via && e.via.length ? chainText(e) : ""],
      ["Listing", e.listing.replace(":", " · ")],
    ];
    const show = (evt) => AT.showCard(evt, { kicker: sName(e.series), title: AT.fullName(e.company),
      sub: VERDICT[v] ? VERDICT[v].why : "", rows: tipRows });
    r.addEventListener("pointermove", show);
    r.addEventListener("pointerleave", AT.hideTip);
    r.addEventListener("click", onClick);
    r.addEventListener("keydown", (k) => { if (k.key === "Enter" || k.key === " ") { k.preventDefault(); onClick(); } });
    return r;
  }

  function rowsBox(rows, move, headOf, clickOf) {
    const box = el("div", { class: "chart sc-rows" });
    const sc = scale(rows, move);
    box.appendChild(axis(sc));
    for (const e of rows) box.appendChild(row(e, move, sc, headOf(e), clickOf(e)));
    return box;
  }

  // ------------------------------------------------------------ price view
  const SERIES_ORDER = Object.keys(S).sort((a, b) =>
    AT.industryOf(S[a].material).localeCompare(AT.industryOf(S[b].material)) || sName(a).localeCompare(sName(b)));

  function drawSeriesPick() {
    const box = $("series-pick");
    box.replaceChildren();
    const groups = {};
    for (const id of SERIES_ORDER) (groups[AT.industryOf(S[id].material)] = groups[AT.industryOf(S[id].material)] || []).push(id);
    for (const g of Object.keys(groups)) {
      const row = el("div", { class: "sc-group" });
      row.appendChild(el("span", { class: "label" }, g));
      for (const id of groups[g]) {
        const n = LINKED.filter((e) => e.series === id).length;
        const b = el("button", { type: "button", class: "pill", "aria-pressed": String(id === ui.series) });
        b.appendChild(document.createTextNode(sName(id).replace(/^Natural gas /, "Gas ")));
        b.appendChild(el("span", { class: "count" }, String(n)));
        b.title = n + " linked compan" + (n === 1 ? "y" : "ies");
        b.addEventListener("click", () => { ui.series = id; drawPrice(); });
        row.appendChild(b);
      }
      box.appendChild(row);
    }
  }

  // How often a monthly move this big happened, so a scenario can be judged as ordinary or extreme.
  function moveContext() {
    const pts = (S[ui.series] || {}).points || [];
    const m = ui.move / 100;
    if (!pts.length || !m) return "";
    let n = 0, best = null;
    for (let i = 1; i < pts.length; i++) {
      const ch = pts[i][1] / pts[i - 1][1] - 1;
      if ((m > 0 && ch >= m) || (m < 0 && ch <= m)) n++;
      if (!best || (m > 0 ? ch > best[1] : ch < best[1])) best = [pts[i][0], ch];
    }
    const since = pts[0][0].slice(0, 4);
    const word = sName(ui.series);
    const when = (k) => new Date(k + "-01T00:00:00Z").toLocaleDateString("en", { month: "short", year: "numeric", timeZone: "UTC" });
    return n
      ? word + " has moved " + signed(m, 0) + " or more in a month " + n + " time" + (n > 1 ? "s" : "") + " since " + since +
        " (the biggest was " + signed(best[1], 0) + " in " + when(best[0]) + ")."
      : word + " hasn't moved that far in a single month since " + since + " (the biggest was " + signed(best[1], 0) +
        " in " + when(best[0]) + "). This would be a record.";
  }

  function drawMove() {
    $("move-readout").replaceChildren();
    const b = el("b", { class: ui.move >= 0 ? "gain" : "loss" }, signed(ui.move / 100, 0));
    $("move-readout").appendChild(b);
    $("move-readout").appendChild(el("span", {}, " " + sWord(ui.series) + " price"));
    $("move").value = ui.move;
    for (const p of $("presets").children) p.setAttribute("aria-pressed", String(Number(p.dataset.v) === ui.move));
    $("move-context").textContent = moveContext();
  }

  function drawPrice() {
    const move = ui.move / 100;
    drawSeriesPick();
    drawMove();
    const rows = LINKED.filter((e) => e.series === ui.series);
    // Most exposed first, whichever way it goes.
    const sized = rows.filter((e) => e.loading != null).sort((a, b) => Math.abs(b.loading) - Math.abs(a.loading));
    const unsized = rows.filter((e) => e.loading == null);
    const all = sized.concat(unsized);
    const ups = all.filter((e) => (e.loading != null ? e.loading : e.sign) * move > 0);
    const downs = all.filter((e) => (e.loading != null ? e.loading : e.sign) * move < 0);

    // hero
    const hero = $("price-hero");
    hero.replaceChildren();
    const main = el("div", { class: "vh-main" });
    const big = el("div", { class: "vh-big" });
    big.appendChild(el("b", {}, String(all.length)));
    big.appendChild(el("span", {}, " exposed"));
    main.appendChild(big);
    const t = el("div", { class: "vh-text" });
    t.appendChild(el("h2", {}, all.length
      ? "If " + sWord(ui.series) + " " + (move >= 0 ? "rises" : "falls") + " " + signed(Math.abs(move), 0).replace("+", "") +
        ", " + ups.length + " compan" + (ups.length === 1 ? "y" : "ies") + " should gain and " + downs.length + " lose."
      : "Nothing in the atlas is linked to " + sWord(ui.series) + " yet."));
    const top = sized.filter((e) => e.verdict !== "contradicted")[0];
    const sub = el("p", { class: "sub" }, top && move
      ? "Most exposed: " + name(top.company) + ", " + signed(shareMove(top.loading, move)) + " beyond its market over that " +
        "month and the next. That's an average from the past, not a forecast. "
      : "");
    sub.appendChild(info(TEXT.move, "What the numbers mean"));
    t.appendChild(sub);
    main.appendChild(t);
    hero.appendChild(main);
    const tiles = el("div", { class: "vh-tiles" });
    for (const [label, rowsOf, tone] of [["Gain", ups, "gain"], ["Lose", downs, "loss"],
      ["Clear matches", all.filter((e) => e.verdict === "confirmed"), ""]]) {
      const d = el("div", { class: "vh-tile" });
      d.appendChild(el("div", { class: "vh-tile-top" }, label));
      d.appendChild(el("div", { class: "vh-n " + tone }, String(rowsOf.length)));
      tiles.appendChild(d);
    }
    hero.appendChild(tiles);

    // rows
    $("price-title").textContent = "Who's exposed to " + sWord(ui.series);
    $("price-sub").textContent = all.length
      ? "Expected share move beyond the market, over the month of the price move and the next."
      : "";
    const box = $("price-rows");
    box.replaceChildren();
    if (all.length) box.appendChild(rowsBox(all, move, (e) => [name(e.company), ticker(e) + " · " + industryOfRow(e)],
      (e) => () => { ui.company = e.company; setView("company"); }));
    else box.appendChild(el("p", { class: "note" }, "No listed company in the atlas makes or buys this. Add sites to " +
      "data/sites/ and rerun the backtest."));

    const others = OTHER.filter((e) => e.series === ui.series)
      .sort((a, b) => Math.abs(b.loading) - Math.abs(a.loading));
    drawOther($("price-other"), others, move, "Also moved with " + sWord(ui.series) + ", with no link in the atlas",
      (e) => [name(e.company), ticker(e) + " · " + industryOfRow(e)],
      (e) => () => { if (linkedCos.includes(e.company)) { ui.company = e.company; setView("company"); } });
    syncURL();
  }

  function drawOther(box, rows, move, title, headOf, clickOf) {
    box.replaceChildren();
    box.hidden = !rows.length;
    if (!rows.length) return;
    const s = el("summary", {}, title + " (" + rows.length + ")");
    box.appendChild(s);
    const p = el("p", { class: "sub" }, "Kept apart: shared commodity risk, not a supply-chain effect. ");
    p.appendChild(info(TEXT.other, "Moved together anyway"));
    box.appendChild(p);
    box.appendChild(rowsBox(rows, move, headOf, clickOf));
  }

  // ------------------------------------------------------------ company view
  function drawCompanyPick() {
    const box = $("company-pick");
    box.replaceChildren();
    const groups = {};
    for (const c of linkedCos) (groups[industryOfCompany(c)] = groups[industryOfCompany(c)] || []).push(c);
    for (const g of Object.keys(groups).sort()) {
      const row = el("div", { class: "sc-group" });
      row.appendChild(el("span", { class: "label" }, g));
      for (const c of groups[g].sort((a, b) => name(a).localeCompare(name(b)))) {
        const b = el("button", { type: "button", class: "pill", "aria-pressed": String(c === ui.company) }, name(c));
        b.addEventListener("click", () => { ui.company = c; drawCompany(); });
        row.appendChild(b);
      }
      box.appendChild(row);
    }
  }

  function drawCompany() {
    drawCompanyPick();
    const c = ui.company, prof = CO[c] || {};
    const rows = LINKED.filter((e) => e.company === c).sort((a, b) =>
      (a.loading == null) - (b.loading == null) || Math.abs(b.loading || 0) - Math.abs(a.loading || 0));
    $("company-title").textContent = "What moves " + poss(c) + " shares";
    $("company-rows-info").replaceChildren(info(TEXT.company, "Reading this"));
    const where = (prof.countries || []).length ? " in " + list(prof.countries.map(the)) : "";
    $("company-sub").textContent = AT.fullName(c) + " (" + (prof.listing || "").replace(":", " · ") + ") makes " +
      list((prof.makes || []).map(matWord)) + where + ". Each row is the expected share move for a 10% rise in that price.";
    const box = $("company-rows");
    box.replaceChildren();
    box.appendChild(rowsBox(rows, 0.1, (e) => [sName(e.series), e.role === "sells" ? "sells" : e.role === "buys" ? "buys, " +
      (e.depth === 2 ? "two steps up" : "one step up") : e.role],
      (e) => () => { ui.series = e.series; ui.move = 10; setView("price"); }));
    const others = OTHER.filter((e) => e.company === c).sort((a, b) => Math.abs(b.loading) - Math.abs(a.loading));
    drawOther($("company-other"), others, 0.1, "Other prices its shares moved with, with no link in the atlas",
      (e) => [sName(e.series), "no link"], (e) => () => { ui.series = e.series; ui.move = 10; setView("price"); });
    syncURL();
  }

  // ------------------------------------------------------------ modes, guide, reading notes
  function setView(v) {
    ui.view = v;
    for (const m of ["price", "company"]) {
      $("mode-" + m).setAttribute("aria-selected", String(m === v));
      $("view-" + m).hidden = m !== v;
    }
    AT.hideTip();
    if (v === "price") drawPrice(); else drawCompany();
    window.scrollTo({ top: 0 });
  }

  function drawGuide() {
    const g = $("guide");
    const col = (title, steps) => {
      const d = el("div", { class: "guide-col" });
      d.appendChild(el("h3", {}, title));
      const ol = el("ol");
      for (const s of steps) ol.appendChild(el("li", {}, s));
      d.appendChild(ol);
      return d;
    };
    g.appendChild(col("If a price moves", [
      "Pick a price. The number on each button is how many listed companies the atlas links to it.",
      "Drag the slider or pick a preset. The line under it says how often a move that big has happened.",
      "Read the bars: blue gains, orange loses. A striped bar means the size can't be told apart from zero.",
      "Hover a row for the numbers. Click it to see everything that company depends on.",
    ]));
    g.appendChild(col("What a company depends on", [
      "Pick a company, grouped by what it makes.",
      "Each row is a price it's linked to, sized for a 10% rise, with the path through its supply chain.",
      "Click a row to run that price as a scenario.",
    ]));
    g.appendChild(el("p", { class: "note" }, "This shows exposure, not a forecast. Anything with an ⓘ explains " +
      "itself: hover over it, tab to it, or tap it."));
    $("guide-toggle").addEventListener("click", () => {
      const open = g.hidden;
      g.hidden = !open;
      $("guide-toggle").setAttribute("aria-expanded", String(open));
    });
  }

  function drawRead() {
    const box = $("read");
    box.replaceChildren();
    box.appendChild(el("h2", {}, "How far to trust these numbers"));
    const ul = el("ul", { class: "limits" });
    const items = [
      ["It's exposure, not a forecast. ", "The backtests found the market prices these links within a day of the price " +
        "move. Knowing who's exposed tells you what a view on a price implies, or why a stock moved. It doesn't let " +
        "you trade ahead of the move."],
      ["The directions are well tested. ", "Looking back, the graph called the direction right in " +
        (L ? L.summary.agree + " of " + L.summary.predicted : "most") + " price links, and every seller moved with " +
        "what it sells."],
      ["The sizes are probably too big. ", "Each size comes from one price at a time, so it also picks up whatever " +
        "moves with that price, like the commodity cycle. That's also why two scenarios can't be added together (#49)."],
      ["It's an average from the past. ", "Hedging, contracts and a company's mix all change. A size measured over " +
        "2005 to today may not hold for next year."],
      ["Only prices in the store. ", "There's no chip price yet, so chip makers don't appear. A price that isn't " +
        "here can't be moved."],
    ];
    for (const [b, t] of items) {
      const li = el("li");
      li.appendChild(el("b", {}, b));
      li.appendChild(document.createTextNode(t));
      ul.appendChild(li);
    }
    box.appendChild(ul);
    if (SC) box.appendChild(el("p", { class: "note" }, "Rule " + SC.rule + ", generated " + B.generated +
      ". Ranges are ±" + SC.z + " standard errors."));
  }

  // ------------------------------------------------------------ start
  AT.drawNav();
  drawGuide();
  drawRead();
  if (!SC || !EX.length) {
    $("view-price").hidden = false;
    $("price-rows").appendChild(el("p", { class: "note" }, "No scenario data yet. Run `python -m atlas links --write` " +
      "after fetching share prices with `tools/prices.py shares`."));
    return;
  }
  $("mode-price-stat").textContent = Object.keys(S).length + " prices";
  $("mode-company-stat").textContent = linkedCos.length + " companies";
  $("series-info").appendChild(info(TEXT.series, "The prices"));
  $("move-info").appendChild(info(TEXT.move, "What a move means"));
  $("price-rows-info").appendChild(info(TEXT.rows, "Reading the bars"));
  for (const v of [-30, -10, 10, 30]) {
    const b = el("button", { type: "button", class: "chip", "data-v": String(v) }, signed(v / 100, 0));
    b.addEventListener("click", () => { ui.move = v; drawPrice(); });
    $("presets").appendChild(b);
  }
  $("move").addEventListener("input", (e) => { ui.move = Number(e.target.value); drawPrice(); });
  $("mode-price").addEventListener("click", () => setView("price"));
  $("mode-company").addEventListener("click", () => setView("company"));
  setView(ui.view);
})();
