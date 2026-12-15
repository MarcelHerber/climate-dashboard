// ACE-Seite: Termine ohne Sturmtyp werden beziffert, aber nicht gezählt (Dezember 2026, Westpazifik).
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.join(__dirname, "..");
const source = fs.readFileSync(path.join(root, "ace.js"), "utf8");
const html = fs.readFileSync(path.join(root, "ace.html"), "utf8");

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

const context = {};
vm.runInNewContext(extract("untypedText") + ";this.untypedText=untypedText;", context);

test("Hinweis nennt Termine und ACE ohne Sturmtyp", () => {
  const basin = { untyped: { "2026": { observations: 1631, ace: 404.9, last_time: "2026-12-13T00:00:00" } } };
  const text = context.untypedText(basin, "2026");
  assert.match(text, /^Unvollständig: 1631 Sechs-Stunden-Termine mit zusammen 404\.9 ACE/);
  assert.match(text, /nicht gezählt/);
  assert.match(text, /Mittel 1991–2020 ist für 2026 erst nach der Typisierung/);
});

test("kein Hinweis ohne untypisierte Termine", () => {
  assert.strictEqual(context.untypedText({ untyped: {} }, "2026"), "");
  assert.strictEqual(context.untypedText({}, "2025"), "");
  assert.strictEqual(context.untypedText({ untyped: { "2026": { observations: 0, ace: 0 } } }, "2026"), "");
});

test("Seite hat ein eigenes, anfangs verborgenes Hinweisfeld", () => {
  assert.match(html, /<p class="status" id="aceUntyped" role="note" hidden><\/p>/);
  assert.match(source, /\$\("aceUntyped"\)\.hidden=!untyped/);
  assert.match(source, /untyped:Object\.fromEntries\(Object\.entries\(global\.untyped_observations\|\|\{\}\)/);
});
