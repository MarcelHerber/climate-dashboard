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

const STATUS_LABEL = { ok: "vorhanden", failed: "fehlgeschlagen", building: "im Aufbau", planned: "geplant", nodata: "ohne Werte an diesem Tag" };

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
// Länder-Codes der Stationen -> englischer Name in der Umrissdatei (nur für die schraffierte Darstellung; fehlt ein Name, bleibt das Land ohne Schraffur)
const CORE_GEO = {
  AJ: "Azerbaijan", AL: "Albania", AM: "Armenia", AU: "Austria", BE: "Belgium", BK: "Bosnia and Herzegovina", BO: "Belarus", BU: "Bulgaria",
  CH: "Switzerland", CY: "Cyprus", CZ: "Czechia", DE: "Germany", DK: "Denmark", EI: "Ireland", EN: "Estonia", ES: "Spain", FI: "Finland",
  FR: "France", GG: "Georgia", GR: "Greece", HR: "Croatia", HU: "Hungary", IC: "Iceland", IT: "Italy", LG: "Latvia", LH: "Lithuania",
  LO: "Slovakia", LU: "Luxembourg", MD: "Moldova", MJ: "Montenegro", MK: "North Macedonia", NL: "Netherlands", NO: "Norway", PL: "Poland",
  PO: "Portugal", RI: "Republic of Serbia", RO: "Romania", RS: "Russia", SE: "Sweden", SI: "Slovenia", TU: "Turkey", UK: "United Kingdom", UP: "Ukraine"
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
// Farben der neutralen Karte stehen in der CSS-Datei (--ea-map-*); der Export liest sie von dort, damit Seite und Datei nicht auseinanderlaufen.
const MAP_DEFAULTS = { sea: "#dadee1", land: "#f1f2f3", line: "#8e979c" };
function mapPalette() {
  const cs = window.getComputedStyle ? getComputedStyle(document.documentElement) : null, out = {};
  for (const k of Object.keys(MAP_DEFAULTS)) {
    const v = cs ? cs.getPropertyValue("--ea-map-" + k).trim() : "";
    out[k] = /^#[0-9a-f]{6}$/i.test(v) ? v.toLowerCase() : MAP_DEFAULTS[k];
  }
  return out;
}
// Anomalieskala (K): 13 Klassen, gleich für Tmax, Tmean und Tmin. Randklassen offen (≤ −12, ≥ +12).
// Negative Grenzen gehören zur kälteren Klasse (−1,0 K liegt in −3…−1), positive zur wärmeren (+1,0 K liegt in +1…+3); die Mitte ist (−1; +1).
const ANOM_EDGES = [-12, -9, -7, -5, -3, -1, 1, 3, 5, 7, 9, 12];
const ANOM_COLORS = ["#0a3670", "#1d5ea2", "#3984bb", "#6eacd1", "#a8d0e4", "#d6e6ee", "#ebe9e4", "#faddcc", "#f8b799", "#e68367", "#ca4c41", "#ac162a", "#8c0a24"];
const edgeText = e => (e > 0 ? "+" : e < 0 ? "−" : "") + Math.abs(e);
const CACHE_MAX = 40;                                                 // Tagesdateien im Speicher (Wert- und Referenzdateien einzeln gezählt)
const JSPDF_SRC = "vendor/jspdf/4.2.1/dist/jspdf.umd.min.js";          // bereits im Repo mitgeliefert, wird erst beim PDF-Export geladen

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
  let i = 0;
  while (i < ANOM_EDGES.length && (ANOM_EDGES[i] < 0 ? n > ANOM_EDGES[i] : n >= ANOM_EDGES[i])) i++;
  return ANOM_COLORS[i];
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
  rowByIdx: new Map(), flagsByIdx: new Map(), selected: null, iso: null, ready: false, geoPromise: null,
  drawn: [], view: null, pdfPromise: null, missingKey: null, missingRev: 0, srcCountries: null, srcCountriesFor: null
};
const isSample = () => S.idx?.synthetic === true;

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
    S.cache.clear(); S.stations = null; S.selected = null; S.srcCountries = null; S.srcCountriesFor = null;
  }
  S.idx = next;
  S.F = Object.fromEntries(fields.map((n, i) => [n, i]));
  S.counts = next.day_station_counts || {};
  S.dates = Object.keys(S.counts).sort().map(md => next.year + "-" + md);
  return next;
}

// „Aktiv“ gibt es nur, wenn der Export das Datum der letzten Messung je Station enthält; sonst ausdrücklich nicht verfügbar statt stillschweigend „alle“.
function syncStationChoice() {
  const sel = $("eaStations"), opt = sel && sel.querySelector('option[value="year"]'), hint = $("eaStationsHint");
  if (!sel || !opt) return;
  opt.disabled = !S.hasLast;
  opt.textContent = "Aktiv (letzte 12 Monate)" + (S.hasLast ? "" : " – nicht im Export");
  if (hint) { hint.hidden = !!S.hasLast; hint.textContent = S.hasLast ? "" : "Der Export enthält noch kein Datum der letzten Messung je Station. „Aktiv“ ist ab dem nächsten Export verfügbar."; }
  if (!S.hasLast && sel.value === "year") sel.value = "all";
  else if (S.hasLast && !S.stationsPicked) sel.value = "year";
}

async function loadStations() {
  if (S.stations) return S.stations;
  const v = encodeURIComponent(S.idx.stations_id);
  const payload = await gunzipJson(S.base + "stations.json.gz?v=" + v);
  if (payload.stations_id !== S.idx.stations_id) throw new Error("Stationsverzeichnis und Index gehören nicht zusammen.");
  const f = Object.fromEntries(payload.fields.map((n, i) => [n, i]));
  S.sources = payload.sources;
  S.hasLast = payload.fields.includes("last_date");
  S.stations = payload.stations.map((s, i) => {
    const last = S.hasLast && /^\d{4}-\d{2}-\d{2}$/.test(String(s[f.last_date] || "")) ? s[f.last_date] : null;
    return { i, id: s[f.id], name: s[f.name], lat: +s[f.lat], lon: +s[f.lon], elev: s[f.elev], country: s[f.country], source: S.sources[s[f.source]] || { key: "?", label: "unbekannte Quelle" }, last, lastTime: ymdTime(last) };
  });
  syncStationChoice();
  return S.stations;
}

function cached(key, url) {
  if (S.cache.has(key)) {                                             // zuletzt benutzt nach hinten, damit die Animation nichts Aktuelles verdrängt
    const hit = S.cache.get(key);
    S.cache.delete(key); S.cache.set(key, hit);
    return hit;
  }
  const task = gunzipJson(url).catch(e => { S.cache.delete(key); throw e; });
  S.cache.set(key, task);
  while (S.cache.size > CACHE_MAX) S.cache.delete(S.cache.keys().next().value);
  return task;
}

async function fetchDay(iso, refKey) {
  const md = iso.slice(5), v = encodeURIComponent(S.idx.generated_at || "");
  const base = await cached(md + "|base", S.base + "calendar/" + md + ".json.gz?v=" + v);
  if (base.date !== iso || base.stations_id !== S.idx.stations_id) throw new Error("Tagesdatei passt nicht zum Index.");
  if (refKey === S.idx.default_reference) return { base, ref: null };
  if (!S.idx.references.some(r => r.key === refKey) || !/^\d{4}_\d{4}$/.test(refKey)) throw new Error("Unbekannte Klimareferenz.");
  const ref = await cached(md + "|" + refKey, S.base + "calendar_ref/" + refKey + "/" + md + ".json.gz?v=" + v);
  if (ref.date !== iso || ref.stations_id !== S.idx.stations_id || ref.ref !== refKey) throw new Error("Referenzdatei passt nicht zum Tag.");
  return { base, ref };
}

