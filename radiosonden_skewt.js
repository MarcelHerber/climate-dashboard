/* Skew-T-log-p-Diagramm als SVG, ohne Bibliothek.
   SkewT.draw(svg, lev, opts) zeichnet ein Profil lev = {p, z, t, td, wd, ws} (hPa, m, °C, °C, Grad, m/s).
   opts.onHover(info|null) bekommt die Werte der Schicht unter dem Mauszeiger. */
(() => {
  const RD = 287.04, CP = 1005.7, LV = 2.501e6, EPS = 0.622, KAPPA = RD / CP;
  const PBOT = 1050, PTOP = 100, TMIN = -40, TMAX = 45;
  const PLEVELS = [1000, 925, 850, 700, 600, 500, 400, 300, 250, 200, 150, 100];
  const es = (tc) => 6.112 * Math.exp((17.67 * tc) / (tc + 243.5));
  const mixr = (tdc, p) => { const e = es(tdc); return (EPS * e) / (p - e); };
  const tdFromW = (w, p) => { const e = (w * p) / (EPS + w); const a = Math.log(e / 6.112); return (243.5 * a) / (17.67 - a); };
  const moistLapse = (tk, p) => { const w = mixr(tk - 273.15, p); return ((RD * tk + LV * w) / p) / (CP + (LV * LV * w * EPS) / (RD * tk * tk)); };

  /* Feuchtadiabate von (tk, p0) bis p1 (beide Richtungen), Schritt 5 hPa */
  function moistAdiabat(tk, p0, p1) {
    const pts = [[p0, tk]];
    let t = tk, p = p0;
    const dir = p1 < p0 ? -1 : 1;
    while ((p1 - p) * dir > 1e-6) {
      const dp = Math.min(5, Math.abs(p1 - p)) * dir;
      const k1 = moistLapse(t, p), k2 = moistLapse(t + k1 * dp, p + dp);
      t += 0.5 * (k1 + k2) * dp; p += dp;
      pts.push([p, t]);
    }
    return pts;
  }
  /* Bodenpaket: trockenadiabatisch bis zum Kondensationsniveau (Bolton), dann feuchtadiabatisch */
  function parcel(t0, td0, p0, reported) {
    const T0 = t0 + 273.15, Td0 = td0 + 273.15;
    const tl = 1 / (1 / (Td0 - 56) + Math.log(T0 / Td0) / 800) + 56;
    const pl = p0 * Math.pow(tl / T0, 1 / KAPPA);
    // Dasselbe 5-hPa-Raster und dieselben Integrationsschritte wie in _parcel.
    const pts = [], w0 = mixr(td0, p0);
    let tm = tl, pm = pl;
    const grid = new Set();
    for (let p = p0; p >= PTOP; p -= 5) grid.add(p);
    if (reported) {
      if (pl >= PTOP) grid.add(pl);
      for (const r of reported) grid.add(r.p);
    }
    for (const p of [...grid].sort((a, b) => b - a)) {
      if (p >= pl) {
        pts.push([p, T0 * Math.pow(p / p0, KAPPA), w0]);
      } else {
        tm = moistAdiabat(tm, pm, p).at(-1)[1];
        pm = p;
        pts.push([p, tm, mixr(tm - 273.15, p)]);
      }
    }
    return {pts, pl};
  }

  const NS = "http://www.w3.org/2000/svg";
  const el = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };

  function draw(svg, lev, opts = {}) {
    const W = Math.max(220, svg.clientWidth || 600);
    const H = Math.round(Math.min(Math.max(W * 0.95, 380), 640));
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("height", H);
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    const narrow = W < 520;
    const m = { l: 40, r: narrow ? 46 : 64, t: 24, b: 26 };
    const pw = W - m.l - m.r, ph = H - m.t - m.b;
    const lnt = Math.log(PTOP), span = Math.log(PBOT) - lnt;
    const y = (p) => m.t + ((Math.log(p) - lnt) / span) * ph;      // 100 hPa oben, 1050 hPa unten
    // Auf schmalen Bildschirmen muss das obere Ende der Messkurve sichtbar bleiben.
    const skew = Math.min(1, 0.92 * pw / ph);
    const x = (tc, p) => m.l + ((tc - TMIN) / (TMAX - TMIN)) * pw + skew * (m.t + ph - y(p));
    const path = (pts) => pts.map(([p, tc], i) => `${i ? "L" : "M"}${x(tc, p).toFixed(1)},${y(p).toFixed(1)}`).join("");

    const defs = el("defs", {}, svg);
    const cp = el("clipPath", { id: "skewclip" + (opts.id || "") }, defs);
    el("rect", { x: m.l, y: m.t, width: pw, height: ph }, cp);
    const bg = el("g", { "clip-path": `url(#skewclip${opts.id || ""})` }, svg);
    el("rect", { x: m.l, y: m.t, width: pw, height: ph, fill: "#fff" }, bg);

    // Isobaren
    for (const p of PLEVELS) el("line", { x1: m.l, x2: m.l + pw, y1: y(p), y2: y(p), stroke: "#d6dee8", "stroke-width": 1 }, bg);
    // Trockenadiabaten
    for (let th = -30; th <= 170; th += 10) {
      const pts = []; for (let p = PBOT; p >= PTOP; p -= 25) pts.push([p, (th + 273.15) * Math.pow(p / 1000, KAPPA) - 273.15]);
      el("path", { d: path(pts), fill: "none", stroke: "#e8c9a8", "stroke-width": 0.8 }, bg);
    }
    // Feuchtadiabaten
    for (let tw = -12; tw <= 36; tw += 4) {
      const up = moistAdiabat(tw + 273.15, 1000, 200), down = moistAdiabat(tw + 273.15, 1000, PBOT);
      const pts = down.reverse().concat(up.slice(1)).map(([p, tk]) => [p, tk - 273.15]);
      el("path", { d: path(pts), fill: "none", stroke: "#a9d4b5", "stroke-width": 0.8, "stroke-dasharray": "4 3" }, bg);
    }
    // Mischungsverhältnis
    for (const w of [0.5, 1, 2, 4, 7, 10, 16, 24]) {
      const pts = []; for (let p = PBOT; p >= 600; p -= 25) pts.push([p, tdFromW(w / 1000, p)]);
      el("path", { d: path(pts), fill: "none", stroke: "#b9a7d6", "stroke-width": 0.7, "stroke-dasharray": "2 3" }, bg);
      if (!narrow) { const t = el("text", { x: x(tdFromW(w / 1000, 620), 620) + 2, y: y(620), "font-size": 9, fill: "#8d79b3" }, bg); t.textContent = String(w); }
    }
    // Isothermen
    for (let tc = -120; tc <= 50; tc += 10) {
      el("line", { x1: x(tc, PBOT), y1: y(PBOT), x2: x(tc, PTOP), y2: y(PTOP), stroke: tc === 0 ? "#5b8fc9" : "#c9d6e4", "stroke-width": tc === 0 ? 1.4 : 0.8 }, bg);
    }

    // Profil vorbereiten
    const rows = lev.p.map((p, i) => ({ p, z: lev.z[i], t: lev.t[i], td: lev.td[i], wd: lev.wd[i], ws: lev.ws[i] })).filter((r) => r.p != null && r.p <= PBOT && r.p >= PTOP);
    // Drucklogarithmisch interpolieren, ohne über die Messreihe hinaus zu extrapolieren.
    const interpolate = (data, p, key) => {
      for (let i = 0; i < data.length; i++) {
        const r = data[i];
        if (r.p === p) return r[key];
        if (r.p < p) {
          if (!i) return null;
          const prev = data[i - 1];
          const f = Math.log(prev.p / p) / Math.log(prev.p / r.p);
          return prev[key] + f * (r[key] - prev[key]);
        }
      }
      return null;
    };
    const ts = rows.filter(r => r.t != null);
    const tds = rows.filter(r => r.td != null);
    const zs = rows.filter(r => r.z != null);
    const winds = rows.filter(r => r.wd != null && r.ws != null).map(r => ({
      p: r.p, u: -r.ws * Math.sin(r.wd * Math.PI / 180), v: -r.ws * Math.cos(r.wd * Math.PI / 180)
    }));
    const seg = (data, key) => data.length > 1 ? path(data.map(r => [r.p, r[key]])) : "";
    const sfc = rows[0];
    const shaded = new Set();
    // Paket mit CAPE (rot) und CIN (blau) schattiert
    if (sfc && sfc.t != null && sfc.td != null) {
      const pp = [], layers = [];
      // IGRA 2.2 Product Description Supplement, 4.3.4.2–3: LCL bis LFC bzw. LFC bis EL.
      const igra = opts.source === "IGRA";
      const {pts, pl} = parcel(sfc.t, Math.min(sfc.td, sfc.t), sfc.p, igra ? ts : null);
      for (const [p, tk, w] of pts) {
        const te = interpolate(ts, p, "t");
        if (te == null) break;
        pp.push([p, tk - 273.15]);
        const td = interpolate(tds, p, "td");
        const tve = (te + 273.15) * (1 + 0.61 * (td == null ? 0 : mixr(td, p)));
        if (igra && p > pl) continue;
        const delta = igra ? tk - 273.15 - te : tk * (1 + 0.61 * w) - tve;
        // Schnittpunkte in log(p) einfügen, damit auch dünne Schichten Dreiecke ergeben.
        const prev = layers.at(-1);
        if (prev && prev.delta * delta < 0) {
          const f = prev.delta / (prev.delta - delta);
          layers.push({p: prev.p * Math.pow(p / prev.p, f), te: prev.te + f * (te - prev.te), delta: 0});
        }
        layers.push({p, te, delta});
      }
      const lfcIndex = layers.findIndex(q => q.delta > 0);
      // Für DWD wie in _kennwerte die virtuelle Temperaturdifferenz ab der Umgebungskurve auftragen.
      const elIndex = igra ? layers.findIndex((q, i) => i > lfcIndex && q.delta < 0) : -1;
      // Für fehlende oder auf null gerundete Energiewerte keine Fläche vortäuschen.
      const shade = (sign, color) => {
        if (lfcIndex < 0) return;
        let run = [];
        const flush = () => {
          if (run.length > 1 && run.some(q => q.delta !== 0)) {
            const edge = run.map(q => [q.p, q.te + q.delta]);
            const back = run.reverse().map(q => [q.p, q.te]);
            shaded.add(sign > 0 ? "cape" : "cin");
            el("path", {d: path(edge.concat(back)) + "Z", fill: color, stroke: "none"}, bg);
          }
          run = [];
        };
        for (let i = 0; i < layers.length; i++) {
          if (elIndex >= 0 && i >= elIndex) break;
          const q = layers[i];
          if (q.delta * sign >= 0 && (sign > 0 || i < lfcIndex)) run.push(q);
          else flush();
        }
        flush();
      };
      if (!opts.vals || opts.vals.cape > 0) shade(1, "rgba(214,69,65,.32)");
      if (!opts.vals || opts.vals.cin < 0) shade(-1, "rgba(52,120,198,.27)");
      el("path", { d: path(pp), fill: "none", stroke: "#3b3b3b", "stroke-width": 1.3, "stroke-dasharray": "5 3" }, bg);
    }
    el("path", { d: seg(tds, "td"), fill: "none", stroke: "#1f8a4c", "stroke-width": 2.4, "stroke-linejoin": "round" }, bg);
    el("path", { d: seg(ts, "t"), fill: "none", stroke: "#c0392b", "stroke-width": 2.6, "stroke-linejoin": "round" }, bg);

    // Rahmen und Achsen
    el("rect", { x: m.l, y: m.t, width: pw, height: ph, fill: "none", stroke: "#8fa1b8" }, svg);
    for (const p of PLEVELS) { const t = el("text", { x: m.l - 5, y: y(p) + 3.5, "text-anchor": "end", "font-size": 10.5, fill: "#5b6b80" }, svg); t.textContent = p; }
    for (let tc = TMIN; tc <= TMAX; tc += (pw < 220 ? 20 : 10)) { const t = el("text", { x: x(tc, PBOT), y: H - 9, "text-anchor": "middle", "font-size": 10.5, fill: tc === 0 ? "#2a63a5" : "#5b6b80" }, svg); t.textContent = tc + "°"; }
    // Höhen (km) an den Hauptdruckflächen
    const zAt = (p) => interpolate(zs, p, "z");
    for (const p of PLEVELS) { const z = zAt(p); if (z == null || p > rows[0].p) continue; const t = el("text", { x: m.l + 4, y: y(p) - 3, "font-size": 9.5, fill: "#7b8ba0" }, svg); t.textContent = (z / 1000).toLocaleString("de-DE", { maximumFractionDigits: 1, minimumFractionDigits: 1 }) + " km"; }

    // Windfahnen (Knoten)
    const bx = m.l + pw + (narrow ? 24 : 34);
    el("line", { x1: bx, x2: bx, y1: m.t, y2: m.t + ph, stroke: "#e1e7ef" }, svg);
    let lastY = -1e9;
    for (const r of rows) {
      if (r.wd == null || r.ws == null) continue;
      const yy = y(r.p); if (Math.abs(yy - lastY) < (narrow ? 15 : 18)) continue; lastY = yy;
      barb(svg, bx, yy, r.wd, r.ws / 0.514444, narrow ? 17 : 22);
    }
    const kt = el("text", { x: bx, y: H - 9, "text-anchor": "middle", "font-size": 9.5, fill: "#5b6b80" }, svg); kt.textContent = "kn";

    // Anzeige unter dem Mauszeiger
    const hl = el("line", { x1: m.l, x2: m.l + pw, y1: 0, y2: 0, stroke: "#17365b", "stroke-width": 1, "stroke-dasharray": "3 3", visibility: "hidden" }, svg);
    const ov = el("rect", { x: m.l, y: m.t, width: pw + m.r, height: ph, fill: "transparent", style: "cursor:crosshair;touch-action:pinch-zoom" }, svg);
    const clear = () => {
      hl.setAttribute("visibility", "hidden");
      if (opts.onHover) opts.onHover(null);
    };
    const pick = (ev) => {
      const matrix = svg.getScreenCTM();
      if (!matrix || !rows.length) return clear();
      const yy = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(matrix.inverse()).y;
      const p = Math.exp(lnt + ((yy - m.t) / ph) * span);
      showPressure(p);
    };
    const showPressure = (p) => {
      if (!rows.length || p > rows[0].p || p < rows[rows.length - 1].p) return clear();
      // Komponenten verwenden, damit die Windrichtung auch über den Nordpunkt stimmt.
      const u = interpolate(winds, p, "u"), v = interpolate(winds, p, "v");
      const ws = u == null || v == null ? null : Math.hypot(u, v);
      const wd = ws == null ? null : ws < 0.05 ? 0 : (Math.round(Math.atan2(-u, -v) * 180 / Math.PI) + 360) % 360;
      const info = { p, z: zAt(p), t: interpolate(ts, p, "t"), td: interpolate(tds, p, "td"), wd, ws };
      hl.setAttribute("y1", y(p)); hl.setAttribute("y2", y(p)); hl.setAttribute("visibility", "visible");
      if (opts.onHover) opts.onHover(info);
    };
    if (opts.selectedPressure != null) showPressure(opts.selectedPressure);
    ov.addEventListener("pointermove", pick);
    ov.addEventListener("pointerdown", pick);
    ov.addEventListener("pointercancel", clear);
    // Auf dem Handy bleibt die zuletzt angetippte Höhe nach dem Loslassen lesbar.
    ov.addEventListener("pointerleave", ev => { if (ev.pointerType !== "touch") clear(); });
    return shaded;
  }

  function barb(svg, cx, cy, dir, kn, len) {
    const g = el("g", { stroke: "#17365b", "stroke-width": 1.3, fill: "#17365b" }, svg);
    if (kn < 2.5) { el("circle", { cx, cy, r: 3, fill: "none" }, g); return; }
    const a = (dir * Math.PI) / 180, dx = Math.sin(a), dy = -Math.cos(a);
    const ex = cx + dx * len, ey = cy + dy * len;
    el("line", { x1: cx, y1: cy, x2: ex, y2: ey }, g);
    const px = -dy, py = dx;            // Fiedern auf einer Seite des Schafts
    let rest = Math.round(kn / 5) * 5, pos = 0;
    const step = len / 7, fl = len * 0.42;
    const at = (d) => [ex - dx * d, ey - dy * d];
    while (rest >= 50) { const [x1, y1] = at(pos), [x2, y2] = at(pos + step * 1.4); el("polygon", { points: `${x1},${y1} ${x1 + px * fl},${y1 + py * fl} ${x2},${y2}` }, g); pos += step * 1.7; rest -= 50; }
    while (rest >= 10) { const [x1, y1] = at(pos); el("line", { x1, y1, x2: x1 + px * fl + dx * 3, y2: y1 + py * fl + dy * 3 }, g); pos += step; rest -= 10; }
    if (rest >= 5) { if (pos === 0) pos = step; const [x1, y1] = at(pos); el("line", { x1, y1, x2: x1 + px * fl * 0.5 + dx * 1.5, y2: y1 + py * fl * 0.5 + dy * 1.5 }, g); }
  }

  window.SkewT = { draw };
})();
