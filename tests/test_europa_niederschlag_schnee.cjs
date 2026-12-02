// Europa · Niederschlag und Schnee: reine Hilfsfunktionen (Klassen, Messfenster, Monatsvollständigkeit, Kennzahlen, Diagramme).
const assert = require("node:assert/strict");
const A = require("../europa_niederschlag_schnee.js");

// Klassen: negative Grenzen gehören zur kleineren Klasse, positive zur größeren
const d1 = A.SCALES.d1.edges;
assert.equal(A.classIndex(-1, d1), 4); assert.equal(A.classIndex(0, d1), 5); assert.equal(A.classIndex(1, d1), 6);
assert.equal(A.classIndex(-50, d1), 0); assert.equal(A.classIndex(50, d1), 10);
assert.equal(A.classIndex(1, A.SCALES.snow.edges), 0); assert.equal(A.classIndex(200, A.SCALES.snow.edges), 6);
for (const sc of Object.values(A.SCALES)) assert.equal(sc.colors.length, sc.edges.length + 1, "eine Farbe mehr als Grenzen");
assert.equal(A.colorFor("sd", 0), "#f4f3ee"); assert.equal(A.colorFor("rr", 0), "#f4f3ee"); assert.equal(A.colorFor("sd", null), "#aeb6bc");
assert.notEqual(A.colorFor("sd_d1", 0), "#f4f3ee", "Änderung 0 ist neutral, nicht „trocken“");

// Messfenster: Datum = Beginn des 24-Stunden-Fensters
assert.equal(A.windowText("rr", "2026-12-01"), "Niederschlag vom 1.12.2026, 06 UTC, bis 2.12.2026, 06 UTC");
assert.equal(A.windowText("rr48", "2026-12-01"), "Niederschlag vom 30.11.2026, 06 UTC, bis 2.12.2026, 06 UTC");
assert.equal(A.windowText("rr7", "2026-03-01"), "Niederschlag vom 23.2.2026, 06 UTC, bis 2.3.2026, 06 UTC");
assert.equal(A.windowText("rrm", "2026-12-31"), "Niederschlag vom 1.12.2026, 06 UTC, bis 1.1.2027, 06 UTC");
assert.ok(A.windowText("sd_d7", "2026-12-08").includes("1.12.2026"));

// Monatssumme: erwartete Tage, Fensterbeginn mitten im Monat
assert.equal(A.expectedMonthDays("2026-12-05", "2026-08-25"), 5);
assert.equal(A.expectedMonthDays("2026-09-03", "2026-09-02"), 2);
assert.equal(A.expectedMonthDays("2024-02-29", "2024-01-01"), 29);

// Kennzahlen
const F = Object.fromEntries(["idx", "rr", "rr_f", "rr48", "rr7", "rrm", "rrm_n", "sd", "sd_f", "sd_d1", "sd_d7"].map((k, i) => [k, i]));
const st = [{ name: "A", country: "AT" }, { name: "B", country: "AT" }, { name: "C", country: "DE" }, { name: "D", country: "DE" }];
const rows = [
  [0, 0, 1, null, null, 0, 5, 0, 0, -3, null],
  [1, 125, 0, 200, null, 400, 5, 120, 2, 15, 40],
  [2, 3, 0, 4, null, 30, 4, 4, 0, null, null],
  [3, null, 0, null, null, null, 0, null, 0, null, null]
];
let s = A.stats(rows, F, st, "sd");
assert.deepEqual([s.n, s.wet, s.max, s.maxSt.name, s.th.join(",")], [3, 2, 120, "B", "1,1,1"]);
assert.equal(s.provisional, 1);
s = A.stats(rows, F, st, "rr");
assert.deepEqual([s.n, s.wet, s.max, s.th.join(",")], [3, 2, 12.5, "1,0,0"]);
s = A.stats(rows, F, st, "rrm", { iso: "2026-12-05", windowFirst: "2026-08-25" });
assert.deepEqual([s.n, s.incomplete, s.max], [2, 1, 40], "unvollständiger Monat wird nicht gezählt");
s = A.stats(rows, F, st, "sd_d1");
assert.deepEqual([s.n, s.max, s.min, s.th.join(",")], [2, 15, -3, "1,0"]);
assert.equal(A.fmtValue("sd_d1", 15, true), "+15 cm"); assert.equal(A.fmtValue("sd_d1", -3, true), "−3 cm"); assert.equal(A.fmtValue("rr", 12.5), "12,5 mm");

// Diagramme
assert.deepEqual(A.niceTicks(0, 1, 5), [0, .2, .4, .6, .8, 1]);
assert.equal(A.pathWithGaps([0, 1, 2, 3], [10, null, 20, 30]), "M0.0 10.0M2.0 20.0L3.0 30.0");
const D = ["2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01"];
let m = A.chartModel("rr", D, [1.2, 0, null, 7.7], "2026-11-30");
assert.equal(m.bars.length, 2, "0 mm und fehlende Tage ohne Balken"); assert.equal(m.missing.length, 1); assert.ok(Math.abs(m.cum.total - 8.9) < 1e-9); assert.ok(m.sel !== null);
m = A.chartModel("sd", D, [10, null, 12, 14], "2026-12-01");
assert.equal((m.line.match(/M/g) || []).length, 2, "Lücke trennt den Linienzug"); assert.equal(m.dots.length, 1, "einzelner Wert als Punkt"); assert.equal(m.areas.length, 2);
assert.equal(A.chartModel("sd", D, [null, null, null, null], "2026-12-01").empty, true);
const svg = A.chartSvg(m, 'Test <"&>', "cm");
assert.ok(svg.includes("&lt;&quot;&amp;&gt;") && !svg.includes('<"&>'), "aria-label wird maskiert");
console.log("Europa Niederschlag und Schnee: Klassen, Messfenster, Monatsvollständigkeit, Kennzahlen, Diagramme OK.");
