/* Europa · Niederschlag und Schnee
   Liest den statischen Export (europe_precip_snow/): index.json, stations.json.gz, days/<YYYY-MM-DD>.json.gz,
   series/<LAND>.json.gz. Die Seite rechnet nichts nach, was die Pipeline schon geliefert hat; sie filtert, färbt,
   zählt und rankt. Fehlende Quellen und Tage werden ausdrücklich als fehlend gezeigt, nie durch eine andere Quelle ersetzt. */
(function (root) {
"use strict";

const DEFAULT_BASE = "europe_precip_snow/";
const GEOGRAPHY = "wettergefahren_basemap.json";
const JSPDF_SRC = "vendor/jspdf/4.2.1/dist/jspdf.umd.min.js";
const NA_COLOR = "#aeb6bc";
const ZERO_COLOR = "#f4f3ee";
const CACHE_MAX = 30;

// ISO-Code -> [deutscher Name, englischer Name der Umrissdatei]
const COUNTRIES = {
  DE: ["Deutschland", "Germany"], AT: ["Österreich", "Austria"], SE: ["Schweden", "Sweden"], FI: ["Finnland", "Finland"],
  CH: ["Schweiz", "Switzerland"], NO: ["Norwegen", "Norway"], FR: ["Frankreich", "France"], DK: ["Dänemark", "Denmark"], IS: ["Island", "Iceland"]
};
const STATUS_LABEL = { ok: "aktuell", stale: "veraltet (letzter Abruf)", failed: "fehlgeschlagen", planned: "geplant", nodata: "ohne Werte an diesem Tag" };

/* ------------------------------------------------------------------ Skalen */
const SNOW_COLORS = ["#d6e6f4", "#a9cbe6", "#78acd6", "#4f8cc4", "#3a68ad", "#433f93", "#3b1e66"];
const RAIN_COLORS = ["#dcefd2", "#a9dba3", "#6cc08a", "#35a08a", "#2a7fa3", "#2c58a8", "#5b3c9f", "#8e2a8a"];
const DELTA_COLORS = ["#7f3b08", "#b35806", "#e08214", "#fdb863", "#fee0b6", "#ebe9e4", "#d1e5f0", "#92c5de", "#4393c3", "#2166ac", "#053061"];
const SCALES = {
  snow: { edges: [5, 10, 20, 50, 100, 200], colors: SNOW_COLORS, first: 1, zero: "0 cm (keine Schneedecke)" },
  rr: { edges: [1, 5, 10, 20, 30, 50, 80], colors: RAIN_COLORS, first: 0.1, zero: "0 mm (trocken)" },
  rr48: { edges: [2, 10, 20, 30, 50, 80, 120], colors: RAIN_COLORS, first: 0.1, zero: "0 mm (trocken)" },
  rr7: { edges: [5, 10, 25, 50, 75, 100, 150], colors: RAIN_COLORS, first: 0.1, zero: "0 mm (trocken)" },
  rrm: { edges: [10, 25, 50, 75, 100, 150, 250], colors: RAIN_COLORS, first: 0.1, zero: "0 mm (trocken)" },
  d1: { edges: [-50, -20, -10, -5, -1, 1, 5, 10, 20, 50], colors: DELTA_COLORS, diverging: true },
  d7: { edges: [-100, -50, -20, -10, -2, 2, 10, 20, 50, 100], colors: DELTA_COLORS, diverging: true }
};

// Darstellungen. tenths: Feld in 0,1 mm. second: zweite Rangliste.
const METRICS = {
  sd: { param: "sd", field: "sd", label: "Schneehöhe", short: "Einzeltag", unit: "cm", kind: "snow", scale: "snow",
    thresholds: [10, 50, 100], second: { field: "sd_d1", dir: -1, title: "Größte Zunahme in 24 Stunden", keep: v => v > 0, note: "Eine Zunahme der Schneehöhe ist nicht automatisch Neuschnee (Verwehung, Messpegel, Setzung)." } },
  sd_d1: { param: "sd", field: "sd_d1", label: "Änderung der Schneehöhe in 24 Stunden", short: "Änderung 24 Stunden", unit: "cm", kind: "delta", scale: "d1", days: 1,
    thresholds: [10, -10], second: { field: "sd_d1", dir: 1, title: "Größte Abnahme in 24 Stunden", keep: v => v < 0 } },
  sd_d7: { param: "sd", field: "sd_d7", label: "Änderung der Schneehöhe in 7 Tagen", short: "Änderung 7 Tage", unit: "cm", kind: "delta", scale: "d7", days: 7,
    thresholds: [20, -20], second: { field: "sd_d7", dir: 1, title: "Größte Abnahme in 7 Tagen", keep: v => v < 0 } },
  rr: { param: "rr", field: "rr", label: "Niederschlag in 24 Stunden", short: "24-Stunden-Summe", unit: "mm", kind: "rain", scale: "rr", tenths: true, days: 1,
    thresholds: [10, 25, 50], second: { field: "rr7", dir: -1, title: "Höchste 7-Tage-Summe", tenths: true } },
  rr48: { param: "rr", field: "rr48", label: "Niederschlag in 48 Stunden", short: "48-Stunden-Summe", unit: "mm", kind: "rain", scale: "rr48", tenths: true, days: 2,
    thresholds: [10, 25, 50], second: { field: "rr", dir: -1, title: "Höchste 24-Stunden-Summe", tenths: true } },
  rr7: { param: "rr", field: "rr7", label: "Niederschlag in 7 Tagen", short: "7-Tage-Summe", unit: "mm", kind: "rain", scale: "rr7", tenths: true, days: 7,
    thresholds: [25, 50, 100], second: { field: "rr", dir: -1, title: "Höchste 24-Stunden-Summe", tenths: true } },
  rrm: { param: "rr", field: "rrm", label: "Niederschlag seit Monatsbeginn", short: "Monatssumme bis Tag", unit: "mm", kind: "rain", scale: "rrm", tenths: true, month: true,
    thresholds: [50, 100, 200], second: { field: "rr7", dir: -1, title: "Höchste 7-Tage-Summe", tenths: true } }
};
const PARAM_METRICS = { sd: ["sd", "sd_d1", "sd_d7"], rr: ["rr", "rr48", "rr7", "rrm"] };

/* ------------------------------------------------------------------ reine Hilfen (auch für Node-Tests) */
const finite = v => typeof v === "number" && Number.isFinite(v);
const fmtNum = (n, d = 0) => Number(n).toLocaleString("de-DE", { minimumFractionDigits: d, maximumFractionDigits: d });
const dateText = iso => iso ? new Date(iso + "T12:00:00Z").toLocaleDateString("de-DE", { timeZone: "UTC" }) : "–";
const shortDate = iso => iso ? new Date(iso + "T12:00:00Z").toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", timeZone: "UTC" }) : "–";
function addDays(iso, n) { const d = new Date(iso + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); }
const countryName = c => (COUNTRIES[c] || [c])[0];

// Wert eines Felds in Anzeigeeinheit (mm oder cm); null, wenn nicht vorhanden.
function valueOf(row, F, field, tenths) {
  const v = row[F[field]];
  return finite(v) ? (tenths ? v / 10 : v) : null;
}
function metricValue(row, F, key) { const m = METRICS[key]; return valueOf(row, F, m.field, m.tenths); }

// Klasse für Wert v. Negative Grenzen gehören zur kleineren Klasse (−1 liegt in −5…−1), positive zur größeren.
function classIndex(v, edges) {
  let i = 0;
  while (i < edges.length && (edges[i] < 0 ? v > edges[i] : v >= edges[i])) i++;
  return i;
}
function colorFor(key, v) {
  if (!finite(v)) return NA_COLOR;
  const m = METRICS[key], sc = SCALES[m.scale];
  if (!sc.diverging && v <= 0) return ZERO_COLOR;
  return sc.colors[classIndex(v, sc.edges)];
}
function legendStrip(key) {
  const m = METRICS[key], sc = SCALES[m.scale];
  const caption = m.label + " (" + m.unit + ")";
  const labels = sc.edges.map(e => (e > 0 && sc.diverging ? "+" : e < 0 ? "−" : "") + fmtNum(Math.abs(e)));
  return { caption, colors: sc.colors, labels, zero: sc.diverging ? null : { color: ZERO_COLOR, label: sc.zero }, first: sc.first };
}

// Erwartete Tage einer Monatssumme bis iso (Fensterbeginn begrenzt, falls der Monat früher anfängt).
function expectedMonthDays(iso, windowFirst) {
  const first = iso.slice(0, 8) + "01", start = windowFirst && windowFirst > first ? windowFirst : first;
  return Math.round((Date.parse(iso + "T00:00:00Z") - Date.parse(start + "T00:00:00Z")) / 864e5) + 1;
}
const monthComplete = (row, F, iso, windowFirst) => row[F.rrm_n] >= expectedMonthDays(iso, windowFirst);

// Messfenster als Text, Datum = Beginn des 24-Stunden-Fensters (Niederschlag) bzw. Morgentermin (Schnee).
function windowText(key, iso) {
  const m = METRICS[key];
  if (m.param === "sd") {
    if (m.kind === "snow") return "Schneehöhe am Morgen des " + dateText(iso) + " (um 06 UTC)";
    return "Schneehöhe am " + dateText(iso) + " minus Schneehöhe am " + dateText(addDays(iso, -m.days)) + " (jeweils Morgentermin)";
  }
  const end = addDays(iso, 1);
  const start = m.month ? iso.slice(0, 8) + "01" : addDays(iso, -(m.days - 1));
  return "Niederschlag vom " + dateText(start) + ", 06 UTC, bis " + dateText(end) + ", 06 UTC";
}

// Kennzahlen eines Landes bzw. einer Auswahl. rows: Tageszeilen, st: Stationsliste.
function stats(rows, F, st, key, opt = {}) {
  const m = METRICS[key];
  const out = { n: 0, wet: 0, max: null, maxSt: null, min: null, minSt: null, sum: 0, th: m.thresholds.map(() => 0), incomplete: 0, provisional: 0 };
  for (const r of rows) {
    const v = metricValue(r, F, key);
    if (v === null) continue;
    if (m.month && opt.iso && !monthComplete(r, F, opt.iso, opt.windowFirst)) { out.incomplete++; continue; }
    const s = st[r[F.idx]];
    out.n++; out.sum += v;
    if (r[F[m.param + "_f"]] & 2) out.provisional++;
    if (m.kind === "snow" ? v >= 1 : m.kind === "rain" ? v >= 0.1 : false) out.wet++;
    if (out.max === null || v > out.max) { out.max = v; out.maxSt = s; }
    if (out.min === null || v < out.min) { out.min = v; out.minSt = s; }
    m.thresholds.forEach((t, i) => { if (t >= 0 ? v >= t : v <= t) out.th[i]++; });
  }
  out.mean = out.n ? out.sum / out.n : null;
  out.share = out.n ? out.wet / out.n : null;
  return out;
}

function fmtValue(key, v, signed) {
  if (!finite(v)) return "–";
  const m = METRICS[key] || { unit: "", tenths: false };
  const d = m.unit === "mm" ? 1 : 0;
  return (signed && v > 0 ? "+" : v < 0 ? "−" : "") + fmtNum(Math.abs(v), d) + " " + m.unit;
}

/* ------------------------------------------------------------------ Diagramm-Modelle (rein, testbar) */
function niceTicks(lo, hi, n = 5) {
  if (!(hi > lo)) hi = lo + 1;
  const raw = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p, out = [];
  for (let v = Math.floor(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(+v.toFixed(10));
  if (out[out.length - 1] < hi) out.push(+(out[out.length - 1] + step).toFixed(10));
  return out;
}
// Linienzug mit Lücken bei fehlenden Werten
function pathWithGaps(xs, ys) {
  let d = "", open = false;
  xs.forEach((x, i) => {
    const y = ys[i];
    if (y === null || y === undefined) { open = false; return; }
    d += (open ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1);
    open = true;
  });
  return d;
}
// Modell für Schneehöhe (Linie) oder Niederschlag (Balken + kumulierte Summe ab Beginn des Ausschnitts)
function chartModel(kind, dates, vals, selIso, W = 760, H = 250) {
  const fr = { x0: 48, x1: W - (kind === "rr" ? 54 : 16), y0: 26, y1: H - 30 };
  const n = dates.length, have = vals.filter(finite);
  if (!n || !have.length) return { empty: true, fr, W, H };
  const step = (fr.x1 - fr.x0) / n, xc = i => fr.x0 + step * (i + .5);
  const maxV = Math.max(kind === "rr" ? 1 : 5, ...have), ticks = niceTicks(0, maxV, 4), top = ticks[ticks.length - 1];
  const y = v => fr.y1 - (v / top) * (fr.y1 - fr.y0);
  const missing = [], model = { kind, W, H, fr, ticks: ticks.map(v => ({ v, y: y(v) })), n, step };
  vals.forEach((v, i) => { if (!finite(v)) missing.push({ x: fr.x0 + step * i, w: step }); });
  model.missing = missing;
  const sel = dates.indexOf(selIso);
  model.sel = sel >= 0 ? xc(sel) : null;
  const every = Math.max(1, Math.ceil(n / 8));
  model.xLabels = dates.map((d, i) => ({ i, d, x: xc(i) })).filter(o => o.i % every === 0 || o.i === n - 1);
  if (kind === "rr") {
    const bw = Math.max(1, step * .78);
    model.bars = vals.map((v, i) => finite(v) && v > 0 ? { x: xc(i) - bw / 2, y: y(v), w: bw, h: fr.y1 - y(v), v, d: dates[i] } : null).filter(Boolean);
    let acc = 0;
    const cum = vals.map(v => (acc += finite(v) ? v : 0));
    const cTicks = niceTicks(0, Math.max(1, acc), 4), cTop = cTicks[cTicks.length - 1];
    const cy = v => fr.y1 - (v / cTop) * (fr.y1 - fr.y0);
    model.cum = { total: acc, d: pathWithGaps(dates.map((_, i) => xc(i)), cum.map(cy)), ticks: cTicks.map(v => ({ v, y: cy(v) })) };
  } else {
    const xs = dates.map((_, i) => xc(i)), ys = vals.map(v => finite(v) ? y(v) : null);
    model.line = pathWithGaps(xs, ys);
    // Fläche je zusammenhängendem Abschnitt
    const areas = []; let seg = [];
    ys.forEach((yy, i) => { if (yy === null) { if (seg.length) areas.push(seg); seg = []; } else seg.push([xs[i], yy]); });
    if (seg.length) areas.push(seg);
    model.areas = areas.map(s => "M" + s[0][0].toFixed(1) + " " + fr.y1 + s.map(([a, b]) => "L" + a.toFixed(1) + " " + b.toFixed(1)).join("") + "L" + s[s.length - 1][0].toFixed(1) + " " + fr.y1 + "Z");
    model.dots = ys.map((yy, i) => (yy !== null && (i === 0 || ys[i - 1] === null) && (i === n - 1 || ys[i + 1] === null)) ? { x: xs[i], y: yy } : null).filter(Boolean);
  }
  return model;
}
const escXml = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
function chartSvg(model, label, unit) {
  if (model.empty) return "";
  const { W, H, fr } = model, p = [];
  p.push('<svg class="ps-svg" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + escXml(label) + '">');
  for (const m of model.missing) p.push('<rect class="ps-missing" x="' + m.x.toFixed(1) + '" y="' + fr.y0 + '" width="' + Math.max(1, m.w).toFixed(1) + '" height="' + (fr.y1 - fr.y0) + '"/>');
  for (const t of model.ticks) p.push('<line class="ps-grid" x1="' + fr.x0 + '" x2="' + fr.x1 + '" y1="' + t.y.toFixed(1) + '" y2="' + t.y.toFixed(1) + '"/><text class="ps-tick" x="' + (fr.x0 - 6) + '" y="' + (t.y + 4).toFixed(1) + '" text-anchor="end">' + fmtNum(t.v) + "</text>");
  p.push('<text class="ps-tick" x="' + (fr.x0 - 6) + '" y="' + (fr.y0 - 12) + '" text-anchor="end">' + escXml(unit) + "</text>");
  if (model.bars) for (const b of model.bars) p.push('<rect class="ps-bar" x="' + b.x.toFixed(1) + '" y="' + b.y.toFixed(1) + '" width="' + b.w.toFixed(1) + '" height="' + Math.max(.5, b.h).toFixed(1) + '"><title>' + escXml(dateText(b.d) + ": " + fmtNum(b.v, 1) + " mm") + "</title></rect>");
  if (model.areas) for (const a of model.areas) p.push('<path class="ps-area" d="' + a + '"/>');
  if (model.line) p.push('<path class="ps-line" d="' + model.line + '"/>');
  if (model.dots) for (const d of model.dots) p.push('<circle class="ps-dot" cx="' + d.x.toFixed(1) + '" cy="' + d.y.toFixed(1) + '" r="2.6"/>');
  if (model.cum) {
    p.push('<path class="ps-cum" d="' + model.cum.d + '"/>');
    for (const t of model.cum.ticks) p.push('<text class="ps-tick" x="' + (fr.x1 + 6) + '" y="' + (t.y + 4).toFixed(1) + '">' + fmtNum(t.v) + "</text>");
    p.push('<text class="ps-tick" x="' + (fr.x1 + 6) + '" y="' + (fr.y0 - 12) + '">Σ mm</text>');
  }
  if (model.sel !== null) p.push('<line class="ps-selday" x1="' + model.sel.toFixed(1) + '" x2="' + model.sel.toFixed(1) + '" y1="' + fr.y0 + '" y2="' + fr.y1 + '"/>');
  p.push('<line class="ps-axis" x1="' + fr.x0 + '" x2="' + fr.x1 + '" y1="' + fr.y1 + '" y2="' + fr.y1 + '"/>');
  for (const l of model.xLabels) p.push('<text class="ps-tick" x="' + l.x.toFixed(1) + '" y="' + (fr.y1 + 16) + '" text-anchor="middle">' + escXml(shortDate(l.d)) + "</text>");
  p.push("</svg>");
  return p.join("");
}

const API = { METRICS, SCALES, PARAM_METRICS, classIndex, colorFor, legendStrip, expectedMonthDays, monthComplete, windowText, stats, fmtValue, valueOf, metricValue, addDays, niceTicks, pathWithGaps, chartModel, chartSvg };
if (typeof module !== "undefined" && module.exports) { module.exports = API; return; }

/* ================================================================== Browser */
const $ = id => document.getElementById(id);
const esc = escXml;
const num = n => Number(n).toLocaleString("de-DE");

const S = {
  base: DEFAULT_BASE, idx: null, F: null, stations: [], sources: new Map(), cache: new Map(), series: new Map(),
  map: null, renderer: null, layer: null, selLayer: null, missingLayer: null, missingKey: null, geoPromise: null,
  rev: 0, view: null, selected: null, ready: false, pdfPromise: null, metricByParam: { sd: "sd", rr: "rr" }, chartDays: 60
};
const param = () => document.querySelector('input[name="psParam"]:checked').value;
const metricKey = () => $("psMetric").value || S.metricByParam[param()];
const isSample = () => S.idx?.synthetic === true;

function resolveBase() {
  const raw = new URLSearchParams(location.search).get("data");
  if (raw === null || raw === "") return DEFAULT_BASE;
  if (!/^[A-Za-z0-9_\-./]+$/.test(raw) || raw.includes("..") || raw.startsWith("/") || raw.includes("//")) throw new Error("Der Parameter data enthält kein zulässiges relatives Verzeichnis.");
  return raw.endsWith("/") ? raw : raw + "/";
}
async function gunzipJson(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error("HTTP " + r.status + " für " + url);
  const bytes = new Uint8Array(await r.arrayBuffer());
  if (bytes[0] === 31 && bytes[1] === 139) {
    if (!window.DecompressionStream) throw new Error("Der Browser unterstützt keine gzip-Entpackung (DecompressionStream).");
    return JSON.parse(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).text());
  }
  return JSON.parse(new TextDecoder().decode(bytes));
}
function cached(key, url) {
  if (S.cache.has(key)) { const p = S.cache.get(key); S.cache.delete(key); S.cache.set(key, p); return p; }
  const p = gunzipJson(url).catch(e => { S.cache.delete(key); throw e; });
  S.cache.set(key, p);
  while (S.cache.size > CACHE_MAX) S.cache.delete(S.cache.keys().next().value);
  return p;
}

async function loadIndex() {
  const r = await fetch(S.base + "index.json?v=" + Date.now(), { cache: "no-store" });
  if (r.status === 404) throw Object.assign(new Error("Der Export ist noch nicht veröffentlicht: " + S.base + "index.json wurde nicht gefunden. Der Workflow „Update Europe precipitation and snow“ erzeugt ihn."), { fatal: true });
  if (!r.ok) throw new Error("HTTP " + r.status + " für index.json");
  const idx = await r.json();
  if (idx.payload_version !== 1) throw new Error("Unbekannte Exportversion " + idx.payload_version + ".");
  S.idx = idx;
  S.F = Object.fromEntries(idx.fields.map((k, i) => [k, i]));
  S.sources = new Map((idx.sources || []).map(s => [s.key, s]));
  const st = await gunzipJson(S.base + "stations.json.gz?v=" + encodeURIComponent(idx.stations_id));
  if (st.stations_id !== idx.stations_id) throw new Error("Stationsverzeichnis passt nicht zum Index.");
  const f = Object.fromEntries(st.fields.map((k, i) => [k, i]));
  S.stations = st.stations.map((r, i) => ({ i, id: r[f.id], name: r[f.name], country: r[f.country], source: r[f.source], lat: r[f.lat], lon: r[f.lon], elev: r[f.elev], net: r[f.net] }));
}
const loadDay = iso => cached("d|" + iso, S.base + "days/" + iso + ".json.gz?v=" + encodeURIComponent(S.idx.generated_at));
function loadSeries(cc) {
  if (!S.series.has(cc)) S.series.set(cc, gunzipJson(S.base + "series/" + cc + ".json.gz?v=" + encodeURIComponent(S.idx.generated_at)).catch(e => { S.series.delete(cc); throw e; }));
  return S.series.get(cc);
}

/* ------------------------------------------------------------------ Bedienelemente */
function fillMetrics() {
  const p = param(), sel = $("psMetric");
  sel.replaceChildren(...PARAM_METRICS[p].map(k => new Option(METRICS[k].short, k)));
  sel.value = S.metricByParam[p];
  $("psZeroLabel").textContent = p === "sd" ? "Stationen ohne Schneedecke zeigen" : "Trockene Stationen (0 mm) zeigen";
}
function populate() {
  const idx = S.idx;
  const present = idx.countries || [];
  $("psCountry").replaceChildren(new Option("Ganz Europa", ""), ...present.map(c => new Option(countryName(c), c)));
  $("psDate").min = idx.dates[0] || ""; $("psDate").max = idx.dates[idx.dates.length - 1] || "";
  $("psDate").value = idx.default_date[param()] || idx.dates[idx.dates.length - 1] || "";
  $("psLatest").disabled = $("psComplete").disabled = false;
  fillMetrics();
  $("psSampleBanner").hidden = !isSample();
}
function col() { return param() === "sd" ? 1 : 0; }
function nearestDate(iso) {
  const d = S.idx.dates;
  if (d.includes(iso)) return iso;
  const earlier = d.filter(x => x <= iso);
  return earlier.length ? earlier[earlier.length - 1] : d[0];
}

function freshness() {
  const idx = S.idx, srcs = idx.sources || [];
  const gen = idx.generated_at ? new Date(idx.generated_at).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" }) : "unbekannt";
  $("psFresh").textContent = "Export vom " + gen + " · " + num(idx.station_count) + " Stationen · Fenster " + dateText(idx.window.first) + " bis " + dateText(idx.window.last);
  const FR = window.DashboardFreshness;
  if (!FR) { $("psIncomplete").hidden = true; return; }
  // Ampel je Quelle und Messgröße, gemessen am jüngsten veröffentlichten Tag (nicht am Erfolg des Abrufs)
  S.fresh = FR.precipEntries(idx, FR.todayUtc());
  const live = S.fresh.filter(e => e.fetch !== "planned"), bad = live.filter(e => e.level !== "green");
  $("psIncomplete").hidden = !bad.length;
  $("psIncompleteSummary").textContent = "Quellen × Messgrößen: " + FR.summaryText(live) + ".";
  $("psIncompleteList").innerHTML = bad.sort((a, b) => FR.LEVELS[a.level].rank - FR.LEVELS[b.level].rank || (b.lag ?? 1e9) - (a.lag ?? 1e9))
    .map(e => "<li>" + FR.badge(e) + "<strong>" + esc(srcLabel(e)) + "</strong><span>" + esc(FR.PARAMS[e.param]) +
      (e.latest ? " · bis " + esc(dateText(e.latest)) + " · " + esc(FR.lagText(e)) : "") + (e.notes.length ? " · " + esc(e.notes.join(" · ")) : "") + "</span></li>").join("");
}
const srcLabel = e => (S.sources.get(e.key) || {}).label + " (" + e.countries.map(countryName).join(", ") + ")";
function freshFor(key, p) { return (S.fresh || []).find(e => e.key === key && e.param === p) || null; }
async function allFreshness() {
  const FR = window.DashboardFreshness, box = $("psAllFresh");
  if (!FR) { box.innerHTML = '<p class="ea-note">Die Ampel (dashboard_freshness.js) wurde nicht geladen.</p>'; return; }
  let anomaly = null, note = "";
  try {
    const r = await fetch("europe_anomaly/index.json?v=" + Date.now(), { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    anomaly = await r.json();
  } catch (e) { note = '<p class="ea-note">Temperaturquellen nicht geladen (' + esc(e.message) + ").</p>"; }
  const rows = FR.matrix(anomaly, S.idx, FR.todayUtc());
  const all = rows.flatMap(r => [r.t, r.rr, r.sd]).filter(e => e.key);
  box.innerHTML = FR.legendHtml() + note + '<p class="ea-note"><strong>Temperatur:</strong> ' + esc(FR.summaryText(all.filter(e => e.param === "t"))) +
    " · <strong>Niederschlag:</strong> " + esc(FR.summaryText(all.filter(e => e.param === "rr" && e.fetch !== "planned"))) +
    " · <strong>Schneehöhe:</strong> " + esc(FR.summaryText(all.filter(e => e.param === "sd" && e.fetch !== "planned"))) + "</p>" + FR.matrixHtml(rows, { highlight: $("psCountry").value });
}

/* ------------------------------------------------------------------ Karte */
async function initMap() {
  if (S.map) return;
  if (!window.ensureEuropeStationLeaflet) throw new Error("Die Kartenhilfe (europe_station_basemap.js) wurde nicht geladen.");
  await window.ensureEuropeStationLeaflet();
  S.map = L.map("psMap", { preferCanvas: true, minZoom: 3, maxZoom: 12, zoomSnap: .5 });
  S.map.fitBounds([[44.5, 3], [71.3, 32]]);
  window.attachEuropeStationBasemap?.(S.map);
  S.renderer = L.canvas({ padding: .4 });
  S.layer = L.layerGroup().addTo(S.map);
  S.selLayer = L.layerGroup().addTo(S.map);
  S.map.createPane("psMissingPane").style.zIndex = "360";
}
function geography() {
  S.geoPromise ??= fetch(GEOGRAPHY, { cache: "force-cache" }).then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); }).catch(e => { S.geoPromise = null; throw e; });
  return S.geoPromise;
}
// Länder ohne Werte: fehlgeschlagene, geplante und an diesem Tag stumme Quellen
function gapCountries(rowsAll, key) {
  const F = S.F, m = METRICS[key], have = new Set(), out = new Map();
  for (const r of rowsAll) if (r[F[m.param]] !== null) have.add(S.stations[r[F.idx]].country);
  for (const s of S.idx.sources || []) for (const c of s.countries) {
    if (have.has(c)) continue;
    const why = s.status === "failed" ? "Quelle fehlgeschlagen" : "keine " + (m.param === "sd" ? "Schneehöhen" : "Niederschlagswerte") + " an diesem Tag";
    out.set(c, { code: c, label: s.label, status: s.status === "failed" ? "failed" : "nodata", text: countryName(c) + ": " + why + " · " + s.label + " (" + (STATUS_LABEL[s.status] || s.status) + ")" });
  }
  for (const p of S.idx.planned || []) for (const c of p.countries) if (!out.has(c)) out.set(c, { code: c, label: p.label, status: "planned", text: countryName(c) + ": " + p.label + " ist geplant, noch nicht angebunden" });
  return out;
}
function drawGaps(gaps) {
  const key = JSON.stringify([...gaps.keys()].sort());
  if (key === S.missingKey) return;
  S.missingKey = key;
  if (S.missingLayer) { S.map.removeLayer(S.missingLayer); S.missingLayer = null; }
  if (!gaps.size) return;
  const byGeo = new Map([...gaps.values()].map(g => [(COUNTRIES[g.code] || [])[1], g]));
  geography().then(data => {
    if (key !== S.missingKey) return;
    const features = (data.countries || []).filter(c => byGeo.has(c.n) && Array.isArray(c.p)).map(c => ({ type: "Feature", properties: byGeo.get(c.n), geometry: { type: "MultiPolygon", coordinates: c.p } }));
    S.missingLayer = L.geoJSON({ type: "FeatureCollection", features }, {
      pane: "psMissingPane", renderer: L.svg({ pane: "psMissingPane" }),
      style: f => f.properties.status === "planned" ? { color: "#7d8a96", weight: 1.2, dashArray: "3 4", fillColor: "#c9d0d6", fillOpacity: .45 } : { color: "#8a6d3b", weight: 1.4, dashArray: "6 4", fillColor: "#c9b79c", fillOpacity: .6 },
      onEachFeature: (f, layer) => layer.bindTooltip(esc(f.properties.text), { sticky: true, className: "ea-tip" })
    }).addTo(S.map);
  }).catch(e => console.warn("Länderumrisse nicht geladen:", e));
}

function legend(key, gaps) {
  const g = legendStrip(key), sc = SCALES[METRICS[key].scale];
  let html = '<div class="ea-strip"><div class="ea-strip-cap">' + esc(g.caption) + '</div><div class="ea-strip-bar">' + g.colors.map(c => '<div style="background:' + c + '"></div>').join("") +
    '</div><div class="ea-strip-ticks">' + g.labels.map((t, j) => '<b style="left:' + ((j + 1) / g.colors.length * 100).toFixed(2) + '%">' + esc(t) + "</b>").join("") + "</div></div>";
  if (g.zero) html += '<span><i style="background:' + g.zero.color + '"></i>' + esc(g.zero.label) + "</span>";
  if (!sc.diverging) html += '<span>erste Klasse ab ' + esc(fmtNum(g.first, g.first < 1 ? 1 : 0)) + " " + METRICS[key].unit + "</span>";
  if (METRICS[key].month) html += '<span><i style="background:' + NA_COLOR + ';border-style:dashed"></i>Monat unvollständig (nicht gerankt)</span>';
  if ([...gaps.values()].some(x => x.status !== "planned")) html += '<span><i class="sq" style="background:#c9b79c;border-color:#8a6d3b;border-style:dashed"></i>ohne Werte bzw. Quelle fehlgeschlagen</span>';
  if ([...gaps.values()].some(x => x.status === "planned")) html += '<span><i class="sq" style="background:#c9d0d6;border-color:#7d8a96;border-style:dashed"></i>Quelle geplant</span>';
  if (METRICS[key].kind === "delta") html += "<span>Zunahme ist nicht gleich Neuschnee.</span>";
  $("psLegend").innerHTML = html;
}

function tooltip(st, row, key) {
  const F = S.F, m = METRICS[key], v = metricValue(row, F, key);
  const lines = ["<b>" + esc(st.name) + "</b> · " + esc(countryName(st.country)) + (st.elev !== null && st.elev !== undefined ? " · " + num(st.elev) + " m" : "")];
  lines.push(esc(m.label) + ": " + esc(fmtValue(key, v, m.kind === "delta")) + (m.month ? " (" + row[F.rrm_n] + " Tage)" : ""));
  if (row[F[m.param + "_f"]] & 2) lines.push("vorläufiger Wert");
  return lines.join("<br>");
}

function render(day, iso) {
  const F = S.F, key = metricKey(), m = METRICS[key], cc = $("psCountry").value, showZero = $("psZero").checked;
  const rowsAll = day.rows, rows = rowsAll.filter(r => !cc || S.stations[r[F.idx]].country === cc);
  const opt = { iso, windowFirst: S.idx.window.first };
  const gaps = gapCountries(rowsAll, key);
  legend(key, gaps);
  drawGaps(gaps);
  S.layer.clearLayers();
  const drawn = [], ranked = [];
  let hiddenZero = 0, incomplete = 0;
  for (const r of rows) {
    const st = S.stations[r[F.idx]], v = metricValue(r, F, key);
    if (v === null || !finite(st.lat) || !finite(st.lon)) continue;
    let style;
    if (m.month && !monthComplete(r, F, iso, opt.windowFirst)) {
      incomplete++;
      style = { radius: 3, weight: .8, color: "#26313a", opacity: .6, fillColor: NA_COLOR, fillOpacity: .45, dashArray: "2 2" };
    } else if (m.kind !== "delta" && v <= 0) {
      if (!showZero) { hiddenZero++; continue; }
      style = { radius: 2.6, weight: .6, color: "#5b6670", opacity: .55, fillColor: ZERO_COLOR, fillOpacity: .8 };
      ranked.push([st, r, v]);
    } else {
      const strong = m.kind === "delta" ? Math.abs(v) >= 1 : true;
      style = { radius: strong ? 5 : 3, weight: .8, color: "#26313a", opacity: .9, fillColor: colorFor(key, v), fillOpacity: .93 };
      ranked.push([st, r, v]);
    }
    drawn.push([st, r, style, v]);
  }
  drawn.sort((a, b) => Math.abs(a[3]) - Math.abs(b[3]));
  for (const [st, r, style] of drawn) {
    const mk = L.circleMarker([st.lat, st.lon], { renderer: S.renderer, ...style });
    mk.on("mouseover", () => { if (!mk.getTooltip()) mk.bindTooltip(tooltip(st, r, key), { sticky: true, className: "ea-tip" }); mk.openTooltip(); });
    mk.on("click", () => select(st.i));
    mk.addTo(S.layer);
  }
  const s = stats(rows, F, S.stations, key, opt);
  S.view = { key, iso, rows, rowsAll, drawn, ranked, stats: s, gaps, hiddenZero, incomplete, cc };
  kpis(s, key);
  lists(ranked, rows, key, iso);
  countryTable(rowsAll, key, iso, gaps);
  summary(s, rows, key, iso, gaps);
  $("psWindow").innerHTML = "<b>Messfenster</b>" + esc(windowText(key, iso)) + "<small>" + esc(windowNote(key)) + "</small>";
  if (S.selected !== null) select(S.selected, true); else detailEmpty();
  return s;
}
function windowNote(key) {
  const m = METRICS[key];
  if (m.param === "sd") return "Morgentermin je Land: DWD 05:50 UTC, alle anderen Dienste um 06 UTC.";
  return "Datum = Beginn des 24-Stunden-Fensters. DWD 05:50–05:50 UTC, GeoSphere 06:01–06:00 UTC, SMHI, FMI, MET Norway und MeteoSchweiz 06–06 UTC (MET Norway datiert auf das Fensterende und ist umgerechnet)." + (m.month ? " Gerankt werden nur Stationen mit allen Tagen des Monats bis zum gewählten Tag." : m.days > 1 ? " Summen nur, wenn alle Einzeltage vorliegen." : "");
}

function kpis(s, key) {
  const m = METRICS[key], set = (id, label, value, small) => { $(id + "l").textContent = label; $(id).textContent = value; const sm = $(id + "s"); if (sm) sm.textContent = small || ""; };
  const where = st => st ? st.name + " (" + countryName(st.country) + (st.elev !== null && st.elev !== undefined ? ", " + num(st.elev) + " m" : "") + ")" : "";
  if (m.kind === "snow") {
    set("psK1", "Maximale Schneehöhe", fmtValue(key, s.max), where(s.maxSt));
    set("psK2", "Stationen mit Schneedecke", s.share === null ? "–" : fmtNum(s.share * 100) + " %", s.n ? num(s.wet) + " von " + num(s.n) + " (≥ 1 cm)" : "");
    set("psK3", "Stationen mit Wert", num(s.n));
    set("psK4", "≥ 10 · ≥ 50 · ≥ 100 cm", s.th.map(num).join(" · "), "Stationen");
  } else if (m.kind === "delta") {
    set("psK1", "Größte Zunahme", s.max !== null && s.max > 0 ? fmtValue(key, s.max, true) : "–", s.max > 0 ? where(s.maxSt) : "");
    set("psK2", "Größte Abnahme", s.min !== null && s.min < 0 ? fmtValue(key, s.min, true) : "–", s.min < 0 ? where(s.minSt) : "");
    set("psK3", "Stationen mit beiden Werten", num(s.n));
    set("psK4", "Zunahme ≥ " + m.thresholds[0] + " · Abnahme ≥ " + Math.abs(m.thresholds[1]) + " cm", s.th.map(num).join(" · "), "Stationen");
  } else {
    set("psK1", "Höchste " + m.short, fmtValue(key, s.max), where(s.maxSt));
    set("psK2", "Stationen mit Niederschlag", s.share === null ? "–" : fmtNum(s.share * 100) + " %", s.n ? num(s.wet) + " von " + num(s.n) + " (≥ 0,1 mm)" : "");
    set("psK3", "Stationen mit Wert", num(s.n));
    set("psK4", m.thresholds.map(t => "≥ " + t).join(" · ") + " mm", s.th.map(num).join(" · "), "Stationen" + (s.incomplete ? " · " + num(s.incomplete) + " mit unvollständigem Monat nicht gezählt" : ""));
  }
}

function rowButton(st, color, value, sub) {
  return '<button type="button" class="ea-row" data-i="' + st.i + '" style="--row-color:' + color + '"><span><b>' + esc(st.name) + "</b><small>" + esc(sub) + "</small></span><strong>" + esc(value) + "</strong></button>";
}
const EMPTY = '<div class="ea-empty">Keine passenden Stationen.</div>';
function lists(ranked, rows, key, iso) {
  const F = S.F, m = METRICS[key], n = Number($("psRank").value) || 25;
  const sub = st => countryName(st.country) + (st.elev !== null && st.elev !== undefined ? " · " + num(st.elev) + " m" : "");
  const top = ranked.filter(x => m.kind === "delta" ? x[2] > 0 : x[2] > 0).sort((a, b) => b[2] - a[2]).slice(0, n);
  $("psTopTitle").textContent = m.kind === "delta" ? "Größte Zunahme · " + m.short : "Höchste Werte · " + m.label;
  $("psTopList").innerHTML = top.map(([st, , v]) => rowButton(st, colorFor(key, v), fmtValue(key, v, m.kind === "delta"), sub(st))).join("") || EMPTY;
  const sc = m.second, out = [];
  for (const r of rows) {
    const v = valueOf(r, F, sc.field, sc.tenths);
    if (v === null || (sc.keep && !sc.keep(v)) || (!sc.keep && v <= 0)) continue;
    if (sc.field === "rrm" && !monthComplete(r, F, iso, S.idx.window.first)) continue;
    out.push([S.stations[r[F.idx]], v]);
  }
  out.sort((a, b) => sc.dir < 0 ? b[1] - a[1] : a[1] - b[1]);
  const secondKey = Object.keys(METRICS).find(k => METRICS[k].field === sc.field) || key;
  $("psSecondTitle").textContent = sc.title;
  $("psSecondList").innerHTML = (sc.note ? '<p class="ea-note" style="margin:0 0 6px">' + esc(sc.note) + "</p>" : "") +
    (out.slice(0, n).map(([st, v]) => rowButton(st, colorFor(secondKey, v), fmtValue(secondKey, v, METRICS[secondKey].kind === "delta"), sub(st))).join("") || EMPTY);
}

function countryRows(rowsAll, key, iso, gaps) {
  const F = S.F, by = new Map();
  for (const r of rowsAll) { const c = S.stations[r[F.idx]].country; (by.get(c) || by.set(c, []).get(c)).push(r); }
  const srcOf = c => (S.idx.sources || []).find(s => s.countries.includes(c));
  const present = [...by.entries()].map(([c, rows]) => {
    const s = stats(rows, F, S.stations, key, { iso, windowFirst: S.idx.window.first }), src = srcOf(c);
    return { code: c, name: countryName(c), src, s, latest: src ? src[METRICS[key].param === "sd" ? "latest_sd" : "latest_rr"] : null };
  }).filter(x => x.s.n || x.s.incomplete);
  present.sort((a, b) => (b.s.max ?? -1e9) - (a.s.max ?? -1e9));
  const missing = [...gaps.values()].filter(g => !present.some(p => p.code === g.code)).sort((a, b) => countryName(a.code).localeCompare(countryName(b.code), "de"));
  return { present, missing };
}
function countryTable(rowsAll, key, iso, gaps) {
  const m = METRICS[key], { present, missing } = countryRows(rowsAll, key, iso, gaps), cc = $("psCountry").value;
  const thHead = m.kind === "delta" ? ["Zunahme ≥ " + m.thresholds[0] + " cm", "Abnahme ≥ " + Math.abs(m.thresholds[1]) + " cm"] : m.thresholds.map(t => "≥ " + t + " " + m.unit);
  const share = m.kind === "snow" ? "mit Schneedecke" : m.kind === "rain" ? "mit Niederschlag" : null;
  const head = ["Land", "Quelle", "Aktualität", "Stationen", ...(share ? [share] : []), m.kind === "delta" ? "Größte Zunahme" : "Höchster Wert", m.kind === "delta" ? "Größte Abnahme" : "Mittel der Stationen", ...thHead, "Datenstand"];
  $("psCountries").tHead.innerHTML = "<tr>" + head.map((h, i) => '<th scope="col"' + (i >= 3 && i < head.length - 1 ? ' class="num"' : "") + ">" + esc(h) + "</th>").join("") + "</tr>";
  const cell = (v, sub) => '<td class="num">' + esc(v) + (sub ? "<small>" + esc(sub) + "</small>" : "") + "</td>";
  const html = present.map(p => {
    const s = p.s, fe = p.src ? freshFor(p.src.key, m.param) : null;
    const status = fe ? window.DashboardFreshness.badge(fe) + "<small>" + esc(window.DashboardFreshness.lagText(fe)) + (fe.fetch === "stale" ? " · letzter erfolgreicher Abruf" : "") + "</small>" : "–";
    return '<tr data-cc="' + p.code + '"' + (cc === p.code ? ' class="active"' : "") + "><td>" + esc(p.name) + "</td><td>" + esc(p.src ? p.src.label : "–") + '</td><td class="fr-cell">' + status + "</td>" +
      cell(num(s.n), s.incomplete ? num(s.incomplete) + " Monat unvollständig" : s.provisional ? num(s.provisional) + " vorläufig" : "") +
      (share ? cell(s.share === null ? "–" : fmtNum(s.share * 100) + " %", num(s.wet)) : "") +
      (m.kind === "delta" ? cell(s.max > 0 ? fmtValue(key, s.max, true) : "–", s.max > 0 ? s.maxSt.name : "") + cell(s.min < 0 ? fmtValue(key, s.min, true) : "–", s.min < 0 ? s.minSt.name : "")
        : cell(fmtValue(key, s.max), s.maxSt ? s.maxSt.name : "") + cell(s.mean === null ? "–" : fmtValue(key, s.mean))) +
      s.th.map(x => cell(num(x))).join("") + "<td>" + esc(dateText(p.latest)) + "</td></tr>";
  }).join("") + missing.map(g => '<tr class="missing"><td>' + esc(countryName(g.code)) + "</td><td>" + esc(g.label) + '</td><td><span class="badge ' + (g.status === "planned" ? "planned" : g.status === "failed" ? "failed" : "nodata") + '">' + esc(STATUS_LABEL[g.status] || g.status) + '</span></td><td colspan="' + (head.length - 3) + '">' + esc(g.text) + "</td></tr>").join("");
  $("psCountries").tBodies[0].innerHTML = html || '<tr><td colspan="' + head.length + '">Keine Werte an diesem Tag.</td></tr>';
  S.view.countries = { present, missing, head };
}

function summary(s, rows, key, iso, gaps) {
  const m = METRICS[key], cc = $("psCountry").value, where = cc ? countryName(cc) : "den angebundenen Ländern";
  const nCountries = new Set(rows.filter(r => metricValue(r, S.F, key) !== null).map(r => S.stations[r[S.F.idx]].country)).size;
  const parts = [];
  if (isSample()) parts.push('<p class="ea-sample-line">Beispieldaten: synthetisch erzeugt, keine Messwerte.</p>');
  if (!s.n) parts.push("<p>Für " + esc(dateText(iso)) + " liegen in " + esc(where) + " keine Werte dieser Größe vor.</p>");
  else if (m.kind === "snow") {
    parts.push("<p>Am Morgen des " + esc(dateText(iso)) + " meldeten <strong>" + num(s.n) + " Stationen</strong> in " + (cc ? esc(where) : num(nCountries) + (nCountries === 1 ? " Land" : " Ländern")) + " eine Schneehöhe. " +
      fmtNum(s.share * 100) + " % von ihnen hatten eine Schneedecke von mindestens 1 cm. " +
      (s.max > 0 ? "Am meisten Schnee lag an der Station <strong>" + esc(s.maxSt.name) + "</strong> (" + esc(countryName(s.maxSt.country)) + (s.maxSt.elev != null ? ", " + num(s.maxSt.elev) + " m" : "") + ") mit " + esc(fmtValue(key, s.max)) + ". " : "Keine Station meldete Schnee. ") +
      num(s.th[0]) + " Stationen hatten mindestens 10 cm, " + num(s.th[1]) + " mindestens 50 cm und " + num(s.th[2]) + " mindestens 1 m.</p>");
  } else if (m.kind === "delta") {
    parts.push("<p>" + esc(windowText(key, iso)) + ": " + num(s.n) + " Stationen hatten beide Werte. " +
      (s.max > 0 ? "Die größte Zunahme hatte <strong>" + esc(s.maxSt.name) + "</strong> (" + esc(countryName(s.maxSt.country)) + ") mit " + esc(fmtValue(key, s.max, true)) + ", " : "") +
      (s.min < 0 ? "die größte Abnahme <strong>" + esc(s.minSt.name) + "</strong> (" + esc(countryName(s.minSt.country)) + ") mit " + esc(fmtValue(key, s.min, true)) + ". " : "") +
      "Eine Zunahme der Schneehöhe ist nicht dasselbe wie Neuschnee: Setzung, Verwehung und Schmelze wirken gleichzeitig.</p>");
  } else {
    parts.push("<p>" + esc(windowText(key, iso)) + ": <strong>" + num(s.n) + " Stationen</strong> mit Wert, davon " + fmtNum(s.share * 100) + " % mit mindestens 0,1 mm. " +
      (s.max > 0 ? "Die höchste " + esc(m.short) + " meldete <strong>" + esc(s.maxSt.name) + "</strong> (" + esc(countryName(s.maxSt.country)) + ") mit " + esc(fmtValue(key, s.max)) + ". " : "Alle Stationen blieben trocken. ") +
      m.thresholds.map((t, i) => num(s.th[i]) + " Stationen ≥ " + t + " mm").join(", ") + "." + (s.incomplete ? " " + num(s.incomplete) + " Stationen mit unvollständigem Monat sind nicht gezählt." : "") + "</p>");
  }
  const g = [...gaps.values()];
  if (g.length) parts.push('<p class="ea-note">Ohne Werte: ' + g.map(x => esc(x.text)).join("; ") + ". Es springt keine andere Quelle ein.</p>");
  const full = (S.idx.counts[S.idx.default_date[m.param]] || [0, 0])[col()], n = (S.idx.counts[iso] || [0, 0])[col()];
  if (full && n < .7 * full) parts.push('<p class="ea-note">Dieser Tag ist noch unvollständig: ' + num(n) + " von etwa " + num(full) + " Stationen haben gemeldet. Viele Niederschlagsstationen melden erst später.</p>");
  $("psSummary").innerHTML = parts.join("");
}

/* ------------------------------------------------------------------ Station */
function detailEmpty() { $("psDetail").innerHTML = "<h3>Station auswählen</h3><p>Eine Station in der Karte oder in einer Rangliste anklicken, um Werte und Verlauf zu sehen.</p>"; S.selLayer?.clearLayers(); }
async function select(i, keep) {
  const st = S.stations[i], F = S.F, v = S.view;
  if (!st || !v) return;
  S.selected = i;
  S.selLayer.clearLayers();
  L.circleMarker([st.lat, st.lon], { radius: 10, weight: 2.5, color: "#c2410c", fill: false, interactive: false }).addTo(S.selLayer);
  const row = v.rowsAll.find(r => r[F.idx] === i), src = S.sources.get(st.source);
  const cell = (label, val, small, flag) => "<div><span>" + esc(label) + "</span><strong>" + esc(val) + "</strong>" + (flag ? '<span class="ps-flag">' + esc(flag) + "</span>" : "") + (small ? "<small>" + esc(small) + "</small>" : "") + "</div>";
  const val = (f, t) => row ? valueOf(row, F, f, t) : null;
  const prov = f => row && (row[F[f]] & 2) ? "vorläufig" : row && (row[F[f]] & 1) ? "Code „kein“" : "";
  const grid = [
    cell("Niederschlag 24 h", fmtValue("rr", val("rr", true)), "ab " + dateText(v.iso) + ", 06 UTC", prov("rr_f")),
    cell("48 Stunden", fmtValue("rr", val("rr48", true))), cell("7 Tage", fmtValue("rr", val("rr7", true))),
    cell("Monat bis Tag", fmtValue("rr", val("rrm", true)), row && row[F.rrm_n] ? row[F.rrm_n] + " von " + expectedMonthDays(v.iso, S.idx.window.first) + " Tagen" : ""),
    cell("Schneehöhe", fmtValue("sd", val("sd")), "Morgen des " + dateText(v.iso), prov("sd_f")),
    cell("Änderung 24 h", fmtValue("sd", val("sd_d1"), true)), cell("Änderung 7 Tage", fmtValue("sd", val("sd_d7"), true))
  ].join("");
  $("psDetail").innerHTML = "<h3>" + esc(st.name) + "</h3><p>" + esc(countryName(st.country)) + " · " + esc(src ? src.label : st.source) + " · " + esc(st.id) +
    (st.elev !== null && st.elev !== undefined ? " · " + num(st.elev) + " m" : "") + " · " + fmtNum(st.lat, 3) + "° N, " + fmtNum(st.lon, 3) + "° E" + (st.net ? " · " + esc(st.net) : "") + "</p>" +
    '<div class="ea-detail-grid">' + grid + "</div>" +
    '<div class="ps-chart-head"><div class="ea-field"><label for="psChartDays">Stationsverlauf</label><select id="psChartDays"><option value="30">30 Tage</option><option value="60">60 Tage</option><option value="0">ganzes Fenster</option></select></div>' +
    '<button type="button" class="ea-action" id="psSeriesCsv" style="padding:0 14px">CSV Verlauf</button></div><div id="psChart" class="ps-chart"><p class="ea-note">Verlauf wird geladen …</p></div>';
  $("psChartDays").value = String(S.chartDays);
  $("psChartDays").onchange = () => { S.chartDays = Number($("psChartDays").value); drawChart(st); };
  $("psSeriesCsv").onclick = () => runExport($("psSeriesCsv"), () => exportSeriesCsv(st));
  if (!keep && S.map) { const b = S.map.getBounds(); if (!b.contains([st.lat, st.lon])) S.map.panTo([st.lat, st.lon]); }
  drawChart(st);
}
async function seriesFor(st) {
  const ser = await loadSeries(st.country);
  return { dates: ser.dates, rr: (ser.rr[String(st.i)] || null), sd: (ser.sd[String(st.i)] || null) };
}
async function drawChart(st) {
  const box = $("psChart");
  if (!box) return;
  try {
    const ser = await seriesFor(st), iso = S.view.iso;
    if (S.selected !== st.i) return;
    let end = ser.dates.indexOf(iso); if (end < 0) end = ser.dates.length - 1;
    const start = S.chartDays ? Math.max(0, end - S.chartDays + 1) : 0, dates = ser.dates.slice(start, end + 1);
    const out = [], first = param();
    const order = first === "sd" ? ["sd", "rr"] : ["rr", "sd"];
    for (const k of order) {
      if (!ser[k]) continue;
      const vals = ser[k].slice(start, end + 1).map(x => x === null ? null : k === "rr" ? x / 10 : x);
      const model = chartModel(k, dates, vals, iso, Math.max(420, Math.min(980, box.clientWidth || 760)));
      if (model.empty) continue;
      const title = k === "sd" ? "Schneehöhe am Morgen (cm)" : "Tagesniederschlag (mm) und kumulierte Summe ab " + dateText(dates[0]) + ": " + fmtNum(model.cum.total, 1) + " mm";
      out.push("<h4 style=\"margin:10px 0 2px;font-size:.9rem\">" + esc(title) + "</h4>" + chartSvg(model, st.name + ": " + title, k === "sd" ? "cm" : "mm"));
    }
    box.innerHTML = out.length ? out.join("") + '<div class="ps-chart-legend">' + (ser.rr ? '<span><i class="ps-sw bar"></i>Tagesniederschlag (Datum = Fensterbeginn)</span><span><i class="ps-sw cum"></i>kumulierte Summe</span>' : "") +
      (ser.sd ? '<span><i class="ps-sw line"></i>Schneehöhe</span>' : "") + '<span><i class="ps-sw sel"></i>gewählter Tag</span><span><i class="ps-sw miss"></i>kein Wert</span></div>' : '<p class="ea-note">Für diesen Ausschnitt liegen keine Werte vor.</p>';
  } catch (e) { box.innerHTML = '<p class="ea-note">Verlauf nicht verfügbar: ' + esc(e.message) + "</p>"; }
}

/* ------------------------------------------------------------------ Export */
function csvCell(v) {
  if (v === null || v === undefined) return "";
  if (typeof v === "number") return Number.isFinite(v) ? String(v) : "";
  let t = String(v);
  if (/^[=+\-@\t\r]/.test(t)) t = "'" + t;
  return /[";\r\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
}
const csvFile = (header, rows) => "﻿" + [header, ...rows].map(r => r.map(csvCell).join(";")).join("\r\n") + "\r\n";
function saveBlob(blob, name) {
  const url = URL.createObjectURL(blob), a = document.createElement("a");
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
  return name;
}
const stem = () => (isSample() ? "BEISPIELDATEN_" : "") + "europa_" + S.view.key + "_" + S.view.iso + ($("psCountry").value ? "_" + $("psCountry").value : "");
function needView() { if (!S.view) throw new Error("Es sind noch keine Daten geladen."); return S.view; }
function exportCsv() {
  const v = needView(), F = S.F, t = x => x === null || x === undefined ? null : x / 10;
  const header = ["datum", "station_id", "station", "land_code", "land", "quelle", "breite", "laenge", "hoehe_m", "netz",
    "niederschlag_24h_mm", "niederschlag_48h_mm", "niederschlag_7d_mm", "niederschlag_monat_bis_tag_mm", "monat_tage_mit_wert", "niederschlag_vorlaeufig",
    "schneehoehe_cm", "schneehoehe_aenderung_24h_cm", "schneehoehe_aenderung_7d_cm", "schnee_vorlaeufig", "niederschlag_fenster", "beispieldaten"];
  const rows = v.rows.map(r => {
    const st = S.stations[r[F.idx]];
    return [v.iso, st.id, st.name, st.country, countryName(st.country), (S.sources.get(st.source) || {}).label || st.source, st.lat, st.lon, st.elev, st.net,
      t(r[F.rr]), t(r[F.rr48]), t(r[F.rr7]), t(r[F.rrm]), r[F.rrm_n], r[F.rr_f] & 2 ? "ja" : "nein",
      r[F.sd], r[F.sd_d1], r[F.sd_d7], r[F.sd_f] & 2 ? "ja" : "nein", windowText("rr", v.iso), isSample() ? "ja" : "nein"];
  });
  return saveBlob(new Blob([csvFile(header, rows)], { type: "text/csv;charset=utf-8" }), stem() + "_stationen.csv") + " · " + num(rows.length) + " Stationen";
}
function exportCountriesCsv() {
  const v = needView(), c = v.countries, m = METRICS[v.key];
  const header = ["land_code", "land", "quelle", "status", "stationen", "anteil_prozent", "hoechster_wert", "station_hoechster_wert", "kleinster_wert", "mittel_der_stationen", ...m.thresholds.map(t => "stationen_" + (t < 0 ? "abnahme_" + Math.abs(t) : "ab_" + t) + "_" + m.unit), "einheit", "datenstand", "datum", "darstellung", "beispieldaten"];
  const rows = c.present.map(p => [p.code, p.name, p.src?.label, p.src?.status, p.s.n, p.s.share === null ? null : Math.round(p.s.share * 1000) / 10, p.s.max, p.s.maxSt?.name, p.s.min, p.s.mean === null ? null : Math.round(p.s.mean * 10) / 10, ...p.s.th, m.unit, p.latest, v.iso, m.label, isSample() ? "ja" : "nein"])
    .concat(c.missing.map(g => [g.code, countryName(g.code), g.label, g.status, 0, null, null, null, null, null, ...m.thresholds.map(() => null), m.unit, null, v.iso, m.label, isSample() ? "ja" : "nein"]));
  return saveBlob(new Blob([csvFile(header, rows)], { type: "text/csv;charset=utf-8" }), stem() + "_laender.csv") + " · " + num(rows.length) + " Länder";
}
async function exportSeriesCsv(st) {
  const ser = await seriesFor(st);
  const rows = ser.dates.map((d, i) => [d, st.id, st.name, ser.rr ? (ser.rr[i] === null ? null : ser.rr[i] / 10) : null, ser.sd ? ser.sd[i] : null]);
  return saveBlob(new Blob([csvFile(["datum", "station_id", "station", "niederschlag_mm_ab_06utc", "schneehoehe_cm_morgens"], rows)], { type: "text/csv;charset=utf-8" }),
    (isSample() ? "BEISPIELDATEN_" : "") + "verlauf_" + st.id.replace(/[^A-Za-z0-9]+/g, "_") + ".csv");
}
function loadJsPdf() {
  if (window.jspdf?.jsPDF) return Promise.resolve(window.jspdf.jsPDF);
  S.pdfPromise ??= new Promise((resolve, reject) => {
    const tag = document.createElement("script"); tag.async = true; tag.src = JSPDF_SRC;
    tag.onload = () => window.jspdf?.jsPDF ? resolve(window.jspdf.jsPDF) : reject(new Error("Die PDF-Bibliothek wurde nicht initialisiert."));
    tag.onerror = () => { tag.remove(); reject(new Error("Die PDF-Bibliothek (" + JSPDF_SRC + ") ist nicht erreichbar.")); };
    document.head.appendChild(tag);
  }).catch(e => { S.pdfPromise = null; throw e; });
  return S.pdfPromise;
}
const MAP_DEFAULTS = { sea: "#dadee1", land: "#f1f2f3", line: "#8e979c" };
function mapPalette() {
  const cs = getComputedStyle(document.documentElement), out = {};
  for (const k of Object.keys(MAP_DEFAULTS)) { const v = cs.getPropertyValue("--ea-map-" + k).trim(); out[k] = /^#[0-9a-f]{6}$/i.test(v) ? v : MAP_DEFAULTS[k]; }
  return out;
}
async function exportModel() {
  const v = needView(), m = METRICS[v.key], geo = await geography().catch(e => { throw new Error("Die Länderumrisse konnten nicht geladen werden: " + e.message); });
  const size = S.map.getSize(), W = size.x, H = size.y, proj = (lat, lon) => { const q = S.map.latLngToContainerPoint([lat, lon]); return [q.x, q.y]; };
  const gapGeo = new Map([...v.gaps.values()].map(g => [(COUNTRIES[g.code] || [])[1], g])), base = [], gaps = [];
  for (const c of geo.countries || []) {
    if (!Array.isArray(c.p)) continue;
    const rings = []; let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const poly of c.p) for (const ring of poly) { const r = ring.map(([lon, lat]) => proj(lat, lon)); for (const [x, y] of r) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); } rings.push(r); }
    if (x1 < 0 || x0 > W || y1 < 0 || y0 > H) continue;
    if (gapGeo.has(c.n)) gaps.push({ rings, planned: gapGeo.get(c.n).status === "planned" }); else base.push(rings);
  }
  const dots = [];
  for (const [st, , style] of v.drawn) {
    const [x, y] = proj(st.lat, st.lon); if (x < -8 || x > W + 8 || y < -8 || y > H + 8) continue;
    dots.push({ x, y, r: style.radius, fill: style.fillColor, fillOpacity: style.fillOpacity, stroke: style.color, strokeOpacity: style.opacity, width: style.weight, dash: style.dashArray ? [2, 2] : null });
  }
  const k = id => $(id).textContent, sel = $("psCountry").value, strip = legendStrip(v.key);
  const lines = [windowText(v.key, v.iso) + (sel ? " · " + countryName(sel) : ""),
    k("psK1l") + ": " + k("psK1") + (k("psK1s") ? " (" + k("psK1s") + ")" : "") + " · " + k("psK2l") + ": " + k("psK2") + " · " + k("psK3l") + ": " + k("psK3")];
  if (v.hiddenZero) lines.push(num(v.hiddenZero) + " Stationen mit " + (m.param === "sd" ? "0 cm" : "0 mm") + " ausgeblendet");
  const okSrc = (S.idx.sources || []).filter(s => s.status !== "failed").map(s => s.label + (s.status === "stale" ? " (letzter Abruf)" : ""));
  const footer = ["Quellen: " + (okSrc.join(", ") || "keine") + " · Messfenster: " + windowNote(v.key),
    "Export vom " + new Date().toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" }) + " · Datenstand " + (S.idx.generated_at ? new Date(S.idx.generated_at).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" }) : "unbekannt")];
  if (v.gaps.size) footer.push("Ohne Werte (schraffiert): " + [...v.gaps.values()].map(g => g.text).join("; "));
  footer.push("Länderumrisse: Natural Earth (gemeinfrei) · Climate Dashboard · Europa: Niederschlag und Schnee");
  return { W, H, title: m.label + " · " + dateText(v.iso) + (sel ? " · " + countryName(sel) : ""), lines, strip, footer, base, gaps, dots, sample: isSample() };
}
function layout(model, measure) {
  const M = 24, W = Math.max(model.W + 2 * M, 480), mx = Math.round((W - model.W) / 2), inner = W - 2 * M;
  const wrap = (text, size, bold) => { const out = []; let cur = ""; for (const w of String(text).split(/\s+/).filter(Boolean)) { const t = cur ? cur + " " + w : w; if (cur && measure(t, size, bold) > inner) { out.push(cur); cur = w; } else cur = t; } if (cur) out.push(cur); return out; };
  const texts = [], banner = model.sample ? 30 : 0; let y = banner + M;
  for (const t of wrap(model.title, 22, true)) { y += 26; texts.push({ t, x: M, y, size: 22, bold: true, color: "#1b3045" }); }
  y += 3; for (const l of model.lines) for (const t of wrap(l, 12.5)) { y += 17; texts.push({ t, x: M, y, size: 12.5, color: "#44566a" }); }
  y += 12; const my = y; y += model.H + 16;
  const sw = Math.max(22, Math.min(40, Math.floor(inner / (model.strip.colors.length + 4)))), band = { x: M, y: y + 15, sw, h: 14 }; y = band.y + 40;
  const foot = []; for (const l of model.footer) for (const t of wrap(l, 10.5)) { y += 14; foot.push({ t, x: M, y, size: 10.5, color: "#536a7f" }); }
  return { W, H: Math.ceil(y + M), mx, my, texts, band, foot, banner };
}
function paint(p, model, lay) {
  const pal = mapPalette();
  p.rect(0, 0, lay.W, lay.H, "#ffffff");
  if (lay.banner) { p.rect(0, 0, lay.W, lay.banner, "#fff0b3"); p.text("BEISPIELDATEN · SYNTHETISCH ERZEUGT · KEINE MESSWERTE", lay.W / 2, 20, { size: 14, bold: true, color: "#4a3b00", align: "center" }); }
  for (const t of lay.texts) p.text(t.t, t.x, t.y, t);
  p.rect(lay.mx, lay.my, model.W, model.H, pal.sea); p.clip(lay.mx, lay.my, model.W, model.H);
  const sh = rings => rings.map(r => r.map(([x, y]) => [x + lay.mx, y + lay.my]));
  for (const rings of model.base.concat(model.gaps.map(g => g.rings))) p.rings(sh(rings), { fill: pal.land, fillOpacity: .94, stroke: pal.line, strokeOpacity: .95, width: 1.1 });
  for (const g of model.gaps) p.rings(sh(g.rings), g.planned ? { fill: "#c9d0d6", fillOpacity: .45, stroke: "#7d8a96", strokeOpacity: 1, width: 1.2, dash: [3, 4] } : { fill: "#c9b79c", fillOpacity: .6, stroke: "#8a6d3b", strokeOpacity: 1, width: 1.4, dash: [6, 4] });
  for (const d of model.dots) p.circle(d.x + lay.mx, d.y + lay.my, d.r, d);
  p.unclip(); p.frame(lay.mx, lay.my, model.W, model.H, pal.line, 1);
  const { x, y, sw, h } = lay.band, s = model.strip, n = s.colors.length;
  p.text(s.caption, x, y - 6, { size: 11, bold: true, color: "#1b3045" });
  s.colors.forEach((c, i) => p.rect(x + i * sw, y, sw + (i < n - 1 ? .6 : 0), h, c));
  p.frame(x, y, sw * n, h, "#6d7f8f", 1);
  s.labels.forEach((t, j) => p.text(t, x + (j + 1) * sw, y + h + 12, { size: 10, color: "#1b3045", align: "center" }));
  if (s.zero) { const zx = x + sw * n + 18; p.rect(zx, y, 14, h, s.zero.color); p.frame(zx, y, 14, h, "#6d7f8f", 1); p.text(s.zero.label, zx + 20, y + 11, { size: 10.5, color: "#1b3045" }); }
  for (const t of lay.foot) p.text(t.t, t.x, t.y, t);
}
function canvasPainter(W, H, scale) {
  const canvas = document.createElement("canvas"); canvas.width = Math.round(W * scale); canvas.height = Math.round(H * scale);
  const g = canvas.getContext("2d"); g.scale(scale, scale); g.lineJoin = "round";
  const font = (s, b) => (b ? "700 " : "400 ") + s + "px Arial, Helvetica, sans-serif";
  const stroke = st => { g.globalAlpha = st.strokeOpacity ?? 1; g.strokeStyle = st.stroke; g.lineWidth = st.width ?? 1; g.setLineDash(st.dash || []); g.stroke(); g.globalAlpha = 1; g.setLineDash([]); };
  const fill = (st, rule) => { g.globalAlpha = st.fillOpacity ?? 1; g.fillStyle = st.fill; rule ? g.fill(rule) : g.fill(); g.globalAlpha = 1; };
  return {
    canvas,
    rect(x, y, w, h, c) { g.fillStyle = c; g.fillRect(x, y, w, h); },
    frame(x, y, w, h, c, wd) { g.strokeStyle = c; g.lineWidth = wd; g.strokeRect(x + .5, y + .5, w - 1, h - 1); },
    clip(x, y, w, h) { g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip(); }, unclip() { g.restore(); },
    rings(rings, st) { g.beginPath(); for (const r of rings) { r.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.closePath(); } if (st.fill) fill(st, "evenodd"); if (st.stroke) stroke(st); },
    circle(x, y, r, st) { g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); if (st.fill) fill(st); if (st.stroke && st.width) stroke(st); },
    text(t, x, y, o) { g.save(); g.font = font(o.size, o.bold); g.fillStyle = o.color || "#000"; g.textAlign = o.align || "left"; g.fillText(t, x, y); g.restore(); },
    measure(t, s, b) { g.save(); g.font = font(s, b); const w = g.measureText(t).width; g.restore(); return w; }
  };
}
const pdfText = t => String(t).replace(/[‐-―−]/g, "-").replace(/≤/g, "<=").replace(/≥/g, ">=").replace(/…/g, "...").replace(/[‘’]/g, "'").replace(/[“”„]/g, '"').replace(/Σ/g, "Summe").replace(/[^\x20-\x7e\xa0-\xff]/g, "?");
function pdfPainter(jsPDF, W, H, title) {
  const pageW = H > W ? 595.28 : 841.89, k = pageW / W, pageH = H * k;
  const doc = new jsPDF({ orientation: pageH > pageW ? "portrait" : "landscape", unit: "pt", format: [pageW, pageH], compress: true });
  doc.setProperties({ title: pdfText(title), subject: "Europa: Niederschlag und Schnee", creator: "Climate Dashboard" });
  const alpha = (f, s) => doc.setGState(new doc.GState({ opacity: f, "stroke-opacity": s }));
  const dash = d => doc.setLineDashPattern(d && d.length ? d.map(v => v * k) : [], 0);
  const line = st => { doc.setDrawColor(st.stroke); doc.setLineWidth((st.width ?? 1) * k); dash(st.dash); };
  const reset = () => { alpha(1, 1); dash(null); };
  return {
    doc,
    rect(x, y, w, h, c) { doc.setFillColor(c); doc.rect(x * k, y * k, w * k, h * k, "F"); },
    frame(x, y, w, h, c, wd) { doc.setDrawColor(c); doc.setLineWidth(wd * k); doc.rect(x * k, y * k, w * k, h * k, "S"); },
    clip(x, y, w, h) { doc.saveGraphicsState(); doc.rect(x * k, y * k, w * k, h * k, null); doc.clip(); doc.discardPath(); }, unclip() { doc.restoreGraphicsState(); },
    rings(rings, st) {
      alpha(st.fill ? st.fillOpacity ?? 1 : 1, st.strokeOpacity ?? 1); if (st.fill) doc.setFillColor(st.fill); if (st.stroke) line(st);
      for (const r of rings) { r.forEach(([x, y], i) => i ? doc.lineTo(x * k, y * k) : doc.moveTo(x * k, y * k)); doc.close(); }
      if (st.fill && st.stroke) doc.fillStrokeEvenOdd(); else if (st.fill) doc.fillEvenOdd(); else doc.stroke(); reset();
    },
    circle(x, y, r, st) { alpha(st.fillOpacity ?? 1, st.strokeOpacity ?? 1); if (st.fill) doc.setFillColor(st.fill); const ln = st.stroke && st.width; if (ln) line(st); doc.circle(x * k, y * k, r * k, st.fill && ln ? "FD" : st.fill ? "F" : "S"); reset(); },
    text(t, x, y, o) { doc.setFont("helvetica", o.bold ? "bold" : "normal"); doc.setFontSize(o.size * k); doc.setTextColor(o.color || "#000000"); doc.text(pdfText(t), x * k, y * k, o.align ? { align: o.align } : {}); },
    measure(t, s, b) { doc.setFont("helvetica", b ? "bold" : "normal"); doc.setFontSize(s * k); return doc.getTextWidth(pdfText(t)) / k; }
  };
}
async function exportPng() {
  const model = await exportModel(), probe = canvasPainter(1, 1, 1), lay = layout(model, probe.measure);
  const scale = Math.min(3, Math.max(1, 2400 / lay.W)), p = canvasPainter(lay.W, lay.H, scale);
  paint(p, model, lay);
  const blob = await new Promise((res, rej) => p.canvas.toBlob(b => b ? res(b) : rej(new Error("Das Bild konnte nicht erzeugt werden.")), "image/png"));
  return saveBlob(blob, stem() + ".png") + " · " + p.canvas.width + " × " + p.canvas.height + " px";
}
async function exportPdf() {
  const jsPDF = await loadJsPdf(), model = await exportModel(), probe = canvasPainter(1, 1, 1), lay = layout(model, probe.measure);
  const p = pdfPainter(jsPDF, lay.W, lay.H, model.title);
  paint(p, model, lay);
  return saveBlob(p.doc.output("blob"), stem() + ".pdf") + " · Vektor";
}
async function runExport(button, task) {
  button.disabled = true; const info = $("psExportInfo"); info.textContent = "Wird erzeugt …"; info.classList.remove("error");
  try { info.textContent = "Gespeichert: " + await task(); }
  catch (e) { console.error(e); info.textContent = "Export fehlgeschlagen: " + e.message; info.classList.add("error"); }
  finally { button.disabled = false; }
}

