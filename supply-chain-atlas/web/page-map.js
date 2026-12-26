// The landing page (index.html): the world map for one product's chain, and the
// latest news. Shared helpers come from web/common.js (window.AT).
(function () {
  "use strict";
  const { A, P, TL, state, SITE, $, el, sv, pct, pct1, ageOf, ageText, color, shortName, fullName, coName,
          countryName, basisText, showCard, hideTip, tags, confTag, sourceLine, layout, curQ } = AT;

  // ------------------------------------------------------------ map
  const M = { ready: false, t: null, proj: null, zoom: null, size: [0, 0] };
  const siteLabel = (st) => st.facility ? A.facilities[st.facility].name
    : st.sector ? countryName(st.country) + " (country total)" : coName(st.company) + " (plants unknown)";
  // Where a site sits on the map: its plant, or for a country total the centre of its
  // country (M.centre, built with the map). Null if neither is known.
  const loc = (st) => st.lat != null ? st
    : (st.sector && st.country && M.centre && M.centre.get(st.country)) || null;
  const radius = (st) => st.share == null ? 5 : 4 + 22 * Math.sqrt(st.share);

  function chainSites() {
    const out = [];
    for (const pid of layout(state.root).nodes) for (const st of A.sites[pid] || []) out.push(st);
    return out;
  }
  function visibleSites() {
    return chainSites().filter((st) => !state.filter || st.product === state.filter);
  }

  function mapStatus(msg) {
    const s = $("map-status");
    s.textContent = msg || "";
    s.hidden = !msg;
  }

  // Draws the map once it has a real size, and again whenever that size changes
  // (a hidden tab, a preview pane or a window resize would otherwise leave it blank).
  // The outlines' own names where they differ from the browser's (Intl says "Türkiye").
  const OUTLINE_NAME = { US: "United States of America", TR: "Turkey", TT: "Trinidad and Tobago",
    CD: "Dem. Rep. Congo", CG: "Congo", CF: "Central African Rep.", SS: "S. Sudan", DO: "Dominican Rep.",
    BA: "Bosnia and Herz.", GQ: "Eq. Guinea", CI: "Côte d'Ivoire", MK: "Macedonia", SZ: "eSwatini",
    MM: "Myanmar", CZ: "Czechia", SB: "Solomon Is.", EH: "W. Sahara", PS: "Palestine" };

  function initMap() {
    if (!window.d3 || !window.topojson) {
      mapStatus("The map library didn't load. It comes from cdnjs.cloudflare.com and cdn.jsdelivr.net; " +
        "check your connection or content blocker. The Supply chain page still works.");
      return;
    }
    if (!window.WORLD) { mapStatus("web/world.js (country outlines) is missing."); return; }
    M.land = topojson.feature(WORLD, WORLD.objects.countries);
    M.box = [[95, 0], [145, 46]];
    // The outlines use ISO numeric ids; the data uses two-letter codes. Match by
    // name, and fall back to whichever outline contains one of the country's plants.
    M.codeOf = new Map();
    const codes = new Set(Object.keys(A.countries || {}));
    for (const views of Object.values(TL.modes)) for (const v of views) for (const c in v.countries) codes.add(c);
    for (const f of Object.values(A.facilities)) if (f.country) codes.add(f.country);
    for (const rows of Object.values(A.flows || {})) for (const r of rows) { codes.add(r.from); codes.add(r.to); }
    // Outline names are short forms ("Dem. Rep. Congo"); compare loosely, then by alias.
    const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
      .replace(/&/g, "and").replace(/\b(the|of|republic|rep)\b/g, "").replace(/[^a-z]/g, "");
    const byNorm = new Map(M.land.features.map((f) => [norm(f.properties.name), f]));
    for (const code of codes) {
      // The outlines' own names where they differ from the browser's (Intl says "Türkiye").
      const outline = OUTLINE_NAME[code] || countryName(code);
      let feat = M.land.features.find((f) => f.properties.name === outline) || byNorm.get(norm(outline));
      if (!feat) {
        const pts = Object.values(A.facilities).filter((f) => f.country === code && f.lat != null);
        feat = M.land.features.find((f) => pts.some((q) => d3.geoContains(f, [q.lon, q.lat])));
      }
      if (feat && !M.codeOf.has(feat)) M.codeOf.set(feat, code);
    }
    // Country centres for country-total dots. Use the largest piece of the outline,
    // so France isn't pulled toward French Guiana or the US toward Alaska.
    M.centre = new Map();
    for (const [feat, code] of M.codeOf) {
      const g = feat.geometry;
      const parts = g.type === "MultiPolygon" ? g.coordinates.map((c) => ({ type: "Polygon", coordinates: c })) : [g];
      const main = parts.reduce((a, b) => (d3.geoArea(b) > d3.geoArea(a) ? b : a));
      const [lon, lat] = d3.geoCentroid(main);
      M.centre.set(code, { lon, lat });
    }
    const svg = $("map");
    const fit = () => {
      const r = svg.getBoundingClientRect();
      if (r.width < 50 || r.height < 50) return;
      if (M.ready && Math.abs(r.width - M.size[0]) < 1 && Math.abs(r.height - M.size[1]) < 1) return;
      buildMap(r.width, r.height);
    };
    if (window.ResizeObserver) new ResizeObserver(fit).observe(svg);
    window.addEventListener("resize", fit);
    fit();
    if (!M.ready) mapStatus("Waiting for the map area to get a size…");
  }

  function buildMap(w, h) {
    const svg = $("map");
    svg.replaceChildren();
    M.size = [w, h];
    M.proj = d3.geoNaturalEarth1().fitExtent([[8, 8], [w - 8, h - 8]], { type: "Sphere" });
    const root = d3.select(svg);
    const base = root.append("g").attr("class", "base");
    base.selectAll("path").data(M.land.features).join("path").attr("class", "country").attr("d", d3.geoPath(M.proj))
      .on("pointermove", (e, d) => countryTip(e, d));
    root.append("g").attr("id", "map-trade");
    root.append("g").attr("id", "map-links");
    root.append("g").attr("id", "map-sites");
    M.zoom = d3.zoom().scaleExtent([1, 60]).on("zoom", (e) => {
      M.t = e.transform; base.attr("transform", M.t); drawSites();
    });
    root.call(M.zoom).on("dblclick.zoom", null);
    M.ready = true;
    mapStatus("");
    viewBox(M.box[0], M.box[1]);
  }

  // Zoom so the [lon, lat] box fills the map.
  function viewBox(sw, ne, animate) {
    if (!M.ready) return;
    M.box = [sw, ne];
    const [w, h] = M.size;
    const a = M.proj(sw), b = M.proj(ne);
    const dx = Math.abs(b[0] - a[0]), dy = Math.abs(b[1] - a[1]);
    const k = Math.min(60, 0.92 / Math.max(dx / w, dy / h));
    const cx = (a[0] + b[0]) / 2, cy = (a[1] + b[1]) / 2;
    const t = d3.zoomIdentity.translate(w / 2 - k * cx, h / 2 - k * cy).scale(k);
    const sel = d3.select("#map");
    (animate ? sel.transition().duration(500) : sel).call(M.zoom.transform, t);
  }

  function screen(st) {
    const l = loc(st);
    const p = M.proj([l.lon, l.lat]);
    return M.t ? M.t.apply(p) : p;
  }

  // Sites closer than a few pixels share a spot: spread them in a ring around it.
  function placeSites(sites) {
    const pts = sites.map((st) => ({ st, p: screen(st) }));
    const groups = [];
    for (const it of pts) {
      const g = groups.find((g) => Math.hypot(g.c[0] - it.p[0], g.c[1] - it.p[1]) < 14);
      if (g) { g.items.push(it); g.c = [(g.c[0] * (g.items.length - 1) + it.p[0]) / g.items.length,
                                      (g.c[1] * (g.items.length - 1) + it.p[1]) / g.items.length]; }
      else groups.push({ c: it.p.slice(), items: [it] });
    }
    const out = [];
    for (const g of groups) {
      g.items.sort((a, b) => (a.st.product + a.st.company + a.st.id).localeCompare(b.st.product + b.st.company + b.st.id));
      const n = g.items.length;
      const ringR = n === 1 ? 0 : Math.max(12, (n * 15) / (2 * Math.PI));
      g.items.forEach((it, i) => {
        const ang = -Math.PI / 2 + (2 * Math.PI * i) / n;
        out.push({ st: it.st, c: g.c, x: g.c[0] + ringR * Math.cos(ang), y: g.c[1] + ringR * Math.sin(ang), ring: n > 1 });
      });
    }
    return out;
  }

  const productLabel = (pid) => P[pid].name;
  const siteName = (id) => shortName(SITE[id].product) + " · " + siteLabel(SITE[id]);

  // Sites on the map, plus, when a product filter is on, the sites at the other
  // end of its known links, so a filtered view still shows where things flow.
  function mapSites() {
    const chain = chainSites();
    if (!state.filter) return chain;
    const inChain = new Set(chain.map((s) => s.id));
    const keep = new Set(chain.filter((s) => s.product === state.filter).map((s) => s.id));
    for (const l of A.site_links) {
      if (!inChain.has(l.from) || !inChain.has(l.to)) continue;
      if (keep.has(l.from)) keep.add(l.to); else if (keep.has(l.to)) keep.add(l.from);
    }
    return chain.filter((s) => keep.has(s.id));
  }

  // Shipments as dots moving along a supply arrow. One trip takes longer the longer
  // the transit, on a log scale so 3-day air and 35-day sea both read. A new dot
  // leaves every shipment interval on the same compressed clock, so the dots on an
  // arrow at any moment are the shipments in transit (lead time / interval of them).
  // Dots are placed from one shared clock each frame, so redrawing on zoom doesn't
  // restart them.
  const REDUCED_MOTION = !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
  const tripSeconds = (days) => 1.5 + 1.6 * Math.log2(1 + days);
  const MAX_DOTS = 24;   // past this many in flight it reads as a stream anyway
  const SHIPS = { lanes: [], frame: 0 };
  function shipmentDots(node, path, t, c) {
    const lead = t && t.lead_time_days, every = t && t.shipment_interval_days;
    if (REDUCED_MOTION || !lead || !every || !(lead.value > 0) || !(every.value > 0)) return false;
    const trip = tripSeconds(lead.value);
    const n = Math.min(Math.ceil(lead.value / every.value), MAX_DOTS);
    const gap = Math.max(trip * every.value / lead.value, trip / n);   // seconds between departures
    const faint = lead.estimated || every.estimated;   // hollow is taken: plants with unknown share
    const dots = [];
    for (let i = 0; i < n; i++) {
      const dot = sv("circle", { class: "ship" + (faint ? " est" : ""), r: 4.5, stroke: c, visibility: "hidden" });
      node.appendChild(dot);
      dots.push(dot);
    }
    // Lanes with the same timing would otherwise move in lockstep. A fixed offset
    // from the lane's ends keeps each one's phase the same across redraws.
    let h = 0;
    for (const ch of node.dataset.from + ">" + node.dataset.to) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
    const phase = (h % 1000) / 1000 * gap;
    SHIPS.lanes.push({ path, len: 0, trip, gap, phase, cycle: n * gap, dots });   // length once it's in the page
    return true;
  }
  // Where each dot is at `sec` seconds: dot i left i gaps ago in the current cycle.
  function placeShips(sec) {
    for (const L of SHIPS.lanes) {
      L.len = L.len || L.path.getTotalLength();
      L.dots.forEach((dot, i) => {
        const age = (((sec + L.phase - i * L.gap) % L.cycle) + L.cycle) % L.cycle;
        if (age >= L.trip) { dot.setAttribute("visibility", "hidden"); return; }
        const p = L.path.getPointAtLength(L.len * age / L.trip);
        dot.setAttribute("cx", p.x.toFixed(1)); dot.setAttribute("cy", p.y.toFixed(1));
        dot.setAttribute("visibility", "visible");
      });
    }
  }
  function runShips() {
    cancelAnimationFrame(SHIPS.frame);
    if (!SHIPS.lanes.length) return;
    placeShips(performance.now() / 1000);   // right away, so a redraw never shows a blank frame
    const tick = (now) => { placeShips(now / 1000); SHIPS.frame = requestAnimationFrame(tick); };
    SHIPS.frame = requestAnimationFrame(tick);
  }
  const dayText = (o) => (o.value === 1 ? "1 day" : (+o.value.toFixed(1)) + " days") + (o.estimated ? " (est.)" : "");
  function timingRows(t) {
    if (!t) return [];
    const rows = [], lead = t.lead_time_days, every = t.shipment_interval_days, buf = t.buffer_days;
    if (t.mode || lead) rows.push(["Transit", [t.mode && t.mode[0].toUpperCase() + t.mode.slice(1), lead && "~" + dayText(lead)]
      .filter(Boolean).join(" · ")]);
    if (every) rows.push(["Shipments", "about every " + dayText(every)]);
    if (buf) rows.push(["Buyer's stock", "~" + dayText(buf) + (buf.period ? ", " + buf.period : "")]);
    return rows;
  }
  const timingMeta = (t) => t && (t.mode || t.lead_time_days)
    ? " · " + [t.mode && "by " + t.mode, t.lead_time_days && "~" + dayText(t.lead_time_days)].filter(Boolean).join(", ") : "";

  // Curved arrow from a to b, bending to the left of travel so A→B and B→A
  // don't overlap. The arrowhead sits a little past the middle of the curve.
  function arc(a, b) {
    const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1;
    const bend = Math.min(0.25 * d, 120);
    const cx = (a.x + b.x) / 2 + (dy / d) * bend, cy = (a.y + b.y) / 2 - (dx / d) * bend;
    const at = (t) => [(1 - t) * (1 - t) * a.x + 2 * (1 - t) * t * cx + t * t * b.x,
                       (1 - t) * (1 - t) * a.y + 2 * (1 - t) * t * cy + t * t * b.y];
    const t = 0.58, [hx, hy] = at(t);
    let tx = 2 * (1 - t) * (cx - a.x) + 2 * t * (b.x - cx), ty = 2 * (1 - t) * (cy - a.y) + 2 * t * (b.y - cy);
    const tl = Math.hypot(tx, ty) || 1; tx /= tl; ty /= tl;
    const L = 16, Wd = 8;
    const head = `M${hx + tx * L / 2},${hy + ty * L / 2} L${hx - tx * L / 2 - ty * Wd},${hy - ty * L / 2 + tx * Wd} ` +
                 `L${hx - tx * L / 2 + ty * Wd},${hy - ty * L / 2 - tx * Wd} Z`;
    return { d: `M${a.x},${a.y} Q${cx},${cy} ${b.x},${b.y}`, head, short: d < 6 };
  }

  function linkTip(e, l) {
    const s = A.supplies[l.edge] || {};
    const a = SITE[l.from], b = SITE[l.to];
    const place = (st) => { const f = st.facility && A.facilities[st.facility];
      return f ? [f.city, countryName(f.country)].filter(Boolean).join(", ") : "location unknown"; };
    showCard(e, {
      kicker: shortName(l.product) + " · supply link", key: color(a.company),
      route: [siteLabel(a), color(a.company), siteLabel(b), color(b.company),
              place(a) + "  →  " + place(b)],
      rows: [["Relationship", l.captive ? coName(a.company) + " makes its own" : coName(a.company) + " sells to " + coName(b.company)],
             ["Feeds", shortName(b.product)], ...timingRows(s.timing)],
      tags: [l.captive && { text: "In-house", tone: "solid" }, confTag(l.confidence),
             l.level === "company" ? { text: "Plant pairing unknown", tone: "dashed" } : { text: "Plant to plant" }],
      note: s.notes,
      foot: sourceLine(s.sources),
    });
  }

  // A country's share of world output is a range: the low end is share placed
  // at its plants, the high end adds share not yet split across plants (graph.py).
  function shareRange(r) {
    const lo = (v) => (v === 0 ? "0" : pct(v));
    if (r.low == null || (r.high == null && !r.low)) return "share unknown";
    if (r.high == null) return "at least " + pct(r.low);
    if (r.high - r.low < 0.0005) return pct(r.low);
    return lo(r.low) + "–" + pct(r.high);
  }
  function countryTip(e, feat) {
    const code = M.codeOf.get(feat);
    const all = (code && A.countries && A.countries[code]) || [];
    const title = code ? countryName(code) : feat.properties.name;
    if (!all.length) return showCard(e, { kicker: "Country", title, sub: "No plants in this atlas yet" });
    const chain = new Set(layout(state.root).nodes);
    const inChain = all.filter((r) => chain.has(r.product)), outside = all.filter((r) => !chain.has(r.product));
    const plants = new Set(all.flatMap((r) => r.plants)), cos = new Set(all.flatMap((r) => r.companies));
    // Headline: the input this country could hold the most of.
    const reach = (r) => (r.high != null ? r.high : r.low) || 0;
    const top = inChain.filter((r) => reach(r) > 0).sort((a, b) => reach(b) - reach(a))[0];
    const n = (k, one, many) => k + " " + (k === 1 ? one : many || one + "s");
    showCard(e, {
      kicker: "Country", title,
      sub: n(plants.size, "plant") + " · " + n(cos.size, "company", "companies") + " in this atlas",
      big: top && [shareRange(top), shortName(top.product) + ": share of world output (est.)"],
      rows: inChain.length
        ? inChain.slice(0, 7).map((r) => [shortName(r.product), shareRange(r) + " · " + n(r.plants.length, "plant")])
        : [["", "Nothing in the " + productLabel(state.root) + " chain"]],
      tags: [...inChain.filter((r) => r.sole).map((r) => ({ text: "Only known source of " + shortName(r.product), tone: "solid" })),
             ...inChain.filter((r) => r.via).map((r) => ({ text: shortName(r.product) + " share is for " + shortName(r.via), tone: "muted" }))],
      note: outside.length ? "Also makes " + outside.map((r) => shortName(r.product)).join(", ") +
        ", outside the " + productLabel(state.root) + " chain." : null,
      foot: "Share of world output. Low end counts share placed at plants here; " +
        "high end adds share not yet split across a company's plants.",
    });
  }

  // Hovering a dot or a link lights up what it touches and fades the rest.
  function focusOn(siteId, linkEl) {
    const links = $("map-links").children, sites = $("map-sites").querySelectorAll(".site");
    const touched = new Set();
    for (const g of links) {
      const on = linkEl ? g === linkEl : siteId ? (g.dataset.from === siteId || g.dataset.to === siteId) : false;
      g.classList.toggle("on", on);
      g.classList.toggle("faded", !!(siteId || linkEl) && !on);
      if (on) { touched.add(g.dataset.from); touched.add(g.dataset.to); }
    }
    if (siteId) touched.add(siteId);
    const any = (siteId || linkEl) && touched.size > 1;
    for (const n of sites) n.classList.toggle("faded", !!any && !touched.has(n.dataset.id));
  }

  // When nothing is hovered, keep the clicked dot's links lit (if that dot is on the map).
  function restFocus() {
    const pinned = state.site && $("map-sites").querySelector('.site[data-id="' + CSS.escape(state.site) + '"]');
    focusOn(pinned ? state.site : null, null);
  }

  // ------------------------------------------------------------ trade between countries
  // Country flows come from customs statistics (docs/model/flows.md). Company supply
  // links inside a flow are its named parts; "remainder" sizes the arrow without them
  // where their volumes are known, "total" shows the whole customs figure.
  state.trade = "remainder";
  try { const s = localStorage.getItem("atlas.trade"); if (s === "off" || s === "total" || s === "remainder") state.trade = s; } catch (_) {}
  const qEnd = (q) => q.slice(0, 4) + "-" + ["03-31", "06-30", "09-30", "12-31"][+q.slice(-1) - 1];
  function currentFlows() {
    const q = curQ(), out = [];
    if (!q || !A.flows) return out;
    for (const pid of layout(state.root).nodes) {
      if (state.filter && pid !== state.filter) continue;
      const rows = (A.flows[pid] || []).filter((r) => state.mode === "known"
        ? (r.released || "9999") <= qEnd(q) && r.sources.every((s) => (A.sources[s] || {}).published <= qEnd(q))
        : r.period <= q.slice(0, 4));
      const year = rows.reduce((y, r) => (r.period > y ? r.period : y), "");
      for (const r of rows) if (r.period === year) out.push(Object.assign({ product: pid }, r));
    }
    return out;
  }
  const money = (v) => v >= 1e9 ? "$" + (v / 1e9).toFixed(1) + "B" : v >= 1e6 ? "$" + Math.round(v / 1e6) + "M" : "$" + Math.round(v / 1e3) + "k";
  const mass = (kg) => kg >= 1e9 ? (kg / 1e9).toFixed(1) + " Mt" : kg >= 1e6 ? Math.round(kg / 1e6) + " kt" : Math.round(kg / 1e3) + " t";
  const tradeSize = (r) => state.trade === "remainder" && r.remainder_value != null ? r.remainder_value : r.value;

  function drawTrade() {
    const g = $("map-trade");
    if (!g) return;
    g.replaceChildren();
    if (state.trade === "off") return 0;
    const rows = currentFlows().filter((r) => r.value > 0 && M.centre.has(r.from) && M.centre.has(r.to));
    const max = Math.max(1, ...rows.map(tradeSize));
    const pt = (code) => { const c = M.centre.get(code), p = M.proj([c.lon, c.lat]), s = M.t ? M.t.apply(p) : p;
      return { x: s[0], y: s[1] }; };
    rows.sort((a, b) => tradeSize(b) - tradeSize(a));
    for (const r of rows) {
      const g2 = arc(pt(r.from), pt(r.to));
      if (g2.short) continue;
      const w = 1 + 9 * Math.sqrt(tradeSize(r) / max);
      const carved = state.trade === "remainder" && r.parts.length && r.remainder_value != null;
      const node = sv("g", { class: "trade" + (carved ? " partial" : ""), role: "img",
        "aria-label": shortName(r.product) + " trade: " + countryName(r.from) + " to " + countryName(r.to) });
      node.appendChild(sv("path", { class: "hit", d: g2.d }));
      node.appendChild(sv("path", { class: "line", d: g2.d, "stroke-width": w }));
      node.appendChild(sv("path", { class: "head", d: g2.head }));
      node.addEventListener("pointermove", (e) => tradeTip(e, r));
      node.addEventListener("pointerleave", hideTip);
      g.appendChild(node);
    }
    return rows.length;
  }

  function tradeTip(e, r) {
    const links = r.parts.map((id) => { const s = A.supplies[id] || {};
      return coName(s.from || "?") + " → " + coName(s.to || "?"); });
    const rem = r.remainder_value == null
      ? (r.parts.length ? "unknown: " + r.unknown_parts + " company link" + (r.unknown_parts > 1 ? "s have" : " has") + " no volume" : null)
      : money(r.remainder_value) + (r.over ? " (company links add up to more than the customs total)" : "");
    showCard(e, {
      kicker: shortName(r.product) + " · trade between countries", key: "var(--trade)",
      title: countryName(r.from) + " → " + countryName(r.to),
      big: [money(r.value), r.period + " customs total" + (r.weight ? " · " + mass(r.weight) : "")],
      rows: [["Reported by", r.mirror ? countryName(r.to) + "'s imports (" + countryName(r.from) + " doesn't report)" : countryName(r.from) + "'s exports"],
             ["Company links inside", links.length ? links.join(", ") : "none known"],
             ["Without them", r.parts.length ? rem : null]],
      tags: [{ text: "Customs statistics", tone: "muted" }, r.mirror && { text: "Mirror data", tone: "dashed" }],
      foot: state.trade === "remainder" ? "Arrow size: what's left after known company links" : "Arrow size: the whole customs total",
    });
  }

  function drawSites() {
    if (!M.ready) return;
    const nTrade = drawTrade();
    const placed = mapSites().filter((st) => loc(st));
    const pos = placeSites(placed);
    const at = {};
    pos.forEach((q) => (at[q.st.id] = q));

    const links = $("map-links");
    links.replaceChildren();
    const degree = {};
    let shown = 0, moving = 0;
    SHIPS.lanes = [];
    for (const l of A.site_links) {
      const a = at[l.from], b = at[l.to];
      if (!a || !b) continue;
      const g = arc(a, b);
      if (g.short) continue;
      shown++;
      degree[l.from] = (degree[l.from] || 0) + 1; degree[l.to] = (degree[l.to] || 0) + 1;
      const c = color(SITE[l.from].company);
      const node = sv("g", { class: "link " + l.level, "data-from": l.from, "data-to": l.to,
        tabindex: 0, role: "img", "aria-label": "Supply link: " + siteName(l.from) + " to " + siteName(l.to) });
      node.appendChild(sv("path", { class: "hit", d: g.d }));
      node.appendChild(sv("path", { class: "halo", d: g.d }));
      const line = node.appendChild(sv("path", { class: "line", d: g.d, stroke: c }));
      node.appendChild(sv("path", { class: "head", d: g.head, fill: c }));
      if (shipmentDots(node, line, (A.supplies[l.edge] || {}).timing, c)) moving++;
      node.addEventListener("pointermove", (e) => { linkTip(e, l); focusOn(null, node); });
      node.addEventListener("pointerleave", () => { hideTip(); restFocus(); });
      node.addEventListener("focus", () => focusOn(null, node));
      node.addEventListener("blur", restFocus);
      node.addEventListener("click", () => selectSite(l.from));
      links.appendChild(node);
    }

    const g = $("map-sites");
    g.replaceChildren();
    // Big dots first so small ones stay clickable on top.
    pos.sort((a, b) => radius(b.st) - radius(a.st));
    for (const q of pos) {
      if (q.ring) g.appendChild(sv("line", { class: "leader", x1: q.c[0], y1: q.c[1], x2: q.x, y2: q.y }));
    }
    for (const q of pos) {
      const st = q.st, r = radius(st), known = st.share != null;
      const dim = state.highlight && st.company !== state.highlight;
      const srow = P[st.product].producers.find((r) => r.company === st.company);
      const stale = !!(srow && srow.share && ageOf(srow.share.period) >= 2);
      const node = sv("g", { class: "site" + (dim ? " dim" : "") + (stale ? " stale" : "") + (state.site === st.id ? " sel" : ""),
        "data-id": st.id, tabindex: 0, role: "button", "aria-label": shortName(st.product) + " at " + siteLabel(st) });
      node.appendChild(sv("circle", { class: "hit", cx: q.x, cy: q.y, r: Math.max(r + 2, 12) }));
      // A dashed ring marks a country total shown at the country's centre, not a plant.
      if (st.sector) node.appendChild(sv("circle", { class: "ring", cx: q.x, cy: q.y, r: r + 3.5, fill: "none",
        stroke: color(st.company), "stroke-width": 1.25, "stroke-dasharray": "2.5 2" }));
      node.appendChild(sv("circle", known
        ? { class: "mark", cx: q.x, cy: q.y, r, fill: color(st.company), stroke: "var(--surface)", "stroke-width": 2 }
        : { class: "mark", cx: q.x, cy: q.y, r, fill: "var(--surface)", stroke: color(st.company), "stroke-width": 2 }));
      node.addEventListener("pointermove", (e) => {
        const f = st.facility && A.facilities[st.facility];
        const ins = A.site_links.filter((l) => l.to === st.id && at[l.from]).length;
        const outs = A.site_links.filter((l) => l.from === st.id && at[l.to]).length;
        const row = P[st.product].producers.find((r) => r.company === st.company);
        const cs = row && row.share;
        showCard(e, {
          kicker: shortName(st.product), key: color(st.company), title: siteLabel(st),
          sub: st.sector ? "Every producer in the country, shown at its centre"
            : [f && [f.city, countryName(f.country)].filter(Boolean).join(", "), coName(st.company)].filter(Boolean).join(" · "),
          big: known ? [pct1(st.share), "of world production (est.)"] : ["?", "share of world production unknown"],
          rows: [["Country", f && f.country ? countryName(f.country) : st.country ? countryName(st.country) : "unknown"],
                 [st.sector ? "Country share" : "Company share", cs ? pct1(cs.value) + " (" + (cs.period || "n/a") + (ageText(cs.period) ? ", " + ageText(cs.period) : "") + ")" : "unknown"],
                 !st.sector && ["This plant", st.fraction && st.facility ? pct(st.fraction.value) + " of " + coName(st.company) + "'s output" : "split unknown"],
                 ["Supply links", ins || outs ? ins + " in · " + outs + " out" : "none known"]].filter(Boolean),
          tags: [known && { text: "Estimate", tone: "dashed" }, st.sector && { text: "Country total", tone: "muted" },
                 st.via && { text: "Share is for " + shortName(st.via), tone: "muted" }],
          foot: "Click for details and sources",
        });
        focusOn(st.id, null);
      });
      node.addEventListener("pointerleave", () => { hideTip(); restFocus(); });
      // Clicking a dot pins its links; clicking it again unpins.
      const toggle = () => selectSite(state.site === st.id ? null : st.id);
      node.addEventListener("click", toggle);
      node.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
      g.appendChild(node);
    }
    restFocus();
    runShips();
    const nLinks = A.site_links.length;
    $("map-hint").textContent = "Each dot is one product at one plant, or a whole country's output (dashed ring, " +
      "at the country's centre) where many small producers make it, like wheat. Size is its estimated share of world " +
      "production; hollow means share unknown. Arrows are known supply links, colored by the supplier; " +
      "dashed means the link is known between companies, not specific plants. " +
      (moving ? "Small moving dots are shipments: slower dots mean longer transit, more dots mean more frequent " +
        "shipments, and faint ones are estimates. " : "") +
      (REDUCED_MOTION ? "Shipment animation is off because your system asks for reduced motion. " : "") +
      (nTrade ? "Wide slate arrows are trade between countries from customs statistics, sized by value (" +
        (state.trade === "remainder" ? "leaving out company links drawn inside them, where their volumes are known" : "whole customs totals") +
        "); the biggest 15 per input each year are shown. " : "") +
      "Hover a dot or arrow for details. Click a dot to keep its links lit; click it again or press Esc to clear. " +
      "Scroll or pinch to zoom. " + (shown ? shown + " of " + nLinks + " links drawn" +
        (shown < nLinks ? " (the rest end at a site with no location)." : ".") : "");
  }

  function drawFilter() {
    const box = $("map-filter");
    box.replaceChildren();
    const counts = {};
    for (const st of chainSites()) counts[st.product] = (counts[st.product] || 0) + 1;
    const mk = (label, val) => {
      const b = el("button", { class: "chip", type: "button", "aria-pressed": String(state.filter === val) }, label);
      b.addEventListener("click", () => { state.filter = val; drawFilter(); drawSites(); drawTray(); });
      box.appendChild(b);
    };
    mk("All products", null);
    for (const pid of Object.keys(counts).sort((a, b) => P[a].name.localeCompare(P[b].name)))
      mk(shortName(pid) + " (" + counts[pid] + ")", pid);
  }

  function drawTray() {
    const box = $("tray");
    box.replaceChildren();
    const rows = visibleSites().filter((st) => !loc(st))
      .sort((a, b) => (b.share ?? -1) - (a.share ?? -1));
    if (!rows.length) { box.appendChild(el("p", { class: "sub" }, "Everything shown is placed.")); return; }
    for (const st of rows) {
      const b = el("button", { class: "tray-row", type: "button" });
      const top = el("div", { class: "top" });
      const co = el("span", { class: "co" });
      const sw = el("span", { class: "sw" }); sw.style.background = color(st.company);
      co.appendChild(sw); co.appendChild(document.createTextNode(shortName(st.product) + " · " + coName(st.company)));
      top.appendChild(co);
      top.appendChild(el("span", { class: "num" }, st.share != null ? pct1(st.share) : "?"));
      b.appendChild(top);
      const plants = (st.unsplit_plants || []).map((f) => A.facilities[f].name);
      b.appendChild(el("div", { class: "sub" }, (plants.length
        ? "Split unknown across " + plants.join(", ") : "No plants listed yet") +
        (st.via ? ". Share is for all " + P[st.via].name.replace(/\s*\(.*\)$/, "").toLowerCase() + "s." : "")));
      b.addEventListener("click", () => selectSite(st.id));
      box.appendChild(b);
    }
  }

  function drawSitePanel() {
    const panel = $("panel");
    panel.replaceChildren();
    const st = SITE[state.site];
    if (!st) {
      panel.appendChild(el("h2", {}, "Plants"));
      panel.appendChild(el("p", { class: "note" }, "Click a dot on the map, or a row in the list beside it, to see " +
        "where its share comes from and what it's connected to."));
      return;
    }
    const f = st.facility && A.facilities[st.facility];
    panel.appendChild(el("h2", {}, shortName(st.product) + " · " + siteLabel(st)));
    panel.appendChild(el("p", { class: "sub" }, st.sector
      ? "Every producer in " + countryName(st.country) + ", shown at the country's centre"
      : (f
      ? [f.city, countryName(f.country)].filter(Boolean).join(", ") + (f.location_precision ? " · location to " + f.location_precision + " level" : "")
      : "Location not known") + " · " + fullName(st.company)));

    const row = P[st.product].producers.find((r) => r.company === st.company);
    const cs = row && row.share;
    const stat = el("div", { class: "stat" });
    const add = (label, value, sub) => {
      const d = el("div");
      d.appendChild(el("div", { class: "label" }, label));
      d.appendChild(el("div", { class: "value" }, value));
      if (sub) d.appendChild(el("div", { class: "label" }, sub));
      stat.appendChild(d);
    };
    add("Share of world production", st.share != null ? pct1(st.share) : "?", st.share != null ? "estimate" : "unknown");
    // A country total's market share is its share of world production, shown above.
    if (!st.sector) add(coName(st.company) + "'s market share", cs ? pct1(cs.value) : "?", cs ? cs.period || "" : "unknown");
    if (st.facility) add("This plant's part", st.fraction ? pct(st.fraction.value) : "?",
      st.fraction ? "of " + coName(st.company) + "'s output" : "split unknown");
    else if (st.fraction) add("Not yet placed", pct(st.fraction.value), "of " + coName(st.company) + "'s output");
    panel.appendChild(stat);
    panel.appendChild(tags([st.share != null && { text: "Estimate", tone: "dashed" },
      cs && cs.estimated && { text: "Market share estimated", tone: "dashed" },
      st.via && { text: "Share is for " + shortName(st.via), tone: "muted" },
      row && row.captive && { text: "Also supplies itself", tone: "solid" }]));

    const how = [];
    if (cs) how.push(`Market share is by ${basisText(cs.basis)}, out of ${cs.denominator}.`);
    if (st.fraction && st.facility) how.push(`The plant's part comes from ${st.fraction.how}${st.fraction.period ? " (" + st.fraction.period + ")" : ""}.`);
    else if (st.facility) how.push("How the company's output splits across its plants isn't known.");
    if (st.via) how.push(`The market share is for the broader "${P[st.via].name}".`);
    if (how.length) panel.appendChild(el("p", { class: "note" }, how.join(" ")));
    if (st.unsplit_plants && st.unsplit_plants.length) panel.appendChild(el("p", { class: "note" },
      "Plants in this group: " + st.unsplit_plants.map((x) => A.facilities[x].name).join(", ") + "."));

    const out = A.site_links.filter((l) => l.from === st.id), inn = A.site_links.filter((l) => l.to === st.id);
    if (out.length || inn.length) {
      panel.appendChild(el("h3", {}, "Known supply links"));
      const box = el("div", { class: "link-rows" });
      const row = (l, dir) => {
        const other = SITE[dir === "out" ? l.to : l.from];
        const b = el("button", { class: "link-row", type: "button" });
        b.appendChild(el("span", { class: "dir", "aria-label": dir === "out" ? "supplies" : "supplied by" }, dir === "out" ? "→" : "←"));
        const n = el("span", { class: "name" });
        const sw = el("span", { class: "sw" }); sw.style.background = color(other.company);
        n.appendChild(sw); n.appendChild(document.createTextNode(siteLabel(other)));
        b.appendChild(n);
        b.appendChild(el("span", { class: "meta" }, (dir === "out" ? "Sends " + shortName(l.product).toLowerCase() + " for " + shortName(other.product)
                                                                  : "Sends " + shortName(l.product).toLowerCase() + " here") +
                                                timingMeta((A.supplies[l.edge] || {}).timing)));
        b.appendChild(tags([l.captive && { text: "In-house", tone: "solid" }, confTag(l.confidence),
                            l.level === "company" && { text: "Plant pairing unknown", tone: "dashed" }]));
        b.addEventListener("click", () => selectSite(other.id));
        box.appendChild(b);
      };
      for (const l of inn) row(l, "in");
      for (const l of out) row(l, "out");
      panel.appendChild(box);
    }

    if (st.facility) {
      const others = [];
      for (const pid in A.sites) for (const o of A.sites[pid]) if (o.facility === st.facility && o.id !== st.id) others.push(o);
      if (others.length) {
        panel.appendChild(el("h3", {}, "Also made here"));
        const chips = el("div", { class: "chips" });
        for (const o of others) {
          const b = el("button", { class: "chip", type: "button" }, P[o.product].name);
          b.addEventListener("click", () => selectSite(o.id));
          chips.appendChild(b);
        }
        panel.appendChild(chips);
      }
      if (f.notes) panel.appendChild(el("p", { class: "note" }, f.notes));
    }

    const linkSrc = A.site_links.filter((l) => l.from === st.id || l.to === st.id)
      .flatMap((l) => (A.supplies[l.edge] || {}).sources || []);
    const srcIds = [...new Set([cs && cs.source, st.fraction && st.fraction.source,
                                ...((f && f.sources) || []), ...linkSrc].filter(Boolean))];
    if (srcIds.length) {
      panel.appendChild(el("h3", {}, "Sources"));
      const ul = el("ul", { class: "sources" });
      for (const id of srcIds) {
        const s = A.sources[id], li = el("li");
        li.appendChild(el("a", { href: s.url, target: "_blank", rel: "noopener" }, s.title));
        li.appendChild(document.createTextNode(` (${s.publisher}, ${s.published})`));
        ul.appendChild(li);
      }
      panel.appendChild(ul);
    }
    // The product's own details live on the chain page, opened on this product.
    const b = el("a", { class: "primary button-link", href: "chain.html" + AT.query({ select: st.product }) },
      "See " + shortName(st.product) + " in the supply chain");
    panel.appendChild(b);
  }

  function selectSite(id) {
    state.site = id;
    if (id && state.filter && SITE[id].product !== state.filter) { state.filter = null; drawFilter(); drawTray(); }
    drawSites(); drawSitePanel();
  }

  // ------------------------------------------------------------ news
  // Events, newest first, from ATLAS.news (export.py). Drafts written by news
  // ingestion carry reviewed: false and get a badge; nothing about them is hidden.
  function drawNews() {
    const box = $("news");
    if (!box) return;
    box.replaceChildren();
    const items = A.news || [];
    if (!items.length) { box.appendChild(el("p", { class: "sub" }, "No events recorded yet.")); return; }
    for (const n of items) {
      const it = el("article", { class: "news-item" });
      const when = el("div", { class: "when" });
      when.appendChild(document.createTextNode(n.start + (n.end ? " to " + n.end : "")));
      if (n.label) when.appendChild(el("span", { class: "badge label" }, n.label));
      when.appendChild(el("span", { class: "badge label" }, n.status));
      if (!n.reviewed) when.appendChild(el("span", { class: "badge draft", title: "Drafted by news ingestion; nobody has checked it yet" }, "Unreviewed draft"));
      it.appendChild(when);
      it.appendChild(el("h3", { class: "title" }, n.name));
      if (n.summary) it.appendChild(el("p", {}, n.summary));
      const hits = el("div", { class: "hits" });
      const im = n.impact || {};
      if (!im.exposed) hits.textContent = "No material exposure in this atlas.";
      else hits.textContent = "Hits " + im.products.map((m) => shortName(m.product) + " (" +
        AT.rangeText(m.low, m.high) + " of world supply, " + (m.tier_name || "tier " + m.tier) + ")").join(", ") +
        (im.hit > im.products.length ? " and " + (im.hit - im.products.length) + " more" : "") + ".";
      it.appendChild(hits);
      const acts = el("div", { class: "acts" });
      const first = im.products && im.products[0];
      // Open the chain page on the end product it feeds, with this input selected.
      if (first) {
        const root = AT.chainRoot(first.product) || state.root;
        acts.appendChild(el("a", { href: "chain.html?" + new URLSearchParams(Object.assign({ root },
          root !== first.product ? { select: first.product } : {})) }, "Supply chain"));
      }
      acts.appendChild(el("a", { href: "backtest.html?event=" + encodeURIComponent(n.id) }, "Backtest"));
      const src = (n.sources || [])[0];
      if (src) acts.appendChild(el("a", { href: src.url, target: "_blank", rel: "noopener" }, "Source"));
      it.appendChild(acts);
      box.appendChild(it);
    }
  }
  AT.drawNews = drawNews;

  // ------------------------------------------------------------ page wiring
  function setRoot(pid) {
    state.root = pid; state.selected = pid; state.highlight = null; state.site = null; state.filter = null;
    $("root").value = pid;
    AT.syncURL();
    // Open on East Asia when the chain has plants there (laptops), else the world (bread).
    const asia = chainSites().some((st) => st.lat != null && st.lon >= 95 && st.lon <= 145 && st.lat >= 0 && st.lat <= 46);
    const box = asia ? [[95, 0], [145, 46]] : [[-170, -58], [180, 78]];
    if (M.ready) viewBox(box[0], box[1]); else M.box = box;   // a jump: every dot changes anyway
    $("chain-link").href = "chain.html" + AT.query();
    $("chain-link").textContent = "Open the " + P[pid].name.toLowerCase() + " supply chain →";
    drawFilter(); drawTray(); drawSites(); drawSitePanel();
  }

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && state.site) selectSite(null);
  });
  function setTrade(mode) {
    state.trade = mode;
    try { localStorage.setItem("atlas.trade", mode); } catch (_) {}
    for (const b of document.querySelectorAll("#trade-mode .chip")) b.setAttribute("aria-pressed", String(b.dataset.mode === mode));
    drawSites();
  }
  for (const b of document.querySelectorAll("#trade-mode .chip")) b.addEventListener("click", () => setTrade(b.dataset.mode));
  for (const b of document.querySelectorAll("#trade-mode .chip")) b.setAttribute("aria-pressed", String(b.dataset.mode === state.trade));
  $("view-asia").addEventListener("click", () => viewBox([95, 0], [145, 46], true));
  $("view-world").addEventListener("click", () => viewBox([-170, -58], [180, 78], true));

  // This page shows "what was true" only; "what we knew then" is on the chain page.
  AT.timeModes = false;
  state.mode = "true";
  AT.onTime = () => {
    drawFilter(); drawTray(); drawSites(); drawSitePanel();
    $("chain-link").href = "chain.html" + AT.query();
  };
  AT.initTimebar();
  AT.fillRootPicker(setRoot);
  AT.drawLegend();
  AT.applyTime();
  setRoot(AT.startRoot());
  drawNews();
  initMap();
})();