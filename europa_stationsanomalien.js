/* Europa · Anomalien und Rekorde
   Liest den statischen Export (europe_anomaly/): index.json, stations.json.gz, calendar/<mm-dd>.json.gz,
   calendar_ref/<referenz>/<mm-dd>.json.gz. Nichts davon wird hier berechnet; die Seite zeigt nur an.
   Fehlendes wird ausdrücklich als fehlend angezeigt: Quellen (failed / building / planned) und Stationen ohne Klimamittel. */
(() => {
"use strict";

const DEFAULT_BASE = "europe_anomaly/";
const GEOGRAPHY = "wettergefahren_basemap.json";
const MAP_VERSION = 1;
const REQUIRED_FIELDS = ["idx", "tx", "tx_anom", "tx_hi", "tx_hi_status", "tx_lo", "tx_lo_status", "tx_years",
                         "tn", "tn_anom", "tn_hi", "tn_hi_status", "tn_lo", "tn_lo_status", "tn_years", "tm", "tm_anom"];

const STATUS_LABEL = { ok: "vorhanden", failed: "fehlgeschlagen", building: "im Aufbau", planned: "geplant" };

// Länder-Codes der Stationen (Codes des Kerns: teils FIPS, z. B. AU = Österreich, EI = Irland, EN = Estland, UK, PO)
const CORE_NAMES = {
  AJ: "Aserbaidschan", AL: "Albanien", AM: "Armenien", AU: "Österreich", BE: "Belgien", BK: "Bosnien und Herzegowina",
  BO: "Belarus", BU: "Bulgarien", CH: "Schweiz", CY: "Zypern", CZ: "Tschechien", DE: "Deutschland", DK: "Dänemark",
  EI: "Irland", EN: "Estland", ES: "Spanien", FI: "Finnland", FR: "Frankreich", GG: "Georgien", GI: "Gibraltar",
  GR: "Griechenland", HR: "Kroatien", HU: "Ungarn", IC: "Island", IT: "Italien", JN: "Jan Mayen", LG: "Lettland",
  LH: "Litauen", LO: "Slowakei", LU: "Luxemburg", MD: "Moldau", MJ: "Montenegro", MK: "Nordmazedonien", MT: "Malta",
  NL: "Niederlande", NO: "Norwegen", PL: "Polen", PO: "Portugal", RI: "Serbien", RO: "Rumänien", RS: "Russland",
  SE: "Schweden", SI: "Slowenien", TU: "Türkei", UK: "Vereinigtes Königreich", UP: "Ukraine"
};
// Länder-Codes in den Quellenangaben (ISO) -> deutscher Name, englischer Name der Umrissdatei
const ISO_NAMES = {
  AT: ["Österreich", "Austria"], BE: ["Belgien", "Belgium"], CH: ["Schweiz", "Switzerland"], CZ: ["Tschechien", "Czechia"],
  DE: ["Deutschland", "Germany"], DK: ["Dänemark", "Denmark"], EE: ["Estland", "Estonia"], ES: ["Spanien", "Spain"],
  FI: ["Finnland", "Finland"], FR: ["Frankreich", "France"], GB: ["Vereinigtes Königreich", "United Kingdom"],
  HU: ["Ungarn", "Hungary"], IE: ["Irland", "Ireland"], LU: ["Luxemburg", "Luxembourg"], NL: ["Niederlande", "Netherlands"],
  NO: ["Norwegen", "Norway"], PL: ["Polen", "Poland"], PT: ["Portugal", "Portugal"], RO: ["Rumänien", "Romania"],
  SE: ["Schweden", "Sweden"], SI: ["Slowenien", "Slovenia"]
};

// Darstellungen: Messfeld, zugehöriges Anomaliefeld, Farbskala
const METRICS = {
  tx_anom: { label: "Tmax-Anomalie", value: "tx", anom: "tx_anom", kind: "anom" },
  tm_anom: { label: "Tmean-Anomalie (berechnet)", value: "tm", anom: "tm_anom", kind: "anom" },
  tn_anom: { label: "Tmin-Anomalie", value: "tn", anom: "tn_anom", kind: "anom" },
  tx: { label: "Tmax", value: "tx", anom: "tx_anom", kind: "tmax" },
  tm: { label: "Tmean (berechnet)", value: "tm", anom: "tm_anom", kind: "tmean" },
  tn: { label: "Tmin", value: "tn", anom: "tn_anom", kind: "tmin" },
  records: { label: "Kalendertagsrekorde", value: "tx", anom: "tx_anom", kind: "records" }
};
// Rekordrichtungen: Rekordwert, Status, Messjahre, Messfeld, Wärme- oder Kälterekord
const DIRECTIONS = [
  { key: "tx_hi", label: "Wärmster Tag", hi: "tx_hi", st: "tx_hi_status", yr: "tx_years", cur: "tx", warm: true },
  { key: "tn_hi", label: "Wärmste Nacht", hi: "tn_hi", st: "tn_hi_status", yr: "tn_years", cur: "tn", warm: true },
  { key: "tx_lo", label: "Kältester Tag", hi: "tx_lo", st: "tx_lo_status", yr: "tx_years", cur: "tx", warm: false },
  { key: "tn_lo", label: "Kälteste Nacht", hi: "tn_lo", st: "tn_lo_status", yr: "tn_years", cur: "tn", warm: false }
];
const NA_COLOR = "#aeb6bc";

/* ------------------------------------------------------------------ Hilfen */
const $ = id => document.getElementById(id);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const tenth = v => (v === null || v === undefined || !Number.isFinite(Number(v))) ? null : Number(v) / 10;
const fmt1 = n => n.toLocaleString("de-DE", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const temp = v => tenth(v) === null ? "–" : fmt1(tenth(v)) + " °C";
const anom = v => tenth(v) === null ? "–" : (tenth(v) > 0 ? "+" : "") + fmt1(tenth(v)) + " K";
const num = n => Number(n).toLocaleString("de-DE");
const dateText = iso => iso ? new Date(iso + "T12:00:00").toLocaleDateString("de-DE") : "–";
const countryName = code => CORE_NAMES[code] || code;

function acol(v) {
  const n = tenth(v);
  if (n === null) return NA_COLOR;
  return n <= -8 ? "#233b75" : n <= -5 ? "#3f69a8" : n <= -3 ? "#6f9bc3" : n <= -1 ? "#b8d1df" : n < 1 ? "#ecebe5"
    : n < 3 ? "#efc6a8" : n < 5 ? "#dc8b62" : n < 8 ? "#bd5140" : "#7f1d2d";
}
function tcol(v, max) {
  const n = tenth(v);
  if (n === null) return NA_COLOR;
  if (max) return n < 0 ? "#466f9d" : n < 10 ? "#7da6a5" : n < 20 ? "#9dbb78" : n < 25 ? "#d5c568" : n < 30 ? "#e3a04e" : n < 35 ? "#d66f43" : n < 40 ? "#b83e37" : "#7b1d2b";
  return n < -20 ? "#35275f" : n < -10 ? "#4f66a6" : n < 0 ? "#79a6c7" : n < 10 ? "#a9c9ba" : n < 15 ? "#d6cb82" : n < 20 ? "#dfa05d" : n < 25 ? "#cc684d" : "#963342";
}
function tmcol(v) {
  const n = tenth(v);
  if (n === null) return NA_COLOR;
  return n < -10 ? "#3f4d86" : n < 0 ? "#668bb1" : n < 10 ? "#9abfb9" : n < 15 ? "#d0c879" : n < 20 ? "#e2aa58" : n < 25 ? "#d77848" : n < 30 ? "#b6453d" : "#7f2430";
}
const REC_WARM = "#b83332", REC_COLD = "#315f9e", REC_BOTH = "#6c3c91", REC_NONE = "#b9c0c5";

/* ------------------------------------------------------------------ Zustand */
const S = {
  base: DEFAULT_BASE, idx: null, F: null, stations: null, sources: null, dates: [], counts: {},
  cache: new Map(), rev: 0, map: null, renderer: null, layer: null, selLayer: null, missingLayer: null,
  rowByIdx: new Map(), flagsByIdx: new Map(), selected: null, iso: null, ready: false, geoPromise: null
};

function resolveBase() {
  const raw = new URLSearchParams(location.search).get("data");
  if (raw === null || raw === "") return DEFAULT_BASE;
  // nur relative Verzeichnisse auf derselben Seite (z. B. für lokale Beispieldaten); nie fremde Adressen
  if (!/^[A-Za-z0-9_\-./]+$/.test(raw) || raw.includes("..") || raw.startsWith("/") || raw.includes("//")) {
    throw new Error("Der Parameter data enthält kein zulässiges relatives Verzeichnis.");
  }
  return raw.endsWith("/") ? raw : raw + "/";
}

/* ------------------------------------------------------------------ Daten laden */
async function gunzipJson(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error("HTTP " + r.status + " für " + url);
  const bytes = new Uint8Array(await r.arrayBuffer());
  if (bytes[0] === 31 && bytes[1] === 139) {                       // gzip-Kennung; sonst hat der Server schon entpackt
    if (!window.DecompressionStream) throw new Error("Der Browser unterstützt keine gzip-Entpackung (DecompressionStream).");
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    return JSON.parse(await new Response(stream).text());
  }
  return JSON.parse(new TextDecoder().decode(bytes));
}

async function loadIndex() {
  const r = await fetch(S.base + "index.json?v=" + Date.now(), { cache: "no-store" });
  if (r.status === 404) throw Object.assign(new Error("Der Europa-Export ist noch nicht veröffentlicht: " + S.base + "index.json wurde nicht gefunden."), { fatal: true });
  if (!r.ok) throw Object.assign(new Error("Der Index des Europa-Exports ist nicht lesbar (HTTP " + r.status + ")."), { fatal: true });
  const next = await r.json();
  if (next.ready !== true || next.version !== MAP_VERSION) throw Object.assign(new Error("Der Europa-Export meldet ein unbekanntes Format oder ist noch nicht fertig."), { fatal: true });
  const fields = next.fields || [];
  const missing = REQUIRED_FIELDS.filter(f => !fields.includes(f));
  if (missing.length) throw Object.assign(new Error("Im Export fehlen Felder: " + missing.join(", ")), { fatal: true });
  if (!S.idx || S.idx.generated_at !== next.generated_at || S.idx.stations_id !== next.stations_id) {
    S.cache.clear(); S.stations = null; S.selected = null;
  }
  S.idx = next;
  S.F = Object.fromEntries(fields.map((n, i) => [n, i]));
  S.counts = next.day_station_counts || {};
  S.dates = Object.keys(S.counts).sort().map(md => next.year + "-" + md);
  return next;
}

async function loadStations() {
  if (S.stations) return S.stations;
  const v = encodeURIComponent(S.idx.stations_id);
  const payload = await gunzipJson(S.base + "stations.json.gz?v=" + v);
  if (payload.stations_id !== S.idx.stations_id) throw new Error("Stationsverzeichnis und Index gehören nicht zusammen.");
  const f = Object.fromEntries(payload.fields.map((n, i) => [n, i]));
  S.sources = payload.sources;
  S.stations = payload.stations.map((s, i) => ({
    i, id: s[f.id], name: s[f.name], lat: +s[f.lat], lon: +s[f.lon], elev: s[f.elev], country: s[f.country], source: S.sources[s[f.source]] || { key: "?", label: "unbekannte Quelle" }
  }));
  return S.stations;
}

function cached(key, url) {
  if (!S.cache.has(key)) S.cache.set(key, gunzipJson(url).catch(e => { S.cache.delete(key); throw e; }));
  return S.cache.get(key);
}

async function loadDay(iso, refKey) {
  const md = iso.slice(5), v = encodeURIComponent(S.idx.generated_at || "");
  const base = await cached(md + "|base", S.base + "calendar/" + md + ".json.gz?v=" + v);
  if (base.date !== iso || base.stations_id !== S.idx.stations_id) throw new Error("Tagesdatei passt nicht zum Index.");
  if (refKey === S.idx.default_reference) return base;
  if (!S.idx.references.some(r => r.key === refKey) || !/^\d{4}_\d{4}$/.test(refKey)) throw new Error("Unbekannte Klimareferenz.");
  const ref = await cached(md + "|" + refKey, S.base + "calendar_ref/" + refKey + "/" + md + ".json.gz?v=" + v);
  if (ref.date !== iso || ref.stations_id !== S.idx.stations_id || ref.ref !== refKey) throw new Error("Referenzdatei passt nicht zum Tag.");
  // Standardanomalien werden ersetzt; fehlt die Station in der Referenzdatei, bleibt die Anomalie leer (kein Rückgriff auf eine andere Referenz)
  const byIdx = new Map(ref.rows.map(r => [r[0], r]));
  const F = S.F;
  return { ...base, rows: base.rows.map(row => {
    const out = row.slice(), x = byIdx.get(row[0]);
    out[F.tx_anom] = x ? x[1] : null; out[F.tn_anom] = x ? x[2] : null; out[F.tm_anom] = x ? x[3] : null;
    return out;
  }) };
}

/* ------------------------------------------------------------------ Steuerung */
const metric = () => METRICS[$("eaMetric").value] || METRICS.tx_anom;
const refKey = () => $("eaRef").value || S.idx.default_reference;
const minYears = iso => { const n = Number($("eaYears").value || 30); return iso.slice(5) === "02-29" ? Math.ceil(n / 4) : n; };
const refLabel = () => (S.idx.references.find(r => r.key === refKey()) || {}).label || refKey();

function flagsFor(row, iso) {
  const F = S.F, dirSel = $("eaDirection").value, need = minYears(iso);
  return DIRECTIONS.filter(d => (dirSel === "all" || dirSel === d.key) && row[F[d.st]] > 0 && (row[F[d.yr]] || 0) >= need);
}

function recordText(row, flags) {
  const F = S.F;
  return flags.map(d => d.label + " " + (row[F[d.st]] === 1 ? "neu" : "eingestellt")).join(" · ") || "kein Rekord";
}
function recordColor(flags) {
  const w = flags.some(d => d.warm), c = flags.some(d => !d.warm);
  return w && c ? REC_BOTH : w ? REC_WARM : c ? REC_COLD : REC_NONE;
}

function setStatus(text, error) {
  const el = $("eaStatus");
  el.textContent = text;
  el.classList.toggle("error", !!error);
}
function showProblem(title, message) {
  const el = $("eaProblem");
  el.innerHTML = "<h2>" + esc(title) + "</h2><p>" + esc(message) + "</p>";
  el.hidden = false;
}

function populateControls() {
  const idx = S.idx;
  const ref = $("eaRef"), old = ref.value;
  ref.replaceChildren(...idx.references.map(r => { const o = document.createElement("option"); o.value = r.key; o.textContent = r.label + (r.default ? " (Standard)" : ""); return o; }));
  ref.value = idx.references.some(r => r.key === old) ? old : idx.default_reference;
  ref.disabled = idx.references.length < 2;
  const years = $("eaYears"), oldY = years.value;
  years.replaceChildren(...(idx.record_year_options || [30, 50, 75, 100]).map(n => { const o = document.createElement("option"); o.value = n; o.textContent = n + " Messjahre"; return o; }));
  if ([...years.options].some(o => o.value === oldY)) years.value = oldY;
  const country = $("eaCountry"), oldC = country.value;
  const codes = [...new Set(S.stations.map(s => s.country))].sort((a, b) => countryName(a).localeCompare(countryName(b), "de"));
  country.replaceChildren(new Option("Alle Länder", ""), ...codes.map(c => new Option(countryName(c), c)));
  country.value = codes.includes(oldC) ? oldC : "";
  const date = $("eaDate");
  date.min = S.dates[0] || ""; date.max = S.dates[S.dates.length - 1] || "";
  if (!date.value || !S.dates.includes(date.value)) date.value = idx.default_date;
}

function currentIso() {
  let iso = $("eaDate").value || S.idx.default_date;
  if (!S.dates.includes(iso)) iso = S.dates.filter(d => d <= iso).at(-1) || S.dates[0];
  $("eaDate").value = iso;
  return iso;
}

function showBanners() {
  const idx = S.idx, banner = $("eaSampleBanner");
  if (idx.synthetic === true) {
    banner.textContent = idx.synthetic_notice || "BEISPIELDATEN: synthetisch erzeugt, keine Messwerte.";
    banner.hidden = false;
    document.title = "BEISPIELDATEN · " + document.title.replace(/^BEISPIELDATEN · /, "");
  } else {
    banner.hidden = true;
  }
  const missing = idx.missing || [];
  const box = $("eaIncomplete");
  box.hidden = !missing.length && idx.complete !== false;
  if (box.hidden) return;
  $("eaIncompleteText").textContent = missing.length
    ? "Es fehlen: " + missing.map(sourceCountries).join(", ") + ". Diese Länder erscheinen ohne Stationen; es wurde keine andere Quelle eingesetzt."
    : "Der Export meldet sich als unvollständig.";
  $("eaIncompleteList").innerHTML = missing.map(m =>
    "<li><b>" + esc(sourceCountries(m)) + "</b> · " + esc(m.label) + ": " + esc(STATUS_LABEL[m.status] || m.status) +
    (m.message ? " · " + esc(m.message) : "") + "</li>").join("");
}

function sourceCountries(src) {
  const codes = src.countries || [];
  if (codes.includes("*")) return "übriges Europa";
  return codes.map(c => (ISO_NAMES[c] || [c])[0]).join(", ") || src.label;
}

/* ------------------------------------------------------------------ Karte */
async function initMap() {
  if (S.map) return;
  if (!window.ensureEuropeStationLeaflet) throw new Error("Die Kartenhilfe (europe_station_basemap.js) wurde nicht geladen.");
  await window.ensureEuropeStationLeaflet();
  S.map = L.map("eaMap", { preferCanvas: true, minZoom: 3, maxZoom: 12, zoomSnap: .5, worldCopyJump: false });
  S.map.fitBounds([[34, -12], [71, 34]]);
  window.attachEuropeStationBasemap?.(S.map);
  S.renderer = L.canvas({ padding: .4 });
  S.layer = L.layerGroup().addTo(S.map);
  S.selLayer = L.layerGroup().addTo(S.map);
  const pane = S.map.createPane("eaMissingPane");
  pane.style.zIndex = "360";                                        // über den Länderumrissen (350), unter den Stationen (400)
}

function drawMissingCountries() {
  if (!S.map) return;
  if (S.missingLayer) { S.map.removeLayer(S.missingLayer); S.missingLayer = null; }
  const wanted = new Map();                                           // englischer Name -> Beschreibung
  for (const m of S.idx.missing || []) {
    for (const code of m.countries || []) {
      const names = ISO_NAMES[code];
      if (names) wanted.set(names[1], names[0] + ": keine nationalen Anomalien · " + m.label + " " + (STATUS_LABEL[m.status] || m.status));
    }
  }
  if (!wanted.size) return;
  S.geoPromise ??= fetch(GEOGRAPHY, { cache: "force-cache" }).then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
  S.geoPromise.then(data => {
    const features = (data.countries || []).filter(c => wanted.has(c.n) && Array.isArray(c.p))
      .map(c => ({ type: "Feature", properties: { name: c.n, tip: wanted.get(c.n) }, geometry: { type: "MultiPolygon", coordinates: c.p } }));
    if (!features.length || !S.map) return;
    S.missingLayer = L.geoJSON({ type: "FeatureCollection", features }, {
      pane: "eaMissingPane", renderer: L.svg({ pane: "eaMissingPane" }),
      style: { color: "#8a6d3b", weight: 1.4, dashArray: "6 4", fillColor: "#c9b79c", fillOpacity: .62 },
      onEachFeature: (f, layer) => layer.bindTooltip(esc(f.properties.tip), { sticky: true, className: "ea-tip" })
    }).addTo(S.map);
  }).catch(e => console.warn("Umrisse fehlender Länder nicht geladen:", e));
}

function tooltipHtml(st, row, m, iso) {
  const F = S.F;
  if (!row) return "<b>" + esc(st.name) + "</b><br>kein Wert am " + dateText(iso);
  const flags = S.flagsByIdx.get(st.i) || [];
  const lines = ["<b>" + esc(st.name) + "</b> · " + esc(countryName(st.country))];
  if (m.kind === "records") lines.push(esc(recordText(row, flags)));
  else if (m.kind === "anom") lines.push(row[F[m.anom]] === null ? "Klimamittel fehlt (zu wenige Referenzjahre)" : esc(METRICS[$("eaMetric").value].label) + ": " + esc(anom(row[F[m.anom]])));
  else lines.push(esc(m.label) + ": " + esc(temp(row[F[m.value]])));
  if (flags.length && m.kind !== "records") lines.push(esc(recordText(row, flags)));
  return lines.join("<br>");
}

function colorFor(row, m) {
  const F = S.F;
  if (m.kind === "anom") return acol(row[F[m.anom]]);
  if (m.kind === "tmax") return tcol(row[F.tx], true);
  if (m.kind === "tmean") return tmcol(row[F.tm]);
  if (m.kind === "tmin") return tcol(row[F.tn], false);
  return NA_COLOR;
}

function legend(m) {
  let items;
  if (m.kind === "anom") items = [["≤ −8 K", "#233b75"], ["−5", "#3f69a8"], ["−3", "#6f9bc3"], ["±0", "#ecebe5"], ["+3", "#dc8b62"], ["+5", "#bd5140"], ["≥ +8 K", "#7f1d2d"]];
  else if (m.kind === "tmax") items = [["< 0", "#466f9d"], ["10", "#7da6a5"], ["20", "#9dbb78"], ["30", "#e3a04e"], ["35", "#d66f43"], ["≥ 40 °C", "#7b1d2b"]];
  else if (m.kind === "tmean") items = [["< −10", "#3f4d86"], ["0", "#668bb1"], ["10", "#9abfb9"], ["15", "#d0c879"], ["20", "#e2aa58"], ["25", "#d77848"], ["≥ 30 °C", "#7f2430"]];
  else if (m.kind === "tmin") items = [["< −20", "#35275f"], ["−10", "#4f66a6"], ["0", "#79a6c7"], ["10", "#a9c9ba"], ["20", "#dfa05d"], ["≥ 25 °C", "#963342"]];
  else items = [["Warmrekord", REC_WARM], ["Kälterekord", REC_COLD], ["beides", REC_BOTH]];
  let html = items.map(x => '<span><i style="background:' + x[1] + '"></i>' + esc(x[0]) + "</span>").join("");
  if (m.kind === "anom") html += '<span><i style="background:' + NA_COLOR + ';border-style:dashed"></i>ohne Klimamittel</span>';
  html += '<span><i style="background:' + NA_COLOR + ';opacity:.4"></i>kein Wert an diesem Tag</span>';
  html += '<span><i class="sq" style="background:#c9b79c;border:1px dashed #8a6d3b"></i>Quelle fehlt (Land ohne Stationen)</span>';
  if (m.kind !== "records") html += "<span>Dicker dunkler Rand: Tagesrekord in der gewählten Richtung</span>";
  $("eaLegend").innerHTML = html;
}

/* ------------------------------------------------------------------ Darstellung */
function render(day, iso) {
  const F = S.F, m = metric(), sel = $("eaCountry").value;
  const rowsAll = day.rows;
  S.rowByIdx = new Map(rowsAll.map(r => [r[F.idx], r]));
  S.flagsByIdx = new Map();
  for (const r of rowsAll) S.flagsByIdx.set(r[F.idx], flagsFor(r, iso));
  const inSel = st => !sel || st.country === sel;
  const rows = rowsAll.filter(r => inSel(S.stations[r[F.idx]]));

  legend(m);
  S.layer.clearLayers();
  const noVal = [], noAnom = [], withVal = [], rec = [];
  const sizeByAnom = $("eaSize").checked && m.kind === "anom";
  for (const st of S.stations) {
    if (!inSel(st) || !Number.isFinite(st.lat) || !Number.isFinite(st.lon)) continue;
    const row = S.rowByIdx.get(st.i);
    const flags = S.flagsByIdx.get(st.i) || [];
    let style;
    if (!row) {
      style = { radius: 2.4, weight: .4, color: "#26313a", opacity: .3, fillColor: NA_COLOR, fillOpacity: .22 };
      noVal.push([st, row, style]);
      continue;
    }
    if (m.kind === "records") {
      style = flags.length
        ? { radius: 6, weight: 2.2, color: "#151515", opacity: .95, fillColor: recordColor(flags), fillOpacity: .92 }
        : { radius: 3, weight: .5, color: "#26313a", opacity: .4, fillColor: NA_COLOR, fillOpacity: .3 };
      (flags.length ? rec : withVal).push([st, row, style]);
      continue;
    }
    const a = row[F[m.anom]], v = row[F[m.value]];
    if (m.kind === "anom" && a === null) {
      style = { radius: 3.8, weight: 1, color: "#26313a", opacity: .75, fillColor: NA_COLOR, fillOpacity: .55, dashArray: "2 2" };
      noAnom.push([st, row, style]);
      continue;
    }
    if (m.kind !== "anom" && v === null) {
      style = { radius: 2.8, weight: .5, color: "#26313a", opacity: .4, fillColor: NA_COLOR, fillOpacity: .3 };
      noAnom.push([st, row, style]);
      continue;
    }
    const radius = sizeByAnom ? 3.5 + Math.min(7, Math.abs(Number(a)) / 15) : 5.2;
    style = { radius, weight: flags.length ? 2.2 : .8, color: flags.length ? "#151515" : "#26313a", opacity: .95, fillColor: colorFor(row, m), fillOpacity: .92 };
    (flags.length ? rec : withVal).push([st, row, style]);
  }
  withVal.sort((x, y) => Math.abs(x[1][F[m.anom]] ?? 0) - Math.abs(y[1][F[m.anom]] ?? 0));       // Extremwerte zuletzt, also oben
  for (const [st, row, style] of [...noVal, ...noAnom, ...withVal, ...rec]) {
    const mk = L.circleMarker([st.lat, st.lon], { renderer: S.renderer, ...style });
    mk.on("mouseover", () => { if (!mk.getTooltip()) mk.bindTooltip(tooltipHtml(st, row, m, iso), { sticky: true, className: "ea-tip" }); mk.openTooltip(); });
    mk.on("click", () => select(st.i, false));
    mk.addTo(S.layer);
  }

  // Kennzahlen
  const withAnom = rows.filter(r => r[F[m.anom]] !== null).length;
  const hasValue = r => r[F[m.value]] !== null;
  $("eaKpiStations").textContent = num(rows.length);
  $("eaKpiAnomaly").textContent = num(withAnom);
  $("eaKpiNoRef").textContent = num(rows.filter(r => hasValue(r) && r[F[m.anom]] === null).length);
  $("eaKpiRecords").textContent = num(rows.filter(r => (S.flagsByIdx.get(r[F.idx]) || []).length).length);

  lists(rows, m, iso);
  countryTable(rowsAll, m, iso);
  if (S.selected !== null) select(S.selected, false); else detailEmpty();
  setTimeout(() => S.map && S.map.invalidateSize(), 50);
}

function rowButton(st, color, value, sub, stack) {
  return '<button type="button" class="ea-row' + (stack ? " stack" : "") + '" data-i="' + st.i + '" style="--row-color:' + color + '"><span><b>' + esc(st.name) + "</b><small>" + esc(sub) +
    "</small></span><strong>" + esc(value) + "</strong></button>";
}
const EMPTY = '<div class="ea-empty">Keine passenden Stationen.</div>';

function lists(rows, m, iso) {
  const F = S.F, st = i => S.stations[i];
  const sub = r => countryName(st(r[F.idx]).country) + " · " + st(r[F.idx]).source.label;
  const records = rows.map(r => ({ r, f: S.flagsByIdx.get(r[F.idx]) || [] })).filter(x => x.f.length);
  const excess = (x, warm) => Math.max(0, ...x.f.filter(d => d.warm === warm).map(d => Math.abs((x.r[F[d.cur]] ?? 0) - (x.r[F[d.hi]] ?? 0))));
  const recRow = x => rowButton(st(x.r[F.idx]), recordColor(x.f), recordText(x.r, x.f), sub(x.r), true);
  if (m.kind === "records") {
    $("eaTopTitle").textContent = "Warmrekorde · größter Abstand";
    $("eaBottomTitle").textContent = "Kälterekorde · größter Abstand";
    const warm = records.filter(x => x.f.some(d => d.warm)).sort((a, b) => excess(b, true) - excess(a, true)).slice(0, 10);
    const cold = records.filter(x => x.f.some(d => !d.warm)).sort((a, b) => excess(b, false) - excess(a, false)).slice(0, 10);
    $("eaTopList").innerHTML = warm.length ? warm.map(recRow).join("") : EMPTY;
    $("eaBottomList").innerHTML = cold.length ? cold.map(recRow).join("") : EMPTY;
  } else {
    const key = m.kind === "anom" ? m.anom : m.value;
    const have = rows.filter(r => r[F[key]] !== null).map(r => ({ r, v: Number(r[F[key]]) }));
    const text = r => m.kind === "anom" ? anom(r[F[key]]) : temp(r[F[key]]);
    const color = r => colorFor(r, m);
    $("eaTopTitle").textContent = "Höchste Werte · " + m.label;
    $("eaBottomTitle").textContent = "Niedrigste Werte · " + m.label;
    const mk = x => rowButton(st(x.r[F.idx]), color(x.r), text(x.r), sub(x.r));
    $("eaTopList").innerHTML = have.length ? [...have].sort((a, b) => b.v - a.v).slice(0, 10).map(mk).join("") : EMPTY;
    $("eaBottomList").innerHTML = have.length ? [...have].sort((a, b) => a.v - b.v).slice(0, 10).map(mk).join("") : EMPTY;
  }
  const dirSel = $("eaDirection").value;
  const counts = DIRECTIONS.filter(d => dirSel === "all" || dirSel === d.key).map(d => d.label + ": " + records.filter(x => x.f.includes(d)).length);
  $("eaRecordSummary").textContent = records.length + " von " + rows.length + " Stationen · " + counts.join(" · ") +
    " · ab " + minYears(iso) + " Messjahren am exakten Kalendertag";
  const order = [...records].sort((a, b) => Math.max(excess(b, true), excess(b, false)) - Math.max(excess(a, true), excess(a, false)));
  $("eaRecordList").innerHTML = order.length ? order.slice(0, 80).map(recRow).join("") +
    (order.length > 80 ? '<div class="ea-empty">… und ' + (order.length - 80) + " weitere</div>" : "") : '<div class="ea-empty">Keine Rekorde mit diesen Einstellungen.</div>';
}

function countryTable(rowsAll, m, iso) {
  const F = S.F, body = document.querySelector("#eaCountries tbody"), sel = $("eaCountry").value;
  const byCountry = new Map();
  for (const r of rowsAll) {
    const st = S.stations[r[F.idx]];
    const c = byCountry.get(st.country) || { code: st.country, n: 0, anom: 0, sum: 0, rec: 0, sources: new Set() };
    c.n++; c.sources.add(st.source.key);
    const a = r[F[m.anom]];
    if (a !== null) { c.anom++; c.sum += Number(a); }
    if ((S.flagsByIdx.get(r[F.idx]) || []).length) c.rec++;
    byCountry.set(st.country, c);
  }
  const info = Object.fromEntries((S.idx.sources || []).map(s => [s.key, s]));
  const kind = m.kind === "anom" ? m.label : m.kind === "records" ? "Tmax-Anomalie" : "Anomalie " + m.label;
  $("eaColMean").textContent = "Ø " + kind;
  const out = [];
  for (const c of byCountry.values()) {
    const srcs = [...c.sources].map(k => info[k]).filter(Boolean);
    const latest = srcs.map(s => s.latest_date).filter(Boolean).sort().at(-1);
    const mean = c.anom ? (c.sum / c.anom) : null;
    out.push({
      name: countryName(c.code), html:
        '<tr data-cc="' + esc(c.code) + '"' + (sel === c.code ? ' class="active"' : "") + "><td>" + esc(countryName(c.code)) + "</td><td>" +
        esc(srcs.map(s => s.label).join(", ") || "–") + '</td><td><span class="badge ok">' + STATUS_LABEL.ok + '</span></td><td class="num">' + num(c.n) +
        '</td><td class="num">' + num(c.anom) + (c.anom < c.n ? ' <small title="Stationen ohne Klimamittel in dieser Referenz">(' + num(c.n - c.anom) + " ohne)</small>" : "") +
        '</td><td class="num ' + (mean === null ? "" : mean > 0 ? "warm" : mean < 0 ? "cold" : "") + '">' + (mean === null ? "–" : anom(mean)) +
        '</td><td class="num">' + num(c.rec) + "</td><td>" + dateText(latest) + "</td></tr>"
    });
  }
  for (const miss of S.idx.missing || []) {                                                       // fehlende Quellen ausdrücklich
    const codes = (miss.countries || []).includes("*") ? ["*"] : miss.countries;
    for (const code of codes) {
      const name = code === "*" ? "übriges Europa" : (ISO_NAMES[code] || [code])[0];
      out.push({
        name, html:
          '<tr class="missing"><td>' + esc(name) + "</td><td>" + esc(miss.label) + '</td><td><span class="badge ' + esc(miss.status) + '">' +
          esc(STATUS_LABEL[miss.status] || miss.status) + '</span></td><td colspan="5"><b>Fehlt:</b> keine Stationen, keine Anomalien · ' + esc(miss.message || "") + "</td></tr>"
      });
    }
  }
  out.sort((a, b) => a.name.localeCompare(b.name, "de"));
  body.innerHTML = out.map(x => x.html).join("");
}

/* ------------------------------------------------------------------ Station */
function detailEmpty() {
  $("eaDetail").innerHTML = "<h3>Station auswählen</h3><p>Eine Station in der Karte oder in einer Liste anklicken.</p>";
  S.selLayer && S.selLayer.clearLayers();
}

function select(i, pan) {
  const st = S.stations[i], F = S.F, iso = S.iso;
  if (!st) return;
  S.selected = i;
  S.selLayer.clearLayers();
  L.circleMarker([st.lat, st.lon], { renderer: S.renderer, radius: 11, weight: 3, color: "#111", fillOpacity: 0, interactive: false }).addTo(S.selLayer);
  if (pan && S.map) S.map.setView([st.lat, st.lon], Math.max(S.map.getZoom(), 6));
  const row = S.rowByIdx.get(i);
  const head = "<h3>" + esc(st.name) + "</h3><p>" + esc(countryName(st.country)) + " · " + esc(st.source.label) + " · " + (st.elev === null || st.elev === undefined ? "Höhe unbekannt" : Math.round(st.elev) + " m") + " · " + dateText(iso) + "</p>";
  if (!row) { $("eaDetail").innerHTML = head + "<p>An diesem Tag liegt für diese Station kein Wert vor.</p>"; return; }
  const noRef = k => row[F[k]] === null && row[F[k.replace("_anom", "")]] !== null ? '<small>Klimamittel fehlt in ' + esc(refLabel()) + "</small>" : "<small>Referenz " + esc(refLabel()) + "</small>";
  const cell = (label, value, extra) => "<div><span>" + label + "</span><strong>" + value + "</strong>" + (extra || "") + "</div>";
  let html = head + '<div class="ea-detail-grid">' +
    cell("Tmax", temp(row[F.tx])) + cell("Tmean (berechnet)", temp(row[F.tm]), "<small>(Tmax+Tmin)/2</small>") + cell("Tmin", temp(row[F.tn])) +
    cell("Tmax-Anomalie", anom(row[F.tx_anom]), noRef("tx_anom")) + cell("Tmean-Anomalie", anom(row[F.tm_anom]), noRef("tm_anom")) + cell("Tmin-Anomalie", anom(row[F.tn_anom]), noRef("tn_anom"));
  const need = minYears(iso);
  for (const d of DIRECTIONS) {
    const prev = row[F[d.hi]], status = row[F[d.st]], years = row[F[d.yr]] || 0, cur = row[F[d.cur]];
    const verdict = prev === null ? "kein historischer Wert" : cur === null ? "kein Messwert" : years < need ? "zu wenige Messjahre für den Filter (" + need + ")"
      : status === 1 ? "neu gebrochen" : status === 2 ? "eingestellt" : "nicht erreicht";
    const hit = prev !== null && cur !== null && years >= need && status > 0;
    html += '<div class="' + (hit ? "rec" + (d.warm ? "" : " cold") : "") + '"><span>' + d.label + " · bisher</span><strong>" + temp(prev) + "</strong><small>" + esc(verdict) + " · " + years + " Messjahre</small></div>";
  }
  $("eaDetail").innerHTML = html + "</div>";
}

/* ------------------------------------------------------------------ Methode, Datenstand */
function method() {
  const idx = S.idx, rows = [];
  const add = (k, v) => rows.push("<dt>" + esc(k) + "</dt><dd>" + v + "</dd>");
  add("Datenstand", esc(dateText(idx.data_through)) + " · letzter vorhandener Messtag " + esc(dateText(idx.latest_date_any)));
  add("Export erzeugt", esc(idx.generated_at ? new Date(idx.generated_at).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" }) : "unbekannt"));
  add("Einheiten", esc(idx.units || ""));
  add("Klimamittel", esc(idx.normals_rule?.text || ""));
  add("Referenzen", esc(idx.references.map(r => r.label).join(" · ")));
  add("Rekorde", esc(idx.record_year_rule || ""));
  add("Rekordstatus", esc(Object.entries(idx.status_codes || {}).map(([k, v]) => k + " = " + v).join(" · ")));
  add("Tmean", esc((idx.tmean?.definition || "") + " · berechnet. " + (idx.tmean?.note || "")));
  add("Fehlende Referenz", esc(idx.missing_reference || ""));
  const src = (idx.sources || []).map(s => "<li>" + esc(s.label) + ": " + esc(STATUS_LABEL[s.status] || s.status) + " · " + num(s.stations) +
    " Stationen" + (s.latest_date ? " · bis " + esc(dateText(s.latest_date)) : "") + (s.message ? " · " + esc(s.message) : "") + "</li>").join("");
  $("eaMethod").innerHTML = "<dl>" + rows.join("") + "</dl><h3>Quellen</h3><ul>" + src + "</ul>";
}

function freshness() {
  const idx = S.idx, today = new Date(), start = new Date(idx.data_through + "T00:00:00Z");
  const days = Number.isFinite(start.getTime()) ? Math.max(0, Math.floor((Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate()) - start.getTime()) / 86400000)) : null;
  const built = idx.generated_at ? new Date(idx.generated_at).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" }) : "unbekannt";
  const stale = days !== null && days >= 3;
  $("eaFresh").textContent = "Datenstand " + dateText(idx.data_through) + " · Export " + built + (stale ? " · Hinweis: Datenstand " + days + " Tage zurück." : "");
  $("eaFresh").style.color = stale ? "#9a5700" : "";
}

/* ------------------------------------------------------------------ Ablauf */
async function draw() {
  const rev = ++S.rev;
  try {
    const iso = currentIso();
    setStatus(dateText(iso) + " wird geladen …");
    const day = await loadDay(iso, refKey());
    if (rev !== S.rev) return;
    S.iso = iso;
    render(day, iso);
    const n = S.counts[iso.slice(5)] || 0, full = S.counts[S.idx.default_date.slice(5)] || 0;
    const partial = full && n < 0.5 * full ? " · Tag unvollständig: " + num(n) + " von " + num(full) + " Stationen" : "";
    const basis = metric().kind === "records"
      ? "Rekorde ab " + minYears(iso) + " Messjahren am exakten Kalendertag"
      : "Referenz " + refLabel() + " (±" + (S.idx.normals_rule?.smoothing_days ?? "?") + " Tage geglättet)";
    setStatus(metric().label + " · " + dateText(iso) + " · " + num(day.rows.length) + " Stationen · " + basis + partial);
    $("eaMapTitle").textContent = metric().label + " · " + dateText(iso);
  } catch (e) {
    if (rev !== S.rev) return;
    console.error(e);
    setStatus("Tag konnte nicht geladen werden: " + e.message, true);
  }
}

async function start(force) {
  const reload = $("eaReload");
  reload.disabled = true;
  try {
    $("eaProblem").hidden = true;
    S.base = resolveBase();
    await loadIndex();
    await loadStations();
    populateControls();
    showBanners();
    method();
    freshness();
    await initMap();
    drawMissingCountries();
    S.ready = true;
    await draw();
  } catch (e) {
    console.error(e);
    setStatus(e.message, true);
    showProblem(e.fatal ? "Europa-Anomalien sind noch nicht verfügbar" : "Die Seite konnte nicht geladen werden", e.message);
  } finally {
    reload.disabled = false;
  }
}

function bind() {
  for (const id of ["eaMetric", "eaRef", "eaDirection", "eaYears", "eaCountry", "eaDate", "eaSize"]) $(id).addEventListener("change", () => {
    if (!S.ready) return;
    if (id === "eaCountry") { S.selected = null; fitCountry(); }
    draw();
  });
  const step = delta => {
    const i = S.dates.indexOf(currentIso()), j = i + delta;
    if (i >= 0 && j >= 0 && j < S.dates.length) { $("eaDate").value = S.dates[j]; draw(); }
  };
  $("eaPrev").addEventListener("click", () => S.ready && step(-1));
  $("eaNext").addEventListener("click", () => S.ready && step(1));
  $("eaReload").addEventListener("click", () => start(true));
  document.addEventListener("click", ev => {
    const btn = ev.target.closest(".ea-row[data-i]");
    if (btn) { select(Number(btn.dataset.i), true); return; }
    const tr = ev.target.closest("#eaCountries tr[data-cc]");
    if (tr) {
      const code = tr.dataset.cc;
      $("eaCountry").value = $("eaCountry").value === code ? "" : code;
      S.selected = null; fitCountry(); draw();
    }
  });
}

function fitCountry() {
  const code = $("eaCountry").value;
  if (!S.map) return;
  const pts = S.stations.filter(s => !code || s.country === code).map(s => [s.lat, s.lon]).filter(p => Number.isFinite(p[0]) && Number.isFinite(p[1]));
  if (code && pts.length) S.map.fitBounds(pts, { padding: [30, 30], maxZoom: 8 });
  else S.map.fitBounds([[34, -12], [71, 34]]);
}

const narrow = window.matchMedia("(max-width: 820px)");
const syncControls = () => { $("eaControlsBox").open = !narrow.matches; $("eaIncompleteBox").open = !narrow.matches; };
syncControls();
narrow.addEventListener("change", syncControls);
bind();
start(false);
window.europaStationsanomalien = { state: S };                 // nur für Prüfungen in der Browserkonsole
})();
