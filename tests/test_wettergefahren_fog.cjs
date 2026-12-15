// Wettergefahren: MOSMIX-Nebel. Ein Fenster ohne MOSMIX-Stunde darf nicht als "Keine" erscheinen
// (falsche Entwarnung), sondern als "Keine Daten".
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "..", "wettergefahren.js"), "utf8");

function extract(name) {
  const start = source.indexOf("function " + name + "(");
  assert.ok(start >= 0, name + " fehlt");
  let depth = 0;
  for (let i = source.indexOf("{", start); i < source.length; i++) {
    if (source[i] === "{") depth++;
    if (source[i] === "}" && --depth === 0) return source.slice(start, i + 1);
  }
  throw new Error("unvollständige Funktion " + name);
}

function element() {
  return {
    children: [], textContent: "", style: {}, className: "",
    replaceChildren() { this.children = []; },
    append(...items) { this.children.push(...items); },
  };
}

function run(period, extra = {}) {
  const elements = { metrics: element(), availability: element(), rainCoverage: element() };
  const context = {
    data: { fog_source: { product: "DWD MOSMIX-L" }, periods: [period], ...extra },
    decoded: { wind: new Uint8Array(4), fog: null },
    currentPeriod: 0, currentDuration: 6, currentType: "all",
    TYPES: { wind: { name: "Wind / Sturm" }, fog: { name: "Nebel / Sicht (nur Gelb)" } },
    NAMES: ["Keine", "Gelb", "Orange", "Rot", "Violett"],
    $: id => elements[id],
    document: { createElement: () => element() },
  };
  vm.runInNewContext(["fogPoints", "showFogPoints", "fogMissing", "summary"].map(extract).join("\n") + "\nsummary();", context);
  const fog = elements.metrics.children.find(box => box.children[1].textContent.startsWith("Nebel"));
  return { strong: fog && fog.children[0].textContent, small: fog && fog.children[1].textContent,
           availability: elements.availability.textContent };
}

const base = { samples: { wind: 6, fog: 6 }, rain_intervals_available: {}, points: { fog: [] } };

test("Nebelstationen werden gezählt", () => {
  const r = run({ ...base, points: { fog: [[51.8, 10.6, 0, "BROCKEN"], [50.7, 13.8, 300, "ZINNWALD-G."]] } });
  assert.strictEqual(r.strong, "Gelb");
  assert.match(r.small, /2 MOSMIX-Stationen \(nur Deutschland\)/);
});

test("Fenster mit Daten, aber ohne Nebel: Keine", () => {
  const r = run(base);
  assert.strictEqual(r.strong, "Keine");
  assert.match(r.small, /0 MOSMIX-Stationen/);
});

test("Fenster ohne MOSMIX-Stunde: Keine Daten statt Entwarnung", () => {
  for (const period of [{ ...base, samples: { wind: 6, fog: 0 }, points: { fog: null } },
                        { ...base, samples: { wind: 6 }, points: {} }]) {
    const r = run(period);
    assert.strictEqual(r.strong, "Keine Daten");
    assert.match(r.small, /keine MOSMIX-Werte für dieses Fenster/);
    assert.match(r.availability, /Nebel \(MOSMIX\): für dieses Fenster keine Daten/);
  }
});

test("teilweise abgedecktes Fenster wird benannt", () => {
  const r = run({ ...base, samples: { wind: 6, fog: 3 } });
  assert.strictEqual(r.strong, "Keine");
  assert.match(r.availability, /nur für 3 von 6 Stunden/);
});

test("ohne MOSMIX-Quelle bleibt alles wie bisher", () => {
  const r = run({ samples: { wind: 6 }, rain_intervals_available: {} }, { fog_source: null });
  assert.strictEqual(r.strong, undefined);
});
