// Aktualitätsampel: gleiche Regeln wie scripts/source_freshness.py (Temperatur, Niederschlag, Schneehöhe getrennt).
const assert = require("node:assert/strict");
const F = require("../dashboard_freshness.js");
const d = "2026-12-02";
assert.equal(F.lagDays("2026-12-01", "t", d), 1); assert.equal(F.lagDays("2026-12-01", "rr", d), 0); assert.equal(F.lagDays("2026-12-02", "sd", d), 0);
assert.deepEqual([null, -1, 0, 2, 3, 7, 8, 63].map(F.levelFor), ["grey", "grey", "green", "green", "yellow", "yellow", "red", "red"]);
assert.equal(F.assess("2026-09-30", "t", d).level, "red"); assert.equal(F.assess("2026-11-28", "t", d).level, "yellow");
assert.equal(F.assess("2026-11-29", "rr", d).lag, 2); assert.equal(F.assess("2026-11-28", "rr", d).level, "yellow");
assert.equal(F.assess(null, "rr", d, "planned").label, "geplant"); assert.equal(F.assess("2026-12-05", "t", d).label, "Datum in der Zukunft");
// Erfolgreicher Abruf mit altem Datenstand bleibt rot
const t = F.temperatureEntries({ sources: [{ key: "imgw_pl", label: "IMGW", status: "ok", latest_date: "2026-09-30", countries: ["PL"] }] }, d);
assert.equal(t[0].level, "red"); assert.equal(t[0].lag, 63);
// Abruf ausgefallen, letzter gültiger Stand übernommen (Status bleibt "ok", Kennzeichnung über stale)
const held = F.temperatureEntries({ sources: [{ key: "arso_si", label: "ARSO", status: "ok", latest_date: "2026-11-30", countries: ["SI"],
  message: "Aktueller Abruf fehlgeschlagen …", stale: { reason: "HTTPError: HTTP Error 503: Service Unavailable", last_success_at: "2026-12-08T19:00:00+00:00" } }] }, d)[0];
assert.equal(held.fetch, "stale"); assert.equal(held.level, "green"); assert.equal(held.lag, 2);
assert.ok(held.notes[0].includes("letzte erfolgreiche") && held.notes[1].includes("503"), "Ersatzstand und Ausfallgrund sichtbar");
assert.equal(t[0].fetch, "ok"); assert.equal(t[0].notes.length, 0);
const frostMsg = 'Frost HTTP 403: { "error" : { "code" : 403, "reason" : "The estimated number of observations (361479) exceeds the maximum number allowed (100000)" } }';
const p = F.precipEntries({ sources: [
  { key: "frost", label: "Frost", status: "failed", countries: ["NO"], stations_rr: 0, stations_sd: 0, message: frostMsg },
  { key: "mch", label: "MCH", status: "ok", countries: ["CH"], stations_rr: 5, latest_rr: "2026-11-30", stations_sd: 5, latest_sd: "2026-12-01" },
  { key: "smhi", label: "SMHI", status: "stale", countries: ["SE"], stations_rr: 5, latest_rr: "2026-11-20", stations_sd: 0 }],
  planned: [{ key: "dmi", label: "DMI", countries: ["DK"] }] }, d);
assert.deepEqual(p.map(e => [e.key, e.param, e.level, e.lag]), [["frost", "rr", "grey", null], ["frost", "sd", "grey", null], ["mch", "rr", "green", 1], ["mch", "sd", "green", 1],
  ["smhi", "rr", "red", 11], ["smhi", "sd", "grey", null], ["dmi", "rr", "grey", null], ["dmi", "sd", "grey", null]]);
assert.ok(p[0].notes.join(" ").includes("The estimated number of observations") && !p[0].notes.join(" ").includes("{"), "Fehlermeldung gekürzt auf reason");
assert.ok(p[4].notes[0].includes("letzte erfolgreiche"));
// Matrix: Temperatur aktuell verdeckt keinen fehlenden Niederschlag
const rows = F.matrix({ sources: [{ key: "frost_no", label: "Frost", status: "ok", latest_date: "2026-12-02", countries: ["NO"] },
  { key: "ghcn", label: "GHCN", status: "ok", latest_date: "2026-11-23", countries: ["*"] }] },
  { sources: [{ key: "frost", label: "Frost", status: "failed", countries: ["NO"], stations_rr: 0, stations_sd: 0 }], planned: [{ key: "dmi", label: "DMI", countries: ["DK"] }] }, d);
const no = rows.find(r => r.code === "NO"), dk = rows.find(r => r.code === "DK"), rest = rows[rows.length - 1];
assert.deepEqual([no.t.level, no.rr.level, no.sd.level], ["green", "grey", "grey"]);
assert.deepEqual([dk.t.label, dk.rr.label], ["nicht angebunden", "geplant"]);
assert.equal(rest.code, "*"); assert.equal(rest.t.level, "red");
assert.equal(F.matrix(null, { sources: [], planned: [] }, d).length, 0);
assert.equal(F.matrix({ sources: [{ key: "x", label: "X", status: "ok", latest_date: d, countries: ["DE"] }] }, null, d)[0].rr.label, "Export nicht geladen");
assert.equal(F.summaryText([...t, ...p.filter(e => e.fetch !== "planned")]), "2 von 7 aktuell · 2 stark verspätet · 3 ohne Daten");
const html = F.matrixHtml(rows);
assert.ok(html.includes("fr-badge fr-red") && html.includes("stark verspätet") && html.includes("Übriges Europa"));
assert.ok(!F.badge({ param: "t", level: "red", label: "<b>", notes: ['"x"'] }).includes("<b>"), "maskiert");
console.log("Aktualitätsampel: Stufen, Niederschlagsfenster, Matrix und Maskierung OK.");