/* ------------------------------------------------------------------ Methode */
function method() {
  const idx = S.idx, srcs = idx.sources || [];
  const rows = srcs.map(s => "<tr><td>" + esc(s.countries.map(countryName).join(", ")) + "</td><td>" + (s.public_url ? '<a href="' + esc(s.public_url) + '" rel="noopener">' + esc(s.label) + "</a>" : esc(s.label)) +
    '</td><td><span class="badge ' + (s.status === "stale" ? "building" : s.status) + '">' + esc(STATUS_LABEL[s.status] || s.status) + "</span></td><td>" + esc(s.windows?.rr || "–") + "</td><td>" + esc(s.windows?.sd || "–") +
    '</td><td class="num">' + num(s.stations_rr || 0) + " / " + num(s.stations_sd || 0) + '</td><td class="fr-cell">' + ["rr", "sd"].map(p => { const e = freshFor(s.key, p); return e ? window.DashboardFreshness.badge(e) + "<small>" + esc((p === "rr" ? "N " : "S ") + dateText(e.latest)) + "</small>" : "–"; }).join("") + "</td><td>" + esc(s.license || "") + "</td></tr>").join("") +
    (idx.planned || []).map(p => "<tr class=\"missing\"><td>" + esc(p.countries.map(countryName).join(", ")) + "</td><td>" + esc(p.label) + '</td><td><span class="badge planned">geplant</span></td><td colspan="5">noch nicht angebunden</td></tr>').join("");
  $("psMethod").innerHTML =
    "<p>Die Seite zeigt Messwerte einzelner Stationen der nationalen Wetterdienste. Es gibt keine Interpolation, keine Flächenmittel und keine Klimareferenz. Länderwerte sind Werte der gemeldeten Stationen und hängen von der Dichte des Messnetzes ab.</p>" +
    "<dl><dt>Datum beim Niederschlag</dt><dd>" + esc(idx.date_convention.rr) + ". Der Wert vom 1. Dezember ist also der Niederschlag vom 1. Dezember morgens bis zum 2. Dezember morgens. Er steht erst am 2. Dezember fest.</dd>" +
    "<dt>Datum bei der Schneehöhe</dt><dd>" + esc(idx.date_convention.sd) + ".</dd>" +
    "<dt>48 Stunden, 7 Tage</dt><dd>" + esc(idx.rules.rr48) + "; " + esc(idx.rules.rr7) + ".</dd>" +
    "<dt>Monatssumme bis Tag</dt><dd>" + esc(idx.rules.rrm) + ". Karte, Ranglisten und Kennzahlen verwenden nur Stationen, die an allen Tagen des Monats bis zum gewählten Tag einen Wert haben.</dd>" +
    "<dt>Änderung der Schneehöhe</dt><dd>" + esc(idx.rules.sd_d1) + "; " + esc(idx.rules.sd_d7) + ". Eine Zunahme ist nicht automatisch Neuschnee: Setzung, Verwehung und Schmelze wirken gleichzeitig, und automatische Pegel reagieren anders als die Handmessung.</dd>" +
    "<dt>Codes „kein Niederschlag“, „kein Schnee“</dt><dd>FMI, MET Norway und die GeoSphere-Handmessung melden −1. Das wird als 0 gespeichert und in der Stationsansicht gekennzeichnet. Bei MET Norway steht −1 für keine oder nur lückenhafte Schneedecke; −3 (Schneehöhe nicht messbar) wird verworfen.</dd>" +
    "<dt>Vorläufige Werte</dt><dd>SMHI-Werte der Qualitätsstufe Y und MET-Norway-Werte mit Qualitätscode 2 bis 4 gelten als vorläufig. Über mehrere Tage aufsummierte SMHI-Werte werden verworfen, weil sie keinem Tag zuzuordnen sind.</dd>" +
    "<dt>Vollständigkeit</dt><dd>" + esc(idx.rules.complete_day) + ". Viele Niederschlagsstationen melden mit Verzögerung; der neueste Tag ist oft noch lückenhaft.</dd>" +
    "<dt>Aktualitätsampel</dt><dd>Je Quelle und Messgröße: grün 0–2 Tage, gelb 3–7 Tage, rot über 7 Tage Rückstand, grau keine Daten. Rückstand = Kalendertage (UTC) bis heute ab dem Ende des jüngsten Messzeitraums; beim Niederschlag endet er am Folgetag um 06 UTC. Ein erfolgreicher Abruf allein gilt nicht als aktuell.</dd>" +
    "<dt>Plausibilität</dt><dd>Tagesniederschlag über 600 mm und Schneehöhen über 20 m werden verworfen. Sonst werden die Werte so übernommen, wie die Dienste sie veröffentlichen.</dd></dl>" +
    '<h3>Quellen und Messfenster</h3><div class="ea-table-wrap"><table><thead><tr><th>Land</th><th>Quelle</th><th>Abruf</th><th>Niederschlag</th><th>Schneehöhe</th><th class="num">Stationen N / S</th><th>Aktualität N / S</th><th>Lizenz</th></tr></thead><tbody>' + rows + "</tbody></table></div>";
}

