// Shared by every page (index.html, chain.html, backtest.html, scenario.html): helpers, the
// tooltip, graph layout, the time bar, URL state and the nav bar. Each page's own
// script (web/page-*.js) takes what it needs from window.AT.
// The pages do no analysis of their own: everything comes from web/data.js, which
// `python -m atlas export` writes.
(function () {
  "use strict";
  const A = window.ATLAS;
  const P = A.products, C = A.companies;
  const SVG = "http://www.w3.org/2000/svg";
  const TL = A.timeline || { quarters: [], modes: {} };
  const AT = (window.AT = { A, P, C, TL });

  // ------------------------------------------------------------ URL state
  // Product, quarter and mode travel in the query string (?root=laptop&q=2024-Q2&mode=known),
  // so a link from one page opens the next on the same view. Old #product links still work.
  const params = new URLSearchParams(location.search);
  AT.param = (k) => params.get(k);
  const qFromURL = TL.quarters.indexOf(params.get("q"));
  const state = (AT.state = {
    root: null, selected: null, highlight: null, site: null, filter: null,
    mode: params.get("mode") === "known" ? "known" : "true",
    qi: qFromURL >= 0 ? qFromURL : Math.max(0, TL.quarters.length - 1),
  });
  // Query for a link to another page that keeps the current view. `extra` adds or
  // overrides keys; a null value drops one.
  AT.query = (extra) => {
    const q = new URLSearchParams();
    if (state.root) q.set("root", state.root);
    if (state.selected && state.selected !== state.root) q.set("select", state.selected);
    if (TL.quarters.length && state.qi !== TL.quarters.length - 1) q.set("q", TL.quarters[state.qi]);
    if (state.mode === "known") q.set("mode", "known");
    for (const k in extra || {}) { if (extra[k] == null) q.delete(k); else q.set(k, extra[k]); }
    const s = q.toString();
    return s ? "?" + s : "";
  };
  // Rewrite this page's own URL (no reload, no history entry), then refresh the nav.
  AT.syncURL = (extra) => {
    const s = AT.query(extra);
    if (location.search !== s || location.hash) history.replaceState(null, "", location.pathname + s);
    drawNav();
  };

  // ------------------------------------------------------------ nav
  const PAGES = [["index.html", "Map & news"], ["chain.html", "Supply chain"], ["backtest.html", "Backtest"],
                 ["scenario.html", "What if"]];
  AT.page = (location.pathname.split("/").pop() || "index.html");
  function drawNav() {
    const nav = document.getElementById("topnav-links");
    if (!nav) return;
    nav.replaceChildren();
    for (const [href, label] of PAGES) {
      // The backtest page is about an event; the scenario page about a price.
      const q = href === "backtest.html" ? AT.backtestQuery() : href === "scenario.html" ? "" : AT.query();
      const a = el("a", { href: href + q }, label);
      if (href === AT.page || (AT.page === "" && href === "index.html")) a.setAttribute("aria-current", "page");
      nav.appendChild(a);
    }
  }
  AT.backtestQuery = () => (AT.state.event ? "?event=" + encodeURIComponent(AT.state.event) : "");
  AT.drawNav = drawNav;

  // ------------------------------------------------------------ site index
  AT.SITE = {};
  AT.indexSites = function () {
    for (const k in AT.SITE) delete AT.SITE[k];
    for (const pid in A.sites) for (const st of A.sites[pid]) AT.SITE[st.id] = st;
  };
  AT.indexSites();

  // ------------------------------------------------------------ helpers
  const $ = (AT.$ = (id) => document.getElementById(id));
  AT.pct = (v) => (v * 100).toFixed(v < 0.1 ? 1 : 0) + "%";
  AT.pct1 = (v) => (v * 100).toFixed(1) + "%";
  // Quarters as integers so ages are a subtraction. A year counts as its last quarter.
  const qnum = (AT.qnum = (p) => {
    if (!p) return null;
    let m = /^(\d{4})-Q([1-4])$/.exec(p); if (m) return +m[1] * 4 + (+m[2] - 1);
    m = /^(\d{4})-(\d{2})/.exec(p); if (m) return +m[1] * 4 + Math.floor((+m[2] - 1) / 3);
    m = /^(\d{4})$/.exec(p); if (m) return +m[1] * 4 + 3;
    return null;
  });
  const curQ = (AT.curQ = () => TL.quarters[state.qi]);
  // How many quarters older than the selected quarter a period is (0 = current).
  AT.ageOf = (period) => (TL.quarters.length && qnum(period) != null ? qnum(curQ()) - qnum(period) : 0);
  AT.ageText = (period) => {
    const a = AT.ageOf(period);
    return a <= 0 ? "" : a === 1 ? "1 quarter old" : a + " quarters old";
  };
  AT.color = (company) => {
    const s = C[company] ? C[company].slot : 0;
    return s ? "var(--s" + s + ")" : "var(--other)";
  };
  function el(tag, attrs, text) {
    const n = document.createElement(tag);
    for (const k in attrs || {}) n.setAttribute(k, attrs[k]);
    if (text != null) n.textContent = text;
    return n;
  }
  function sv(tag, attrs, text) {
    const n = document.createElementNS(SVG, tag);
    for (const k in attrs || {}) n.setAttribute(k, attrs[k]);
    if (text != null) n.textContent = text;
    return n;
  }
  AT.el = el; AT.sv = sv;
  AT.tier = (hhi) => {
    if (hhi > 2500) return { label: "Highly concentrated", short: "High", c: "var(--high)" };
    if (hhi >= 1500) return { label: "Moderately concentrated", short: "Moderate", c: "var(--moderate)" };
    return { label: "Unconcentrated", short: "Low", c: "var(--low)" };
  };
  // Boxes use short names; the panel shows the full one.
  AT.shortName = (pid) => (P[pid] ? P[pid].name : pid).replace(/\s*\(.*\)$/, "");
  // A producer's name. A country total (a sector-level site such as wheat@FR) has no
  // company, so its "company" is its own site id, and it's named by its country.
  AT.fullName = (c) => C[c] ? C[c].name : /@[A-Z]{2}$/.test(c) ? countryName(c.slice(-2)) : c;
  AT.coName = (c) => AT.fullName(c).replace(/ (Electronics|Technology)$/, "");
  // Industry a material belongs to, for filters on the backtest and scenario pages.
  // Unlisted materials fall back to their own name.
  const INDUSTRY = { copper: "Copper", "copper-concentrate": "Copper", aluminium: "Aluminium", alumina: "Aluminium",
    bauxite: "Aluminium", ammonia: "Fertiliser", potash: "Fertiliser", eggs: "Eggs", bread: "Bread",
    "coffee-beans": "Coffee", "roasted-coffee": "Coffee", "cocoa-beans": "Cocoa and chocolate",
    "cocoa-products": "Cocoa and chocolate", chocolate: "Cocoa and chocolate", dram: "Chips", "nand-flash": "Chips",
    "logic-wafer": "Chips", "leading-edge-logic-wafer": "Chips", "mature-logic-wafer": "Chips", "neon-gas": "Chips",
    "notebook-cpu": "Chips", "natural-gas": "Energy", wheat: "Grains and feed", maize: "Grains and feed",
    soybeans: "Grains and feed", "soybean-meal": "Grains and feed" };
  AT.industryOf = (m) => INDUSTRY[m] || (P[m] ? P[m].name : m).replace(/ \(.*\)$/, "");
  AT.usedIn = (pid) => Object.keys(P).filter((q) => P[q].inputs.includes(pid)).sort();

  // ------------------------------------------------------------ tooltip
  let tip = null;
  const tipEl = () => tip || (tip = $("tip"));
  // Structured tooltip: kicker (what kind of thing), title or route, one big
  // number, label/value rows, tags, a note and a source footer. Text only, via textContent.
  function tags(list) {
    const box = el("div", { class: "tags" });
    for (const g of list.filter(Boolean)) box.appendChild(el("span", { class: "tag " + (g.tone || "") }, g.text));
    return box;
  }
  AT.tags = tags;
  AT.showCard = function (evt, c) {
    const tip = tipEl();
    tip.replaceChildren();
    tip.className = "card-tip";
    if (c.kicker) {
      const k = el("div", { class: "tip-kicker" });
      if (c.key) { const sw = el("span", { class: "sw" }); sw.style.background = c.key; k.appendChild(sw); }
      k.appendChild(document.createTextNode(c.kicker));
      tip.appendChild(k);
    }
    if (c.route) {
      const r = el("div", { class: "tip-route" });
      const end = (name, key) => {
        const sw = el("span", { class: "sw" }); sw.style.background = key; r.appendChild(sw);
        r.appendChild(el("span", { class: "name" }, name));
      };
      end(c.route[0], c.route[1]);
      r.appendChild(el("span", { class: "via" }, "↓ " + c.route[4]));
      end(c.route[2], c.route[3]);
      tip.appendChild(r);
    }
    if (c.title) tip.appendChild(el("div", { class: "tip-title" }, c.title));
    if (c.sub) tip.appendChild(el("div", { class: "tip-sub" }, c.sub));
    if (c.big) {
      const b = el("div", { class: "tip-big" });
      b.appendChild(el("b", {}, c.big[0]));
      b.appendChild(el("span", {}, c.big[1]));
      tip.appendChild(b);
    }
    const rows = (c.rows || []).filter((r) => r && r[1]);
    if (rows.length) {
      const dl = el("dl", { class: "tip-rows" });
      for (const [k, v] of rows) { dl.appendChild(el("dt", {}, k)); dl.appendChild(el("dd", {}, v)); }
      tip.appendChild(dl);
    }
    if (c.tags && c.tags.filter(Boolean).length) tip.appendChild(tags(c.tags));
    if (c.note) tip.appendChild(el("div", { class: "tip-note" }, c.note));
    if (c.foot) tip.appendChild(el("div", { class: "tip-foot" }, c.foot));
    tip.style.display = "block";
    const r = tip.getBoundingClientRect();
    let x = evt.clientX + 14, y = evt.clientY + 14;
    if (x + r.width > window.innerWidth - 8) x = evt.clientX - r.width - 14;
    if (y + r.height > window.innerHeight - 8) y = evt.clientY - r.height - 14;
    tip.style.left = Math.max(8, x) + "px"; tip.style.top = Math.max(8, y) + "px";
  };
  AT.hideTip = () => { if (tipEl()) tipEl().style.display = "none"; };

  // ------------------------------------------------------------ info icons
  // AT.info(text, label): a small (i) button that explains the thing next to it. Shows
  // on hover and keyboard focus, toggles on tap (touch has no hover), Esc closes.
  // One shared popover, described-by the button, so screen readers read it too.
  let infoPop = null, infoOwner = null, infoN = 0;
  function infoEl() {
    if (!infoPop) {
      infoPop = el("div", { class: "info-pop", role: "tooltip", id: "info-pop" });
      document.body.appendChild(infoPop);
    }
    return infoPop;
  }
  function placeInfo(btn) {
    const pop = infoEl(), r = btn.getBoundingClientRect();
    pop.style.display = "block";
    const w = pop.offsetWidth, h = pop.offsetHeight;
    let x = r.left + r.width / 2 - w / 2, y = r.bottom + 8;
    x = Math.max(8, Math.min(x, window.innerWidth - w - 8));
    if (y + h > window.innerHeight - 8) y = r.top - h - 8;
    pop.style.left = x + window.scrollX + "px"; pop.style.top = y + window.scrollY + "px";
  }
  function showInfo(btn) {
    const pop = infoEl();
    pop.replaceChildren();
    if (btn.dataset.title) pop.appendChild(el("b", {}, btn.dataset.title));
    for (const para of btn.dataset.info.split("\n\n")) pop.appendChild(el("p", {}, para));
    infoOwner = btn;
    btn.setAttribute("aria-describedby", "info-pop");
    btn.setAttribute("aria-expanded", "true");
    placeInfo(btn);
  }
  function hideInfo() {
    if (infoPop) infoPop.style.display = "none";
    if (infoOwner) { infoOwner.removeAttribute("aria-describedby"); infoOwner.setAttribute("aria-expanded", "false"); }
    infoOwner = null;
  }
  AT.info = function (text, title) {
    const b = el("button", { type: "button", class: "info", "aria-label": "About " + (title || "this"),
      "aria-expanded": "false", "data-info": text }, "i");
    if (title) b.dataset.title = title;
    b.id = "info-" + ++infoN;
    b.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") showInfo(b); });
    b.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") hideInfo(); });
    b.addEventListener("focus", () => showInfo(b));
    b.addEventListener("blur", hideInfo);
    b.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); infoOwner === b ? hideInfo() : showInfo(b); });
    return b;
  };
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") hideInfo(); });
  document.addEventListener("click", (e) => { if (infoOwner && !e.target.closest(".info")) hideInfo(); });
  window.addEventListener("scroll", () => { if (infoOwner) placeInfo(infoOwner); }, { passive: true });
  // Hide the tooltip when the pointer leaves anything that shows one.
  document.addEventListener("pointermove", (e) => {
    if (!(e.target.closest && e.target.closest(".seg, .site, .link, .country, .hist, .trade, .chart"))) AT.hideTip();
  });

  let regionNames = null;
  try { regionNames = new Intl.DisplayNames(["en"], { type: "region" }); } catch (_) { /* older browsers */ }
  const SHORT_COUNTRY = { CN: "China", TW: "Taiwan", KR: "South Korea", US: "United States", CD: "DR Congo" };
  const countryName = (AT.countryName = (code) => {
    try { return SHORT_COUNTRY[code] || (regionNames && code && regionNames.of(code)) || code; } catch (_) { return code; }
  });
  AT.basisText = (b) => b === "unstated" ? "an unstated measure" : b;
  AT.confTag = (c) => c && { text: { high: "High confidence", med: "Medium confidence", low: "Low confidence" }[c] || c,
                             tone: c === "high" ? "solid" : "muted" };
  AT.sourceLine = (ids) => {
    const src = (ids || []).map((id) => A.sources[id]).filter(Boolean);
    return src.length ? "Source: " + src.map((x) => x.publisher + ", " + x.published).join(" · ") : "No source cited yet";
  };
  // A list of sources as links, for panels.
  AT.sourceList = (ids) => {
    const ul = el("ul", { class: "sources" });
    for (const id of ids) {
      const s = A.sources[id];
      if (!s) continue;
      const li = el("li");
      li.appendChild(el("a", { href: s.url, target: "_blank", rel: "noopener" }, s.title));
      li.appendChild(document.createTextNode(` (${s.publisher}, ${s.published})`));
      ul.appendChild(li);
    }
    return ul;
  };

  // ------------------------------------------------------------ layout
  // Longest-path depth from the root, so every input sits left of everything it feeds.
  const W = 200, H = 76, GX = 52, GY = 16, PAD = 8;
  AT.BOX = { W, H };
  AT.layout = function (root) {
    const depth = { [root]: 0 };
    let changed = true;
    while (changed) {
      changed = false;
      for (const n of Object.keys(depth)) {
        for (const i of P[n].inputs) {
          if (depth[i] === undefined || depth[i] < depth[n] + 1) {
            depth[i] = depth[n] + 1; changed = true;
          }
        }
      }
    }
    const nodes = Object.keys(depth);
    const maxD = Math.max(...nodes.map((n) => depth[n]));
    const cols = [];
    for (let d = 0; d <= maxD; d++) cols.push([]);
    nodes.forEach((n) => cols[depth[n]].push(n));
    // Order each column by the average position of what it feeds (barycenter).
    const row = {};
    cols[0].forEach((n, i) => (row[n] = i));
    for (let d = 1; d <= maxD; d++) {
      const bary = (n) => {
        const consumers = nodes.filter((m) => P[m].inputs.includes(n) && row[m] !== undefined);
        return consumers.length ? consumers.reduce((a, m) => a + row[m], 0) / consumers.length : 0;
      };
      cols[d].sort((a, b) => bary(a) - bary(b) || P[a].name.localeCompare(P[b].name));
      cols[d].forEach((n, i) => (row[n] = i));
    }
    const tallest = Math.max(...cols.map((c) => c.length));
    const pos = {};
    cols.forEach((col, d) => {
      const offset = ((tallest - col.length) * (H + GY)) / 2;
      col.forEach((n, i) => {
        pos[n] = { x: PAD + (maxD - d) * (W + GX), y: PAD + offset + i * (H + GY) };
      });
    });
    return {
      nodes, pos,
      width: PAD * 2 + (maxD + 1) * W + maxD * GX,
      height: PAD * 2 + tallest * H + (tallest - 1) * GY,
    };
  };

  // ------------------------------------------------------------ root picker and legend
  // Products that have inputs, end products first.
  AT.roots = Object.keys(P).filter((q) => P[q].inputs.length)
    .sort((a, b) => (AT.usedIn(a).length - AT.usedIn(b).length) || P[a].name.localeCompare(P[b].name));
  // The product a page opens on: ?root=, then an old #product link, then laptops.
  AT.startRoot = () => {
    const want = params.get("root") || location.hash.slice(1);
    return AT.roots.includes(want) ? want : (AT.roots.includes("laptop") ? "laptop" : AT.roots[0]);
  };
  // The chain to open a material in: the first end product whose chain includes it
  // (roots are sorted end products first), else the material itself if it has inputs.
  AT.chainRoot = (pid) => AT.roots.find((r) => AT.layout(r).nodes.includes(pid)) ||
    (AT.roots.includes(pid) ? pid : null);
  AT.fillRootPicker = function (onChange) {
    const sel = $("root");
    if (!sel) return;
    for (const q of AT.roots) sel.appendChild(el("option", { value: q }, P[q].name));
    sel.addEventListener("change", (e) => onChange(e.target.value));
  };
  // Legend: fixed company colors, then Other and Unknown.
  AT.drawLegend = function () {
    const leg = $("legend");
    if (!leg) return;
    const named = Object.keys(C).filter((c) => C[c].slot).sort((a, b) => C[a].slot - C[b].slot);
    for (const c of named) {
      const s = el("span"), sw = el("i", { class: "sw" }); sw.style.background = AT.color(c);
      s.appendChild(sw); s.appendChild(document.createTextNode(C[c].name)); leg.appendChild(s);
    }
    for (const [label, bg] of [["Other", "var(--other)"], ["Share unknown", "var(--grid)"]]) {
      const s = el("span"), sw = el("i", { class: "sw" }); sw.style.background = bg;
      s.appendChild(sw); s.appendChild(document.createTextNode(label)); leg.appendChild(s);
    }
  };

  // ------------------------------------------------------------ time
  // export.py precomputes one view per quarter for each mode. Switching quarters
  // swaps that view in; the page still does no analysis of its own.
  // `AT.onTime` is the page's redraw, set by its script. `AT.timeModes` is false on
  // pages that only show "what was true".
  AT.onTime = () => {};
  AT.timeModes = true;
  AT.applyTime = function () {
    const views = TL.modes[state.mode];
    if (!views || !views.length) return;
    const v = views[state.qi];
    for (const pid in v.products) Object.assign(P[pid], v.products[pid]);
    for (const pid in v.sites) for (const st of v.sites[pid]) {
      const f = st.facility && A.facilities[st.facility];
      st.lat = f ? f.lat : null; st.lon = f ? f.lon : null;
      // A country total has no plant: it keeps its own country (the CC in wheat@CC).
      st.country = f ? f.country : st.sector ? (st.country || st.id.slice(-2)) : null; st.city = f ? f.city : null;
    }
    A.sites = v.sites; A.site_links = v.site_links; A.countries = v.countries;
    AT.indexSites();
    if (state.site && !AT.SITE[state.site]) state.site = null;
    drawTimebar();
  };
  function drawTimebar() {
    const n = TL.quarters.length;
    if (!$("timebar")) return;
    $("timebar").hidden = !n;
    if (!n) return;
    const r = $("tb-q");
    r.max = n - 1; r.value = state.qi;
    $("tb-label").textContent = curQ();
    if ($("mode-true")) {
      $("mode-true").setAttribute("aria-selected", String(state.mode === "true"));
      $("mode-known").setAttribute("aria-selected", String(state.mode === "known"));
    }
    const stale = Object.keys(P).filter((pid) => P[pid].concentration && AT.ageOf(P[pid].concentration.period) >= 2)
      .map((pid) => AT.shortName(pid));
    $("tb-hint").textContent = (state.mode === "true"
      ? "Numbers for each quarter, including ones published after it ended." +
        (AT.timeModes ? "" : " To see only what had been published by then, use the Supply chain page.")
      : "Only what had been published by the end of " + curQ() + ". Rankings come out two to three months after a quarter ends, so this view runs about a quarter behind.") +
      (stale.length ? " Older than two quarters here: " + stale.join(", ") + " (faded on the map)." : "");
  }
  AT.setTime = function (qi, mode) {
    if (qi != null) state.qi = Math.max(0, Math.min(TL.quarters.length - 1, qi));
    if (mode) state.mode = mode;
    AT.applyTime();
    AT.syncURL();
    AT.onTime();
  };
  let player = null;
  AT.stopPlay = () => { clearInterval(player); player = null; if ($("tb-play")) $("tb-play").textContent = "Play"; };
  // Wire the time bar's controls, if the page has one.
  AT.initTimebar = function () {
    if (!$("timebar")) return;
    $("tb-q").addEventListener("input", (e) => { AT.stopPlay(); AT.setTime(+e.target.value); });
    if ($("mode-true")) {
      $("mode-true").addEventListener("click", () => AT.setTime(null, "true"));
      $("mode-known").addEventListener("click", () => AT.setTime(null, "known"));
    }
    $("tb-play").addEventListener("click", () => {
      if (player) return AT.stopPlay();
      if (state.qi >= TL.quarters.length - 1) AT.setTime(0);
      $("tb-play").textContent = "Pause";
      player = setInterval(() => {
        if (state.qi >= TL.quarters.length - 1) return AT.stopPlay();
        AT.setTime(state.qi + 1);
      }, 900);
    });
  };

  // ------------------------------------------------------------ evidence tiers
  // Tier names match atlas/events.py TIERS.
  AT.TIER_TEXT = { 0: "reported", 1: "located", 2: "statistical", 3: "reasoned" };
  AT.tierTag = (t, name) => el("span", { class: "tier t" + t, title: "Evidence tier " + t },
    "tier " + t + " · " + (name || AT.TIER_TEXT[t] || "?"));
  // A low–high share, with an unknown high end said in words.
  AT.rangeText = (lo, hi) => {
    const f = (v) => (v == null ? "?" : AT.pct1(v));
    if (lo == null && hi == null) return "unknown";
    if (hi == null) return "at least " + f(lo);
    return lo === hi ? f(lo) : f(lo) + " – " + f(hi);
  };

  document.addEventListener("DOMContentLoaded", drawNav);
  if (document.readyState !== "loading") drawNav();
})();
