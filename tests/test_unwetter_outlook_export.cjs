// PNG-Export des Unwetter-Outlooks: eingebunden, im Build enthalten, schreibgeschützte Schnittstelle vorhanden.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const root = path.join(__dirname, "..");
const read = (f) => fs.readFileSync(path.join(root, f), "utf8");

test("Seite bindet den Export nach dem Hauptskript ein und hat einen Download-Knopf", () => {
  const html = read("unwetter_outlook.html");
  assert.ok(html.indexOf("unwetter_outlook.js") < html.indexOf("unwetter_outlook_export.js"));
  assert.match(html, /<button id="exportPng"[^>]*disabled/);
  assert.match(html, /id="exportStatus"/);
});

test("Hauptskript stellt den Lesezugriff bereit und meldet Änderungen", () => {
  const js = read("unwetter_outlook.js");
  assert.match(js, /window\.UnwetterOutlook = Object\.freeze\(/);
  assert.match(js, /new CustomEvent\("unwetteroutlookchange"\)/);
});

test("Export zeichnet selbst (kein Screenshot), mit Hinweis und Quellen", () => {
  const js = read("unwetter_outlook_export.js");
  assert.match(js, /canvas\.toBlob\(/);
  assert.doesNotMatch(js, /html2canvas/);
  assert.match(js, /keine amtliche Warnung/);
  assert.match(js, /ECMWF Open Data \(CC BY 4\.0\)/);
  new Function(js);   // Syntax
});

test("Pages-Build kopiert und prüft die Export-Datei", () => {
  const build = read("scripts/build_pages_site.sh");
  assert.match(build, /\n  unwetter_outlook_export\.js\n/);
  assert.match(build, /node --check _site\/unwetter_outlook_export\.js/);
});
