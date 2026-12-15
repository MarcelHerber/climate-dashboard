// Zwischenspeicher für areaRows/aggregatePeriod (js/core.js) liefern exakt die alten Ergebnisse.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const core = fs.readFileSync(path.join(__dirname, "..", "js", "core.js"), "utf8");
const start = core.indexOf("// Performance (12/2026)");
const seriesAt = core.indexOf("function seriesFor(");
const end = core.indexOf("\n}\n", seriesAt) + 3;
assert.ok(start > 0 && seriesAt > start && end > seriesAt, "Funktionsblock in js/core.js gefunden");
const block = core.slice(start, end);

function load(data) {
  const ctx = vm.createContext({monthlyData: data});
  vm.runInContext("var monthlyData = this.monthlyData;\n" + block +
    "\nthis.api = {areaRows, aggregatePeriod, seriesFor, setData: d => { monthlyData = d; }};", ctx);
  return ctx.api;
}

// Referenz = Implementierung vor der Optimierung
function refSeries(data, area, selection, param) {
  const rows = data.filter(item => item.area === area);
  const keysFor = (year) => {
    const y = Number(year);
    if (/^\d{2}$/.test(selection)) return [{year: y, month: Number(selection)}];
    const map = {spring: [3, 4, 5], summer: [6, 7, 8], autumn: [9, 10, 11]};
    if (map[selection]) return map[selection].map(month => ({year: y, month}));
    if (selection === "winter") return [{year: y - 1, month: 12}, {year: y, month: 1}, {year: y, month: 2}];
    return Array.from({length: 12}, (_, i) => ({year: y, month: i + 1}));
  };
  const agg = (year) => {
    const byDate = new Map(rows.map(item => [item.date, item]));
    const keys = keysFor(year);
    const entries = keys.map(k => byDate.get(`${k.year}-${String(k.month).padStart(2, "0")}`));
    if (entries.some(e => !e || e[param] === null || e[param] === undefined)) return null;
    if (param === "temp") {
      let w = 0, d = 0;
      entries.forEach((e, i) => { const days = new Date(keys[i].year, keys[i].month, 0).getDate(); w += e.temp * days; d += days; });
      return w / d;
    }
    return entries.reduce((s, e) => s + e[param], 0);
  };
  const years = [...new Set(rows.map(item => Number(item.date.slice(0, 4))))].sort((a, b) => a - b);
  return years.map(year => ({year, value: agg(year)})).filter(x => x.value !== null && Number.isFinite(x.value));
}

function synthetic(seed = 3) {
  let s = seed;
  const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
  const data = [];
  for (const area of ["Deutschland", "Bayern", "Hamburg"]) {
    for (let y = 1881; y <= 2026; y++) {
      for (let m = 1; m <= 12; m++) {
        if (y === 2026 && m > 11) continue;
        data.push({area, date: `${y}-${String(m).padStart(2, "0")}`,
          temp: rnd() < 0.01 ? null : Math.round((8 + 9 * Math.sin((m - 4) / 12 * 2 * Math.PI) + rnd()) * 10) / 10,
          rain: Math.round(rnd() * 1200) / 10});
      }
    }
  }
  return data;
}

test("seriesFor liefert für alle Zeiträume exakt die bisherigen Werte", () => {
  const data = synthetic();
  const api = load(data);
  for (const area of ["Deutschland", "Bayern", "Hamburg", "Nirgendwo"])
    for (const sel of ["01", "07", "12", "spring", "summer", "autumn", "winter", "year"])
      for (const param of ["temp", "rain"])
        assert.deepEqual(JSON.parse(JSON.stringify(api.seriesFor(area, sel, param))), refSeries(data, area, sel, param), `${area} ${sel} ${param}`);
});

test("Aufrufer dürfen die Rückgabe verändern, ohne den Speicher zu verfälschen", () => {
  const api = load(synthetic());
  const a = api.areaRows("Bayern");
  const n = a.length;
  a.reverse(); a.length = 3;
  const b = api.areaRows("Bayern");
  assert.equal(b.length, n);
  assert.equal(b[0].date, "1881-01");
});

test("neuer Datensatz und nachträglich ergänzte Zeilen werden erkannt", () => {
  const data = synthetic();
  const api = load(data);
  const before = api.seriesFor("Hamburg", "year", "rain").length;
  data.push(...Array.from({length: 12}, (_, i) => ({area: "Hamburg", date: `2027-${String(i + 1).padStart(2, "0")}`, temp: 9, rain: 50})));
  assert.equal(api.seriesFor("Hamburg", "year", "rain").length, before + 1);
  api.setData(data.filter(r => r.area !== "Hamburg"));
  assert.equal(api.areaRows("Hamburg").length, 0);
  const rows = api.areaRows("Bayern");
  const v1 = api.aggregatePeriod(rows, 2000, "year", "rain");
  rows.push({area: "Bayern", date: "2099-01", rain: 1});
  assert.equal(api.aggregatePeriod(rows, 2000, "year", "rain"), v1);
});
