// The chain page (chain.html?root=<product>): one product's supply graph with
// concentration bars, the detail panel with its history, the companies it depends
// on, and the full time bar (what was true / what we knew then).
(function () {
  "use strict";
  const { A, P, TL, state, $, el, sv, pct, pct1, ageOf, ageText, color, tier, shortName, fullName,
          basisText, showCard, hideTip, sourceLine, layout, curQ, usedIn } = AT;
  const { W, H } = AT.BOX;
  const stopPlay = AT.stopPlay, setTime = AT.setTime;

  // ------------------------------------------------------------ graph
  function fitText(t, max) {
    if (t.getComputedTextLength() <= max) return;
    let s = t.textContent;
    while (s.length > 1 && t.getComputedTextLength() > max) {
      s = s.slice(0, -1); t.textContent = s.trimEnd() + "…";
    }
  }

  function drawGraph() {
    const svg = $("graph");
    svg.replaceChildren();
    const L = layout(state.root);
    svg.setAttribute("width", L.width);
    svg.setAttribute("height", L.height);
    svg.setAttribute("viewBox", "0 0 " + L.width + " " + L.height);

    const sel = state.selected;
    const edges = sv("g");
    svg.appendChild(edges);
    for (const n of L.nodes) {
      for (const i of P[n].inputs) {
        const a = L.pos[i], b = L.pos[n];
        const x1 = a.x + W, y1 = a.y + H / 2, x2 = b.x, y2 = b.y + H / 2, mx = (x1 + x2) / 2;
        const on = sel && (n === sel || i === sel);
        const dim = state.highlight && !(involves(n) && involves(i));
        edges.appendChild(sv("path", {
          d: `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`,
          class: "edge" + (on ? " on" : "") + (dim ? " dim" : ""),
        }));
      }
    }

    for (const pid of L.nodes) {
      const p = P[pid], at = L.pos[pid], conc = p.concentration;
      const g = sv("g", {
        class: "node" + (pid === sel ? " selected" : "") +
          (state.highlight && !involves(pid) ? " dim" : ""),
        transform: `translate(${at.x},${at.y})`, tabindex: 0, role: "button",
        "aria-label": p.name + (conc ? ", HHI " + conc.hhi : ", no share data"),
      });
      g.appendChild(sv("rect", { class: "box", width: W, height: H, rx: 8 }));
      const name = sv("text", { x: 12, y: 22 }, shortName(pid));
      g.appendChild(name);
      svg.appendChild(g);
      fitText(name, W - 24);

      let line2;
      if (conc) {
        const t = tier(conc.hhi);
        g.appendChild(sv("circle", { cx: 16, cy: 38, r: 4, fill: t.c }));
        line2 = sv("text", { x: 26, y: 42, class: "muted" },
          `${t.short} · HHI ${conc.hhi.toLocaleString()}` +
          (p.via ? "*" : "") + (ageOf(conc.period) >= 2 ? " · " + conc.period : ""));
      } else {
        line2 = sv("text", { x: 12, y: 42, class: "muted" },
          p.producers.length ? "No share data yet" : (p.inputs.length ? "No producers listed" : "Not researched yet"));
      }
      g.appendChild(line2);
      fitText(line2, W - 30);
      drawBar(g, p, 12, 54, W - 24);

      g.addEventListener("click", () => select(pid));
      g.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(pid); }
      });
    }
  }

  // Thin segmented bar: one segment per producer with a share, 2px gaps, grey track = unknown.
  function drawBar(g, p, x, y, w) {
    const id = "clip-" + Math.random().toString(36).slice(2);
    const clip = sv("clipPath", { id });
    clip.appendChild(sv("rect", { x, y, width: w, height: 8, rx: 4 }));
    g.appendChild(clip);
    g.appendChild(sv("rect", { x, y, width: w, height: 8, rx: 4, fill: "var(--grid)" }));
    const segs = sv("g", { "clip-path": `url(#${id})` });
    g.appendChild(segs);
    let cx = x;
    for (const r of p.producers) {
      if (!r.share) continue;
      const full = r.share.value * w;
      const seg = sv("rect", {
        x: cx, y, width: Math.max(0, full - 2), height: 8, fill: color(r.company),
        class: "seg" + (state.highlight === r.company ? " hl" : ""),
      });
      seg.addEventListener("pointermove", (e) => {
        e.stopPropagation();
        showCard(e, {
          kicker: p.name.replace(/\s*\(.*\)$/, ""), key: color(r.company), title: fullName(r.company),
          big: [pct1(r.share.value), "market share"],
          rows: [["Measured by", basisText(r.share.basis)], ["Out of", r.share.denominator], ["Period", r.share.period]],
          tags: [r.share.estimated && { text: "Estimate", tone: "dashed" },
                 r.captive && { text: "Also supplies itself" },
                 p.via && { text: "Share is for " + shortName(p.via), tone: "muted" }],
          foot: sourceLine([r.share.source]),
        });
      });
      seg.addEventListener("pointerleave", hideTip);
      segs.appendChild(seg);
      cx += full;
    }
  }

  function involves(pid) {
    return !state.highlight || P[pid].producers.some((r) => r.company === state.highlight);
  }

  // ------------------------------------------------------------ panel
  function drawPanel() {
    const pid = state.selected, p = P[pid], conc = p.concentration;
    const panel = $("panel");
    panel.replaceChildren();
    panel.appendChild(el("h2", {}, p.name));
    panel.appendChild(el("p", { class: "sub" },
      [p.category, p.hs_codes.length ? "HS " + p.hs_codes.join(", ") : ""].filter(Boolean).join(" · ")));

    if (conc) {
      const t = tier(conc.hhi);
      const stat = el("div", { class: "stat" });
      const a = el("div");
      a.appendChild(el("div", { class: "label" }, "Concentration (HHI)"));
      a.appendChild(el("div", { class: "value" }, conc.hhi.toLocaleString()));
      const st = el("span", { class: "status" });
      const dot = el("i"); dot.style.background = t.c;
      st.appendChild(dot); st.appendChild(document.createTextNode(t.label));
      a.appendChild(st);
      const b = el("div");
      b.appendChild(el("div", { class: "label" }, "Known shares cover"));
      b.appendChild(el("div", { class: "value" }, pct(conc.coverage)));
      stat.appendChild(a); stat.appendChild(b);
      panel.appendChild(stat);
      panel.appendChild(el("p", { class: "note" },
        `${conc.basis} share of ${conc.denominator}, ${conc.period}.` +
        (ageOf(conc.period) > 0 ? ` That's the newest data for ${curQ()} (${ageText(conc.period)}).` : "") +
        (p.producers.some((r) => r.share && r.share.forecast) ? " A projection, published before the quarter ended." : "") +
        (conc.coverage < 0.95 ? " Producers without a share are left out, so the real figure is higher." : "")));
      if (p.via) panel.appendChild(el("p", { class: "note" },
        `No shares for this product itself. These are for the broader "${P[p.via].name}", ` +
        "counting only companies known to make this one."));
    } else {
      panel.appendChild(el("p", { class: "note" }, TL.quarters.length
        ? "No market-share data for this product as of " + curQ() + "." : "No market-share data for this product yet."));
    }
    drawHistory(panel, pid);

    if (p.producers.length) {
      panel.appendChild(el("h3", {}, "Producers"));
      const tbl = el("table");
      const hr = el("tr");
      ["Company", "Share", "Period"].forEach((h, i) => hr.appendChild(el("th", i ? { style: "text-align:right" } : {}, h)));
      tbl.appendChild(hr);
      for (const r of p.producers) {
        const tr = el("tr");
        const td = el("td");
        const co = el("div", { class: "co" });
        const sw = el("span", { class: "sw" }); sw.style.background = color(r.company);
        co.appendChild(sw);
        co.appendChild(document.createTextNode(fullName(r.company)));
        if (r.captive) co.appendChild(el("span", { class: "tag" }, "in-house"));
        if (r.share && r.share.estimated) co.appendChild(el("span", { class: "tag" }, "estimate"));
        td.appendChild(co);
        if (r.facilities.length) td.appendChild(el("div", { class: "sub" },
          r.facilities.map((f) => A.facilities[f].name).join(", ")));
        tr.appendChild(td);
        tr.appendChild(el("td", { class: "num" }, r.share ? pct1(r.share.value) : "?"));
        tr.appendChild(el("td", { class: "num" }, r.share ? r.share.period || "" : ""));
        tbl.appendChild(tr);
      }
      panel.appendChild(tbl);
    }

    const sup = Object.values(A.supplies).filter((s) => s.product === pid);
    if (sup.length) {
      panel.appendChild(el("h3", {}, "Known supply relationships"));
      const ul = el("ul", { class: "sources" });
      for (const s of sup) {
        ul.appendChild(el("li", {}, s.captive
          ? `${fullName(s.from)} makes its own (in-house)`
          : `${fullName(s.from)} → ${fullName(s.to)}` + (s.confidence !== "high" ? ` (${s.confidence} confidence)` : "")));
      }
      panel.appendChild(ul);
    }

    const chipRow = (title, ids) => {
      if (!ids.length) return;
      panel.appendChild(el("h3", {}, title));
      const row = el("div", { class: "chips" });
      for (const q of ids) {
        const b = el("button", { class: "chip", type: "button" }, P[q].name);
        b.addEventListener("click", () => (q in layout(state.root).pos ? select(q) : setRoot(q)));
        row.appendChild(b);
      }
      panel.appendChild(row);
    };
    chipRow("Inputs", p.inputs);
    chipRow("Used in", usedIn(pid));

    if (p.notes) panel.appendChild(el("p", { class: "note" }, p.notes));

    const srcIds = [...new Set(p.producers.map((r) => r.share && r.share.source).filter(Boolean))];
    if (srcIds.length) {
      panel.appendChild(el("h3", {}, "Sources"));
      const ul = el("ul", { class: "sources" });
      for (const id of srcIds) {
        const s = A.sources[id], li = el("li");
        const a = el("a", { href: s.url, target: "_blank", rel: "noopener" }, s.title);
        li.appendChild(a);
        li.appendChild(document.createTextNode(` (${s.publisher}, ${s.published})`));
        ul.appendChild(li);
      }
      panel.appendChild(ul);
    }

    const acts = el("div", { class: "chips", style: "align-items:center;gap:12px" });
    if (pid !== state.root && p.inputs.length) {
      const b = el("button", { class: "primary", type: "button" }, "Trace from " + p.name);
      b.addEventListener("click", () => setRoot(pid));
      acts.appendChild(b);
    }
    if ((A.sites[pid] || []).length) acts.appendChild(el("a", { href: "index.html" + AT.query(),
      style: "margin-top:14px" }, "See where it's made on the map"));
    panel.appendChild(acts);
  }

  // ------------------------------------------------------------ exposure
  function drawExposure() {
    const nodes = layout(state.root).nodes;
    const best = {};
    for (const pid of nodes) {
      for (const r of P[pid].producers) {
        const e = best[r.company] || (best[r.company] = { company: r.company, share: null, product: null, products: [] });
        e.products.push(pid);
        if (r.share && (!e.share || r.share.value > e.share.value)) { e.share = r.share; e.product = pid; }
      }
    }
    const rows = Object.values(best).sort((a, b) =>
      (b.share ? b.share.value : -1) - (a.share ? a.share.value : -1) || fullName(a.company).localeCompare(fullName(b.company)));
    $("exp-title").textContent = "Companies that " + P[state.root].name + " depends on";
    const box = $("exposure");
    box.replaceChildren();
    if (!rows.length) { box.appendChild(el("p", { class: "sub" }, "No producers upstream yet.")); return; }
    for (const r of rows) {
      const row = el("div", { class: "exp-row", tabindex: 0 });
      const co = el("div", { class: "co" });
      const sw = el("span", { class: "sw" }); sw.style.background = color(r.company);
      co.appendChild(sw); co.appendChild(document.createTextNode(fullName(r.company)));
      row.appendChild(co);
      const track = el("div", { class: "track" });
      if (r.share) {
        const b = el("b"); b.style.width = r.share.value * 100 + "%"; b.style.background = color(r.company);
        track.appendChild(b);
      }
      row.appendChild(track);
      row.appendChild(el("div", { class: "num", style: "text-align:right;font-variant-numeric:tabular-nums" },
        r.share ? pct1(r.share.value) : "?"));
      const others = r.products.filter((q) => q !== r.product).map((q) => P[q].name);
      row.appendChild(el("div", { class: "meta" },
        (r.share ? "of " + P[r.product].name + (P[r.product].via ? " (via parent)" : "") : "share unknown") +
        (others.length ? " · also makes " + others.join(", ") : "")));
      const on = () => { if (state.highlight !== r.company) { state.highlight = r.company; redraw(); } };
      const off = () => { if (state.highlight) { state.highlight = null; redraw(); } };
      row.addEventListener("pointerenter", on); row.addEventListener("focus", on);
      row.addEventListener("pointerleave", off); row.addEventListener("blur", off);
      box.appendChild(row);
    }
  }
  // Concentration of one product across every quarter, in the current mode.
  // One series, so no legend: the heading names it. Reference lines mark the
  // usual "moderately" (1,500) and "highly" (2,500) concentrated thresholds.
  function drawHistory(panel, pid) {
    const views = TL.modes[state.mode] || [];
    const pts = views.map((v, i) => {
      const c = v.products[pid] && v.products[pid].concentration;
      return c ? { i, hhi: c.hhi, c } : null;
    });
    if (pts.filter(Boolean).length < 2) return;
    panel.appendChild(el("h3", {}, "Concentration over time"));
    const Wd = 340, Ht = 120, L = 34, R = 8, T = 8, B = 20;
    const maxV = Math.max(3000, Math.ceil(Math.max(...pts.filter(Boolean).map((q) => q.hhi)) / 1000) * 1000);
    const x = (i) => L + (i * (Wd - L - R)) / Math.max(1, views.length - 1);
    const y = (v) => T + (1 - v / maxV) * (Ht - T - B);
    const svg = sv("svg", { class: "hist", viewBox: `0 0 ${Wd} ${Ht}`, role: "img",
      "aria-label": "HHI of " + P[pid].name + " by quarter" });
    for (let v = 0; v <= maxV; v += maxV > 6000 ? 2000 : 1000) {
      svg.appendChild(sv("line", { class: "grid", x1: L, x2: Wd - R, y1: y(v), y2: y(v) }));
      svg.appendChild(sv("text", { x: L - 4, y: y(v) + 4, "text-anchor": "end" }, v ? (v / 1000) + "k" : "0"));
    }
    for (const [v, label] of [[1500, "moderate"], [2500, "high"]]) {
      svg.appendChild(sv("line", { class: "ref", x1: L, x2: Wd - R, y1: y(v), y2: y(v) }));
      svg.appendChild(sv("text", { x: Wd - R, y: y(v) - 3, "text-anchor": "end" }, label));
    }
    const years = [];
    TL.quarters.forEach((q, i) => { if (q.endsWith("Q1") || i === 0) years.push(i); });
    for (const i of years.filter((_, k) => k % 2 === 0 || years.length < 6)) {
      svg.appendChild(sv("text", { x: x(i), y: Ht - 4, "text-anchor": "middle" }, TL.quarters[i].slice(0, 4)));
    }
    let d = "", pen = false;
    for (const q of pts) {
      if (!q) { pen = false; continue; }
      d += (pen ? "L" : "M") + x(q.i).toFixed(1) + "," + y(q.hhi).toFixed(1);
      pen = true;
    }
    svg.appendChild(sv("path", { class: "line", d }));
    svg.appendChild(sv("line", { class: "cursor", x1: x(state.qi), x2: x(state.qi), y1: T, y2: Ht - B }));
    const cur = pts[state.qi];
    if (cur) svg.appendChild(sv("circle", { cx: x(cur.i), cy: y(cur.hhi), r: 4, fill: "var(--accent)",
      stroke: "var(--surface)", "stroke-width": 2 }));
    const hair = sv("line", { class: "hair", y1: T, y2: Ht - B, visibility: "hidden" });
    const dot = sv("circle", { r: 4, fill: "var(--accent)", stroke: "var(--surface)", "stroke-width": 2, visibility: "hidden" });
    svg.appendChild(hair); svg.appendChild(dot);
    const nearest = (evt) => {
      const r = svg.getBoundingClientRect();
      const px = ((evt.clientX - r.left) / r.width) * Wd;
      return Math.max(0, Math.min(views.length - 1, Math.round(((px - L) / (Wd - L - R)) * (views.length - 1))));
    };
    svg.addEventListener("pointermove", (evt) => {
      const i = nearest(evt), q = pts[i];
      hair.setAttribute("x1", x(i)); hair.setAttribute("x2", x(i)); hair.setAttribute("visibility", "visible");
      if (q) { dot.setAttribute("cx", x(i)); dot.setAttribute("cy", y(q.hhi)); }
      dot.setAttribute("visibility", q ? "visible" : "hidden");
      showCard(evt, {
        kicker: shortName(pid), title: TL.quarters[i],
        big: q ? [q.hhi.toLocaleString(), "HHI · " + tier(q.hhi).label.toLowerCase()] : ["?", "no share data"],
        rows: q ? [["Data period", q.c.period + (q.c.period !== TL.quarters[i] ? " (newest then)" : "")],
                   ["Largest", fullName(q.c.top) + " " + pct1(q.c.top_share)],
                   ["Shares cover", pct(q.c.coverage)]] : [],
        foot: "Click to jump to this quarter",
      });
    });
    svg.addEventListener("pointerleave", () => { hair.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); hideTip(); });
    svg.addEventListener("click", (evt) => { stopPlay(); setTime(nearest(evt)); });
    panel.appendChild(svg);
  }

  // ------------------------------------------------------------ state
  const redraw = drawGraph;
  function select(pid) {
    state.selected = pid; drawGraph(); drawPanel();
    AT.syncURL();
  }
  function setRoot(pid) {
    state.root = pid; state.selected = pid; state.highlight = null;
    $("root").value = pid;
    $("chain-title").textContent = P[pid].name + ": supply chain";
    AT.syncURL();
    drawExposure(); drawGraph(); drawPanel();
    const sc = $("graph-scroll"); sc.scrollLeft = sc.scrollWidth;
  }

  AT.onTime = () => { drawExposure(); drawGraph(); drawPanel(); };
  AT.initTimebar();
  AT.fillRootPicker(setRoot);
  AT.drawLegend();
  AT.applyTime();
  setRoot(AT.startRoot());
  // ?select= opens the panel on one input of the chain (links from the map and news).
  const want = AT.param("select");
  if (want && want in layout(state.root).pos) select(want);
})();