/* ------------------------------------------------------------------ Ablauf */
async function draw() {
  const rev = ++S.rev, iso = $("psDate").value, key = metricKey();
  try {
    setStatus(dateText(iso) + " wird geladen …");
    const day = await loadDay(iso);
    if (rev !== S.rev) return;
    const s = render(day, iso), m = METRICS[key];
    $("psMapTitle").textContent = m.label + " · " + dateText(iso);
    const n = (S.idx.counts[iso] || [0, 0])[col()], full = (S.idx.counts[S.idx.default_date[m.param]] || [0, 0])[col()];
    setStatus(m.label + " · " + dateText(iso) + " · " + num(s.n) + " Stationen" + (S.view.hiddenZero ? " · " + num(S.view.hiddenZero) + " mit 0 ausgeblendet" : "") +
      (S.view.incomplete ? " · " + num(S.view.incomplete) + " Monat unvollständig" : "") + (full && n < .7 * full ? " · Tag unvollständig (" + num(n) + " von etwa " + num(full) + ")" : ""));
    $("psPrev").disabled = S.idx.dates.indexOf(iso) <= 0;
    $("psNext").disabled = S.idx.dates.indexOf(iso) >= S.idx.dates.length - 1;
  } catch (e) {
    if (rev !== S.rev) return;
    console.error(e);
    setStatus("Tag konnte nicht geladen werden: " + e.message, true);
  }
}
function setStatus(t, err) { const el = $("psStatus"); el.textContent = t; el.classList.toggle("error", !!err); }
function showProblem(title, msg) { const el = $("psProblem"); el.innerHTML = "<h2>" + esc(title) + "</h2><p>" + esc(msg) + "</p>"; el.hidden = false; }

