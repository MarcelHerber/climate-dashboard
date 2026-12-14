/* Aktualitätsampel für die Europa-Stationsquellen (Temperatur, Niederschlag, Schneehöhe getrennt).
   Ein technisch erfolgreicher Abruf macht eine Quelle nicht aktuell: Bewertet wird allein der jüngste
   veröffentlichte Messtag, und zwar für jede Quelle und jeden Parameter für sich.

   Rückstand = Kalendertage (UTC) zwischen heute und dem Ende des jüngsten Messzeitraums:
     Temperatur  – Messtag (Tmax/Tmin des Tages)
     Schneehöhe  – Messtag (Morgentermin)
     Niederschlag – Folgetag des Datums, denn das 24-Stunden-Fenster endet dort um 06 UTC
   Stufen: grün 0–2 Tage, gelb 3–7 Tage, rot über 7 Tage, grau keine Daten (oder ein Datum in der Zukunft). */
(function (root) {
"use strict";

const LEVELS = {
  green: { label: "aktuell", rank: 3 },
  yellow: { label: "verspätet", rank: 2 },
  red: { label: "stark verspätet", rank: 1 },
  grey: { label: "keine Daten", rank: 0 }
};
const PARAMS = { t: "Temperatur", rr: "Niederschlag", sd: "Schneehöhe" };
const NAMES = {
  AT: "Österreich", BE: "Belgien", BG: "Bulgarien", CH: "Schweiz", CY: "Zypern", CZ: "Tschechien", DE: "Deutschland", DK: "Dänemark",
  EE: "Estland", ES: "Spanien", FI: "Finnland", FR: "Frankreich", GB: "Vereinigtes Königreich", GR: "Griechenland", HR: "Kroatien",
  HU: "Ungarn", IE: "Irland", IS: "Island", IT: "Italien", LT: "Litauen", LU: "Luxemburg", LV: "Lettland", MT: "Malta", NL: "Niederlande",
  NO: "Norwegen", PL: "Polen", PT: "Portugal", RO: "Rumänien", RS: "Serbien", SE: "Schweden", SI: "Slowenien", SK: "Slowakei",
  UA: "Ukraine", UK: "Vereinigtes Königreich", "*": "Übriges Europa"
};
const isoOk = s => typeof s === "string" && /^\d{4}-\d{2}-\d{2}$/.test(s) && Number.isFinite(Date.parse(s + "T00:00:00Z"));
const dayNum = s => Math.round(Date.parse(s + "T00:00:00Z") / 864e5);
function todayUtc(now = new Date()) { return now.toISOString().slice(0, 10); }
function addDays(iso, n) { const d = new Date(iso + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); }
const dateText = iso => isoOk(iso) ? new Date(iso + "T12:00:00Z").toLocaleDateString("de-DE", { timeZone: "UTC" }) : "–";
const countryName = c => NAMES[c] || c;

function lagDays(latest, param, today) {
  if (!isoOk(latest) || !isoOk(today)) return null;
  const end = param === "rr" ? addDays(latest, 1) : latest;
  return dayNum(today) - dayNum(end);
}
function levelFor(lag) {
  if (lag === null || lag === undefined || !Number.isFinite(lag) || lag < 0) return "grey";
  return lag <= 2 ? "green" : lag <= 7 ? "yellow" : "red";
}
// Fehlermeldungen kurz halten (Frost liefert z. B. ganze JSON-Antworten): „reason“ bevorzugen.
function shorten(msg, max = 160) {
  const text = String(msg || ""), reason = text.match(/"reason"\s*:\s*"([^"]+)"/);
  const t = (reason ? reason[1] : text).replace(/\s+/g, " ").trim();
  return t.length > max ? t.slice(0, max - 1) + "…" : t;
}
// Bewertung eines Parameters einer Quelle. fetch: "ok" | "stale" | "failed" | "planned" | sonstiges
function assess(latest, param, today, fetch = "ok", extra = {}) {
  const lag = fetch === "planned" ? null : lagDays(latest, param, today);
  const level = fetch === "planned" ? "grey" : levelFor(lag);
  let label = LEVELS[level].label;
  if (fetch === "planned") label = "geplant";
  else if (lag !== null && lag < 0) label = "Datum in der Zukunft";
  const notes = [];
  if (fetch === "stale") notes.push("aktueller Abruf fehlgeschlagen, gezeigt wird der letzte erfolgreiche");
  if (fetch === "failed") notes.push("Abruf fehlgeschlagen");
  if (extra.message && fetch !== "ok") notes.push(shorten(extra.message));
  const { message, ...rest } = extra;
  return { ...rest, param, latest: isoOk(latest) ? latest : null, lag, level, label, fetch, notes };
}

// Einträge je Quelle und Parameter aus den beiden Exporten
function temperatureEntries(idx, today) {
  // s.stale: Abruf heute ausgefallen, der Export zeigt den letzten gültigen Stand derselben Quelle (Status bleibt "ok").
  return ((idx && idx.sources) || []).map(s => assess(s.latest_date, "t", today,
    s.status === "ok" ? (s.stale ? "stale" : "ok") : s.status === "missing" || s.status === "failed" ? "failed" : s.status,
    { key: s.key, source: s.label, countries: s.countries || [],
      message: s.status !== "ok" ? s.message || "" : s.stale ? s.stale.reason || "" : "" }));
}
function precipEntries(idx, today) {
  const out = [];
  for (const s of (idx && idx.sources) || []) for (const p of ["rr", "sd"]) {
    const n = s["stations_" + p] || 0;
    out.push(assess(n ? s["latest_" + p] : null, p, today, s.status, { key: s.key, source: s.label, countries: s.countries || [], stations: n, message: s.message || "" }));
  }
  for (const s of (idx && idx.planned) || []) for (const p of ["rr", "sd"]) out.push(assess(null, p, today, "planned", { key: s.key, source: s.label, countries: s.countries || [] }));
  return out;
}

// Matrix: eine Zeile je Land, Spalten Temperatur, Niederschlag, Schneehöhe. Länder ohne Quelle: grau „nicht angebunden“.
function matrix(anomalyIdx, precipIdx, today = todayUtc()) {
  const rows = new Map();
  const row = c => rows.get(c) || rows.set(c, { code: c, name: countryName(c), t: null, rr: null, sd: null }).get(c);
  const entries = [...temperatureEntries(anomalyIdx, today), ...precipEntries(precipIdx, today)];
  for (const e of entries) for (const c of e.countries.length ? e.countries : ["*"]) {
    const r = row(c), cur = r[e.param];
    // Mehrere Quellen je Land und Parameter (sollte nicht vorkommen): die schlechteste zählt.
    if (!cur || LEVELS[e.level].rank < LEVELS[cur.level].rank) r[e.param] = e;
  }
  const temperatureLoaded = !!anomalyIdx, precipLoaded = !!precipIdx;
  for (const r of rows.values()) for (const p of ["t", "rr", "sd"]) {
    const loaded = p === "t" ? temperatureLoaded : precipLoaded;
    if (!r[p]) r[p] = { param: p, latest: null, lag: null, level: "grey", label: loaded ? "nicht angebunden" : "Export nicht geladen", fetch: "none", notes: [] };
  }
  return [...rows.values()].sort((a, b) => (a.code === "*") - (b.code === "*") || a.name.localeCompare(b.name, "de"));
}
function counts(entries) {
  const c = { green: 0, yellow: 0, red: 0, grey: 0 };
  for (const e of entries) c[e.level]++;
  return c;
}
function worst(entries) {
  return entries.reduce((w, e) => !w || LEVELS[e.level].rank < LEVELS[w].rank ? e.level : w, null) || "grey";
}

/* ------------------------------------------------------------------ HTML */
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
function lagText(e) {
  if (e.lag === null) return e.label;
  if (e.lag < 0) return "Datum in der Zukunft";
  return e.lag === 1 ? "1 Tag Rückstand" : e.lag + " Tage Rückstand";
}
// Farbe nie allein: Punkt plus Wort.
function badge(e) {
  return '<span class="fr-badge fr-' + e.level + '" title="' + esc(PARAMS[e.param] + ": " + e.label + (e.notes.length ? " · " + e.notes.join(" · ") : "")) + '"><i aria-hidden="true"></i>' + esc(e.label) + "</span>";
}
function cell(e) {
  const parts = ['<td class="fr-cell">', badge(e)];
  if (e.latest) parts.push("<small>" + esc(dateText(e.latest)) + (e.param === "rr" ? " (Fenster bis " + esc(dateText(addDays(e.latest, 1))) + ", 06 UTC)" : "") + " · " + esc(lagText(e)) + "</small>");
  if (e.notes.length) parts.push("<small>" + esc(e.notes.join(" · ")) + "</small>");
  parts.push("</td>");
  return parts.join("");
}
function sourceLabel(r) {
  const labels = [...new Set(["t", "rr", "sd"].map(p => r[p] && r[p].key ? r[p].source : null).filter(Boolean))];
  return labels.join(" · ");
}
function matrixHtml(rows, opt = {}) {
  const head = '<thead><tr><th scope="col">Land</th><th scope="col">Temperatur</th><th scope="col">Niederschlag</th><th scope="col">Schneehöhe</th><th scope="col">Quellen</th></tr></thead>';
  const body = rows.map(r => "<tr" + (opt.highlight && opt.highlight === r.code ? ' class="active"' : "") + "><th scope=\"row\">" + esc(r.name) + "</th>" + cell(r.t) + cell(r.rr) + cell(r.sd) + "<td><small>" + esc(sourceLabel(r)) + "</small></td></tr>").join("");
  return '<div class="ea-table-wrap" tabindex="0" role="region" aria-label="Aktualität aller Quellen, scrollbar"><table class="fr-table">' + head + "<tbody>" + body + "</tbody></table></div>";
}
function legendHtml() {
  return '<p class="fr-legend">' + ["green", "yellow", "red", "grey"].map(l => '<span class="fr-badge fr-' + l + '"><i aria-hidden="true"></i>' + esc(LEVELS[l].label) + "</span>").join(" ") +
    " <span>grün 0–2 Tage, gelb 3–7 Tage, rot über 7 Tage Rückstand (Kalendertage, UTC). Beim Niederschlag zählt das Ende des 24-Stunden-Fensters am Folgetag um 06 UTC.</span></p>";
}
function summaryText(entries) {
  const c = counts(entries), n = entries.length;
  return c.green + " von " + n + " aktuell" + (c.yellow ? " · " + c.yellow + " verspätet" : "") + (c.red ? " · " + c.red + " stark verspätet" : "") + (c.grey ? " · " + c.grey + " ohne Daten" : "");
}

const API = { shorten, LEVELS, PARAMS, todayUtc, addDays, lagDays, levelFor, assess, temperatureEntries, precipEntries, matrix, counts, worst, badge, cell, matrixHtml, legendHtml, summaryText, lagText, countryName };
if (typeof module !== "undefined" && module.exports) module.exports = API;
else root.DashboardFreshness = API;
})(typeof window === "undefined" ? globalThis : window);
