// Browser-Loader für vorkomprimierte JSON-Archive (tools/compress_site_json.py) in Node prüfen.
const test = require("node:test");
const assert = require("node:assert");
const zlib = require("node:zlib");
const {execFileSync} = require("node:child_process");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "..");
const LOADER = execFileSync("python3", ["-c",
  "import sys; sys.path.insert(0,'tools'); import compress_site_json as c; " +
  "print(c.LOADER_JS.replace('__CONFIG__', '{\"dirs\":[\"data/mosmix\"],\"files\":[\"data/dwd_big.json\"]}'))"],
  {cwd: ROOT, encoding: "utf8"});

function setup(files) {
  const calls = [];
  const nativeFetch = async (url, init = {}) => {
    const u = new URL(typeof url === "string" ? url : url.url, "https://example.org/site/index.html");
    calls.push(`${(init.method || "GET").toUpperCase()} ${u.pathname}${u.search}`);
    const body = files[u.pathname];
    if (body === undefined) return new Response("missing", {status: 404});
    return new Response(init.method === "HEAD" ? null : body, {status: 200, headers: {"content-type": "application/gzip"}});
  };
  const win = {fetch: nativeFetch};
  const sandbox = {
    window: win, location: new URL("https://example.org/site/index.html"),
    document: {currentScript: {src: "https://example.org/site/json_gzip_loader.js?v=abc"}},
    URL, Headers, Response, Request, Blob, DecompressionStream,
  };
  new Function(...Object.keys(sandbox), LOADER)(...Object.values(sandbox));
  return {fetch: win.fetch, calls};
}

const gz = (obj) => zlib.gzipSync(Buffer.from(JSON.stringify(obj)));

test("leitet komprimierte Pfade auf .gz um und entpackt", async () => {
  const {fetch, calls} = setup({"/site/data/mosmix/a.json.gz": gz({a: 1}), "/site/data/dwd_big.json.gz": gz([1, 2])});
  const r = await fetch("data/mosmix/a.json?t=5", {cache: "no-store"});
  assert.deepStrictEqual(await r.json(), {a: 1});
  assert.strictEqual(r.headers.get("content-type"), "application/json; charset=utf-8");
  assert.deepStrictEqual(await (await fetch("https://example.org/site/data/dwd_big.json")).json(), [1, 2]);
  assert.deepStrictEqual(calls, ["GET /site/data/mosmix/a.json.gz?t=5", "GET /site/data/dwd_big.json.gz"]);
});

test("lässt andere Dateien, fremde Hosts und POST unverändert", async () => {
  const {fetch, calls} = setup({"/site/data.json": "{}", "/site/data/mosmix/x.png": "png", "/other/data/mosmix/a.json": "{}"});
  await fetch("data.json");
  await fetch("data/mosmix/x.png");
  await fetch("https://example.org/other/data/mosmix/a.json");
  await fetch("data/mosmix/a.json", {method: "POST"});
  assert.deepStrictEqual(calls, ["GET /site/data.json", "GET /site/data/mosmix/x.png",
    "GET /other/data/mosmix/a.json", "POST /site/data/mosmix/a.json"]);
});

test("HEAD-Prüfung und Rückfall auf die Originaldatei", async () => {
  const {fetch, calls} = setup({"/site/data/dwd_big.json.gz": gz({}), "/site/data/mosmix/old.json": '{"plain":true}'});
  const head = await fetch("data/dwd_big.json", {method: "HEAD"});
  assert.ok(head.ok);
  const r = await fetch("data/mosmix/old.json");     // .gz fehlt -> Original
  assert.deepStrictEqual(await r.json(), {plain: true});
  assert.deepStrictEqual(calls, ["HEAD /site/data/dwd_big.json.gz", "GET /site/data/mosmix/old.json.gz", "GET /site/data/mosmix/old.json"]);
});

test("schon vom Server entpackte Antwort wird nicht doppelt entpackt", async () => {
  const {fetch} = setup({"/site/data/mosmix/b.json.gz": '{"already":"plain"}'});
  assert.deepStrictEqual(await (await fetch("data/mosmix/b.json")).json(), {already: "plain"});
});
