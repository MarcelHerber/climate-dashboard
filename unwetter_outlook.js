/* Unwetter-Outlook: Gefahrenzonen Level 1–3 aus Ensemble-Wahrscheinlichkeiten (ECMWF ENS / ICON-D2-EPS). */
(() => {
  "use strict";
  const DEFAULT_DATA = "https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/unwetter-outlook-data/data/unwetter-outlook";
  const params = new URLSearchParams(location.search);
  const localPreview = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  const DATA = ((localPreview && params.get("data")) || DEFAULT_DATA).replace(/\/$/, "");
  const REGION_ORDER = ["europe", "central"];
  const HZ_ORDER = ["convective", "wind", "rain", "snow", "ice", "heat"];
  const HZ_COLOR = {convective: "#7c3aed", wind: "#2563eb", rain: "#0d9488", snow: "#0ea5e9", ice: "#db2777", heat: "#ea580c"};
  const LEVEL = {
    1: {fill: "#f2c92e", stroke: "#a98500", label: "Level 1", text: "Unwetter vereinzelt möglich"},
    2: {fill: "#f08a1c", stroke: "#a85400", label: "Level 2", text: "Unwetter wahrscheinlicher"},
    3: {fill: "#dc2f36", stroke: "#86101a", label: "Level 3", text: "extremes Unwetter möglich"},
  };
  const RAMP_T = [0.16, 0.34, 0.54, 0.74, 0.94];
  const WEEKDAYS = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
  const state = {
    region: params.get("region") === "central" ? "central" : "europe",
    day: Math.max(1, parseInt(params.get("day") || "1", 10) || 1),
    hazard: params.get("hazard") || "all",
    run: "current", index: null, doc: null,
  };
  const $ = (id) => document.getElementById(id);
  let map, basemap, outlookLayer, labelLayer;
  let basemapData = null, labelSpecs = [];

  // ------------------------------------------------------------------ helpers
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
  const dark = () => document.documentElement.dataset.theme === "dark";
  const cap = (s) => s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
  function fmtRun(iso) {
    const d = toDate(iso);
    if (isNaN(d)) return iso;
    return `${String(d.getUTCDate()).padStart(2, "0")}.${String(d.getUTCMonth() + 1).padStart(2, "0")}.${d.getUTCFullYear()} ${String(d.getUTCHours()).padStart(2, "0")} UTC`;
  }
  function toDate(iso) { return new Date(String(iso).replace(/Z$/, "") + ":00Z"); }
  function dayShort(iso) {
    const d = toDate(iso);
    return `${WEEKDAYS[d.getUTCDay()]} ${String(d.getUTCDate()).padStart(2, "0")}.${String(d.getUTCMonth() + 1).padStart(2, "0")}.`;
  }
  function stampLabel(stamp) {
    return `${stamp.slice(6, 8)}.${stamp.slice(4, 6)}.${stamp.slice(0, 4)} ${stamp.slice(8, 10)} UTC`;
  }
  function mix(hex, t) {
    const base = dark() ? [23, 36, 56] : [255, 255, 255];
    const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    return "#" + c.map((v, i) => Math.round(base[i] + (v - base[i]) * t).toString(16).padStart(2, "0")).join("");
  }
  function setStatus(text, kind = "") {
    const el = $("status");
    el.className = "uo-status" + (kind ? " " + kind : "");
    el.innerHTML = text;
  }
  async function getJSON(url) {
    const r = await fetch(url + (url.includes("?") ? "&" : "?") + "t=" + Date.now(), {cache: "no-store"});
    if (!r.ok) throw new Error(`${r.status} ${url}`);
    return r.json();
  }
  function updateURL() {
    const p = new URLSearchParams(location.search);
    p.set("region", state.region); p.set("day", state.day); p.set("hazard", state.hazard);
    if (state.run !== "current") p.set("run", state.run); else p.delete("run");
    history.replaceState(null, "", location.pathname + "?" + p.toString());
  }

  // ------------------------------------------------------------------ map
  function initMap() {
    map = L.map("outlookMap", {zoomSnap: 0.25, zoomDelta: 0.5, worldCopyJump: false, attributionControl: true, preferCanvas: false});
    map.attributionControl.setPrefix(false);
    map.attributionControl.addAttribution("Kartengrundlage © Natural Earth · Modelldaten © ECMWF (CC BY 4.0) / DWD");
    map.createPane("labels");
    map.getPane("labels").style.zIndex = 650;
    map.getPane("labels").style.pointerEvents = "none";
    labelLayer = L.layerGroup().addTo(map);
    map.on("zoomend", placeLabels);
    map.setView([52, 10], 4);
  }
  function basemapStyle() {
    return dark()
      ? {color: "#4b6079", weight: 0.7, fillColor: "#1b2a3d", fillOpacity: 1}
      : {color: "#8d9aa6", weight: 0.7, fillColor: "#f5f3ee", fillOpacity: 1};
  }
  async function loadBasemap() {
    for (const file of ["wettergefahren_basemap_50m.json", "wettergefahren_basemap.json"]) {
      try {
        const r = await fetch(file);
        if (!r.ok) continue;
        const d = await r.json();
        basemapData = {
          type: "FeatureCollection",
          features: d.countries.map((c) => ({type: "Feature", properties: {name: c.n},
            geometry: {type: "MultiPolygon", coordinates: c.p}})),
        };
        break;
      } catch (_e) { /* try next */ }
    }
    if (!basemapData) return;
    basemap = L.geoJSON(basemapData, {style: basemapStyle, interactive: false}).addTo(map);
    basemap.bringToBack();
  }

  const rampT = (i) => dark() ? 0.32 + 0.68 * RAMP_T[i] : RAMP_T[i];
  function probStyle(hid, prob) {
    const i = Math.max(0, [0.05, 0.15, 0.30, 0.50, 0.70].indexOf(prob));
    const c = HZ_COLOR[hid] || "#555";
    return {color: mix(c, Math.min(1, rampT(i) + 0.12)), weight: 0.6, fillColor: mix(c, rampT(i)), fillOpacity: 0.8};
  }

  function render() {
    const day = currentDay();
    if (outlookLayer) map.removeLayer(outlookLayer);
    labelSpecs = [];
    outlookLayer = L.layerGroup().addTo(map);
    if (!day) { placeLabels(); return; }
    const lineColor = dark() ? "#d4deea" : "#25384b";
    if (state.hazard === "all") {
      const feats = day.overview.features;
      const levels = feats.filter((f) => f.properties.kind === "level").sort((a, b) => a.properties.level - b.properties.level);
      for (const f of levels) {
        const k = f.properties.level;
        L.geoJSON(f, {style: {color: LEVEL[k].stroke, weight: 1.6 + 0.3 * k, fillColor: LEVEL[k].fill, fillOpacity: 0.42 + 0.05 * k}})
          .bindPopup(() => popupOverview(f.properties), {maxWidth: 320}).addTo(outlookLayer);
        if (f.properties.label) labelSpecs.push({ll: f.properties.label, level: k, hz: f.properties.hazards || [], area: f.properties.area_km2 || 0});
      }
      for (const f of feats.filter((f) => f.properties.kind === "thunder")) {
        const strong = f.properties.prob >= 0.5;
        L.geoJSON(f, {interactive: false, style: {color: lineColor, weight: strong ? 2.2 : 1.6, dashArray: strong ? null : "7 6", fill: false, opacity: 0.9}}).addTo(outlookLayer);
      }
    } else {
      const fc = day.hazards[state.hazard];
      if (fc) {
        const probs = fc.features.filter((f) => f.properties.kind === "prob").sort((a, b) => a.properties.prob - b.properties.prob);
        for (const f of probs) {
          L.geoJSON(f, {style: probStyle(state.hazard, f.properties.prob)})
            .bindPopup(() => popupProb(f.properties), {maxWidth: 300}).addTo(outlookLayer);
        }
        const lv = fc.features.filter((f) => f.properties.kind === "level").sort((a, b) => a.properties.level - b.properties.level);
        for (const f of lv) {
          const k = f.properties.level;
          L.geoJSON(f, {interactive: false, style: {color: dark() ? "#0008" : "#fffc", weight: 5.5, fill: false}}).addTo(outlookLayer);
          L.geoJSON(f, {style: {color: LEVEL[k].fill, weight: 3, fill: true, fillOpacity: 0, opacity: 1}})
            .bindPopup(() => popupHazardLevel(f.properties), {maxWidth: 300}).addTo(outlookLayer);
          if (f.properties.label) labelSpecs.push({ll: f.properties.label, level: k, hz: [], area: 0});
        }
      }
    }
    placeLabels();
  }

  function placeLabels() {
    if (!labelLayer) return;
    labelLayer.clearLayers();
    const placed = [];
    const specs = [...labelSpecs].sort((a, b) => b.level - a.level || b.area - a.area);
    for (const s of specs) {
      const ll = L.latLng(s.ll[1], s.ll[0]);
      const pt = map.latLngToLayerPoint(ll);
      if (placed.some((p) => p.distanceTo(pt) < 52)) continue;
      placed.push(pt);
      const icons = s.hz.slice(0, 3).map((h) => `<span class="ic">${esc(state.doc.hazards[h]?.icon || "")}</span>`).join("");
      L.marker(ll, {pane: "labels", interactive: false, keyboard: false,
        icon: L.divIcon({className: "uo-maplabel", iconSize: [0, 0], html: `<div class="l${s.level}">${s.level}${icons}</div>`})}).addTo(labelLayer);
    }
  }

  // ------------------------------------------------------------------ popups
  function popupOverview(p) {
    const hz = state.doc.hazards;
    const rows = HZ_ORDER.filter((h) => p.probs && p.probs[h]).map((h) =>
      `<tr><td>${esc(hz[h].icon)} ${esc(hz[h].short)}${p.hazards.includes(h) ? "" : " <small>(unter Stufe)</small>"}</td><td class="n">${p.probs[h].sev} %</td><td class="n">${p.probs[h].ext} %</td></tr>`).join("");
    return `<div class="uo-pop"><div class="t"><span class="uo-badge l${p.level}">L${p.level}</span>${esc(p.hazards.map((h) => hz[h].short).join(", "))}</div>` +
      `<div class="a">${esc(cap((p.areas || []).join(", ")))}</div>` +
      (rows ? `<table><tr><td></td><td class="n">schwer</td><td class="n">extrem</td></tr>${rows}</table>` : "") +
      `<div class="h">Höchste Wahrscheinlichkeit in diesem Teilgebiet, Ereignis im Umkreis von 40 km.</div></div>`;
  }
  function popupHazardLevel(p) {
    const h = state.doc.hazards[state.hazard];
    return `<div class="uo-pop"><div class="t"><span class="uo-badge l${p.level}">L${p.level}</span>${esc(h.label)}</div>` +
      `<div class="a">${esc(cap((p.areas || []).join(", ")))}</div>` +
      `<table><tr><td>${esc(h.severe_text)}</td><td class="n">${p.p_sev ?? "–"} %</td></tr>` +
      `<tr><td>${esc(h.extreme_text)}</td><td class="n">${p.p_ext ?? "–"} %</td></tr></table>` +
      `<div class="h">Höchste Wahrscheinlichkeit im Teilgebiet dieser Stufe, Umkreis 40 km.</div></div>`;
  }
  function popupProb(p) {
    const h = state.doc.hazards[state.hazard];
    return `<div class="uo-pop"><div class="t">≥ ${Math.round(p.prob * 100)} % · ${esc(h.short)}</div>` +
      `<div class="a">Wahrscheinlichkeit für ${esc(h.severe_text)} im Umkreis von 40 km</div></div>`;
  }

  // ------------------------------------------------------------------ panels
  function currentDay() {
    const days = state.doc?.days || [];
    return days.find((d) => d.index === state.day) || days[0] || null;
  }
  function hazardMax(day, hid) {
    const fc = day?.hazards?.[hid];
    if (!fc) return null;
    return fc.features.reduce((m, f) => f.properties.kind === "level" ? Math.max(m, f.properties.level) : m, 0);
  }

  function renderRegionButtons() {
    const box = $("regionButtons");
    const regions = REGION_ORDER.filter((r) => state.index?.regions?.[r] || r === state.region);
    box.innerHTML = regions.map((r) => {
      const meta = state.index?.regions?.[r];
      const label = meta?.label || (r === "europe" ? "Europa" : "Mitteleuropa");
      const beta = meta?.experimental ? ' <span class="uo-beta">beta</span>' : "";
      return `<button type="button" data-region="${r}" aria-pressed="${r === state.region}">${esc(label)}${beta}</button>`;
    }).join("");
    box.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      if (b.dataset.region === state.region) return;
      state.region = b.dataset.region; state.run = "current";
      loadRegion(true);
    }));
  }

  function renderRunSelect() {
    const sel = $("runSelect");
    const runs = state.index?.regions?.[state.region]?.runs || [];
    sel.innerHTML = `<option value="current">Aktueller Lauf</option>` +
      runs.slice(1).map((s) => `<option value="${s}">${stampLabel(s)}</option>`).join("");
    sel.value = runs.slice(1).includes(state.run) ? state.run : "current";
    sel.disabled = runs.length < 2;
  }

  function renderDayButtons() {
    const days = state.doc?.days || [];
    $("dayButtons").innerHTML = days.map((d) => {
      const partial = d.hours_covered && d.hours_covered < 23.5 ? ` · ${Math.round(d.hours_covered)} h` : "";
      return `<button type="button" class="uo-day" data-day="${d.index}" aria-pressed="${d.index === state.day}">` +
        `<span class="uo-badge l${d.max_level}">${d.max_level ? "L" + d.max_level : "–"}</span>` +
        `<span><strong>Tag ${d.index}</strong><span class="sub">${dayShort(d.start)}${partial}</span></span></button>`;
    }).join("");
    $("dayButtons").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => selectDay(+b.dataset.day)));
  }

  function renderHazardButtons() {
    const day = currentDay();
    const hz = state.doc?.hazards || {};
    const chips = [`<button type="button" class="uo-hz" data-h="all" aria-pressed="${state.hazard === "all"}"><span class="ic">◎</span>Gesamtübersicht<span class="uo-dot l${day?.max_level || 0}"></span></button>`];
    for (const h of HZ_ORDER) {
      if (!hz[h]) continue;
      const available = !!day?.hazards?.[h];
      const lvl = hazardMax(day, h) || 0;
      chips.push(`<button type="button" class="uo-hz" data-h="${h}" aria-pressed="${state.hazard === h}" ${available ? "" : "disabled title=\"Für dieses Modell nicht verfügbar\""}>` +
        `<span class="ic">${esc(hz[h].icon)}</span>${esc(hz[h].short)}<span class="uo-dot l${lvl}"></span></button>`);
    }
    $("hazardButtons").innerHTML = chips.join("");
    $("hazardButtons").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      state.hazard = b.dataset.h; updateAll();
    }));
  }

  function renderLegend() {
    const L1 = LEVEL;
    if (state.hazard === "all") {
      $("legend").innerHTML = [1, 2, 3].map((k) =>
        `<span class="item"><span class="sw" style="background:${L1[k].fill};border-color:${L1[k].stroke}"></span><b>${L1[k].label}</b> ${L1[k].text}</span>`).join("") +
        `<span class="item"><span class="line dashed"></span>Gewitter ≥ 15 %</span><span class="item"><span class="line"></span>Gewitter ≥ 50 %</span>`;
    } else {
      const c = HZ_COLOR[state.hazard];
      const ramp = [5, 15, 30, 50, 70].map((p, i) => `<span style="background:${mix(c, rampT(i))}" class="${rampT(i) > 0.5 || dark() ? "dark" : ""}">${p}</span>`).join("");
      $("legend").innerHTML = `<span class="item">Wahrscheinlichkeit „schwer“ (%)<span class="ramp">${ramp}</span></span>` +
        [1, 2, 3].map((k) => `<span class="item"><span class="sw" style="background:transparent;border:3px solid ${L1[k].fill}"></span>${L1[k].label}</span>`).join("");
    }
  }

  function renderSummary() {
    const day = currentDay();
    const doc = state.doc;
    const box = $("summary");
    if (!day) { $("headline").textContent = "–"; box.innerHTML = ""; return; }
    $("summaryTitle").textContent = `Lagebericht Tag ${day.index}`;
    if (state.hazard === "all") {
      $("headline").innerHTML = `<span class="uo-badge l${day.max_level}" style="margin-right:8px">${day.max_level ? "L" + day.max_level : "L0"}</span>${esc(day.headline)}`;
      const entries = day.text.map((t) => {
        const lines = t.hazards.map((h) => {
          const x = doc.hazards[h], pr = (t.probs || {})[h] || {sev: 0, ext: 0};
          const ext = pr.ext >= 5 ? `<span class="ext">${esc(x.extreme_short)} ${pr.ext} %</span>` : "";
          return `<div class="hzl"><span class="ic">${esc(x.icon)}</span><span>${esc(cap(x.severe_short))} <b class="pc">${pr.sev} %</b>${ext}</span></div>`;
        }).join("");
        return `<div class="uo-entry"><span class="uo-badge l${t.level}">L${t.level}</span><div class="txt"><b>${esc(cap(t.areas))}</b>${lines}</div></div>`;
      }).join("");
      const th = day.thunder_text.map((t) =>
        `<div>⚡ ${t.prob >= 50 ? "Gewitter wahrscheinlich" : "Einzelne Gewitter möglich"} (≥ ${t.prob} %): ${esc(t.areas)}</div>`).join("");
      box.innerHTML = (entries || `<p class="uo-empty">Keine Gebiete mit Unwetterstufe. Gewöhnliches Wetter ist dennoch möglich.</p>`) +
        (th ? `<div class="uo-thunder">${th}</div>` : "");
    } else {
      const h = doc.hazards[state.hazard];
      const lv = (day.hazards[state.hazard]?.features || []).filter((f) => f.properties.kind === "level")
        .sort((a, b) => b.properties.level - a.properties.level);
      const max = lv.length ? lv[0].properties.level : 0;
      $("headline").innerHTML = `<span class="uo-badge l${max}" style="margin-right:8px">L${max}</span>${esc(h.icon)} ${esc(h.label)}`;
      box.innerHTML = lv.length ? lv.slice(0, 8).map((f) => {
        const p = f.properties;
        return `<div class="uo-entry"><span class="uo-badge l${p.level}">L${p.level}</span><div class="txt"><b>${esc(cap((p.areas || []).join(", ") || "Gebiet"))}</b>` +
          `<div class="hzl"><span>${esc(cap(h.severe_short))} <b class="pc">${p.p_sev} %</b>${p.p_ext >= 5 ? `<span class="ext">${esc(h.extreme_short)} ${p.p_ext} %</span>` : ""}</span></div></div></div>`;
      }).join("") : `<p class="uo-empty">Keine Stufe für ${esc(h.label)} an diesem Tag.</p>`;
    }
  }

  function renderThresholds() {
    const hz = state.doc?.hazards;
    if (!hz) return;
    $("thresholdTable").querySelector("tbody").innerHTML = HZ_ORDER.filter((h) => hz[h]).map((h) => {
      const x = hz[h], l = x.levels;
      return `<tr><td><span class="ic">${esc(x.icon)}</span><b>${esc(x.label)}</b></td><td>${esc(x.severe_text)}</td><td>${esc(x.extreme_text)}</td>` +
        `<td>P(schwer) ≥ ${Math.round(l.l1 * 100)} %</td><td>P(schwer) ≥ ${Math.round(l.l2 * 100)} %</td><td>P(extrem) ≥ ${Math.round(l.l3 * 100)} %</td></tr>`;
    }).join("");
  }

  function renderHeader() {
    const doc = state.doc, day = currentDay();
    $("regionTitle").textContent = doc?.label || "";
    document.title = `Unwetter-Outlook ${doc?.label || ""} · Climate Dashboard Deutschland`;
    $("mapTitle").textContent = state.hazard === "all" ? "Gesamtübersicht" : `${doc.hazards[state.hazard].icon} ${doc.hazards[state.hazard].label}`;
    $("validLabel").textContent = day ? `Gültig ${day.label}` : "–";
    $("runLabel").innerHTML = doc ? `${esc(doc.model)}<br>Lauf ${fmtRun(doc.run)} · ${doc.members} Member` : "–";
  }

  function statusLine() {
    const doc = state.doc;
    if (!doc) return;
    const age = (Date.now() - toDate(doc.run).getTime()) / 3.6e6;
    if (doc.synthetic) setStatus("<strong>Vorschau mit synthetischen Testdaten</strong> – kein echter Modelllauf.", "warn");
    else if (state.run !== "current") setStatus(`Archiv: Lauf ${fmtRun(doc.run)}. <a href="#" id="backCurrent">Zum aktuellen Lauf</a>`, "warn");
    else if (age > 36) setStatus(`Achtung: Der neueste verfügbare Lauf ist ${Math.round(age)} Stunden alt (${fmtRun(doc.run)}).`, "warn");
    else setStatus(`Erstellt ${fmtRun(doc.generated)} aus dem Lauf ${fmtRun(doc.run)}${doc.experimental ? " · <strong>experimentelle Region</strong>" : ""}. Automatisch, ohne Prüfung durch Meteorologen.`);
    $("backCurrent")?.addEventListener("click", (e) => { e.preventDefault(); state.run = "current"; loadRegion(false); });
  }

  function updateAll() {
    const day = currentDay();
    if (day) state.day = day.index;
    if (state.hazard !== "all" && !day?.hazards?.[state.hazard]) state.hazard = "all";
    renderDayButtons(); renderHazardButtons(); renderLegend(); renderHeader(); renderSummary(); render();
    updateURL();
    document.dispatchEvent(new CustomEvent("unwetteroutlookchange"));
  }
  function selectDay(i) { state.day = i; updateAll(); }

  // Lesezugriff für den PNG-Export (unwetter_outlook_export.js)
  window.UnwetterOutlook = Object.freeze({
    get state() { return state; },
    get map() { return map; },
    get basemap() { return basemapData; },
    currentDay: () => currentDay(),
    LEVEL, HZ_COLOR, HZ_ORDER, RAMP_T, fmtRun, dayShort,
  });

  // ------------------------------------------------------------------ loading
  async function loadRegion(fit) {
    renderRegionButtons();
    renderRunSelect();
    setStatus("Outlook wird geladen …");
    const file = state.run === "current" ? "current.json" : `runs/${state.run}.json`;
    try {
      state.doc = await getJSON(`${DATA}/${state.region}/${file}`);
    } catch (e) {
      state.doc = null;
      if (outlookLayer) map.removeLayer(outlookLayer);
      labelSpecs = []; placeLabels();
      setStatus(`Für dieses Gebiet liegt noch kein Outlook vor. Der erste automatische Lauf erzeugt die Daten (${esc(e.message)}).`, "error");
      return;
    }
    if (fit) {
      const [w, s, e, n] = state.doc.bbox;
      map.fitBounds([[s, w], [n, e]], {padding: [6, 6]});
      map.setMaxBounds(L.latLngBounds([[s - 8, w - 14], [n + 6, e + 14]]));
    }
    renderThresholds();
    statusLine();
    updateAll();
  }

  async function init() {
    initMap();
    await loadBasemap();
    try {
      state.index = await getJSON(`${DATA}/index.json`);
    } catch (_e) {
      state.index = null;
    }
    if (state.index && !state.index.regions?.[state.region]) {
      state.region = REGION_ORDER.find((r) => state.index.regions?.[r]) || state.region;
    }
    if (/^\d{10}$/.test(params.get("run"))) state.run = params.get("run");
    $("runSelect").addEventListener("change", (e) => { state.run = e.target.value; loadRegion(false); });
    document.addEventListener("keydown", (e) => {
      if (!state.doc || e.target.closest?.("select,input,textarea")) return;
      const idx = state.doc.days.findIndex((d) => d.index === state.day);
      if (e.key === "ArrowRight" && idx < state.doc.days.length - 1) selectDay(state.doc.days[idx + 1].index);
      if (e.key === "ArrowLeft" && idx > 0) selectDay(state.doc.days[idx - 1].index);
    });
    document.addEventListener("dashboardthemechange", () => {
      basemap?.setStyle(basemapStyle());
      if (state.doc) { renderLegend(); render(); }
    });
    await loadRegion(true);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