async function start() {
  $("psReload").disabled = true;
  try {
    $("psProblem").hidden = true;
    S.base = resolveBase();
    S.cache.clear(); S.series.clear();
    await loadIndex();
    if (!S.idx.dates.length) throw Object.assign(new Error("Der Export enthält noch keine Tage."), { fatal: true });
    populate(); freshness(); method(); allFreshness();
    await initMap();
    S.ready = true;
    await draw();
  } catch (e) {
    console.error(e);
    setStatus(e.message, true);
    showProblem(e.fatal ? "Niederschlag und Schnee sind noch nicht verfügbar" : "Die Seite konnte nicht geladen werden", e.message);
  } finally { $("psReload").disabled = false; }
}
function fitCountry() {
  const cc = $("psCountry").value;
  if (!S.map) return;
  const pts = S.stations.filter(s => !cc || s.country === cc).map(s => [s.lat, s.lon]);
  if (cc && pts.length) S.map.fitBounds(pts, { padding: [30, 30], maxZoom: 8, animate: false }); else S.map.fitBounds([[44.5, 3], [71.3, 32]], { animate: false });
}
function bind() {
  for (const r of document.querySelectorAll('input[name="psParam"]')) r.addEventListener("change", () => {
    if (!S.ready) return;
    fillMetrics();
    const iso = $("psDate").value;
    if (!((S.idx.counts[iso] || [0, 0])[col()] > 0)) $("psDate").value = S.idx.default_date[param()] || iso;
    draw();
  });
  $("psMetric").addEventListener("change", () => { S.metricByParam[param()] = $("psMetric").value; if (S.ready) draw(); });
  $("psCountry").addEventListener("change", () => { S.selected = null; fitCountry(); if (S.ready) draw(); });
  $("psDate").addEventListener("change", () => { if (!S.ready) return; $("psDate").value = nearestDate($("psDate").value); draw(); });
  for (const id of ["psZero"]) $(id).addEventListener("change", () => S.ready && draw());
  $("psRank").addEventListener("change", () => { if (S.ready && S.view) lists(S.view.ranked, S.view.rows, S.view.key, S.view.iso); });
  const step = d => { const i = S.idx.dates.indexOf($("psDate").value), j = i + d; if (i >= 0 && j >= 0 && j < S.idx.dates.length) { $("psDate").value = S.idx.dates[j]; draw(); } };
  $("psPrev").addEventListener("click", () => S.ready && step(-1));
  $("psNext").addEventListener("click", () => S.ready && step(1));
  $("psLatest").addEventListener("click", () => { if (S.ready && S.idx.latest_date[param()]) { $("psDate").value = S.idx.latest_date[param()]; draw(); } });
  $("psComplete").addEventListener("click", () => { if (S.ready && S.idx.default_date[param()]) { $("psDate").value = S.idx.default_date[param()]; draw(); } });
  $("psReload").addEventListener("click", () => start());
  $("psPng").addEventListener("click", ev => runExport(ev.currentTarget, exportPng));
  $("psPdf").addEventListener("click", ev => runExport(ev.currentTarget, exportPdf));
  $("psCsv").addEventListener("click", ev => runExport(ev.currentTarget, exportCsv));
  $("psCsvCountries").addEventListener("click", ev => runExport(ev.currentTarget, exportCountriesCsv));
  document.addEventListener("click", ev => {
    const b = ev.target.closest(".ea-row[data-i]");
    if (b) { select(Number(b.dataset.i)); const el = $("psMap"), r = el.getBoundingClientRect(); if (r.bottom < 0 || r.top > innerHeight) el.scrollIntoView({ block: "center" }); return; }
    const tr = ev.target.closest("#psCountries tr[data-cc]");
    if (tr) { $("psCountry").value = $("psCountry").value === tr.dataset.cc ? "" : tr.dataset.cc; S.selected = null; fitCountry(); draw(); }
  });
  const narrow = matchMedia("(max-width: 820px)"), sync = () => { $("psControlsBox").open = !narrow.matches; };
  sync(); narrow.addEventListener("change", sync);
}
bind();
start();
root.europaNiederschlagSchnee = { state: S, api: API };
})(typeof window === "undefined" ? globalThis : window);