async function loadDay(iso, refKey) {
  const { base, ref } = await fetchDay(iso, refKey);
  if (!ref) return base;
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
const rankN = () => { const n = Number($("eaRank").value); return [10, 25, 50, 100].includes(n) ? n : 10; };
const refLabel = () => (S.idx.references.find(r => r.key === refKey()) || {}).label || refKey();

function flagsFor(row, iso, dirSel = $("eaDirection").value) {
  const F = S.F, need = minYears(iso);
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
  const held = idx.stale || [];                                       // Abruf ausgefallen: letzter gültiger Stand derselben Quelle
  const box = $("eaIncomplete");
  box.hidden = !missing.length && !held.length && idx.complete !== false;
  if (box.hidden) return;
  const parts = [];
  if (missing.length) parts.push("Es fehlen: " + missing.map(sourceCountries).join(", ") + ". Diese Länder erscheinen ohne Stationen; es wurde keine andere Quelle eingesetzt.");
  if (held.length) parts.push("Nur mit letztem gültigem Stand: " + held.map(h => sourceCountries(h) + " (bis " + dateText(h.latest_date) + ")").join(", ") +
    ". Der heutige Abruf dieser Quellen ist fehlgeschlagen; es wurde keine andere Quelle eingesetzt.");
  $("eaIncompleteText").textContent = parts.join(" ") || "Der Export meldet sich als unvollständig.";
  $("eaIncompleteList").innerHTML = missing.map(m =>
    "<li><b>" + esc(sourceCountries(m)) + "</b> · " + esc(m.label) + ": " + esc(STATUS_LABEL[m.status] || m.status) +
    (m.message ? " · " + esc(m.message) : "") + "</li>").join("") +
    held.map(h => "<li><b>" + esc(sourceCountries(h)) + "</b> · " + esc(h.label) + ": letzter gültiger Stand bis " + esc(dateText(h.latest_date)) +
    (h.reason ? " · Abruf fehlgeschlagen: " + esc(h.reason) : "") + "</li>").join("");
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

// Quellen mit Status "ok", von denen am gewählten Tag keine einzige Station einen Wert hat (z. B. weil der Datenstand der Quelle früher endet).
// Sie werden ausdrücklich als fehlend gezeigt und nie durch eine andere Quelle ersetzt.
function sourceCountryMap() {
  if (S.srcCountriesFor !== S.stations) {
    const map = new Map();
    for (const st of S.stations) {
      const set = map.get(st.source.key) || new Set();
      set.add(st.country);
      map.set(st.source.key, set);
    }
    S.srcCountries = map; S.srcCountriesFor = S.stations;
  }
  return S.srcCountries;
}

function dayGaps(rowsAll, iso) {
  const F = S.F, have = new Set(), own = sourceCountryMap(), out = [];
  for (const r of rowsAll) have.add(S.stations[r[F.idx]].source.key);
  for (const src of S.idx.sources || []) {
    if (src.status !== "ok" || have.has(src.key)) continue;
    let countries = [...(own.get(src.key) || [])].map(code => ({ code, name: countryName(code), geo: CORE_GEO[code] || null }));
    if (!countries.length) {                                                                        // keine Station im Verzeichnis: Länder aus den Quellenangaben
      countries = (src.countries || []).filter(c => c !== "*").map(code => ({ code, name: (ISO_NAMES[code] || [code])[0], geo: (ISO_NAMES[code] || [])[1] || null }));
    }
    countries.sort((a, b) => a.name.localeCompare(b.name, "de"));
    out.push({ key: src.key, label: src.label, wild: (src.countries || []).includes("*"), countries, latest: src.latest_date || null, iso });
  }
  return out.sort((a, b) => gapName(a).localeCompare(gapName(b), "de"));                           // feste Reihenfolge in Tabelle, Zusammenfassung und Statuszeile
}

const gapName = g => g.wild
  ? "Rest-Europa" + (g.countries.length ? " (" + g.countries.length + (g.countries.length === 1 ? " Land)" : " Länder)") : "")
  : g.countries.map(c => c.name).join(", ") || g.label;
const gapText = g => g.latest && g.iso > g.latest
  ? "Datenstand der Quelle endet am " + dateText(g.latest)
  : "kein Stationswert an diesem Tag" + (g.latest ? " (Datenstand der Quelle " + dateText(g.latest) + ")" : "");
const gapTip = (g, c) => c.name + ": keine Stationswerte an diesem Tag · " + g.label + (g.latest ? " · Datenstand der Quelle " + dateText(g.latest) : "");
const gapLine = g => esc(gapName(g)) + " · " + esc(g.label) + ": " + esc(gapText(g));
const gapParagraph = gaps => gaps.length
  ? "<p><strong>Quellen ohne Werte an diesem Tag.</strong> " + gaps.map(gapLine).join("; ") +
    ". Diese Länder fehlen in allen Aussagen zu diesem Tag; es wurde keine andere Quelle eingesetzt.</p>"
  : "";

function missingMap(view = S.view) {
  const wanted = new Map();                                           // englischer Name -> Beschreibung
  for (const m of S.idx.missing || []) {
    for (const code of m.countries || []) {
      const names = ISO_NAMES[code];
      if (names) wanted.set(names[1], names[0] + ": keine nationalen Anomalien · " + m.label + " " + (STATUS_LABEL[m.status] || m.status));
    }
  }
  for (const g of view?.gaps || []) {
    for (const c of g.countries) if (c.geo && !wanted.has(c.geo)) wanted.set(c.geo, gapTip(g, c));
  }
  return wanted;
}

function geography() {
  S.geoPromise ??= fetch(GEOGRAPHY, { cache: "force-cache" })
    .then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .catch(e => { S.geoPromise = null; throw e; });
  return S.geoPromise;
}

function drawMissingCountries() {
  if (!S.map) return;
  const wanted = missingMap(), key = JSON.stringify([...wanted]);
  if (key === S.missingKey) return;                                   // gleiche Länder wie zuletzt: Ebene bleibt (die Animation ruft das für jeden Tag auf)
  S.missingKey = key;
  const mine = ++S.missingRev;
  if (S.missingLayer) { S.map.removeLayer(S.missingLayer); S.missingLayer = null; }
  if (!wanted.size) return;
  geography().then(data => {
    if (mine !== S.missingRev || !S.map) return;                      // inzwischen gibt es eine neuere Auswahl
    const features = (data.countries || []).filter(c => wanted.has(c.n) && Array.isArray(c.p))
      .map(c => ({ type: "Feature", properties: { name: c.n, tip: wanted.get(c.n) }, geometry: { type: "MultiPolygon", coordinates: c.p } }));
    if (!features.length) return;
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
  else if (m.kind === "anom") lines.push(row[F[m.anom]] === null ? (row[F[m.value]] === null ? "Kein Messwert dieser Größe an diesem Tag" : "Klimamittel fehlt (zu wenige Referenzjahre)") : esc(METRICS[$("eaMetric").value].label) + ": " + esc(anom(row[F[m.anom]])));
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

// Stationsauswahl: „year“ = aktiv (letzte Messung höchstens 12 Monate vor dem Datenstand), „all“ = alle Stationen im Export,
// „day“ = nur Stationen mit Wert am gewählten Tag. Eine Station mit Wert am gewählten Tag wird nie ausgeblendet; ohne Datum
// der letzten Messung (ältere Exporte) wird nichts als historisch eingestuft.
const ACTIVE_DAYS = 365;
const stationMode = () => { const e = $("eaStations"); return e && ["year", "all", "day"].includes(e.value) ? e.value : "all"; };
const ymdTime = iso => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || "")); return m ? Date.UTC(+m[1], +m[2] - 1, +m[3]) : null; };
function isHistoric(st) {
  if (!S.hasLast || st.lastTime === null || st.lastTime === undefined) return false;
  const ref = ymdTime((S.idx && (S.idx.latest_date_any || S.idx.default_date)) || "");
  return ref !== null && (ref - st.lastTime) / 86400000 > ACTIVE_DAYS;
}
function stationNote() {
  const mode = stationMode(), n = num(S.hiddenInactive || 0);
  if (mode === "day") return "nur Stationen mit Wert an diesem Tag: " + n + " ausgeblendet";
  if (mode === "year") return "aktive Stationen (Messung in den letzten 12 Monaten): " + n + " ausgeblendet";
  return "";
}

// Schalter „Stationen ohne Klimamittel ausblenden“: wirkt nur in der Anomalie-Darstellung und nur auf die Kartenpunkte (grau, gestrichelt). Kennzahlen,
// Ranglisten und Länderübersicht zählen diese Stationen unverändert weiter; die Zahl der ausgeblendeten Stationen steht ausdrücklich in Hinweis, Statuszeile und Export.
const hideNoRef = m => !!m && m.kind === "anom" && !!$("eaHideNoRef") && $("eaHideNoRef").checked;
function noRefNote() {
  const h = S.noRefHidden;
  if (!h) return "";
  const st = n => num(n) + (n === 1 ? " Station" : " Stationen");
  return st(h.ref) + " ohne Klimamittel (zu wenige Referenzjahre) ausgeblendet" + (h.noValue ? " · " + st(h.noValue) + " ohne Messwert dieser Größe ausgeblendet" : "");
}
function syncNoRefControl(m) {
  const box = $("eaHideNoRef"), hint = $("eaNoRefHint");
  if (!box || !hint) return;
  box.disabled = m.kind !== "anom";
  const text = m.kind !== "anom" ? "Nur in der Anomalie-Darstellung verfügbar." : noRefNote() ? noRefNote() + ". Kennzahlen und Länderübersicht zählen sie weiter." : "";
  hint.textContent = text; hint.hidden = !text;
}

function legendModel(m) {
  let items, strip = null;
  if (m.kind === "anom") {
    items = [];
    const labels = ANOM_EDGES.map(edgeText);
    strip = {
      colors: ANOM_COLORS, edges: ANOM_EDGES, labels,
      caption: "Anomalie in K · Randklassen offen (≤ " + labels[0] + ", ≥ " + labels[labels.length - 1] + ")",
      aria: "Farbskala der Anomalie in Kelvin, " + ANOM_COLORS.length + " Klassen mit den Grenzen " + labels.join(", ") + "; die äußeren Klassen sind offen."
    };
  }
  else if (m.kind === "tmax") items = [["< 0", "#466f9d"], ["10", "#7da6a5"], ["20", "#9dbb78"], ["30", "#e3a04e"], ["35", "#d66f43"], ["≥ 40 °C", "#7b1d2b"]];
  else if (m.kind === "tmean") items = [["< −10", "#3f4d86"], ["0", "#668bb1"], ["10", "#9abfb9"], ["15", "#d0c879"], ["20", "#e2aa58"], ["25", "#d77848"], ["≥ 30 °C", "#7f2430"]];
  else if (m.kind === "tmin") items = [["< −20", "#35275f"], ["−10", "#4f66a6"], ["0", "#79a6c7"], ["10", "#a9c9ba"], ["20", "#dfa05d"], ["≥ 25 °C", "#963342"]];
  else items = [["Warmrekord", REC_WARM], ["Kälterekord", REC_COLD], ["beides", REC_BOTH]];
  const notes = [];
  if (m.kind === "anom" && !S.hideNoRef) notes.push({ label: "ohne Klimamittel", color: NA_COLOR, dashed: true });
  if (stationMode() !== "day") notes.push({ label: "kein Wert an diesem Tag", color: NA_COLOR, faint: true });
  notes.push({ label: "Quelle fehlt oder ohne Werte an diesem Tag", color: "#c9b79c", square: true, border: "#8a6d3b" });
  return { items, strip, notes, text: m.kind !== "records" ? "Dicker dunkler Rand: Tagesrekord in der gewählten Richtung" : "" };
}

function stripHtml(t) {
  const k = t.colors.length;
  return '<div class="ea-strip" role="img" aria-label="' + esc(t.aria) + '"><div class="ea-strip-cap">' + esc(t.caption) + '</div><div class="ea-strip-bar">' +
    t.colors.map(c => '<div style="background:' + c + '"></div>').join("") + '</div><div class="ea-strip-ticks" aria-hidden="true">' +
    t.labels.map((l, j) => '<b style="left:' + ((j + 1) * 100 / k).toFixed(3) + '%">' + esc(l) + "</b>").join("") + "</div></div>";
}

function legend(m) {
  const g = legendModel(m);
  let html = (g.strip ? stripHtml(g.strip) : "") + g.items.map(x => '<span><i style="background:' + x[1] + '"></i>' + esc(x[0]) + "</span>").join("");
  for (const n of g.notes) {
    html += "<span><i" + (n.square ? ' class="sq"' : "") + ' style="background:' + n.color + (n.border ? ";border:1px dashed " + n.border : n.dashed ? ";border-style:dashed" : "") +
      (n.faint ? ";opacity:.4" : "") + '"></i>' + esc(n.label) + "</span>";
  }
  if (g.text) html += "<span>" + esc(g.text) + "</span>";
  $("eaLegend").innerHTML = html;
}

/* ------------------------------------------------------------------ Darstellung */
function render(day, iso, light) {
  const F = S.F, m = metric(), sel = $("eaCountry").value;
  const rowsAll = day.rows;
  S.rowByIdx = new Map(rowsAll.map(r => [r[F.idx], r]));
  S.flagsByIdx = new Map();
  for (const r of rowsAll) S.flagsByIdx.set(r[F.idx], flagsFor(r, iso));
  const inSel = st => !sel || st.country === sel;
  const rows = rowsAll.filter(r => inSel(S.stations[r[F.idx]]));
  const gaps = dayGaps(rowsAll, iso);

  S.hideNoRef = hideNoRef(m);
  legend(m);
  S.layer.clearLayers();
  const noVal = [], noAnom = [], withVal = [], rec = [];
  const sizeByAnom = $("eaSize").checked && m.kind === "anom", mode = stationMode();
  let hidden = 0, hiddenNoRef = 0, hiddenNoValue = 0;
  for (const st of S.stations) {
    if (!inSel(st) || !Number.isFinite(st.lat) || !Number.isFinite(st.lon)) continue;
    const row = S.rowByIdx.get(st.i);
    const flags = S.flagsByIdx.get(st.i) || [];
    let style;
    if (!row) {
      if (mode === "day" || (mode === "year" && isHistoric(st))) { hidden++; continue; }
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
    if (mode === "day" && v === null) { hidden++; continue; }                                                // Zeile vorhanden, aber ohne Messwert der gewählten Größe
    if (m.kind === "anom" && a === null) {
      if (S.hideNoRef) { if (v === null) hiddenNoValue++; else hiddenNoRef++; continue; }                // Schalter „ohne Klimamittel ausblenden“; die Zahl steht in Hinweis, Status und Export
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
  S.drawn = [...noVal, ...noAnom, ...withVal, ...rec];
  S.hiddenInactive = hidden;
  S.noRefHidden = S.hideNoRef ? { ref: hiddenNoRef, noValue: hiddenNoValue } : null;
  syncNoRefControl(m);
  S.drawnIdx = new Set(S.drawn.map(d => d[0].i));
  S.view = { m, iso, rows, rowsAll, gaps };
  drawMissingCountries();
  for (const [st, row, style] of S.drawn) {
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

  if (light) return;                                                                              // Animation: nur Karte und Kennzahlen
  lists(rows, m, iso);
  countryTable(rowsAll, m, iso);
  summary(rows, m, iso);
  if (S.selected !== null) select(S.selected, false); else detailEmpty();
  setTimeout(() => S.map && S.map.invalidateSize(), 50);
}

function rowButton(st, color, value, sub, stack) {
  return '<button type="button" class="ea-row' + (stack ? " stack" : "") + '" data-i="' + st.i + '" style="--row-color:' + color + '"><span><b>' + esc(st.name) + "</b><small>" + esc(sub) +
    "</small></span><strong>" + esc(value) + "</strong></button>";
}
const EMPTY = '<div class="ea-empty">Keine passenden Stationen.</div>';

function setScroll(el, on) {
  el.classList.toggle("scroll", on);
  if (on) { el.tabIndex = 0; el.setAttribute("role", "region"); } else { el.removeAttribute("tabindex"); el.removeAttribute("role"); }
}

function lists(rows, m, iso) {
  const F = S.F, st = i => S.stations[i], size = rankN();
  setScroll($("eaTopList"), size > 10); setScroll($("eaBottomList"), size > 10);
  const sub = r => countryName(st(r[F.idx]).country) + " · " + st(r[F.idx]).source.label;
  const records = rows.map(r => ({ r, f: S.flagsByIdx.get(r[F.idx]) || [] })).filter(x => x.f.length);
  const excess = (x, warm) => Math.max(0, ...x.f.filter(d => d.warm === warm).map(d => Math.abs((x.r[F[d.cur]] ?? 0) - (x.r[F[d.hi]] ?? 0))));
  const recRow = x => rowButton(st(x.r[F.idx]), recordColor(x.f), recordText(x.r, x.f), sub(x.r), true);
  if (m.kind === "records") {
    $("eaTopTitle").textContent = "Warmrekorde · größter Abstand";
    $("eaBottomTitle").textContent = "Kälterekorde · größter Abstand";
    const warm = records.filter(x => x.f.some(d => d.warm)).sort((a, b) => excess(b, true) - excess(a, true)).slice(0, size);
    const cold = records.filter(x => x.f.some(d => !d.warm)).sort((a, b) => excess(b, false) - excess(a, false)).slice(0, size);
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
    $("eaTopList").innerHTML = have.length ? [...have].sort((a, b) => b.v - a.v).slice(0, size).map(mk).join("") : EMPTY;
    $("eaBottomList").innerHTML = have.length ? [...have].sort((a, b) => a.v - b.v).slice(0, size).map(mk).join("") : EMPTY;
  }
  const dirSel = $("eaDirection").value;
  const counts = DIRECTIONS.filter(d => dirSel === "all" || dirSel === d.key).map(d => d.label + ": " + records.filter(x => x.f.includes(d)).length);
  $("eaRecordSummary").textContent = records.length + " von " + rows.length + " Stationen · " + counts.join(" · ") +
    " · ab " + minYears(iso) + " Messjahren am exakten Kalendertag";
  const order = [...records].sort((a, b) => Math.max(excess(b, true), excess(b, false)) - Math.max(excess(a, true), excess(a, false)));
  $("eaRecordList").innerHTML = order.length ? order.slice(0, 80).map(recRow).join("") +
    (order.length > 80 ? '<div class="ea-empty">… und ' + (order.length - 80) + " weitere</div>" : "") : '<div class="ea-empty">Keine Rekorde mit diesen Einstellungen.</div>';
}

function countryData(rowsAll, m, gaps = []) {
  const F = S.F, byCountry = new Map();
  for (const r of rowsAll) {
    const st = S.stations[r[F.idx]];
    const c = byCountry.get(st.country) || { code: st.country, n: 0, anom: 0, sum: 0, rec: 0, sources: new Set() };
    c.n++; c.sources.add(st.source.key);
    const a = r[F[m.anom]];
    if (a !== null) { c.anom++; c.sum += Number(a); }
    if ((S.flagsByIdx.get(r[F.idx]) || []).length) c.rec++;
    byCountry.set(st.country, c);
  }
  const info = Object.fromEntries((S.idx.sources || []).map(x => [x.key, x]));
  const present = [...byCountry.values()].map(c => {
    const srcs = [...c.sources].map(k => info[k]).filter(Boolean);
    return {
      code: c.code, name: countryName(c.code), sources: srcs.map(x => x.label), n: c.n, anom: c.anom, mean: c.anom ? c.sum / c.anom : null, rec: c.rec,
      latest: srcs.map(x => x.latest_date).filter(Boolean).sort().at(-1) || null
    };
  });
  const missing = [];
  for (const miss of S.idx.missing || []) {                                                       // fehlende Quellen ausdrücklich
    const codes = (miss.countries || []).includes("*") ? ["*"] : miss.countries || [];
    for (const code of codes) {
      missing.push({ name: code === "*" ? "übriges Europa" : (ISO_NAMES[code] || [code])[0], label: miss.label, status: miss.status, message: miss.message || "" });
    }
  }
  return { present, missing, gaps };
}

const anomalyColumnLabel = m => "Ø " + (m.kind === "anom" ? m.label : m.kind === "records" ? "Tmax-Anomalie" : "Anomalie " + m.label);

function countryTable(rowsAll, m, iso) {
  const body = document.querySelector("#eaCountries tbody"), sel = $("eaCountry").value;
  const data = countryData(rowsAll, m, S.view?.gaps || []);
  $("eaColMean").textContent = anomalyColumnLabel(m);
  const out = [];
  for (const c of data.present) {
    out.push({
      name: c.name, html:
        '<tr data-cc="' + esc(c.code) + '"' + (sel === c.code ? ' class="active"' : "") + "><td>" + esc(c.name) + "</td><td>" +
        esc(c.sources.join(", ") || "–") + '</td><td><span class="badge ok">' + STATUS_LABEL.ok + '</span></td><td class="num">' + num(c.n) +
        '</td><td class="num">' + num(c.anom) + (c.anom < c.n ? ' <small title="Stationen ohne Klimamittel in dieser Referenz">(' + num(c.n - c.anom) + " ohne)</small>" : "") +
        '</td><td class="num ' + (c.mean === null ? "" : c.mean > 0 ? "warm" : c.mean < 0 ? "cold" : "") + '">' + (c.mean === null ? "–" : anom(c.mean)) +
        '</td><td class="num">' + num(c.rec) + "</td><td>" + dateText(c.latest) + "</td></tr>"
    });
  }
  for (const miss of data.missing) {
    out.push({
      name: miss.name, html:
        '<tr class="missing"><td>' + esc(miss.name) + "</td><td>" + esc(miss.label) + '</td><td><span class="badge ' + esc(miss.status) + '">' +
        esc(STATUS_LABEL[miss.status] || miss.status) + '</span></td><td colspan="5"><b>Fehlt:</b> keine Stationen, keine Anomalien · ' + esc(miss.message) + "</td></tr>"
    });
  }
  for (const g of data.gaps) {                                                                    // Quelle ok, aber am Tag ohne Werte
    const names = g.wild ? g.countries.map(c => c.name).join(", ") : "";
    out.push({
      name: gapName(g), html:
        '<tr class="missing gap"><td>' + esc(gapName(g)) + "</td><td>" + esc(g.label) + '</td><td><span class="badge nodata">' + esc(STATUS_LABEL.nodata) +
        '</span></td><td class="num">0</td><td colspan="3"><b>Fehlt an diesem Tag:</b> keine Stationen, keine Anomalien · ' + esc(gapText(g)) +
        (names ? " · Länder: " + esc(names) : "") + "</td><td>" + dateText(g.latest) + "</td></tr>"
    });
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
  if (!S.drawnIdx || S.drawnIdx.has(i))                                                            // Auswahlring nur um sichtbare Stationen (nicht um ausgeblendete)
    L.circleMarker([st.lat, st.lon], { renderer: S.renderer, radius: 11, weight: 3, color: "#111", fillOpacity: 0, interactive: false }).addTo(S.selLayer);
  if (pan && S.map) S.map.setView([st.lat, st.lon], Math.max(S.map.getZoom(), 6), { animate: false });   // ohne Animation: Leaflet verwirft sonst den nächsten Kartenwechsel
  const row = S.rowByIdx.get(i);
  const head = "<h3>" + esc(st.name) + "</h3><p>" + esc(countryName(st.country)) + " · " + esc(st.source.label) + " · " + (st.elev === null || st.elev === undefined ? "Höhe unbekannt" : Math.round(st.elev) + " m") + " · " + dateText(iso) + "</p>";
  if (!row) { $("eaDetail").innerHTML = head + "<p>An diesem Tag liegt für diese Station kein Wert vor.</p>"; return; }
  // Klimamittel = Messwert minus Anomalie (aus dem Export abgeleitet; die Anomalie ist auf 0,1 K gerundet)
  const normalOf = k => { const v = row[F[k]], a = row[F[k + "_anom"]]; return v === null || v === undefined || a === null || a === undefined ? null : Number(v) - Number(a); };
  const noRef = k => {
    const base = k.replace("_anom", ""), nrm = normalOf(base);
    if (row[F[k]] === null && row[F[base]] !== null) return "<small>Klimamittel fehlt in " + esc(refLabel()) + "</small>";
    return "<small>Referenz " + esc(refLabel()) + (nrm === null ? "" : " · Klimamittel ≈ " + esc(temp(nrm))) + "</small>";
  };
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
  $("eaDetail").innerHTML = html + "</div>" +
    '<p class="ea-note">Klimamittel ≈ Messwert minus Anomalie, aus dem Export abgeleitet; wegen der Rundung der Anomalie auf 0,1 K bis zu ±0,1 K ungenau.</p>';
}

/* ------------------------------------------------------------------ Methode, Datenstand */
function method() {
  const idx = S.idx, rows = [];
  const add = (k, v) => rows.push("<dt>" + esc(k) + "</dt><dd>" + v + "</dd>");
  add("Jüngster ausreichend vollständiger Messtag", esc(dateText(idx.default_date)) + " (mindestens 50 % der maximalen Stationszahl im jeweiligen 14-Tage-Fenster)");
  add("Jüngster verfügbarer Messtag", esc(dateText(idx.latest_date_any)));
  add("Aktualisierung", "Alle sechs Stunden; Exportzeit und tatsächliche Messtage werden getrennt ausgewiesen.");
  add("Export erzeugt", esc(idx.generated_at ? new Date(idx.generated_at).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" }) : "unbekannt"));
  add("Einheiten", esc(idx.units || ""));
  add("Stationsauswahl", "Aktiv: Station hat in den letzten 12 Monaten vor dem Datenstand mindestens einen Tmax- oder Tmin-Wert (Datum der letzten Messung aus dem Export); Stationen mit Wert am gewählten Tag werden nie ausgeblendet. Alle Stationen: alle Stationen des Exports, auch ohne Wert am gewählten Tag (blass, „kein Wert an diesem Tag“). Nur mit Wert am gewählten Tag: nur Stationen mit Messwert der gewählten Größe. Der Export enthält nur Stationen mit Werten im Exportjahr.");
  add("Klimamittel", esc(idx.normals_rule?.text || ""));
  add("Ohne Klimamittel", "Stationen mit zu wenigen Referenzjahren haben für die gewählte Referenz kein Klimamittel und damit keine Anomalie; sie werden grau gestrichelt gezeigt und nie mit einer anderen Referenz oder Quelle ersetzt. Der Schalter „Stationen ohne Klimamittel ausblenden“ nimmt sie nur aus der Karte; die Kennzahlen und die Länderübersicht zählen sie weiter.");
  add("Referenzen", esc(idx.references.map(r => r.label).join(" · ")));
  add("Rekorde", esc(idx.record_year_rule || ""));
  add("Rekordstatus", esc(Object.entries(idx.status_codes || {}).map(([k, v]) => k + " = " + v).join(" · ")));
  add("Tmean", esc((idx.tmean?.definition || "") + " · berechnet. " + (idx.tmean?.note || "")));
  add("Fehlende Referenz", esc(idx.missing_reference || ""));
  const src = (idx.sources || []).map(s => "<li>" + esc(s.label) + ": " + esc(STATUS_LABEL[s.status] || s.status) + " · " + num(s.stations) +
    " Stationen" + (s.latest_date ? " · bis " + esc(dateText(s.latest_date)) : "") + (s.message ? " · " + esc(s.message) : "") + "</li>").join("");
  $("eaMethod").innerHTML = "<dl>" + rows.join("") + "</dl><h3>Quellen</h3><ul>" + src + "</ul>";
}

function ageDays(iso, today = new Date()) {
  if (!iso || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return null;
  const stamp = Date.parse(iso + "T00:00:00Z");
  return Number.isFinite(stamp) ? Math.floor((Date.UTC(today.getUTCFullYear(),today.getUTCMonth(),today.getUTCDate())-stamp)/86400000) : null;
}
function sourceFreshness(src, today = new Date()) {
  const age = ageDays(src.latest_date, today);
  return {age, state: src.status !== "ok" || age === null ? "fehlend" : age < 0 ? "ungültig" : age <= 2 ? "aktuell" : age <= 7 ? "verspätet" : "stark verspätet"};
}
function freshness() {
  const idx = S.idx, latest = idx.latest_date_any, full = idx.default_date;
  const built = idx.generated_at ? new Date(idx.generated_at).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" }) : "unbekannt";
  const count = iso => iso ? (idx.day_station_counts || {})[iso.slice(5)] || 0 : 0;
  const age = ageDays(full), hours = (Date.now()-Date.parse(idx.generated_at))/3600000;
  const stale = (age !== null && age >= 3) || hours > 12;
  $("eaFresh").textContent = "Jüngster Messtag: " + dateText(latest) + " (" + num(count(latest)) + " Stationen) · ausreichend vollständiger Tag: " + dateText(full) + " (" + num(count(full)) + " Stationen) · Export: " + built + (hours > 12 ? " · Export älter als 12 Stunden." : "") + (age !== null && age >= 3 ? " · Standardtag " + age + " Tage zurück." : "");
  $("eaFresh").style.color = stale ? "#9a5700" : "";
  for (const [id,label,iso] of [["eaLatestDate","Neuester Messtag",latest],["eaCompleteDate","Standardtag",full]]) {
    const button = $(id); if (!button) continue;
    button.textContent = label + ": " + dateText(iso);
    button.disabled = !S.dates.includes(iso);
  }
  const FR = window.DashboardFreshness;
  if (FR) {
    // Ampel je Quelle (Temperatur): grün 0–2, gelb 3–7, rot > 7 Tage, grau keine Daten; unabhängig vom Abrufstatus
    const entries = FR.temperatureEntries(idx, FR.todayUtc());
    entries.sort((a,b)=>FR.LEVELS[a.level].rank-FR.LEVELS[b.level].rank || (b.lag ?? 1e9)-(a.lag ?? 1e9) || a.source.localeCompare(b.source,"de"));
    $("eaSourceFreshSummary").textContent = "Aktualität der Länderquellen (Temperatur): " + FR.summaryText(entries);
    $("eaSourceFreshList").innerHTML = entries.map(e=>"<li>"+FR.badge(e)+"<strong>"+esc(e.source)+"</strong><span>"+esc(dateText(e.latest))+" · "+esc(FR.lagText(e))+(e.notes.length?" · "+esc(e.notes.join(" · ")):"")+"</span></li>").join("");
    if (entries.some(e=>e.level==="red"||e.level==="grey")) $("eaSourceFreshBox").open = true;
    allFreshness(idx);
    return;
  }
  const sources = (idx.sources || []).map(src => ({src,...sourceFreshness(src)}));
  const order = {"fehlend":0,"ungültig":1,"stark verspätet":2,"verspätet":3,"aktuell":4};
  sources.sort((a,b)=>order[a.state]-order[b.state] || (b.age ?? -1)-(a.age ?? -1) || a.src.label.localeCompare(b.src.label,"de"));
  const delayed = sources.filter(x=>x.state!=="aktuell").length;
  $("eaSourceFreshSummary").textContent = "Aktualität der Länderquellen: " + (sources.length-delayed) + " von " + sources.length + " aktuell" + (delayed ? " · " + delayed + " auffällig" : "");
  $("eaSourceFreshList").innerHTML = sources.map(({src,age,state})=>"<li><strong>"+esc(src.label)+"</strong> · "+esc(dateText(src.latest_date))+" · "+esc(age===null?"kein Datum":age+" Tage")+" · <span class='badge "+(state==="aktuell"?"ok":"failed")+"'>"+esc(state)+"</span>"+(src.stale?" · Abruf fehlgeschlagen, letzter gültiger Stand":"")+"</li>").join("");
}
// Matrix Temperatur | Niederschlag | Schneehöhe je Land (Niederschlag/Schnee aus europe_precip_snow/index.json)
async function allFreshness(idx) {
  const FR = window.DashboardFreshness, box = $("eaAllFresh");
  if (!FR || !box) return;
  let precip = null, note = "";
  try {
    const r = await fetch("europe_precip_snow/index.json?v=" + Date.now(), { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    precip = await r.json();
  } catch (e) { note = "<p>Niederschlag und Schnee nicht geladen (" + esc(e.message) + ").</p>"; }
  const rows = FR.matrix(idx, precip, FR.todayUtc()), all = rows.flatMap(r => [r.t, r.rr, r.sd]).filter(e => e.key && e.fetch !== "planned");
  const sum = p => esc(FR.summaryText(all.filter(e => e.param === p)));
  box.innerHTML = FR.legendHtml() + note + '<p class="ea-note"><strong>Temperatur:</strong> ' + sum("t") + " · <strong>Niederschlag:</strong> " + sum("rr") + " · <strong>Schneehöhe:</strong> " + sum("sd") + "</p>" + FR.matrixHtml(rows);
}

/* ------------------------------------------------------------------ Automatische Zusammenfassung */
// Regelbasiert: nur Zahlen aus den angezeigten Stationsdaten, keine Deutung, kein Textbaustein über Ursachen.
const MIN_COUNTRY_STATIONS = 5;
const median = list => {
  const a = [...list].sort((x, y) => x - y), n = a.length;
  return n ? (n % 2 ? a[(n - 1) / 2] : (a[n / 2 - 1] + a[n / 2]) / 2) : null;
};

function summary(rows, m, iso) {
  const F = S.F, box = $("eaSummaryBody"), sel = $("eaCountry").value, stOf = r => S.stations[r[F.idx]];
  const out = [];
  if (isSample()) out.push('<p class="ea-sample-line">Beispieldaten: Alle Zahlen beschreiben synthetisch erzeugte Werte, keine Messungen.</p>');
  const scope = sel ? "Auswahl: " + countryName(sel) : "Auswahl: alle Länder mit Daten";
  const gaps = (S.view?.gaps || []).filter(g => !sel || g.countries.some(c => c.code === sel));
  if (!rows.length) {
    box.innerHTML = out.join("") + "<p>Am " + esc(dateText(iso)) + " liegen für diese Auswahl keine Stationswerte vor (" + esc(scope) + ").</p>" + gapParagraph(gaps);
    return;
  }
  const nCountries = new Set(rows.map(r => stOf(r).country)).size;
  const total = S.counts[iso.slice(5)] || 0, full = S.counts[S.idx.default_date.slice(5)] || 0;
  let first = "<p><strong>Überblick.</strong> Am " + esc(dateText(iso)) + " liegen " + num(rows.length) + " Stationen aus " + num(nCountries) +
    (nCountries === 1 ? " Land" : " Ländern") + " vor (" + esc(scope) + ").";
  if (full && total < 0.5 * full) first += " Der Tag ist unvollständig: Es sind erst " + num(total) + " von " + num(full) + " Stationen des Standardtags eingegangen.";
  out.push(first + "</p>");
  out.push(gapParagraph(gaps));

  // Abweichung vom Klimamittel
  const smoothing = S.idx.normals_rule?.smoothing_days ?? "?";
  const stats = [["Tmax", "tx"], ["Tmean (berechnet)", "tm"], ["Tmin", "tn"]].map(([label, k]) => {
    const vals = rows.map(r => r[F[k + "_anom"]]).filter(v => v !== null && v !== undefined).map(Number);
    return { label, n: vals.length, med: median(vals), above: vals.filter(v => v > 0).length };
  }).filter(x => x.n);
  if (stats.length) {
    out.push("<p><strong>Abweichung vom Klimamittel</strong> (Referenz " + esc(refLabel()) + ", ±" + esc(smoothing) + " Tage geglättet). Median der Stationsabweichungen: " +
      stats.map(x => esc(x.label) + " " + anom(x.med) + " (" + num(x.n) + " Stationen, " + Math.round(100 * x.above / x.n) + "\u00a0% darüber)").join(" · ") + ".</p>");
  } else {
    out.push("<p><strong>Abweichung vom Klimamittel.</strong> In der Referenz " + esc(refLabel()) + " liegt für diese Auswahl an keiner Station ein Klimamittel vor.</p>");
  }
  const who = r => esc(stOf(r).name) + ", " + esc(countryName(stOf(r).country));
  const ext = [];
  for (const [label, k] of [["Tmax", "tx"], ["Tmin", "tn"]]) {
    const key = F[k + "_anom"], have = rows.filter(r => r[key] !== null && r[key] !== undefined);
    if (!have.length) continue;
    const hi = have.reduce((a, b) => b[key] > a[key] ? b : a), lo = have.reduce((a, b) => b[key] < a[key] ? b : a);
    ext.push(esc(label) + ": höchste " + anom(hi[key]) + " (" + who(hi) + "), niedrigste " + anom(lo[key]) + " (" + who(lo) + ")");
  }
  if (ext.length) out.push("<p><strong>Größte Einzelabweichungen.</strong> " + ext.join(" · ") + ".</p>");

  if (!sel) {
    const by = new Map();
    for (const r of rows) {
      const a = r[F.tm_anom];
      if (a === null || a === undefined) continue;
      const e = by.get(stOf(r).country) || { c: stOf(r).country, n: 0, sum: 0 };
      e.n++; e.sum += Number(a); by.set(e.c, e);
    }
    const list = [...by.values()].filter(e => e.n >= MIN_COUNTRY_STATIONS).map(e => ({ ...e, mean: e.sum / e.n })).sort((a, b) => b.mean - a.mean);
    const fmtC = e => esc(countryName(e.c)) + " " + anom(e.mean) + " (" + num(e.n) + ")";
    const lead = "<p><strong>Länder im Vergleich</strong> (Mittel der Tmean-Abweichung, nur Länder mit mindestens " + MIN_COUNTRY_STATIONS + " Stationen mit Klimamittel; in Klammern die Stationszahl). ";
    if (list.length >= 6) out.push(lead + "Höchste Landesmittel: " + list.slice(0, 3).map(fmtC).join(", ") + ". Niedrigste Landesmittel: " + list.slice(-3).reverse().map(fmtC).join(", ") + ".</p>");
    else if (list.length >= 2) out.push(lead + list.map(fmtC).join(", ") + ".</p>");
  }

  // Rekorde: immer alle vier Richtungen, mit der gewählten Mindestlänge
  const per = DIRECTIONS.map(d => ({ d, all: 0, fresh: 0, best: null }));
  let recStations = 0;
  for (const r of rows) {
    const flags = flagsFor(r, iso, "all");
    if (flags.length) recStations++;
    for (const d of flags) {
      const e = per.find(x => x.d === d);
      e.all++;
      if (r[F[d.st]] !== 1) continue;
      e.fresh++;
      const prev = r[F[d.hi]], cur = r[F[d.cur]];
      if (prev === null || prev === undefined || cur === null || cur === undefined) continue;
      const margin = Math.abs(Number(cur) - Number(prev));
      if (!e.best || margin > e.best.margin) e.best = { r, margin, prev, cur };
    }
  }
  const need = minYears(iso);
  let rec = "<p><strong>Rekorde</strong> (exakter Kalendertag, Reihen ab " + need + " Messjahren). ";
  if (!recStations) rec += "Keine Station mit neuem Rekord oder Gleichstand.";
  else {
    rec += num(recStations) + " von " + num(rows.length) + " Stationen mit mindestens einem Rekord oder Gleichstand: " +
      per.map(e => esc(e.d.label) + " " + num(e.all) + " (davon neu " + num(e.fresh) + ")").join(" · ") + ".";
    const bests = per.filter(e => e.best).map(e => esc(e.d.label) + " " + (e.d.warm ? "+" : "") + fmt1((e.d.warm ? 1 : -1) * e.best.margin / 10) + " K (" + who(e.best.r) + "; jetzt " +
      esc(temp(e.best.cur)) + ", bisher " + esc(temp(e.best.prev)) + ")");
    if (bests.length) rec += " Größter Abstand zum bisherigen Rekord: " + bests.join(" · ") + ".";
  }
  out.push(rec + "</p>");

  // Was fehlt
  const miss = S.idx.missing || [];
  if (miss.length) {
    out.push("<p><strong>Nicht enthalten.</strong> " + miss.map(x => esc(sourceCountries(x)) + " (" + esc(STATUS_LABEL[x.status] || x.status) + ")").join(", ") +
      ". Diese Länder fehlen in allen Aussagen; es wurde keine andere Quelle eingesetzt.</p>");
  }
  const noNormal = rows.filter(r => (r[F.tx] !== null && r[F.tx_anom] === null) || (r[F.tn] !== null && r[F.tn_anom] === null)).length;
  if (noNormal) out.push("<p><strong>Ohne Klimamittel.</strong> " + num(noNormal) + " Stationen haben in der Referenz " + esc(refLabel()) + " zu wenige Jahre und fehlen in den Abweichungen.</p>");
  out.push('<p class="ea-note">Automatisch aus den angezeigten Stationsdaten erzeugt, nicht redaktionell geprüft. Die Aussagen gelten für die Stationen mit Daten, nicht für Europa als Fläche; dicht besetzte Netze zählen stärker. Tmean ist berechnet: (Tmax + Tmin) / 2.</p>');
  box.innerHTML = out.join("");
}

/* ------------------------------------------------------------------ Export: CSV, PNG, PDF */
function csvCell(v) {
  if (v === null || v === undefined) return "";
  if (typeof v === "number") return Number.isFinite(v) ? String(v) : "";
  let t = String(v);
  if (/^[=+\-@\t\r]/.test(t)) t = "'" + t;                                  // Tabellenkalkulationen würden den Text sonst als Formel lesen
  return /[";\r\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
}
// Semikolon als Trenner, Dezimalpunkt, UTF-8 mit Kennung: öffnet in deutschem Excel direkt in Spalten
const csvFile = (header, rows) => "﻿" + [header, ...rows].map(r => r.map(csvCell).join(";")).join("\r\n") + "\r\n";

function saveBlob(blob, name) {
  const url = URL.createObjectURL(blob), a = document.createElement("a");
  a.href = url; a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
  return name;
}

function fileStem() {
  const v = S.view, key = $("eaMetric").value;
  const basis = v.m.kind === "records" ? "ab" + minYears(v.iso) + "jahre" : "ref" + refKey();
  const country = $("eaCountry").value ? "_" + $("eaCountry").value : "";
  return (isSample() ? "BEISPIELDATEN_" : "") + "europa_" + key + "_" + v.iso + "_" + basis + country;
}

function exportInfo(text, error) {
  const el = $("eaExportInfo");
  el.textContent = text;
  el.classList.toggle("error", !!error);
}

function needView() {
  if (!S.view || !S.map) throw new Error("Es sind noch keine Daten geladen.");
  return S.view;
}

function exportCsv() {
  const { iso, rows } = needView(), F = S.F, ref = refLabel();
  const t = v => v === null || v === undefined ? null : Number(v) / 10;
  const norm = (row, k) => { const v = row[F[k]], a = row[F[k + "_anom"]]; return v === null || v === undefined || a === null || a === undefined ? null : (Number(v) - Number(a)) / 10; };
  const status = v => v === 1 ? "neu" : v === 2 ? "eingestellt" : "kein";
  const header = ["datum", "station_id", "station", "land_code", "land", "quelle", "breite", "laenge", "hoehe_m",
    "tmax_c", "tmean_c_berechnet", "tmin_c", "referenz", "tmax_anomalie_k", "tmean_anomalie_k", "tmin_anomalie_k",
    "tmax_klimamittel_c_abgeleitet", "tmean_klimamittel_c_abgeleitet", "tmin_klimamittel_c_abgeleitet",
    "tmax_rekord_hoch_bisher_c", "tmax_rekord_hoch_status", "tmin_rekord_hoch_bisher_c", "tmin_rekord_hoch_status",
    "tmax_rekord_tief_bisher_c", "tmax_rekord_tief_status", "tmin_rekord_tief_bisher_c", "tmin_rekord_tief_status",
    "tmax_messjahre", "tmin_messjahre", "rekord_im_filter", "filter_min_messjahre", "beispieldaten"];
  const data = rows.map(row => {
    const st = S.stations[row[F.idx]];
    return [iso, st.id, st.name, st.country, countryName(st.country), st.source.label, st.lat, st.lon, st.elev === undefined ? null : st.elev,
      t(row[F.tx]), t(row[F.tm]), t(row[F.tn]), ref, t(row[F.tx_anom]), t(row[F.tm_anom]), t(row[F.tn_anom]),
      norm(row, "tx"), norm(row, "tm"), norm(row, "tn"),
      t(row[F.tx_hi]), status(row[F.tx_hi_status]), t(row[F.tn_hi]), status(row[F.tn_hi_status]),
      t(row[F.tx_lo]), status(row[F.tx_lo_status]), t(row[F.tn_lo]), status(row[F.tn_lo_status]),
      row[F.tx_years], row[F.tn_years], flagsFor(row, iso).map(d => d.key).join("|"), minYears(iso), isSample() ? "ja" : "nein"];
  });
  const name = saveBlob(new Blob([csvFile(header, data)], { type: "text/csv;charset=utf-8" }), fileStem() + "_stationen.csv");
  return name + " · " + num(data.length) + " Stationen";
}

function exportCountriesCsv() {
  const { m, rowsAll, gaps } = needView(), data = countryData(rowsAll, m, gaps);
  const header = ["land_code", "land", "status", "quellen", "stationen", "mit_anomalie", "mittlere_anomalie_k", "anomalie_bezug", "rekordstationen", "datenstand", "meldung", "beispieldaten"];
  const bezug = anomalyColumnLabel(m).replace(/^Ø /, "") + ", Referenz " + refLabel();
  const sample = isSample() ? "ja" : "nein";
  const rows = [
    ...data.present.map(c => [c.code, c.name, "vorhanden", c.sources.join(", "), c.n, c.anom, c.mean === null ? null : Math.round(c.mean * 10) / 100, bezug, c.rec, c.latest, "", sample]),
    ...data.missing.map(x => ["", x.name, x.status, x.label, null, null, null, "", null, null, x.message, sample]),
    ...data.gaps.flatMap(g => (g.countries.length ? g.countries : [{ code: "", name: gapName(g) }]).map(c =>
      [c.code, c.name, "ohne_werte", g.label, 0, 0, null, "", 0, g.latest, gapText(g), sample]))
  ].sort((a, b) => String(a[1]).localeCompare(String(b[1]), "de"));
  const name = saveBlob(new Blob([csvFile(header, rows)], { type: "text/csv;charset=utf-8" }), fileStem() + "_laender.csv");
  return name + " · " + num(rows.length) + " Zeilen";
}

function loadJsPdf() {
  if (window.jspdf?.jsPDF) return Promise.resolve(window.jspdf.jsPDF);
  S.pdfPromise ??= new Promise((resolve, reject) => {
    const tag = document.createElement("script");
    tag.async = true; tag.src = JSPDF_SRC;
    tag.onload = () => window.jspdf?.jsPDF ? resolve(window.jspdf.jsPDF) : reject(new Error("Die PDF-Bibliothek wurde nicht initialisiert."));
    tag.onerror = () => { tag.remove(); reject(new Error("Die PDF-Bibliothek (" + JSPDF_SRC + ") ist nicht erreichbar.")); };
    document.head.appendChild(tag);
  }).catch(e => { S.pdfPromise = null; throw e; });
  return S.pdfPromise;
}

const basisText = (m, iso) => m.kind === "records"
  ? "Rekorde ab " + minYears(iso) + " Messjahren am exakten Kalendertag"
  : "Referenz " + refLabel() + " (±" + (S.idx.normals_rule?.smoothing_days ?? "?") + " Tage geglättet)";
const exportBasis = (m, iso) => m.kind === "anom" || m.kind === "records" ? basisText(m, iso)
  : "Messwerte" + (m.kind === "tmean" ? ", Tmean berechnet als (Tmax+Tmin)/2" : "") + " · Referenz der Zählung ohne Klimamittel: " + refLabel();

// Alles, was der Export braucht, in Kartenpixeln des aktuellen Ausschnitts (Aussehen wie auf dem Bildschirm)
async function exportModel() {
  const { m, iso, gaps: dayGapList } = needView();
  let geo;
  try { geo = await geography(); } catch (e) { throw new Error("Die Länderumrisse konnten nicht geladen werden: " + e.message); }
  const size = S.map.getSize(), W = size.x, H = size.y;
  const proj = (lat, lon) => { const q = S.map.latLngToContainerPoint([lat, lon]); return [q.x, q.y]; };
  const missing = missingMap(), base = [], gaps = [];
  for (const c of geo.countries || []) {
    if (!Array.isArray(c.p) || !c.p.length) continue;
    const rings = [];
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const poly of c.p) for (const ring of poly) {
      const r = ring.map(([lon, lat]) => proj(lat, lon));
      for (const [x, y] of r) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
      rings.push(r);
    }
    if (x1 < 0 || x0 > W || y1 < 0 || y0 > H) continue;                       // liegt außerhalb des Ausschnitts
    (missing.has(c.n) ? gaps : base).push(rings);
  }
  const dots = [];
  for (const [st, , style] of S.drawn) {
    const [x, y] = proj(st.lat, st.lon), r = (style.radius || 4) + (style.weight || 1);
    if (x < -r || x > W + r || y < -r || y > H + r) continue;
    dots.push({ x, y, r: style.radius || 4, fill: style.fillColor, fillOpacity: style.fillOpacity ?? 1, stroke: style.color, strokeOpacity: style.opacity ?? 1,
      width: style.weight ?? 1, dash: style.dashArray ? String(style.dashArray).split(/[ ,]+/).map(Number) : null });
  }
  const idx = S.idx, sel = $("eaCountry").value, g = legendModel(m);
  const entries = [
    ...g.items.map(([label, color]) => ({ label, color })),
    ...g.notes.map(n => ({ label: n.label, color: n.color, square: n.square, dashed: n.dashed, faint: n.faint, border: n.border })),
    ...(g.text ? [{ label: g.text, text: true }] : [])
  ];
  const kpi = id => $(id).textContent;
  const lines = [
    exportBasis(m, iso) + (sel ? " · " + countryName(sel) : ""),
    kpi("eaKpiStations") + " Stationen mit Wert · " + kpi("eaKpiAnomaly") + " mit Anomalie · " + kpi("eaKpiNoRef") + " ohne Klimamittel · " + kpi("eaKpiRecords") + " Rekordstationen"
  ];
  if (stationNote()) lines.push("Stationsauswahl: " + stationNote());
  if (noRefNote()) lines.push("Klimamittel: " + noRefNote() + " (in den Kennzahlen mitgezählt)");
  const gapKeys = new Set(dayGapList.map(g => g.key));
  const okSources = (idx.sources || []).filter(x => x.status === "ok" && !gapKeys.has(x.key)).map(x => x.label);
  const footer = [
    "Quellen: " + (okSources.join(", ") || "keine"),
    "Datenstand " + dateText(idx.data_through) + " · Export erzeugt " + (idx.generated_at ? new Date(idx.generated_at).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" }) : "unbekannt") +
      " · Tmean = (Tmax+Tmin)/2, berechnet"
  ];
  if ((idx.missing || []).length) footer.push("Fehlende Quellen (in der Karte gestrichelt, es springt keine andere Quelle ein): " + idx.missing.map(x => sourceCountries(x) + " (" + (STATUS_LABEL[x.status] || x.status) + ")").join(", "));
  if (dayGapList.length) footer.push("Quellen ohne Werte an diesem Tag (in der Karte gestrichelt, es springt keine andere Quelle ein): " + dayGapList.map(g => gapName(g) + " · " + g.label + ": " + gapText(g)).join("; "));
  footer.push("Länderumrisse: Natural Earth (gemeinfrei), ohne Hintergrundkacheln · Climate Dashboard · Europa: Anomalien und Rekorde");
  return { size: { x: W, y: H }, title: m.label + " · " + dateText(iso) + (sel ? " · " + countryName(sel) : ""), lines, entries, strip: g.strip, footer, base, gaps, dots, sample: isSample(), iso };
}

function buildExport(model) {
  const M = 24, mw = Math.round(model.size.x), mh = Math.round(model.size.y);
  const W = Math.max(mw + 2 * M, 440), mx = Math.round((W - mw) / 2), inner = W - 2 * M;
  const tmp = document.createElement("canvas").getContext("2d");
  const measure = (text, size, bold) => { tmp.font = (bold ? "700 " : "400 ") + size + "px Arial, Helvetica, sans-serif"; return tmp.measureText(text).width; };
  const wrap = (text, size, bold, maxW) => {
    const lines = []; let cur = "";
    for (const word of String(text).split(/\s+/).filter(Boolean)) {
      const t = cur ? cur + " " + word : word;
      if (cur && measure(t, size, bold) > maxW) { lines.push(cur); cur = word; } else cur = t;
    }
    if (cur) lines.push(cur);
    return lines;
  };
  const texts = [], BANNER = model.sample ? 30 : 0;
  let y = BANNER + M;
  for (const t of wrap(model.title, 22, true, inner)) { y += 26; texts.push({ text: t, size: 22, bold: true, color: "#1b3045", x: M, y }); }
  y += 3;
  for (const line of model.lines) for (const t of wrap(line, 12.5, false, inner)) { y += 17; texts.push({ text: t, size: 12.5, color: "#44566a", x: M, y }); }
  y += 12;
  const my = y;
  y += mh + 14;
  const legend = [], strip = model.strip;
  let lx = M, ly = y + 8, bandLay = null;
  if (strip) {                                                                   // Farbband mit den Klassengrenzen zwischen den Flächen
    const sw = Math.max(20, Math.min(36, Math.floor(inner / strip.colors.length)));
    bandLay = { x: M, y: y + 15, sw, h: 14 };
    ly = y + 57;
  }
  for (const e of model.entries) {
    const w = (e.text ? 0 : 20) + measure(e.label, 11, false) + 16;
    if (lx > M && lx + w > W - M) { lx = M; ly += 20; }
    legend.push({ ...e, x: lx, y: ly });
    lx += w;
  }
  y = ly + 14;
  const foot = [];
  for (const line of model.footer) for (const t of wrap(line, 10.5, false, inner)) { y += 14; foot.push({ text: t, size: 10.5, color: "#536a7f", x: M, y }); }
  const H = Math.ceil(y + M);

  const pal = mapPalette();
  const paint = p => {
    p.rect(0, 0, W, H, "#ffffff");
    if (BANNER) {
      p.rect(0, 0, W, BANNER, "#fff0b3"); p.rect(0, BANNER - 3, W, 3, "#c99a00");
      p.text("BEISPIELDATEN · SYNTHETISCH ERZEUGT · KEINE MESSWERTE", W / 2, 20, { size: 14, bold: true, color: "#4a3b00", align: "center" });
    }
    for (const t of texts) p.text(t.text, t.x, t.y, t);
    p.rect(mx, my, mw, mh, pal.sea);
    p.clip(mx, my, mw, mh);
    const shift = rings => rings.map(r => r.map(([x, yy]) => [x + mx, yy + my]));
    for (const rings of model.base.concat(model.gaps)) p.rings(shift(rings), { fill: pal.land, fillOpacity: .94, stroke: pal.line, strokeOpacity: .95, width: 1.1 });   // Land auch unter der Schraffur, wie auf der Seite
    for (const rings of model.gaps) p.rings(shift(rings), { fill: "#c9b79c", fillOpacity: .62, stroke: "#8a6d3b", strokeOpacity: 1, width: 1.4, dash: [6, 4] });
    for (const d of model.dots) p.circle(d.x + mx, d.y + my, d.r, d);
    if (model.sample) {
      const label = "BEISPIELDATEN", a = 25 * Math.PI / 180, w0 = p.measure(label, 100, true);
      const size = Math.max(18, Math.min(100 * .86 * mw / (w0 * Math.cos(a)), mh / 5)), w = w0 * size / 100;      // passt in die Karte, wird nicht angeschnitten
      const cx = mx + mw / 2, cy = my + mh / 2;
      p.text(label, cx - Math.cos(a) * w / 2, cy + Math.sin(a) * w / 2 + size * .3, { size, bold: true, color: "#b3261e", alpha: .24, angle: 25 });
    }
    p.unclip();
    p.frame(mx, my, mw, mh, pal.line, 1);
    if (bandLay) {
      const { x, y: by, sw, h } = bandLay, k = strip.colors.length;
      p.text(strip.caption, x, by - 6, { size: 11, bold: true, color: "#1b3045" });
      strip.colors.forEach((c, i) => p.rect(x + i * sw, by, sw + (i < k - 1 ? .6 : 0), h, c));          // leichte Überlappung gegen Haarlinien zwischen den Flächen
      p.frame(x, by, sw * k, h, "#6d7f8f", 1);
      strip.labels.forEach((t, j) => p.text(t, x + (j + 1) * sw, by + h + 12, { size: 10, color: "#1b3045", align: "center" }));
    }
    for (const e of legend) {
      if (e.text) { p.text(e.label, e.x, e.y + 8, { size: 11, color: "#536a7f" }); continue; }
      const sw = { fill: e.color, fillOpacity: e.faint ? .4 : 1, stroke: e.border || "#26313a", strokeOpacity: e.faint ? .4 : .55, width: 1, dash: e.dashed || e.border ? [3, 2] : null };
      if (e.square) p.rings([[[e.x, e.y - 2], [e.x + 12, e.y - 2], [e.x + 12, e.y + 10], [e.x, e.y + 10]]], sw);
      else p.circle(e.x + 6, e.y + 4, 6, sw);
      p.text(e.label, e.x + 20, e.y + 8, { size: 11, color: "#1b3045" });
    }
    for (const t of foot) p.text(t.text, t.x, t.y, t);
  };
  return { W, H, paint };
}

function canvasPainter(W, H, scale) {
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(W * scale); canvas.height = Math.round(H * scale);
  const g = canvas.getContext("2d");
  if (!g) throw new Error("Die Zeichenfläche konnte nicht erstellt werden.");
  g.scale(scale, scale);
  g.lineJoin = "round";
  const stroke = (st, alpha) => { g.globalAlpha = alpha ?? 1; g.strokeStyle = st.stroke; g.lineWidth = st.width ?? 1; g.setLineDash(st.dash || []); g.stroke(); g.globalAlpha = 1; g.setLineDash([]); };
  const fill = (st, rule) => { g.globalAlpha = st.fillOpacity ?? 1; g.fillStyle = st.fill; rule ? g.fill(rule) : g.fill(); g.globalAlpha = 1; };
  const font = (size, bold) => (bold ? "700 " : "400 ") + size + "px Arial, Helvetica, sans-serif";
  return {
    canvas,
    rect(x, y, w, h, color) { g.fillStyle = color; g.fillRect(x, y, w, h); },
    frame(x, y, w, h, color, width) { g.strokeStyle = color; g.lineWidth = width; g.strokeRect(x + .5, y + .5, w - 1, h - 1); },
    clip(x, y, w, h) { g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip(); },
    unclip() { g.restore(); },
    rings(rings, st) {
      g.beginPath();
      for (const ring of rings) { ring.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.closePath(); }
      if (st.fill) fill(st, "evenodd");
      if (st.stroke) stroke(st, st.strokeOpacity);
    },
    circle(x, y, r, st) {
      g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2);
      if (st.fill) fill(st);
      if (st.stroke && st.width) stroke(st, st.strokeOpacity);
    },
    text(t, x, y, o) {
      g.save();
      g.font = font(o.size, o.bold); g.fillStyle = o.color || "#000"; g.globalAlpha = o.alpha ?? 1; g.textBaseline = "alphabetic";
      g.textAlign = o.align || "left";
      g.translate(x, y);
      if (o.angle) g.rotate(-o.angle * Math.PI / 180);                       // Winkel gegen den Uhrzeigersinn, wie im PDF
      g.fillText(t, 0, 0);
      g.restore();
    },
    measure(t, size, bold) { g.save(); g.font = font(size, bold); const w = g.measureText(t).width; g.restore(); return w; }
  };
}

// Die Standardschrift des PDF kennt nur Latin-1: übrige Zeichen werden ersetzt statt als Kauderwelsch ausgegeben
const pdfText = t => String(t).replace(/[‐-―−]/g, "-").replace(/≤/g, "<=").replace(/≥/g, ">=").replace(/…/g, "...")
  .replace(/[‘’]/g, "'").replace(/[“”]/g, '"').replace(/[^ -~ -ÿ]/g, "?");

function pdfPainter(jsPDF, W, H, title) {
  const pageW = H > W ? 595.28 : 841.89, k = pageW / W, pageH = H * k;
  const doc = new jsPDF({ orientation: pageH > pageW ? "portrait" : "landscape", unit: "pt", format: [pageW, pageH], compress: true });
  doc.setProperties({ title: pdfText(title), subject: "Europa: Anomalien und Rekorde", creator: "Climate Dashboard", author: "Climate Dashboard" });
  const alpha = (f, s) => doc.setGState(new doc.GState({ opacity: f, "stroke-opacity": s }));
  const dash = d => doc.setLineDashPattern(d && d.length ? d.map(v => v * k) : [], 0);
  const lineStyle = st => { doc.setDrawColor(st.stroke); doc.setLineWidth((st.width ?? 1) * k); dash(st.dash); };
  const reset = () => { alpha(1, 1); dash(null); };
  return {
    doc,
    rect(x, y, w, h, color) { doc.setFillColor(color); doc.rect(x * k, y * k, w * k, h * k, "F"); },
    frame(x, y, w, h, color, width) { doc.setDrawColor(color); doc.setLineWidth(width * k); doc.rect(x * k, y * k, w * k, h * k, "S"); },
    clip(x, y, w, h) { doc.saveGraphicsState(); doc.rect(x * k, y * k, w * k, h * k, null); doc.clip(); doc.discardPath(); },
    unclip() { doc.restoreGraphicsState(); },
    rings(rings, st) {
      alpha(st.fill ? st.fillOpacity ?? 1 : 1, st.strokeOpacity ?? 1);                 // Zustand vor dem Pfad: zwischen Pfadoperatoren nicht erlaubt
      if (st.fill) doc.setFillColor(st.fill);
      if (st.stroke) lineStyle(st);
      for (const ring of rings) {
        ring.forEach(([x, y], i) => i ? doc.lineTo(x * k, y * k) : doc.moveTo(x * k, y * k));
        doc.close();
      }
      if (st.fill && st.stroke) doc.fillStrokeEvenOdd(); else if (st.fill) doc.fillEvenOdd(); else doc.stroke();
      reset();
    },
    circle(x, y, r, st) {
      alpha(st.fillOpacity ?? 1, st.strokeOpacity ?? 1);
      if (st.fill) doc.setFillColor(st.fill);
      const hasLine = st.stroke && st.width;
      if (hasLine) lineStyle(st);
      doc.circle(x * k, y * k, r * k, st.fill && hasLine ? "FD" : st.fill ? "F" : "S");
      reset();
    },
    text(t, x, y, o) {
      doc.setFont("helvetica", o.bold ? "bold" : "normal");
      doc.setFontSize(o.size * k);
      doc.setTextColor(o.color || "#000000");
      alpha(o.alpha ?? 1, o.alpha ?? 1);
      const opt = {};
      if (o.align) opt.align = o.align;
      if (o.angle) opt.angle = o.angle;
      doc.text(pdfText(t), x * k, y * k, opt);
      reset();
    },
    measure(t, size, bold) { doc.setFont("helvetica", bold ? "bold" : "normal"); doc.setFontSize(size * k); return doc.getTextWidth(pdfText(t)) / k; }
  };
}

async function exportPng() {
  const model = await exportModel(), lay = buildExport(model);
  const scale = Math.min(3, Math.max(1, 2400 / lay.W)), p = canvasPainter(lay.W, lay.H, scale);
  lay.paint(p);
  const blob = await new Promise((resolve, reject) => p.canvas.toBlob(b => b ? resolve(b) : reject(new Error("Das Bild konnte nicht erzeugt werden.")), "image/png"));
  return saveBlob(blob, fileStem() + ".png") + " · " + p.canvas.width + " × " + p.canvas.height + " px";
}

async function exportPdf() {
  const jsPDF = await loadJsPdf();
  const model = await exportModel(), lay = buildExport(model);
  const p = pdfPainter(jsPDF, lay.W, lay.H, model.title);
  lay.paint(p);
  return saveBlob(p.doc.output("blob"), fileStem() + ".pdf") + " · Vektor";
}

async function runExport(button, task) {
  button.disabled = true;
  exportInfo("Wird erzeugt …");
  try {
    exportInfo("Gespeichert: " + await task());
  } catch (e) {
    console.error(e);
    exportInfo("Export fehlgeschlagen: " + e.message, true);
  } finally {
    button.disabled = false;
  }
}

/* ------------------------------------------------------------------ Animation der Tage */
const A = { playing: false, token: 0, days: [] };
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const ANIM_HINT = "Spielt die Tage bis zum gewählten Datum ab.";

function animWindow() {
  const n = Number($("eaAnimDays").value) || 14, end = S.dates.indexOf(currentIso());
  return end < 0 ? [] : S.dates.slice(Math.max(0, end - n + 1), end + 1);
}

function animUi(playing) {
  const b = $("eaPlay");
  b.textContent = playing ? "❚❚ Anhalten" : "▶ Abspielen";
  $("eaAnimDays").disabled = playing;
}

function animShow(i) {
  const slider = $("eaAnimPos"), text = "Tag " + (i + 1) + " von " + A.days.length + " · " + dateText(A.days[i]);
  slider.value = i;
  slider.setAttribute("aria-valuetext", text);
  $("eaAnimInfo").textContent = text;
}

function animReset() {                                                  // anderes Datum gewählt: das Fenster der letzten Animation gilt nicht mehr
  if (A.playing) return;
  A.days = [];
  const slider = $("eaAnimPos");
  slider.disabled = true; slider.max = 0; slider.value = 0;
  $("eaAnimInfo").textContent = ANIM_HINT;
}

function stopAnim() {
  if (!A.playing) return false;
  A.playing = false; A.token++;
  animUi(false);
  return true;
}

async function playAnim() {
  if (A.playing) { stopAnim(); await draw(); return; }
  if (!S.ready) return;
  const days = animWindow();
  if (days.length < 2) { $("eaAnimInfo").textContent = "Vor dem gewählten Datum liegen zu wenige Tage vor."; return; }
  const token = ++A.token;
  A.days = days; A.playing = true;
  animUi(true);
  const slider = $("eaAnimPos");
  slider.max = days.length - 1; slider.disabled = false;
  let failed = false;
  for (let i = 0; i < days.length && token === A.token; i++) {
    const started = performance.now();
    for (let j = i + 1; j <= i + 3 && j < days.length; j++) fetchDay(days[j], refKey()).catch(() => {});      // Vorladen; Fehler zeigt der Schritt selbst
    $("eaDate").value = days[i];
    animShow(i);
    const result = await draw(true);
    if (token !== A.token) return;                                      // angehalten
    if (result === false) { failed = true; break; }                     // fehlende Tagesdatei: nicht überspringen, sondern anhalten
    const wait = Number($("eaAnimSpeed").value) - (performance.now() - started);
    if (wait > 0 && i < days.length - 1) await sleep(wait);
  }
  if (token !== A.token) return;
  A.playing = false;
  animUi(false);
  if (failed) $("eaAnimInfo").textContent = "Animation angehalten: " + dateText($("eaDate").value) + " konnte nicht geladen werden.";
  await draw();                                                         // vollständige Darstellung für den letzten Tag
  if (!failed) $("eaAnimInfo").textContent = "Animation beendet · " + dateText($("eaDate").value) + ". Mit dem Regler zurückspringen.";
}

/* ------------------------------------------------------------------ Ablauf */
async function draw(light) {
  const rev = ++S.rev;
  try {
    const iso = currentIso();
    if (!light) setStatus(dateText(iso) + " wird geladen …");
    const day = await loadDay(iso, refKey());
    if (rev !== S.rev) return "stale";
    S.iso = iso;
    render(day, iso, light);
    const n = S.counts[iso.slice(5)] || 0, full = S.counts[S.idx.default_date.slice(5)] || 0;
    const partial = full && n < 0.5 * full ? " · Tag unvollständig: " + num(n) + " von " + num(full) + " Stationen" : "";
    const gapNote = S.view.gaps.length ? " · Quellen ohne Werte an diesem Tag: " + S.view.gaps.map(gapName).join(", ") : "";
    const activeNote = (stationNote() ? " · " + stationNote() : "") + (noRefNote() ? " · " + noRefNote() : "");
    setStatus(metric().label + " · " + dateText(iso) + " · " + num(day.rows.length) + " Stationen · " + basisText(metric(), iso) + partial + gapNote + activeNote);
    $("eaMapTitle").textContent = metric().label + " · " + dateText(iso);
    return true;
  } catch (e) {
    if (rev !== S.rev) return "stale";
    console.error(e);
    setStatus("Tag konnte nicht geladen werden: " + e.message, true);
    return false;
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
  for (const id of ["eaMetric", "eaRef", "eaDirection", "eaYears", "eaCountry", "eaDate", "eaSize", "eaStations", "eaHideNoRef"]) $(id).addEventListener("change", () => {
    if (!S.ready) return;
    if (id === "eaDate") { stopAnim(); animReset(); }
    if (id === "eaCountry") { S.selected = null; fitCountry(); }
    if (id === "eaStations") S.stationsPicked = true;               // eigene Wahl bleibt bestehen (Standard „aktiv“ nur, solange nicht gewählt)
    draw(A.playing);                                                // während der Animation nur der leichte Durchlauf
  });
  $("eaRank").addEventListener("change", () => { if (S.ready && S.view) lists(S.view.rows, S.view.m, S.view.iso); });
  const step = delta => {
    const wasPlaying = stopAnim();
    const i = S.dates.indexOf(currentIso()), j = i + delta;
    if (i >= 0 && j >= 0 && j < S.dates.length) { $("eaDate").value = S.dates[j]; animReset(); draw(); }
    else if (wasPlaying) draw();
  };
  $("eaPrev").addEventListener("click", () => S.ready && step(-1));
  $("eaNext").addEventListener("click", () => S.ready && step(1));
  $("eaReload").addEventListener("click", () => start(true));
  for (const [id, key] of [["eaLatestDate","latest_date_any"],["eaCompleteDate","default_date"]]) {
    const b = $(id);
    if (b) b.addEventListener("click", () => {
      if (!S.ready || !S.dates.includes(S.idx[key])) return;
      $("eaDate").value = S.idx[key]; $("eaDate").dispatchEvent(new Event("change"));
    });
  }
  const slider = $("eaAnimPos");
  slider.addEventListener("input", () => {
    if (!S.ready || !A.days.length) return;
    stopAnim();
    const i = Number(slider.value);
    $("eaDate").value = A.days[i]; animShow(i); draw(true);
  });
  slider.addEventListener("change", () => { if (S.ready && A.days.length) draw(); });
  $("eaPlay").addEventListener("click", () => { playAnim(); });
  $("eaPng").addEventListener("click", ev => runExport(ev.currentTarget, exportPng));
  $("eaPdf").addEventListener("click", ev => runExport(ev.currentTarget, exportPdf));
  $("eaCsv").addEventListener("click", ev => runExport(ev.currentTarget, exportCsv));
  $("eaCsvCountries").addEventListener("click", ev => runExport(ev.currentTarget, exportCountriesCsv));
  document.addEventListener("visibilitychange", () => { if (document.hidden && stopAnim()) draw(); });
  document.addEventListener("click", ev => {
    const btn = ev.target.closest(".ea-row[data-i]");
    if (btn) { select(Number(btn.dataset.i), true); revealMap(); return; }
    const tr = ev.target.closest("#eaCountries tr[data-cc]");
    if (tr) {
      const code = tr.dataset.cc;
      $("eaCountry").value = $("eaCountry").value === code ? "" : code;
      S.selected = null; fitCountry(); draw(A.playing);
    }
  });
}

// Die Ranglisten liegen unter der Karte (Mobil, Tablet und jetzt auch am Desktop): nach einem Klick die Karte ins Bild holen, falls sie nicht sichtbar ist.
function revealMap() {
  const el = $("eaMap");
  if (!el || !el.scrollIntoView) return;
  const r = el.getBoundingClientRect(), vh = window.innerHeight || document.documentElement.clientHeight;
  const visible = Math.min(r.bottom, vh) - Math.max(r.top, 0);
  if (visible >= .7 * Math.min(r.height, vh)) return;                                            // überwiegend sichtbar: nicht scrollen
  const calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" });
}

function fitCountry() {
  const code = $("eaCountry").value;
  if (!S.map) return;
  const pts = S.stations.filter(s => !code || s.country === code).map(s => [s.lat, s.lon]).filter(p => Number.isFinite(p[0]) && Number.isFinite(p[1]));
  if (code && pts.length) S.map.fitBounds(pts, { padding: [30, 30], maxZoom: 8, animate: false });
  else S.map.fitBounds([[34, -12], [71, 34]], { animate: false });
}

const narrow = window.matchMedia("(max-width: 820px)");
const syncControls = () => { $("eaControlsBox").open = !narrow.matches; $("eaIncompleteBox").open = !narrow.matches; };
syncControls();
narrow.addEventListener("change", syncControls);
bind();
start(false);
window.europaStationsanomalien = { state: S, acol, syncStationChoice };                 // nur für Prüfungen in der Browserkonsole
})();
