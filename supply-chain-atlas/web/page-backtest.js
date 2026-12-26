// The backtest page: two checks of the atlas against what really happened.
//
// "Do prices move shares?" (?view=links): for every listed company and price series,
// the sign the graph predicted (atlas/backtest.py predict_links) against the measured
// monthly loading, from web/backtest.js. Told in plain words: what the graph says,
// what happened, and whether they agree.
//
// "Could we have seen it coming?" (?view=shocks&event=<id>&cutoff=<date>): a past
// event judged with only what had been published by a cut-off. Impact is precomputed
// by export.py for a few cut-offs per event (ATLAS.events); the page picks one.
(function () {
  "use strict";
  const { A, P, state, $, el, sv, pct1, shortName, fullName, countryName, tierTag, rangeText } = AT;
  const info = AT.info;
  const EV = A.events || {};
  const NEWS = {};
  for (const n of A.news || []) NEWS[n.id] = n;
  const ids = Object.keys(EV).sort((a, b) => ((NEWS[b] || {}).start || "").localeCompare((NEWS[a] || {}).start || "") || a.localeCompare(b));
  const B = window.ATLAS_BACKTEST, L = B && B.links;

  const params = new URLSearchParams(location.search);
  const ui = {
    view: params.get("view") || (params.get("event") ? "shocks" : "links"),
    group: params.get("group") || "",
    pair: params.get("pair") || "",
    evGroup: "",
  };
  function syncURL() {
    const q = new URLSearchParams();
    q.set("view", ui.view);
    if (ui.view === "links") {
      if (ui.group) q.set("group", ui.group);
      if (ui.pair) q.set("pair", ui.pair);
    } else if (state.event) {
      q.set("event", state.event);
      const c = EV[state.event].cutoffs[state.ci];
      if (state.ci) q.set("cutoff", c.as_of || "now");
    }
    history.replaceState(null, "", location.pathname + "?" + q);
    AT.drawNav();
  }

  // ------------------------------------------------------------ words
  const name = (c) => AT.coName(c);
  const poss = (c) => name(c) + (/s$/.test(name(c)) ? "'" : "'s");
  const matName = (m) => (P[m] ? P[m].name : m);
  const matWord = (m) => matName(m).replace(/ \(.*\)$/, "").toLowerCase();   // "ammonia", not "Ammonia (fixed nitrogen)"
  // "Natural gas, Europe" -> "Natural gas (Europe)"; lower-cased for use mid-sentence.
  const sName = (id) => { const n = (S[id] || {}).name || id; const i = n.indexOf(", ");
    return i > 0 ? n.slice(0, i) + " (" + n.slice(i + 2) + ")" : n; };
  const sWord = (id) => { const n = sName(id); return n[0].toLowerCase() + n.slice(1); };
  const pctAbs = (x) => (Math.abs(x) < 0.05 ? "0" : Math.abs(x).toFixed(1)) + "%";
  const list = (xs) => xs.length <= 1 ? xs.join("") : xs.slice(0, -1).join(", ") + " and " + xs[xs.length - 1];
  const VERDICT = {
    confirmed: { icon: "✓", label: "Clear match", tone: "good",
      why: "The shares moved the way the graph predicted, by enough that chance is an unlikely explanation." },
    contradicted: { icon: "✗", label: "Clear miss", tone: "bad",
      why: "The shares clearly moved the opposite way. Misses are the most useful results: they show what the graph is missing." },
    unclear: { icon: "○", label: "Too close to call", tone: "meh",
      why: "The move was too small or too noisy to tell apart from no effect. Not evidence either way." },
    spurious: { icon: "!", label: "False alarm", tone: "warn",
      why: "The graph sees no link here, but the numbers look linked anyway: what chance alone produces about 1 time in 20." },
    quiet: { icon: "○", label: "No link, as expected", tone: "meh", why: "No link predicted, and none seen." },
    too_short: { icon: "–", label: "Not enough history", tone: "meh", why: "Fewer than 36 months of share prices." },
  };
  const TEXT = {
    score: "For each company the graph says, before looking at any prices, which way its shares should move with each " +
      "price in its supply chain: up with what it sells, down with what it buys.\n\nThen up to 20 years of monthly share " +
      "prices show what happened. A pair counts as right when the shares moved the predicted way, however small.",
    naive: "A lazy guess to beat. Shares and commodity prices both tend to rise when the economy grows, so " +
      "\"everything moves up together\" already gets some right. The graph is only adding something if it does better.",
    groups: "Filter by what the company makes. Each company card lists every price the graph links it to.",
    card: "Each row is one price. The arrow is the prediction: ↑ the shares should rise with it (the company sells " +
      "it), ↓ they should fall (the company buys it, or something made from it).\n\nThe bar is what happened: the dot is " +
      "the best estimate, the line the likely range. Right of the centre line means the shares rose when the price rose.\n\n" +
      "Click a row for the full story.",
    market: "Shares rise and fall with the whole stock market. That's taken out first, using the index of the company's " +
      "own exchange (the S&P 500 for New York, OBX for Oslo, the IPC for Mexico), so what's left is the company's own move.",
    range: "If the method's assumptions hold, there's a 95% chance the true effect is in this range. A range that " +
      "crosses zero means we can't tell which way it goes.",
    chart: "The monthly average price, from the World Bank or the US Bureau of Labor Statistics. The shaded part is " +
      "the period the test used.\n\nShare prices aren't drawn: the free sources they come from don't allow " +
      "republishing them, so only statistics computed from them are shown.",
    explain: "Looking back: if you already know which way the commodity moved this month, does the graph tell you " +
      "which way the shares went? That's explaining, and it's what the headline above scores.",
    forecast: "Looking ahead: at the end of each month, take the commodity's published price change and the graph's " +
      "prediction, and call whether the shares will beat their market next month. Nothing published later is used, " +
      "not even to fit how the stock follows its market (that uses the five years before each call).\n\n" +
      "50% is a coin flip. Anything well above it, over thousands of calls, would be an edge.",
    partners: "Investors have been found slow to pass news along a supply link: a good month for a customer's " +
      "shares (more orders) shows up in its supplier's shares the month after (Cohen and Frazzini, 2008).\n\n" +
      "Here: for each supplier and customer named in a 10-K, call the supplier's next month from the customer's " +
      "this month. Every unlinked pair of listed companies is a placebo.",
    drift: "The second-order test (rule drift-v1). Markets price the obvious victim of a shock on the day. The idea: " +
      "they may price the indirect effects (competitors who gain, buyers who pay more) more slowly.\n\nAt the close of " +
      "day 1, call competitors up and buyers down if the commodity's futures price rose over days 0–1 (the other way " +
      "if it fell), and check the move beyond the market over days 2–20. Placebo: the same companies and rule on " +
      "ordinary dates before each event.",
    eventcalls: "On the day of each past shock, using the graph as known then: did the companies it hit fall, and " +
      "their competitors rise, over the next five trading days?",
    placebo: "Like a sugar pill in a drug trial. We also test every pair where the graph sees no link at all, such " +
      "as chipmakers against wheat. If our yardstick is fair, about 5 in 100 of those should look linked by chance.\n\n" +
      "More than that means the yardstick is too generous, so borderline results deserve extra doubt.",
    events: "Past supply shocks. Hand-entered events are checked; ones drafted automatically from news and hazard " +
      "feeds carry an \"Unreviewed\" badge until a person checks them.",
    time: "Move along the timeline to see what the atlas could have said on that day, using only facts and " +
      "sources published by then. Nothing learned later leaks in.\n\nA filled dot means new information changed the " +
      "answer on that date; a hollow one means nothing new had come out.",
    impact: "Share of world supply lost is a range, low to high, because we don't always know which plants a " +
      "company's output comes from.\n\nEvidence tiers: 0 reported by a source, 1 located (a plant sits in the affected " +
      "area), 2 statistical (from trade data), 3 reasoned (plausible, nobody reported it).",
    reaction: "For each company the model linked to the event on its start date, how its shares moved each trading " +
      "day beyond what its own stock market did. Day 0 is the first trading day on or after the event.\n\n" +
      "Hit companies should fall (they lose output), competitors rise (prices go up, they sell more), buyers fall " +
      "(their input gets scarce). The verdict uses the move over days 0 to 5.\n\nWith a handful of events, other news " +
      "on the same day can swamp the event: treat single results as anecdotes.",
    timing: "Each bar is how much of the share move lines up with the price change that many months earlier (left) " +
      "or later (right). Bars past the centre to the right mean the shares moved before the monthly average price " +
      "did.\n\nFilled bars are clear (|t| ≥ 2); faint ones could be noise. With 7 bars per pair, one faint-looking " +
      "clear bar can be luck.",
  };
  function verdictPill(v, big) {
    const d = VERDICT[v] || { icon: "", label: v, tone: "meh", why: "" };
    const s = el("span", { class: "vpill " + d.tone + (big ? " big" : "") });
    s.appendChild(el("b", { "aria-hidden": "true" }, d.icon));
    s.appendChild(document.createTextNode(d.label));
    return s;
  }

  // ------------------------------------------------------------ modes
  function setView(v) {
    ui.view = v;
    for (const m of ["links", "shocks"]) {
      $("mode-" + m).setAttribute("aria-selected", String(m === v));
      $("view-" + m).hidden = m !== v;
    }
    AT.hideTip();
    syncURL();
  }
  $("mode-links").addEventListener("click", () => setView("links"));
  $("mode-shocks").addEventListener("click", () => setView("shocks"));

  // ------------------------------------------------------------ guide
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
    g.appendChild(col("Do prices move shares?", [
      "Read the headline: how often the graph called the direction right, against a lazy guess.",
      "Pick what the companies make (fertiliser, eggs, bread) to narrow the cards.",
      "Each card row is a price: the arrow is the prediction, the dot and line are what happened.",
      "Click a row to see the story: why the graph expects that move, how big it was, and the price's history.",
      "Check \"Can we trust this?\" at the bottom before reading too much into a borderline result.",
    ]));
    g.appendChild(col("Could we have seen it coming?", [
      "Pick a past shock from the strip of events.",
      "Move along the timeline: on the day, a month later, a year later, or today.",
      "Read what the model said with only what was published by then. Blue marks where today's answer differs.",
      "Follow a product's name to its supply chain page.",
    ]));
    g.appendChild(el("p", { class: "note" }, "Anything with an ⓘ explains itself: hover over it, tab to it, or tap it."));
    $("guide-toggle").addEventListener("click", () => {
      const open = g.hidden;
      g.hidden = !open;
      $("guide-toggle").setAttribute("aria-expanded", String(open));
    });
  }

  // ============================================================ prices -> shares
  const R = L ? L.results : [];
  const S = L ? L.series : {};
  const CO = L ? L.companies || {} : {};
  const pred = R.filter((r) => r.sign !== 0);
  const plac = R.filter((r) => r.sign === 0 && r.loading != null);
  const key = (r) => r.company + "|" + r.series;
  const industryOf = AT.industryOf;
  const groupOf = (r) => { const mk = (CO[r.company] || {}).makes || [];
    const own = mk.find((m) => industryOf(m) === industryOf((S[r.series] || {}).material || ""));
    return industryOf(own || mk[0] || "other"); };
  const groups = [...new Set(pred.map(groupOf))].sort();
  const LIM = 1.2;
  const xpos = (v) => 50 + 50 * Math.max(-LIM, Math.min(LIM, v)) / LIM;

  function score(rows) {
    const s = rows.filter((r) => r.loading != null);
    const n = (v) => s.filter((r) => r.verdict === v).length;
    return { n: s.length, agree: s.filter((r) => (r.loading > 0) === (r.sign > 0)).length,
      naive: s.filter((r) => r.loading > 0).length, confirmed: n("confirmed"), contradicted: n("contradicted"),
      unclear: n("unclear") };
  }

  // An effect bar: centre line at zero, the likely range as a line, the estimate as a dot.
  function effectBar(r, big) {
    const d = el("div", { class: "effect" + (big ? " big" : ""), "aria-hidden": "true" });
    d.appendChild(el("i", { class: "zero" }));
    if (r.loading == null) return d;
    const lo = r.loading - 1.96 * r.se, hi = r.loading + 1.96 * r.se;
    const span = el("i", { class: "span" });
    span.style.left = xpos(lo) + "%"; span.style.width = Math.max(0.5, xpos(hi) - xpos(lo)) + "%";
    if (lo < -LIM) span.classList.add("cut-left");
    if (hi > LIM) span.classList.add("cut-right");
    d.appendChild(span);
    const dot = el("i", { class: "dot " + (VERDICT[r.verdict] || {}).tone });
    dot.style.left = xpos(r.loading) + "%";
    d.appendChild(dot);
    return d;
  }

  function effectSentence(r) {
    const s = S[r.series] || {};
    const move = r.loading * 10, lo = (r.loading - 1.96 * r.se) * 10, hi = (r.loading + 1.96 * r.se) * 10;
    const dir = move >= 0 ? "rose" : "fell";
    const mkt = { XNYS: "the US market", XNAS: "the US market", XOSL: "the Oslo market", XMEX: "the Mexican market",
      XLON: "the London market", XTAI: "the Taiwan market", XKRX: "the Korean market", XTKS: "the Tokyo market",
      XHKG: "the Hong Kong market", XSHG: "the Shanghai market", ROCO: "the Taiwan market" }[(r.listing || "").split(":")[0]] || "its market";
    const range = (lo < 0 && hi > 0) ? " The likely range, " + (lo < 0 ? "−" : "") + pctAbs(lo) + " to +" + pctAbs(hi) +
      ", includes zero, so it could be no effect at all." : " Likely range: " + (lo < 0 ? "−" : "+") + pctAbs(lo) + " to " +
      (hi < 0 ? "−" : "+") + pctAbs(hi) + ".";
    return "In months when " + sWord(r.series) + " rose 10%, " + poss(r.company) + " shares " + dir +
      " about " + pctAbs(move) + " more than " + mkt + "." + range;
  }

  function predictionSentence(r) {
    const c = CO[r.company] || {}, s = S[r.series] || {};
    const makes = list((c.makes || []).map(matWord));
    const the = (cc) => (["US", "GB", "NL"].includes(cc) ? "the " : "") + countryName(cc);
    const where = (c.countries || []).length ? " in " + list(c.countries.map(the)) : "";
    const plants = c.plants ? " at " + c.plants + " plant" + (c.plants > 1 ? "s" : "") : "";
    const what = sWord(r.series);
    if (r.role === "sells") return name(r.company) + " makes " + makes + plants + where + ". The " + what + " price is " +
      "what it sells at" + (s.proxy ? " (or close to it)" : "") + ", so when it rises, the shares should rise.";
    const chain = (r.via || []).map(matWord);
    return name(r.company) + " makes " + makes + where + ". " + (chain.length > 2
      ? "Its supply chain runs " + chain.join(" → ") + ", so " + what + " is a cost two steps up."
      : chain[0][0].toUpperCase() + chain[0].slice(1) + " goes into " + chain[1] + ", so it's a cost.") +
      " When it rises, the shares should fall.";
  }

  function drawHero() {
    const s = score(pred), box = $("links-hero");
    box.replaceChildren();
    const main = el("div", { class: "vh-main" });
    const big = el("div", { class: "vh-big" });
    big.appendChild(el("b", {}, String(s.agree)));
    big.appendChild(el("span", {}, " of " + s.n));
    main.appendChild(big);
    const t = el("div", { class: "vh-text" });
    const h = el("h2", {}, "Looking back, the supply chain called the direction right " + s.agree + " times out of " + s.n + ".");
    h.appendChild(info(TEXT.score, "How this is scored"));
    t.appendChild(h);
    const p = el("p", { class: "sub" }, "A coin flip would average " + (s.n / 2) + "; guessing \"everything rises " +
      "together\" gets " + s.naive + ". ");
    p.appendChild(info(TEXT.naive, "The lazy guess"));
    t.appendChild(p);
    main.appendChild(t);
    box.appendChild(main);
    const tiles = el("div", { class: "vh-tiles" });
    for (const v of ["confirmed", "contradicted", "unclear"]) {
      const d = el("div", { class: "vh-tile " + VERDICT[v].tone });
      const top = el("div", { class: "vh-tile-top" });
      top.appendChild(verdictPill(v));
      top.appendChild(info(VERDICT[v].why, VERDICT[v].label));
      d.appendChild(top);
      d.appendChild(el("div", { class: "vh-n" }, String(s[v])));
      tiles.appendChild(d);
    }
    box.appendChild(tiles);
    $("mode-links-stat").textContent = s.agree + " of " + s.n + " right";
  }

  function drawForecast() {
    const F = L.forecast, box = $("links-forecast");
    box.replaceChildren();
    if (!F || !F.calls) { box.hidden = true; return; }
    const h = el("div", { class: "h-row" });
    h.appendChild(el("h2", {}, "Could you have traded on it?"));
    h.appendChild(info(TEXT.forecast, "Forecasting"));
    box.appendChild(h);
    const evRows = Object.values((B && B.events) || {}).flatMap((e) => e.rows).filter((r) => r.car_0_5 != null);
    const evRight = evRows.filter((r) => (r.car_0_5 > 0) === (r.sign > 0)).length;
    box.appendChild(el("p", { class: "lead" }, "No. Called ahead of time, every test so far does no better than a coin flip. " +
      "Markets price this information in before the monthly price data shows it, and on the day news breaks."));
    const grid = el("div", { class: "fc-grid" });
    const meter = (title, infoText, rate, sub) => {
      const d = el("div", { class: "fc" });
      const t = el("div", { class: "fc-title" }, title);
      if (infoText) t.appendChild(info(infoText, title));
      d.appendChild(t);
      d.appendChild(el("div", { class: "fc-big" }, rate == null ? "–" : Math.round(rate * 1000) / 10 + "%"));
      const track = el("div", { class: "fc-track", "aria-hidden": "true" });
      const fill = el("i"); fill.style.width = (rate || 0) * 100 + "%"; track.appendChild(fill);
      track.appendChild(el("b", { class: "fc-coin" }));
      d.appendChild(track);
      d.appendChild(el("div", { class: "fc-sub" }, sub));
      grid.appendChild(d);
    };
    const sc = score(pred);
    meter("Looking back", TEXT.explain, sc.n ? sc.agree / sc.n : null, sc.agree + " of " + sc.n + " pairs moved the predicted way");
    meter("Next month, from published prices", TEXT.forecast, F.hit_rate, F.hits.toLocaleString() + " of " +
      F.calls.toLocaleString() + " monthly calls right; " + Math.round(F.big_hit_rate * 1000) / 10 + "% after big price moves");
    const PP = L.partners;
    if (PP && PP.calls) {
      const pr = PP.pairs.filter((p) => p.sign);
      meter("Next month, from a customer's shares", TEXT.partners, PP.hit_rate, PP.hits.toLocaleString() + " of " +
        PP.calls.toLocaleString() + " calls right across " + pr.length + " supplier–customer pairs (" +
        pr.map((p) => name(p.supplier) + " ← " + name(p.customer)).join(", ") + ")");
    }
    const D = B && B.drift;
    if (D && D.indirect && D.indirect.n) meter("Indirect drift, days 2–20 after shocks", TEXT.drift, D.indirect.hit_rate,
      D.indirect.hits + " of " + D.indirect.n + " calls right after " + D.indirect.events + " shocks; on ordinary dates " +
      (D.placebo.hit_rate == null ? "–" : Math.round(D.placebo.hit_rate * 100) + "%"));
    if (evRows.length) meter("After past shocks", TEXT.eventcalls, evRight / evRows.length,
      evRight + " of " + evRows.length + " companies moved the predicted way in the 5 days after");
    box.appendChild(grid);
    box.appendChild(el("p", { class: "note" }, "The marker on each bar is 50%, a coin flip. Where an edge could still be: " +
      "shocks at a supplier that investors are slow to pass on to its customers, and how fast prices react to news " +
      "within the day (#61). The supplier and customer test needs many more 10-K links to say anything (#60)."));
  }

  function drawGroups() {
    const box = $("links-groups");
    box.replaceChildren();
    const pill = (g, label, n) => {
      const b = el("button", { type: "button", class: "pill", "aria-pressed": String(ui.group === g) });
      b.appendChild(document.createTextNode(label));
      b.appendChild(el("span", { class: "count" }, String(n)));
      b.addEventListener("click", () => { ui.group = g; ui.pair = ""; drawLinks(); });
      box.appendChild(b);
    };
    pill("", "Everything", new Set(pred.map((r) => r.company)).size);
    for (const g of groups) pill(g, g, new Set(pred.filter((r) => groupOf(r) === g).map((r) => r.company)).size);
    const i = $("links-groups-info");
    i.replaceChildren(info(TEXT.groups, "Filter"));
  }

  function drawCards(rows) {
    const box = $("links-cards");
    box.replaceChildren();
    const by = {};
    for (const r of rows) (by[r.company] = by[r.company] || []).push(r);
    const order = (r) => [r.role === "sells" ? 0 : 1, r.depth || 0, r.series].join("|");
    let first = true;
    for (const cid of Object.keys(by).sort((a, b) => name(a).localeCompare(name(b)))) {
      const c = CO[cid] || {};
      const card = el("article", { class: "card co-card" });
      const head = el("div", { class: "co-head" });
      const hn = el("div");
      hn.appendChild(el("h3", {}, name(cid)));
      hn.appendChild(el("p", { class: "sub" }, "Makes " + list((c.makes || []).map(matWord)) +
        ((c.countries || []).length ? " · " + c.countries.map(countryName).join(", ") : "")));
      head.appendChild(hn);
      const right = el("div", { class: "co-tools" });
      right.appendChild(el("span", { class: "ticker" }, (c.listing || "").replace(":", " ")));
      if (first) { right.appendChild(info(TEXT.card, "How to read a card")); first = false; }
      head.appendChild(right);
      card.appendChild(head);
      for (const r of by[cid].sort((a, b) => order(a).localeCompare(order(b)))) {
        const b = el("button", { type: "button", class: "pair" + (key(r) === ui.pair ? " on" : ""),
          "aria-pressed": String(key(r) === ui.pair),
          "aria-label": name(cid) + " and " + sName(r.series) + ": predicted " + (r.sign > 0 ? "up" : "down") +
            ", result " + (VERDICT[r.verdict] || {}).label });
        const lab = el("span", { class: "pair-label" });
        lab.appendChild(el("span", { class: "arrow " + (r.sign > 0 ? "up" : "down") }, r.sign > 0 ? "↑" : "↓"));
        const nm = el("span", { class: "pair-name" });
        nm.appendChild(el("b", {}, sName(r.series)));
        nm.appendChild(el("small", {}, r.role === "sells" ? "sells" : (r.depth > 1 ? "cost, 2 steps up" : "cost")));
        lab.appendChild(nm);
        b.appendChild(lab);
        b.appendChild(effectBar(r));
        b.appendChild(verdictPill(r.verdict));
        b.addEventListener("click", () => { ui.pair = key(r); drawLinks(); });
        card.appendChild(b);
      }
      box.appendChild(card);
    }
  }

  // Timing: the share move's response to the price change at each month offset.
  function timingSentence(r) {
    const best = r.lags.reduce((a, b) => (Math.abs(b.t) > Math.abs(a.t) ? b : a));
    if (Math.abs(best.t) < 2) return "No month stands out: the timing can't be pinned down from monthly data.";
    const k = best.lag, n = Math.abs(k), mo = n + " month" + (n > 1 ? "s" : "");
    if (k > 0) return "Most of the move came " + mo + " before " + sWord(r.series) + "'s monthly average caught up: the " +
      "shares moved first. The market reacts to news within days; a monthly average takes weeks to show it.";
    if (k < 0) return "Most of the move came " + mo + " after the price changed: the shares were slow to react.";
    return "The shares and the price moved in the same month.";
  }
  function lagChart(r) {
    const d = el("div", { class: "lagchart" });
    const max = Math.max(0.05, ...r.lags.map((x) => Math.abs(x.coef)));
    for (const x of r.lags) {
      const col = el("div", { class: "lag" + (Math.abs(x.t) >= 2 ? " sig" : "") + (x.lag === 0 ? " zero" : "") });
      const bar = el("div", { class: "lag-bar" });
      const b = el("i", { class: x.coef >= 0 ? "pos" : "neg" });
      b.style.height = Math.round(50 * Math.abs(x.coef) / max) + "%";
      bar.appendChild(b);
      col.appendChild(bar);
      col.appendChild(el("span", {}, x.lag === 0 ? "same" : (x.lag > 0 ? "+" : "−") + Math.abs(x.lag)));
      col.addEventListener("pointermove", (e) => AT.showCard(e, {
        kicker: x.lag === 0 ? "Same month" : x.lag > 0 ? "Price moved " + x.lag + " month" + (x.lag > 1 ? "s" : "") + " later"
          : "Price moved " + -x.lag + " month" + (x.lag < -1 ? "s" : "") + " earlier",
        big: [(x.coef >= 0 ? "+" : "−") + Math.abs(x.coef * 10).toFixed(1) + "%", "share move per 10% price move"],
        rows: [["t", x.t.toFixed(1) + (Math.abs(x.t) >= 2 ? " (clear)" : " (could be noise)")]] }));
      col.addEventListener("pointerleave", AT.hideTip);
      d.appendChild(col);
    }
    const wrap = el("div", { class: "chart" });
    wrap.appendChild(d);
    wrap.appendChild(el("div", { class: "lag-axis" }, "← price moved earlier · months · price moved later →"));
    return wrap;
  }

  // A monthly price line with the tested window shaded and a hover crosshair.
  function priceChart(r) {
    const s = S[r.series];
    const wrap = el("div", { class: "chart" });
    if (!s || !s.points || !s.points.length) return wrap;
    const pts = s.points, W = 600, H = 190, m = { l: 44, r: 10, t: 10, b: 24 };
    const xs = (i) => m.l + (W - m.l - m.r) * i / (pts.length - 1);
    const vmax = Math.max(...pts.map((p) => p[1])), vmin = 0;
    const ys = (v) => m.t + (H - m.t - m.b) * (1 - (v - vmin) / (vmax - vmin || 1));
    const svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img",
      "aria-label": s.name + " price, " + pts[0][0] + " to " + pts[pts.length - 1][0] });
    const step = Math.pow(10, Math.floor(Math.log10(vmax / 3)));
    const tick = [1, 2, 2.5, 5, 10].map((k) => k * step).find((k) => vmax / k <= 4);
    for (let v = 0; v <= vmax; v += tick) {
      svg.appendChild(sv("line", { class: "grid", x1: m.l, x2: W - m.r, y1: ys(v), y2: ys(v) }));
      svg.appendChild(sv("text", { x: m.l - 6, y: ys(v) + 4, "text-anchor": "end" }, String(+v.toFixed(2))));
    }
    const i0 = pts.findIndex((p) => p[0] >= r.start), i1 = pts.findIndex((p) => p[0] >= r.end);
    if (i0 >= 0) svg.appendChild(sv("rect", { class: "window", x: xs(i0), y: m.t, width: xs(i1 >= 0 ? i1 : pts.length - 1) - xs(i0),
      height: H - m.t - m.b }));
    for (let y = +pts[0][0].slice(0, 4); y <= +pts[pts.length - 1][0].slice(0, 4); y++) {
      if (y % 5) continue;
      const i = pts.findIndex((p) => p[0] === y + "-01");
      if (i >= 0) svg.appendChild(sv("text", { x: xs(i), y: H - 6, "text-anchor": "middle" }, String(y)));
    }
    svg.appendChild(sv("path", { class: "line", d: pts.map((p, i) => (i ? "L" : "M") + xs(i).toFixed(1) + "," + ys(p[1]).toFixed(1)).join("") }));
    const hair = sv("line", { class: "hair", y1: m.t, y2: H - m.b, style: "display:none" });
    const dot = sv("circle", { class: "hdot", r: 4, style: "display:none" });
    svg.appendChild(hair); svg.appendChild(dot);
    const hit = sv("rect", { x: m.l, y: 0, width: W - m.l - m.r, height: H, fill: "transparent" });
    hit.addEventListener("pointermove", (e) => {
      const b = svg.getBoundingClientRect();
      const fx = (e.clientX - b.left) / b.width * W;
      const i = Math.max(0, Math.min(pts.length - 1, Math.round((fx - m.l) / (W - m.l - m.r) * (pts.length - 1))));
      const [d, v] = pts[i];
      hair.setAttribute("x1", xs(i)); hair.setAttribute("x2", xs(i)); hair.style.display = "";
      dot.setAttribute("cx", xs(i)); dot.setAttribute("cy", ys(v)); dot.style.display = "";
      AT.showCard(e, { kicker: s.name, big: [String(+v.toFixed(2)), s.unit], sub: d,
        note: d >= r.start && d <= r.end ? "Inside the tested period" : "" });
    });
    hit.addEventListener("pointerleave", () => { hair.style.display = "none"; dot.style.display = "none"; AT.hideTip(); });
    svg.appendChild(hit);
    wrap.appendChild(svg);
    return wrap;
  }

  function drawDetail(r) {
    const box = $("links-detail");
    box.replaceChildren();
    if (!r) { box.appendChild(el("p", { class: "note" }, "Click a row to see its story.")); return; }
    const s = S[r.series] || {};
    box.appendChild(el("div", { class: "kicker" }, "Company and price"));
    box.appendChild(el("h2", {}, name(r.company) + " and " + sWord(r.series)));
    const step = (n, title, body, extra) => {
      const d = el("div", { class: "step" });
      d.appendChild(el("span", { class: "step-n" }, String(n)));
      const c = el("div");
      const h = el("h3", {}, title);
      if (extra) h.appendChild(extra);
      c.appendChild(h);
      if (body instanceof Node) c.appendChild(body); else c.appendChild(el("p", {}, body));
      d.appendChild(c);
      box.appendChild(d);
      return c;
    };
    step(1, "What the graph predicts", predictionSentence(r));
    if (r.loading == null) {
      step(2, "What happened", "Not enough share-price history to test (" + (VERDICT[r.verdict] || {}).label.toLowerCase() + ").");
      return;
    }
    const c2 = step(2, "What happened", effectSentence(r), info(TEXT.market, "After taking out the market"));
    const scale = el("div", { class: "effect-scale" });
    scale.appendChild(effectBar(r, true));
    const lab = el("div", { class: "scale-labels" });
    for (const t of ["shares fell", "no effect", "shares rose"]) lab.appendChild(el("span", {}, t));
    scale.appendChild(lab);
    c2.appendChild(scale);
    const rr = el("p", { class: "note" }, "Dot: best estimate. Line: likely range. ");
    rr.appendChild(info(TEXT.range, "Likely range"));
    c2.appendChild(rr);
    const c3 = step(3, "Verdict", el("div"));
    c3.appendChild(verdictPill(r.verdict, true));
    c3.appendChild(el("p", { class: "note" }, (VERDICT[r.verdict] || {}).why));
    if (r.verdict === "contradicted" && r.company === "cf-industries") c3.appendChild(el("p", { class: "note" },
      "Why: CF's plants are mostly in North America, but European gas sets the world price of nitrogen fertiliser. " +
      "So dear European gas raises what CF sells at, more than it raises CF's costs. The graph doesn't model that yet (#51)."));
    if ((r.lags || []).length) {
      const c4 = step(4, "When did the shares move?", timingSentence(r), info(TEXT.timing, "Timing"));
      c4.appendChild(lagChart(r));
    }
    const ch = el("div", { class: "chart-head" });
    ch.appendChild(el("h3", {}, sName(r.series) + ", " + s.unit));
    ch.appendChild(info(TEXT.chart, "The price chart"));
    box.appendChild(ch);
    box.appendChild(priceChart(r));
    if (s.proxy) box.appendChild(el("p", { class: "note" }, s.proxy));
    const more = el("details", { class: "curious" });
    more.appendChild(el("summary", {}, "For the curious"));
    const dl = el("dl", { class: "tip-rows" });
    const rows = [["Effect (loading)", (r.loading >= 0 ? "+" : "") + r.loading.toFixed(3) + " (% move in shares per 1% move in price)"],
      ["t statistic", r.t.toFixed(1) + " (|t| ≥ 2 counts as clear)"], ["Months", r.n + ", " + r.start + " to " + r.end],
      ["Market alone explains", Math.round(r.r2_market * 100) + "% of monthly moves"],
      ["Market and price", Math.round(r.r2 * 100) + "%"], ["Shares", r.listing],
      ["Price source", (A.sources[s.source] || {}).publisher || s.source], ["Licence", s.licence],
      ["Rule", L.summary.rule + ", run " + B.generated]];
    for (const [k, v] of rows) { if (!v) continue; dl.appendChild(el("dt", {}, k)); dl.appendChild(el("dd", {}, v)); }
    more.appendChild(dl);
    box.appendChild(more);
  }

  function drawTrust() {
    const box = $("links-trust");
    box.replaceChildren();
    const h = el("div", { class: "h-row" });
    h.appendChild(el("h2", {}, "Can we trust this?"));
    box.appendChild(h);
    const spur = plac.filter((r) => r.verdict === "spurious");
    const rate = plac.length ? spur.length / plac.length : 0;
    const row = el("div", { class: "trust-row" });
    const left = el("div");
    const ph = el("h3", {}, "False alarms in placebo tests ");
    ph.appendChild(info(TEXT.placebo, "Placebo tests"));
    left.appendChild(ph);
    const bars = el("div", { class: "trust-bars" });
    const bar = (label, v, cls) => {
      const d = el("div", { class: "tb" });
      d.appendChild(el("span", { class: "tb-label" }, label));
      const t = el("span", { class: "tb-track" });
      const f = el("i", { class: cls }); f.style.width = Math.min(100, v * 100 * 5) + "%";
      t.appendChild(f); d.appendChild(t);
      d.appendChild(el("span", { class: "tb-v" }, Math.round(v * 100) + "%"));
      bars.appendChild(d);
    };
    bar("What we got", rate, rate > 0.07 ? "warn" : "good");
    bar("Chance alone", 0.05, "base");
    left.appendChild(bars);
    left.appendChild(el("p", { class: "note" }, spur.length + " of " + plac.length + " unlinked pairs looked linked. " +
      (rate > 0.07 ? "That's more than chance alone, so treat results that only just pass with extra doubt."
        : "That's about what chance alone gives, so the yardstick looks fair.")));
    row.appendChild(left);
    const right = el("div");
    right.appendChild(el("h3", {}, "Limits to keep in mind"));
    const ul = el("ul", { class: "limits" });
    for (const t of ["It predicts direction only, not size: the graph has no cost shares yet.",
      "It uses today's map of plants for the whole 20 years, including plants that closed along the way.",
      "Commodity prices are monthly averages, which trail share prices, so the test looks at this month and the next.",
      "Still a small sample: " + new Set(pred.map((r) => r.company)).size + " companies with predictions, in " +
        groups.length + " industries."]) ul.appendChild(el("li", {}, t));
    right.appendChild(ul);
    row.appendChild(right);
    box.appendChild(row);
  }

  function drawLinks() {
    if (!L) {
      $("links-hero").replaceChildren(el("p", { class: "placeholder" }, "No share-price results on this copy of the site. " +
        "Run tools/prices.py shares, then python -m atlas links --write."));
      return;
    }
    if (ui.group && !groups.includes(ui.group)) ui.group = "";
    const rows = pred.filter((r) => !ui.group || groupOf(r) === ui.group);
    if (!rows.some((r) => key(r) === ui.pair)) {
      const best = rows.filter((r) => r.t != null).sort((a, b) => Math.abs(b.t) - Math.abs(a.t))[0];
      ui.pair = best ? key(best) : "";
    }
    drawGroups();
    drawCards(rows);
    drawDetail(rows.find((r) => key(r) === ui.pair));
    syncURL();
  }

  // ============================================================ past shocks
  const cutoffShort = (c) => c.as_of == null ? "Today" : c.days === 0 ? "On the day"
    : c.days >= 365 ? Math.round(c.days / 365) + " year" + (c.days >= 730 ? "s" : "") + " later" : c.days + " days later";
  const cutoffLabel = (c) => c.as_of == null ? "Everything published so far" : cutoffShort(c) + " (" + c.as_of + ")";
  const days = (r) => !r ? "unknown" : (r.low === r.high ? r.low : r.low + "–" + r.high) + " days";
  const siteName = (s) => (s.facility && A.facilities[s.facility] ? A.facilities[s.facility].name : fullName(s.company) +
    (s.facility ? "" : " (plants unknown)"));
  const chainHref = (pid) => {
    const root = AT.chainRoot(pid);
    return root ? "chain.html?root=" + encodeURIComponent(root) + (root !== pid ? "&select=" + encodeURIComponent(pid) : "") : null;
  };

  // A low–high share drawn as a bar: solid from low to high, faint up to low.
  function rangeBar(lo, hi) {
    const bar = el("div", { class: "range", role: "img", "aria-label": "Share of world supply lost: " + rangeText(lo, hi) });
    const l = Math.max(0, Math.min(1, lo || 0)), h = hi == null ? 1 : Math.max(l, Math.min(1, hi));
    const i = el("i"); i.style.width = l * 100 + "%"; bar.appendChild(i);
    const b = el("b"); b.style.left = l * 100 + "%"; b.style.width = (h - l) * 100 + "%";
    if (hi == null) b.style.opacity = ".35";
    bar.appendChild(b);
    return bar;
  }

  function table(head, rows) {
    const t = el("table");
    const hr = el("tr");
    head.forEach((h, i) => hr.appendChild(el("th", i ? { style: "text-align:right" } : {}, h)));
    t.appendChild(hr);
    for (const r of rows) {
      const tr = el("tr");
      r.forEach((v, i) => {
        const td = el("td", i ? { class: "num" } : {});
        if (v instanceof Node) td.appendChild(v); else td.textContent = v;
        tr.appendChild(td);
      });
      t.appendChild(tr);
    }
    return t;
  }

  function drawHit(box, m, now) {
    const w = m.world_supply_lost;
    const d = el("section", { class: "bt-hit" });
    const h = el("h3", { class: "hit-title" });
    const href = chainHref(m.product);
    if (href) h.appendChild(el("a", { href }, P[m.product] ? P[m.product].name : m.product));
    else h.textContent = P[m.product] ? P[m.product].name : m.product;
    d.appendChild(h);
    const line = el("div", { class: "chips", style: "align-items:center" });
    line.appendChild(el("span", {}, "World supply lost: " + rangeText(w.low, w.high)));
    line.appendChild(tierTag(w.tier, w.tier_name));
    if (now) {
      const nw = now.world_supply_lost;
      if (nw.low !== w.low || nw.high !== w.high) line.appendChild(el("span", { class: "changed" },
        "now " + rangeText(nw.low, nw.high)));
    }
    d.appendChild(line);
    d.appendChild(rangeBar(w.low, w.high));
    const notes = [];
    if (w.via && w.via.length) notes.push("Shares are for the broader " + w.via.map(shortName).join(", ") + ".");
    if (w.unplaced_share_in_high) notes.push("The high end includes " + pct1(w.unplaced_share_in_high) +
      " of share not yet placed at plants, so it may not be in the area at all.");
    if (notes.length) d.appendChild(el("p", { class: "note" }, notes.join(" ")));

    if (m.sites.length) {
      d.appendChild(el("h3", {}, "Plants hit"));
      d.appendChild(table(["Plant", "Share of world", "Capacity lost", "For", "Evidence"],
        m.sites.map((s) => [siteName(s) + (s.country ? ", " + countryName(s.country) : ""),
          s.share != null ? pct1(s.share) : "not split",
          s.loss ? rangeText(s.loss.low, s.loss.high) : "unknown",
          days(s.duration),
          tierTag(s.tier, AT.TIER_TEXT[s.tier])])));
    }
    for (const st of m.stated) {
      const p = el("p", { class: "note" }, "Stated share of world: " + rangeText(st.share.low, st.share.high) +
        (st.share.source && A.sources[st.share.source] ? " (" + A.sources[st.share.source].publisher + ")" : "") + " ");
      p.appendChild(tierTag(st.share.tier));
      d.appendChild(p);
    }
    for (const t of m.trade) {
      const p = el("p", { class: "note" }, "Exports from " + t.countries.map(countryName).join(", ") + ": " +
        rangeText(t.share.low, t.share.high) + " of " + t.denominator + " (" + t.period + ") ");
      p.appendChild(tierTag(2));
      d.appendChild(p);
    }
    const rows = [["Recovery", days(m.recovery_days) + (m.recovery_days ? " (tier " + m.recovery_days.tier + ")" : "")]];
    const sub = m.substitution || {};
    rows.push(["Substitution", (sub.feasible || "unknown") + (sub.why ? ": " + sub.why : "")]);
    if (sub.alternative_share != null) rows.push(["Other producers hold", pct1(sub.alternative_share) +
      (sub.alternative_share_via ? " (of " + shortName(sub.alternative_share_via) + ")" : "")]);
    if (sub.stated_days) rows.push(["Stated time to substitute", days(sub.stated_days)]);
    for (const b of m.buyers) {
      const f = b.felt_after_days;
      rows.push(["Felt by " + fullName(b.buyer), f ? (f.low === f.high ? f.low : f.low + "–" + f.high) + " days" +
        (f.from ? " (from " + f.from + (f.estimated ? ", estimated" : "") + ")" : "") : "unknown (no " + b.missing.join(" or ") + ")"]);
    }
    const dl = el("dl", { class: "tip-rows" });
    for (const [k, v] of rows) { dl.appendChild(el("dt", {}, k)); dl.appendChild(el("dd", {}, v)); }
    d.appendChild(dl);
    if (m.downstream.length) {
      d.appendChild(el("h3", {}, "Downstream"));
      const chips = el("div", { class: "chips" });
      for (const x of m.downstream) {
        const href = chainHref(x.product);
        const c = el(href ? "a" : "span", Object.assign({ class: "chip" }, href ? { href } : {}),
          shortName(x.product) + ({ true: "", null: " (essential?)", false: " (not essential)" })[String(x.essential)]);
        chips.appendChild(c);
      }
      d.appendChild(chips);
    }
    box.appendChild(d);
  }
  function drawImpact() {
    const ev = EV[state.event], box = $("impact");
    box.replaceChildren();
    const c = ev.cutoffs[state.ci], r = c.impact, now = ev.cutoffs[ev.cutoffs.length - 1].impact;
    const isNow = c.as_of == null;
    $("impact-title").textContent = isNow ? "What the model says today" : "What the model said on " + c.as_of;
    $("impact-sub").textContent = isNow
      ? "Using everything published so far. Move the timeline back to see what could have been known then."
      : "Using only facts and sources published by " + c.as_of + ". Where today's answer differs, it's shown in blue.";
    if (!r.exposed) box.appendChild(el("p", { class: "lead" }, "Nothing in this atlas is exposed to it."));
    else box.appendChild(el("p", { class: "lead" }, "Hits " + r.products.length + " product" + (r.products.length > 1 ? "s" : "") +
      " in the atlas: " + list(r.products.map((m) => shortName(m.product))) + "."));
    const nowBy = {};
    for (const m of now.products) nowBy[m.product] = m;
    for (const m of r.products) drawHit(box, m, isNow ? null : nowBy[m.product]);
    const later = now.products.filter((m) => !r.products.some((x) => x.product === m.product));
    if (!isNow && later.length) box.appendChild(el("p", { class: "note changed" }, "Not visible yet at this point: " +
      later.map((m) => shortName(m.product)).join(", ") + "."));
    if (r.claims.length) {
      box.appendChild(el("h3", {}, "Claims"));
      const ul = el("ul", { class: "sources" });
      for (const cl of r.claims) {
        const li = el("li", {}, cl.text + " ");
        li.appendChild(tierTag(cl.tier, cl.tier_name));
        if (cl.source && A.sources[cl.source]) li.appendChild(document.createTextNode(" " + A.sources[cl.source].publisher));
        ul.appendChild(li);
      }
      box.appendChild(ul);
    }
    if (r.out_of_model.length) {
      box.appendChild(el("h3", {}, "Outside this atlas"));
      const ul = el("ul", { class: "sources" });
      for (const o of r.out_of_model) ul.appendChild(el("li", {}, o.name + (o.why ? ": " + o.why : "")));
      box.appendChild(ul);
    }
  }

  function drawEvent() {
    const n = NEWS[state.event] || {}, ev = EV[state.event], box = $("event-panel");
    box.replaceChildren();
    box.appendChild(el("div", { class: "kicker" }, n.label || "event"));
    box.appendChild(el("h2", {}, n.name || state.event));
    box.appendChild(el("p", { class: "sub" }, [n.start + (n.end ? " to " + n.end : ""), n.status].filter(Boolean).join(" · ")));
    if (!ev.reviewed) box.appendChild(el("p", {}, "")).appendChild(el("span", { class: "badge draft" }, "Unreviewed draft"));
    if (n.summary) box.appendChild(el("p", { class: "note" }, n.summary));
    if ((ev.sources || []).length) {
      box.appendChild(el("h3", {}, "Sources"));
      box.appendChild(AT.sourceList(ev.sources.map((s) => s.id)));
    }
  }

  function drawStrip() {
    const box = $("event-strip");
    box.replaceChildren();
    const h = el("div", { class: "strip-head" });
    h.appendChild(el("h3", {}, "Pick a past shock"));
    h.appendChild(info(TEXT.events, "Past shocks"));
    box.appendChild(h);
    const evInd = (id) => { const n = NEWS[id] || {}, im = n.impact || {};
      const mats = (im.products || im.materials || []).map((x) => x.product || x.material);
      return mats.length ? industryOf(mats[0]) : "Other"; };
    const inds = [...new Set(ids.map(evInd))].sort();
    if (!inds.includes(ui.evGroup)) ui.evGroup = inds.includes(evInd(state.event)) && ui.evGroup ? ui.evGroup : "";
    const pills = el("div", { class: "pills", style: "margin-bottom:10px" });
    const pill = (g, label) => {
      const n = ids.filter((id) => !g || evInd(id) === g).length;
      const b = el("button", { type: "button", class: "pill", "aria-pressed": String(ui.evGroup === g) });
      b.appendChild(document.createTextNode(label)); b.appendChild(el("span", { class: "count" }, String(n)));
      b.addEventListener("click", () => { ui.evGroup = g; const first = ids.find((id) => !g || evInd(id) === g);
        if (first && g && evInd(state.event) !== g) setEvent(first); else drawStrip(); });
      pills.appendChild(b);
    };
    pill("", "Every industry");
    for (const g of inds) pill(g, g);
    box.appendChild(pills);
    const row = el("div", { class: "strip" });
    for (const id of ids.filter((id) => !ui.evGroup || evInd(id) === ui.evGroup)) {
      const n = NEWS[id] || {};
      const b = el("button", { type: "button", class: "ev-card", "aria-pressed": String(id === state.event) });
      b.appendChild(el("span", { class: "ev-date" }, n.start || ""));
      b.appendChild(el("b", {}, n.name || id));
      const meta = el("span", { class: "ev-meta" }, n.label || "");
      if (!EV[id].reviewed) meta.appendChild(el("span", { class: "badge draft" }, "Unreviewed"));
      b.appendChild(meta);
      b.addEventListener("click", () => setEvent(id));
      row.appendChild(b);
    }
    box.appendChild(row);
    $("mode-shocks-stat").textContent = ids.length + " past shock" + (ids.length === 1 ? "" : "s");
  }

  function drawCutoffs() {
    const box = $("cutoffs");
    box.replaceChildren();
    const cs = EV[state.event].cutoffs;
    cs.forEach((c, i) => {
      const changed = !i || !c.same_as_previous;
      const b = el("button", { type: "button", class: "tt-step" + (changed ? " changed" : "") + (i === state.ci ? " on" : ""),
        "aria-pressed": String(i === state.ci),
        "aria-label": cutoffLabel(c) + (changed ? (i ? ", the answer changed" : ", first answer") : ", nothing new") });
      b.appendChild(el("i", { class: "tt-dot" }));
      b.appendChild(el("b", {}, cutoffShort(c)));
      b.appendChild(el("small", {}, c.as_of || "now"));
      b.addEventListener("click", () => { state.ci = i; drawShocks(); });
      box.appendChild(b);
    });
  }

  const ROLE = { hit: { label: "Hit", color: "var(--s2)", why: "should fall: it lost output" },
    competitor: { label: "Competitor", color: "var(--s1)", why: "should rise: prices go up and it can sell more" },
    buyer: { label: "Buyer", color: "var(--s3)", why: "should fall: its input got scarce" } };
  const pc = (x) => (x >= 0 ? "+" : "−") + Math.abs(x * 100).toFixed(1) + "%";
  function drawMarket() {
    const box = $("market-body");
    box.replaceChildren();
    const E = B && B.events && B.events[state.event];
    if (!E) {
      box.appendChild(el("p", { class: "placeholder" }, "No share-price results on this copy of the site. " +
        "Run tools/prices.py shares, then python -m atlas links --write."));
      return;
    }
    const rows = E.rows.filter((r) => r.path && r.path.length);
    if (!E.rows.length) {
      box.appendChild(el("p", { class: "lead" }, "No prediction: on the day, nothing in the atlas was exposed to this " +
        "event, so there are no companies to check."));
      return;
    }
    const n = (v) => rows.filter((r) => r.verdict === v).length;
    const peak = rows.slice().sort((a, b) => Math.abs(b.peak) - Math.abs(a.peak))[0];
    if (peak) box.appendChild(el("p", { class: "lead" }, "Biggest single-day move in the first week: " + name(peak.company) +
      " " + pc(peak.peak) + " beyond its market, on day " + peak.peak_day + (peak.peak_day === 0 ? " (the day itself)" : "") +
      ". Of " + rows.length + " companies, " + n("confirmed") + " moved clearly as predicted, " + n("contradicted") +
      " clearly the other way, and " + n("unclear") + " too little to tell."));
    // legend
    const lg = el("div", { class: "legend", style: "margin:8px 0 4px" });
    for (const k of Object.keys(ROLE)) {
      if (!rows.some((r) => r.role === k)) continue;
      const it = el("span"); const sw = el("span", { class: "sw" }); sw.style.background = ROLE[k].color;
      it.appendChild(sw); it.appendChild(document.createTextNode(ROLE[k].label + " (" + ROLE[k].why + ")"));
      lg.appendChild(it);
    }
    box.appendChild(lg);
    box.appendChild(carChart(E, rows));
    // table
    const t = el("table", { class: "car-table" });
    const hr = el("tr");
    for (const h of ["Company", "Role", "Predicted", "Day 0", "Days 0–5", "Days 0–20", "Verdict", "After day 1"]) hr.appendChild(el("th", {}, h));
    t.appendChild(hr);
    for (const r of E.rows) {
      const tr = el("tr", { "data-company": r.company });
      tr.appendChild(el("td", {}, name(r.company)));
      const role = el("td"); const sw = el("span", { class: "sw" }); sw.style.background = ROLE[r.role].color;
      role.appendChild(sw); role.appendChild(document.createTextNode(" " + ROLE[r.role].label)); tr.appendChild(role);
      tr.appendChild(el("td", { class: "pred" }, r.sign > 0 ? "↑ rise" : "↓ fall"));
      const day0 = r.path && r.path.find((x) => x[0] === 0);
      tr.appendChild(el("td", { class: "num" }, day0 ? pc(day0[1]) : "–"));
      tr.appendChild(el("td", { class: "num" }, r.car_0_5 == null ? "–" : pc(r.car_0_5)));
      tr.appendChild(el("td", { class: "num" }, r.car_0_20 == null ? "–" : pc(r.car_0_20)));
      const v = el("td"); v.appendChild(verdictPill(r.verdict)); tr.appendChild(v);
      const dr = el("td", { class: "num" });
      if (r.car_2_20 != null && r.drift_sign) {
        const ok = (r.car_2_20 > 0) === (r.drift_sign > 0);
        dr.appendChild(el("span", { class: "vpill " + (ok ? "good" : "meh"), title: "Called " + (r.drift_sign > 0 ? "up" : "down") +
          " at day 1's close" + (r.fut_0_1 != null ? " (futures " + pc(r.fut_0_1) + " over days 0–1)" : "") }, (r.drift_sign > 0 ? "↑ " : "↓ ") + pc(r.car_2_20)));
      } else dr.textContent = "–";
      tr.appendChild(dr);
      tr.addEventListener("pointerenter", () => highlight(r.company));
      tr.addEventListener("pointerleave", () => highlight(null));
      t.appendChild(tr);
    }
    const sc = el("div", { class: "links-scroll" }); sc.appendChild(t); box.appendChild(sc);
    box.appendChild(el("p", { class: "note" }, "Lines start from the close before the event: left of day 0 is how far shares had " +
      "already moved (news leaking or the market seeing it coming), right of it is the reaction. " +
      "Moves are beyond what each company's own stock market did, fitted on the " +
      "year before the event. Predictions come from the graph as known on " + E.start + " (rule " + E.rule + "). " +
      "Other news on the same days can swamp an event, so a single result is an anecdote, not a test."));
  }
  let carSvg = null;
  function highlight(c) {
    if (!carSvg) return;
    carSvg.querySelectorAll(".car").forEach((p) => p.classList.toggle("dim", c != null && p.dataset.company !== c));
    carSvg.querySelectorAll(".car").forEach((p) => p.classList.toggle("hi", p.dataset.company === c));
  }
  function carChart(E, rows) {
    const wrap = el("div", { class: "chart" });
    const W = 760, H = 240, m = { l: 44, r: 12, t: 10, b: 26 };
    const [lo, hi] = E.window;
    const vals = rows.flatMap((r) => r.path.map((p) => p[1])).concat([0.02, -0.02]);
    const vmax = Math.max(...vals.map(Math.abs)) * 1.1;
    const xs = (d) => m.l + (W - m.l - m.r) * (d - lo) / (hi - lo);
    const ys = (v) => m.t + (H - m.t - m.b) * (0.5 - v / (2 * vmax));
    const svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Cumulative share moves beyond the market, by trading day" });
    const step = [0.01, 0.02, 0.05, 0.1, 0.2].find((k) => vmax / k <= 3) || 0.5;
    for (let v = -Math.floor(vmax / step) * step; v <= vmax; v += step) {
      svg.appendChild(sv("line", { class: Math.abs(v) < 1e-9 ? "axis0" : "grid", x1: m.l, x2: W - m.r, y1: ys(v), y2: ys(v) }));
      svg.appendChild(sv("text", { x: m.l - 6, y: ys(v) + 4, "text-anchor": "end" }, Math.abs(v) < 1e-9 ? "0%" : pc(v).replace(".0%", "%")));
    }
    svg.appendChild(sv("rect", { class: "window", x: xs(0), y: m.t, width: xs(E.test_days) - xs(0), height: H - m.t - m.b }));
    svg.appendChild(sv("line", { class: "day0", x1: xs(0), x2: xs(0), y1: m.t, y2: H - m.b }));
    for (const d of [lo, 0, 5, 10, 15, hi]) svg.appendChild(sv("text", { x: xs(d), y: H - 8, "text-anchor": "middle" },
      d === 0 ? "day 0" : (d > 0 ? "+" : "") + d));
    for (const r of rows) {
      const pts = r.path;
      const path = sv("path", { class: "car", "data-company": r.company, stroke: ROLE[r.role].color,
        d: pts.map((p, i) => (i ? "L" : "M") + xs(p[0]).toFixed(1) + "," + ys(p[1]).toFixed(1)).join("") });
      svg.appendChild(path);
    }
    const hit = sv("rect", { x: m.l, y: 0, width: W - m.l - m.r, height: H, fill: "transparent" });
    hit.addEventListener("pointermove", (e) => {
      const b = svg.getBoundingClientRect();
      const fx = (e.clientX - b.left) / b.width * W, fy = (e.clientY - b.top) / b.height * H;
      const d = Math.max(lo, Math.min(hi, Math.round(lo + (fx - m.l) / (W - m.l - m.r) * (hi - lo))));
      let best = null, bd = 1e9;
      for (const r of rows) {
        const p = r.path.find((x) => x[0] === d);
        if (p && Math.abs(ys(p[1]) - fy) < bd) { bd = Math.abs(ys(p[1]) - fy); best = [r, p]; }
      }
      if (!best) return;
      highlight(best[0].company);
      AT.showCard(e, { kicker: ROLE[best[0].role].label + " · day " + d, title: name(best[0].company),
        big: [pc(best[1][1]), d < 0 ? "already moved by the close before the event" : "beyond the market since the close before the event"],
        rows: [["Predicted", best[0].sign > 0 ? "rise" : "fall"], ["Through", (best[0].materials || []).map(matWord).join(", ")]] });
    });
    hit.addEventListener("pointerleave", () => { highlight(null); AT.hideTip(); });
    svg.appendChild(hit);
    carSvg = svg;
    wrap.appendChild(svg);
    return wrap;
  }
  window.drawMarket = drawMarket;

  function drawShocks() {
    if (!state.event) return;
    drawStrip(); drawCutoffs(); drawImpact(); drawEvent(); drawMarket();
    syncURL();
  }
  function setEvent(id, cutoff) {
    state.event = id;
    const cs = EV[id].cutoffs;
    const ci = cutoff ? cs.findIndex((c) => (c.as_of || "now") === cutoff) : 0;
    state.ci = ci >= 0 ? ci : 0;
    drawShocks();
  }

  // ------------------------------------------------------------ start
  $("tt-info").appendChild(info(TEXT.time, "Time travel"));
  $("impact-info").appendChild(info(TEXT.impact, "Reading the impact"));
  $("market-info").appendChild(info(TEXT.reaction, "How shares reacted"));
  drawGuide();
  if (L) { drawHero(); drawForecast(); drawTrust(); }
  drawLinks();
  if (ids.length) {
    const want = params.get("event");
    setEvent(ids.includes(want) ? want : ids[0], params.get("cutoff"));
  } else {
    $("impact").appendChild(el("p", { class: "note" }, "No events in data/events yet."));
    drawMarket();
  }
  setView(ui.view === "shocks" ? "shocks" : "links");
})();
