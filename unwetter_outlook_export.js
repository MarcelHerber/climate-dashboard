/* Unwetter-Outlook: aktuelle Ansicht als hochauflösendes PNG (eigenes Canvas-Rendering, keine Screenshot-Bibliothek). */
(function () {
  "use strict";
  const button = document.getElementById("exportPng");
  const notice = document.getElementById("exportStatus");
  if (!button) return;

  const SCALE = 2;                         // Ausgabe in doppelter Auflösung
  const MAP_W = 1120, MAP_H = 772;         // Kartenfläche (CSS-Pixel)
  const PANEL_W = 380, HEAD_H = 92, FOOT_H = 46, PAD = 22;
  const FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
  const C = {
    head: "#162c41", headSub: "#b9cde0", ink: "#14263a", muted: "#52677b", line: "#dce5ec",
    sea: "#dbe7ef", land: "#f5f3ee", border: "#8d9aa6", panel: "#ffffff", soft: "#eef6fb",
    thunder: "#25384b", l0: "#e5ebf0",
  };

  const api = () => window.UnwetterOutlook;
  function info(message, error = false) {
    if (!notice) return;
    notice.textContent = message || "";
    notice.className = "uo-export-status" + (error ? " error" : "");
    notice.hidden = !message;
  }
  function mixWhite(hex, t) {
    const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    return "#" + c.map((v) => Math.round(255 + (v - 255) * t).toString(16).padStart(2, "0")).join("");
  }
  const cap = (s) => s ? s.charAt(0).toUpperCase() + s.slice(1) : s;

  // ------------------------------------------------------------ Projektion
  // Gleiche Web-Mercator-Projektion wie die Leaflet-Karte; Ausschnitt = sichtbarer Bereich,
  // auf das feste Exportformat erweitert (unabhängig von Bildschirm- und Handygröße).
  function projector(map) {
    const z = map.getZoom();
    const b = map.getBounds();
    const nw = map.project(b.getNorthWest(), z), se = map.project(b.getSouthEast(), z);
    const cx = (nw.x + se.x) / 2, cy = (nw.y + se.y) / 2;
    let w = se.x - nw.x, h = se.y - nw.y;
    const aspect = MAP_W / MAP_H;
    if (w / h < aspect) w = h * aspect; else h = w / aspect;
    const s = MAP_W / w;
    return ([lon, lat]) => {
      const p = map.project([lat, lon], z);
      return [(p.x - cx) * s + MAP_W / 2, (p.y - cy) * s + MAP_H / 2];
    };
  }

  function tracePolygon(ctx, proj, rings) {
    for (const ring of rings) {
      ring.forEach((pt, i) => {
        const [x, y] = proj(pt);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.closePath();
    }
  }
  function polygons(geom) {
    if (!geom) return [];
    if (geom.type === "Polygon") return [geom.coordinates];
    if (geom.type === "MultiPolygon") return geom.coordinates;
    return [];
  }
  function drawFeature(ctx, proj, f, style) {
    for (const rings of polygons(f.geometry)) {
      ctx.beginPath();
      tracePolygon(ctx, proj, rings);
      if (style.fill) { ctx.globalAlpha = style.fillOpacity ?? 1; ctx.fillStyle = style.fill; ctx.fill("evenodd"); ctx.globalAlpha = 1; }
      if (style.stroke) {
        ctx.strokeStyle = style.stroke; ctx.lineWidth = style.width || 1;
        ctx.setLineDash(style.dash || []); ctx.lineJoin = "round"; ctx.stroke(); ctx.setLineDash([]);
      }
    }
  }

  // ------------------------------------------------------------ Karte
  function drawMap(ctx, ox, oy) {
    const A = api(), st = A.state, day = A.currentDay(), proj = projector(A.map);
    ctx.save();
    ctx.translate(ox, oy);
    ctx.beginPath(); ctx.rect(0, 0, MAP_W, MAP_H); ctx.clip();
    ctx.fillStyle = C.sea; ctx.fillRect(0, 0, MAP_W, MAP_H);
    const base = A.basemap?.features || [];
    for (const f of base) drawFeature(ctx, proj, f, {fill: C.land});
    for (const f of base) drawFeature(ctx, proj, f, {stroke: C.border, width: 0.7});

    const labels = [];
    if (st.hazard === "all") {
      const feats = day.overview.features;
      feats.filter((f) => f.properties.kind === "level").sort((a, b) => a.properties.level - b.properties.level).forEach((f) => {
        const k = f.properties.level, L = A.LEVEL[k];
        drawFeature(ctx, proj, f, {fill: L.fill, fillOpacity: 0.42 + 0.05 * k, stroke: L.stroke, width: 1.6 + 0.3 * k});
        if (f.properties.label) labels.push({ll: f.properties.label, level: k, hz: f.properties.hazards || [], area: f.properties.area_km2 || 0});
      });
      feats.filter((f) => f.properties.kind === "thunder").forEach((f) => {
        const strong = f.properties.prob >= 0.5;
        drawFeature(ctx, proj, f, {stroke: C.thunder, width: strong ? 2.2 : 1.6, dash: strong ? [] : [7, 6]});
      });
    } else {
      const fc = day.hazards[st.hazard];
      const color = A.HZ_COLOR[st.hazard] || "#555555";
      const probs = [0.05, 0.15, 0.30, 0.50, 0.70];
      (fc?.features || []).filter((f) => f.properties.kind === "prob").sort((a, b) => a.properties.prob - b.properties.prob).forEach((f) => {
        const i = Math.max(0, probs.indexOf(f.properties.prob));
        drawFeature(ctx, proj, f, {fill: mixWhite(color, A.RAMP_T[i]), fillOpacity: 0.8, stroke: mixWhite(color, Math.min(1, A.RAMP_T[i] + 0.12)), width: 0.6});
      });
      (fc?.features || []).filter((f) => f.properties.kind === "level").sort((a, b) => a.properties.level - b.properties.level).forEach((f) => {
        const k = f.properties.level;
        drawFeature(ctx, proj, f, {stroke: "rgba(255,255,255,.85)", width: 5.5});
        drawFeature(ctx, proj, f, {stroke: A.LEVEL[k].fill, width: 3});
        if (f.properties.label) labels.push({ll: f.properties.label, level: k, hz: [], area: 0});
      });
    }

    // Stufen-Plaketten wie auf der Karte, ohne Überlappung
    labels.sort((a, b) => b.level - a.level || b.area - a.area);
    const placed = [];
    for (const l of labels) {
      const [x, y] = proj(l.ll);
      if (x < 10 || y < 10 || x > MAP_W - 10 || y > MAP_H - 10) continue;
      if (placed.some(([px, py]) => Math.hypot(px - x, py - y) < 52)) continue;
      placed.push([x, y]);
      const icons = l.hz.slice(0, 3).map((h) => st.doc.hazards[h]?.icon || "").join(" ");
      const txt = String(l.level) + (icons ? " " + icons : "");
      ctx.font = `800 13px ${FONT}`;
      const w = ctx.measureText(txt).width + 14, h = 22;
      ctx.shadowColor = "rgba(0,0,0,.28)"; ctx.shadowBlur = 4; ctx.shadowOffsetY = 1;
      ctx.fillStyle = A.LEVEL[l.level].fill;
      ctx.beginPath(); ctx.roundRect(x - w / 2, y - h / 2, w, h, 8); ctx.fill();
      ctx.shadowColor = "transparent";
      ctx.lineWidth = 1.5; ctx.strokeStyle = "#fff"; ctx.stroke();
      ctx.fillStyle = l.level === 1 ? "#5b4700" : "#fff";
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(txt, x, y + 0.5);
      ctx.textAlign = "left"; ctx.textBaseline = "alphabetic";
    }
    ctx.restore();
    ctx.strokeStyle = C.line; ctx.lineWidth = 1; ctx.strokeRect(ox + 0.5, oy + 0.5, MAP_W - 1, MAP_H - 1);
  }

  // ------------------------------------------------------------ Texte
  function wrap(ctx, text, maxW) {
    const words = String(text).split(/\s+/), lines = [];
    let line = "";
    for (const w of words) {
      const t = line ? line + " " + w : w;
      if (ctx.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t;
    }
    if (line) lines.push(line);
    return lines;
  }
  function badge(ctx, x, y, level, label) {
    const fill = level ? api().LEVEL[level].fill : C.l0;
    ctx.font = `800 12px ${FONT}`;
    const w = Math.max(30, ctx.measureText(label).width + 14);
    ctx.fillStyle = fill; ctx.beginPath(); ctx.roundRect(x, y, w, 22, 6); ctx.fill();
    ctx.fillStyle = level === 1 ? "#5b4700" : level ? "#fff" : C.muted;
    ctx.textAlign = "center"; ctx.fillText(label, x + w / 2, y + 15.5); ctx.textAlign = "left";
    return w;
  }

  function drawPanel(ctx, ox, oy, h) {
    const A = api(), st = A.state, doc = st.doc, day = A.currentDay();
    const x0 = ox + 18, maxW = PANEL_W - 36, bottom = oy + h - 150;
    let y = oy + 30;
    ctx.fillStyle = C.ink; ctx.font = `800 18px ${FONT}`;
    ctx.fillText(`Lagebericht Tag ${day.index}`, x0, y); y += 16;

    // Überschrift
    const hz = st.hazard === "all" ? null : doc.hazards[st.hazard];
    let topLevel = day.max_level, headline = day.headline;
    if (hz) {
      const lv = (day.hazards[st.hazard]?.features || []).filter((f) => f.properties.kind === "level");
      topLevel = lv.reduce((m, f) => Math.max(m, f.properties.level), 0);
      headline = `${hz.icon} ${hz.label}`;
    }
    ctx.font = `700 14px ${FONT}`;
    const hl = wrap(ctx, headline, maxW - 52);
    const boxH = Math.max(40, 18 + hl.length * 19);
    ctx.fillStyle = C.soft; ctx.beginPath(); ctx.roundRect(x0, y, maxW, boxH, 9); ctx.fill();
    badge(ctx, x0 + 9, y + (boxH - 22) / 2, topLevel, `L${topLevel}`);
    ctx.fillStyle = C.ink; ctx.font = `700 14px ${FONT}`;
    hl.forEach((t, i) => ctx.fillText(t, x0 + 50, y + (boxH - hl.length * 19) / 2 + 14 + i * 19));
    y += boxH + 14;

    // Einträge
    const entries = [];
    if (!hz) {
      for (const t of day.text) {
        const lines = t.hazards.map((h) => {
          const x = doc.hazards[h], pr = (t.probs || {})[h] || {sev: 0, ext: 0};
          let s = `${x.icon} ${cap(x.severe_short || x.short)} ${pr.sev} %`;
          if (pr.ext >= 5) s += ` · ${x.extreme_short || "extrem"} ${pr.ext} %`;
          return s;
        });
        entries.push({level: t.level, title: cap(t.areas), lines});
      }
    } else {
      const lv = (day.hazards[st.hazard]?.features || []).filter((f) => f.properties.kind === "level")
        .sort((a, b) => b.properties.level - a.properties.level);
      for (const f of lv.slice(0, 8)) {
        const p = f.properties;
        let s = `${cap(hz.severe_short || hz.short)} ${p.p_sev} %`;
        if (p.p_ext >= 5) s += ` · ${hz.extreme_short || "extrem"} ${p.p_ext} %`;
        entries.push({level: p.level, title: cap((p.areas || []).join(", ") || "Gebiet"), lines: [s]});
      }
    }
    let omitted = 0;
    for (const e of entries) {
      ctx.font = `800 13.5px ${FONT}`;
      const tl = wrap(ctx, e.title, maxW - 44);
      ctx.font = `500 12.5px ${FONT}`;
      const bl = e.lines.flatMap((l) => wrap(ctx, l, maxW - 44));
      const need = tl.length * 18 + bl.length * 17 + 12;
      if (y + need > bottom) { omitted++; continue; }
      badge(ctx, x0, y, e.level, `L${e.level}`);
      ctx.fillStyle = C.ink; ctx.font = `800 13.5px ${FONT}`;
      tl.forEach((t, i) => ctx.fillText(t, x0 + 42, y + 15 + i * 18));
      ctx.fillStyle = C.muted; ctx.font = `500 12.5px ${FONT}`;
      bl.forEach((t, i) => ctx.fillText(t, x0 + 42, y + 15 + tl.length * 18 + i * 17));
      y += need;
      ctx.strokeStyle = C.line; ctx.beginPath(); ctx.moveTo(x0, y - 5); ctx.lineTo(x0 + maxW, y - 5); ctx.stroke();
      y += 4;
    }
    if (!entries.length) {
      ctx.fillStyle = C.muted; ctx.font = `500 13px ${FONT}`;
      wrap(ctx, hz ? `Keine Stufe für ${hz.label} an diesem Tag.` : "Keine Gebiete mit Unwetterstufe.", maxW)
        .forEach((t, i) => ctx.fillText(t, x0, y + 14 + i * 18));
    }
    if (omitted) {
      ctx.fillStyle = C.muted; ctx.font = `italic 500 12px ${FONT}`;
      ctx.fillText(`+ ${omitted} weitere Gebiete auf der Webseite`, x0, Math.min(y + 14, bottom + 4));
    }

    // Gewitterlinien (nur Gesamtübersicht)
    if (!hz && day.thunder_text?.length && y + 60 < bottom) {
      ctx.font = `500 12.5px ${FONT}`;
      let ty = y + 14;
      for (const t of day.thunder_text) {
        const s = `⚡ ${t.prob >= 50 ? "Gewitter wahrscheinlich" : "Einzelne Gewitter möglich"} (≥ ${t.prob} %): ${t.areas}`;
        const ls = wrap(ctx, s, maxW);
        if (ty + ls.length * 17 > bottom) break;
        ctx.fillStyle = C.muted;
        ls.forEach((l, i) => ctx.fillText(l, x0, ty + i * 17));
        ty += ls.length * 17 + 4;
      }
    }
    drawLegend(ctx, x0, oy + h - 132, maxW);
  }

  function drawLegend(ctx, x0, y, maxW) {
    const A = api(), st = A.state;
    ctx.strokeStyle = C.line; ctx.beginPath(); ctx.moveTo(x0, y - 10); ctx.lineTo(x0 + maxW, y - 10); ctx.stroke();
    ctx.fillStyle = C.muted; ctx.font = `800 11px ${FONT}`; ctx.fillText("LEGENDE", x0, y + 4);
    y += 16;
    ctx.font = `500 12px ${FONT}`;
    if (st.hazard === "all") {
      [1, 2, 3].forEach((k, i) => {
        const L = A.LEVEL[k], yy = y + i * 21;
        ctx.globalAlpha = 0.6; ctx.fillStyle = L.fill; ctx.fillRect(x0, yy, 24, 14); ctx.globalAlpha = 1;
        ctx.strokeStyle = L.stroke; ctx.lineWidth = 1.5; ctx.strokeRect(x0 + 0.75, yy + 0.75, 22.5, 12.5);
        ctx.fillStyle = C.ink; ctx.font = `800 12px ${FONT}`; ctx.fillText(L.label, x0 + 32, yy + 11.5);
        ctx.fillStyle = C.muted; ctx.font = `500 12px ${FONT}`; ctx.fillText(L.text, x0 + 92, yy + 11.5);
      });
      const yy = y + 66;
      ctx.strokeStyle = C.thunder; ctx.lineWidth = 1.6; ctx.setLineDash([7, 6]);
      ctx.beginPath(); ctx.moveTo(x0, yy + 7); ctx.lineTo(x0 + 26, yy + 7); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = C.muted; ctx.fillText("Gewitter ≥ 15 %", x0 + 32, yy + 11);
      ctx.lineWidth = 2.2; ctx.beginPath(); ctx.moveTo(x0 + 150, yy + 7); ctx.lineTo(x0 + 176, yy + 7); ctx.stroke();
      ctx.fillText("≥ 50 %", x0 + 182, yy + 11);
    } else {
      const color = A.HZ_COLOR[st.hazard];
      ctx.fillStyle = C.muted; ctx.fillText("Wahrscheinlichkeit „schwer“ (%)", x0, y + 11);
      [5, 15, 30, 50, 70].forEach((p, i) => {
        const xx = x0 + i * 40, yy = y + 20;
        ctx.fillStyle = mixWhite(color, A.RAMP_T[i]); ctx.fillRect(xx, yy, 40, 18);
        ctx.fillStyle = A.RAMP_T[i] > 0.5 ? "#fff" : C.ink; ctx.font = `800 11px ${FONT}`;
        ctx.textAlign = "center"; ctx.fillText(String(p), xx + 20, yy + 13); ctx.textAlign = "left";
      });
      ctx.font = `500 12px ${FONT}`;
      [1, 2, 3].forEach((k, i) => {
        const xx = x0 + i * 92, yy = y + 52;
        ctx.strokeStyle = A.LEVEL[k].fill; ctx.lineWidth = 3; ctx.strokeRect(xx + 1.5, yy + 1.5, 21, 11);
        ctx.fillStyle = C.ink; ctx.fillText(A.LEVEL[k].label, xx + 30, yy + 12);
      });
    }
  }

  function drawHeader(ctx, W) {
    const A = api(), st = A.state, doc = st.doc, day = A.currentDay();
    ctx.fillStyle = C.head; ctx.fillRect(0, 0, W, HEAD_H);
    const view = st.hazard === "all" ? "Gesamtübersicht" : `${doc.hazards[st.hazard].icon} ${doc.hazards[st.hazard].label}`;
    ctx.fillStyle = "#9fc6ea"; ctx.font = `800 12px ${FONT}`;
    ctx.fillText("UNWETTER-OUTLOOK · PROBABILISTISCHE GEFAHRENZONEN LEVEL 1–3", PAD, 28);
    ctx.fillStyle = "#fff"; ctx.font = `800 26px ${FONT}`;
    ctx.fillText(`${doc.label} · Tag ${day.index} · ${view}`, PAD, 60);
    ctx.fillStyle = C.headSub; ctx.font = `600 14px ${FONT}`;
    ctx.fillText(`Gültig ${day.label}`, PAD, 82);
    ctx.textAlign = "right";
    ctx.fillText(`${doc.model}`, W - PAD, 60);
    ctx.fillText(`Lauf ${A.fmtRun(doc.run)} · ${doc.members} Member${doc.experimental ? " · experimentell" : ""}`, W - PAD, 82);
    ctx.textAlign = "left";
  }

  // Weißer Abschluss: export_source.js hängt beim Download darunter die einheitliche
  // Quellenzeile des Dashboards an, deshalb steht die Adresse hier nicht noch einmal.
  function drawFooter(ctx, W, y) {
    ctx.fillStyle = "#ffffff"; ctx.fillRect(0, y, W, FOOT_H);
    ctx.strokeStyle = C.line; ctx.beginPath(); ctx.moveTo(0, y + 0.5); ctx.lineTo(W, y + 0.5); ctx.stroke();
    ctx.font = `700 12px ${FONT}`; ctx.fillStyle = C.ink;
    ctx.fillText("Automatische Modellauswertung – keine amtliche Warnung (DWD, Meteoalarm).", PAD, y + 20);
    ctx.font = `500 11.5px ${FONT}`; ctx.fillStyle = C.muted;
    ctx.fillText("Daten: ECMWF Open Data (CC BY 4.0) / DWD Open Data · Kartengrundlage Natural Earth · Stufen nach ESTOFEX-Vorbild (40 km)", PAD, y + 37);
  }

  function render() {
    const W = MAP_W + PANEL_W + PAD * 3, H = HEAD_H + PAD + MAP_H + PAD + FOOT_H;
    const canvas = document.createElement("canvas");
    canvas.width = W * SCALE; canvas.height = H * SCALE;
    const ctx = canvas.getContext("2d");
    ctx.scale(SCALE, SCALE);
    ctx.fillStyle = "#f1f5f8"; ctx.fillRect(0, 0, W, H);
    drawHeader(ctx, W);
    const top = HEAD_H + PAD;
    ctx.fillStyle = C.panel; ctx.fillRect(PAD, top, MAP_W, MAP_H);
    drawMap(ctx, PAD, top);
    const px = PAD * 2 + MAP_W;
    ctx.fillStyle = C.panel; ctx.strokeStyle = C.line;
    ctx.beginPath(); ctx.roundRect(px, top, PANEL_W, MAP_H, 12); ctx.fill(); ctx.stroke();
    drawPanel(ctx, px, top, MAP_H);
    drawFooter(ctx, W, H - FOOT_H);
    return canvas;
  }

  function fileName() {
    const A = api(), st = A.state, day = A.currentDay();
    const view = st.hazard === "all" ? "gesamt" : st.hazard;
    return `unwetter-outlook_${st.region}_tag${day.index}_${view}_${day.start.slice(0, 10)}.png`;
  }

  async function exportPng() {
    const A = api();
    if (!A?.state?.doc || !A.currentDay()) { info("Es ist noch kein Outlook geladen.", true); return; }
    button.disabled = true;
    info("PNG wird erstellt …");
    try {
      await (document.fonts?.ready || Promise.resolve());
      const canvas = render();
      const blob = await new Promise((resolve, reject) =>
        canvas.toBlob((b) => b ? resolve(b) : reject(Error("PNG-Kodierung fehlgeschlagen")), "image/png"));
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url; link.download = fileName();
      document.body.appendChild(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
      info(`Gespeichert: ${link.download}`);
      setTimeout(() => info(""), 6000);
    } catch (e) {
      info(`PNG konnte nicht erstellt werden: ${e.message}`, true);
    } finally {
      button.disabled = !api()?.state?.doc;
    }
  }

  button.addEventListener("click", exportPng);
  document.addEventListener("unwetteroutlookchange", () => { button.disabled = !api()?.state?.doc; });
  // für Tests: Canvas ohne Download erzeugen
  window.UnwetterOutlookExport = Object.freeze({render, fileName});
})();
