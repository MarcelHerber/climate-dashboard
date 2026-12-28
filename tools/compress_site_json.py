#!/usr/bin/env python3
"""Große JSON-Archive im Pages-Artefakt vorkomprimieren (GitHub-Pages-Limit 1 GB).

Ersetzt im fertigen ``_site``-Ordner ausgewählte ``*.json`` durch ``*.json.gz`` und
fügt jeder HTML-Seite als erstes Skript ``json_gzip_loader.js`` hinzu. Der Loader
leitet ``fetch("…/x.json")`` für genau diese Dateien auf ``x.json.gz`` um, entpackt
sie im Browser (DecompressionStream) und liefert eine normale JSON-Response zurück.
Bestehender Seitencode muss dafür nicht geändert werden; fehlt eine .gz-Datei,
fällt der Loader automatisch auf die ursprüngliche URL zurück.

Bewusst NICHT komprimiert werden Dateien im Hauptverzeichnis (z. B. data.json, das
der alpenwetter-worker serverseitig liest) und alle kleinen Statusdateien, die
Überwachungs-Workflows direkt von der Live-Seite abrufen.

    python tools/compress_site_json.py --root _site
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
from pathlib import Path

# Ordner (relativ zu _site), deren JSON-Dateien vollständig komprimiert werden.
GZIP_DIRS = [
    "data/rekordlabor",
    "data/mosmix",
    "data/satellite_mslp",
    "ifs_weekly_europe",
    "ifs_weekly_arctic",
    "station_archive",
    "station_snow_height_years",
    "station_snow_height_profiles",
    "ace",
    "era5_europe",
    "europe_stations",
    # synop_preliminary/index.json wird direkt von monitor_public_freshness.py gelesen.
]
# Einzelne große Archive (Glob relativ zu _site) ab MIN_FILE_BYTES.
GZIP_FILE_GLOBS = ["data/dwd_*.json"]
MIN_FILE_BYTES = 512 * 1024

LOADER_NAME = "json_gzip_loader.js"
LOADER_TAG = f'<script src="{LOADER_NAME}"></script>'
HEAD_RE = re.compile(r"(<meta\s+charset=[^>]*>|<head\b[^>]*>)", re.IGNORECASE)

LOADER_JS = r"""/* Vorkomprimierte JSON-Archive (.json.gz) transparent laden – erzeugt von tools/compress_site_json.py. */
(function () {
  "use strict";
  var CFG = __CONFIG__;
  if (window.__jsonGzipLoader || !window.fetch || typeof DecompressionStream === "undefined") return;
  window.__jsonGzipLoader = CFG;
  var nativeFetch = window.fetch.bind(window);
  var script = document.currentScript;
  var root = new URL(".", (script && script.src) || location.href).pathname;

  function sitePath(url) {
    if (url.origin !== location.origin || url.pathname.indexOf(root) !== 0) return null;
    try { return decodeURIComponent(url.pathname.slice(root.length)); } catch (e) { return null; }
  }
  function isCompressed(path) {
    if (!path || !/\.json$/i.test(path)) return false;
    if (CFG.files.indexOf(path) !== -1) return true;
    for (var i = 0; i < CFG.dirs.length; i++) if (path.indexOf(CFG.dirs[i] + "/") === 0) return true;
    return false;
  }

  window.fetch = function (input, init) {
    try {
      var isRequest = typeof Request !== "undefined" && input instanceof Request;
      var method = String((init && init.method) || (isRequest ? input.method : "GET")).toUpperCase();
      if (method !== "GET" && method !== "HEAD") return nativeFetch(input, init);
      var url = new URL(isRequest ? input.url : String(input), location.href);
      if (!isCompressed(sitePath(url))) return nativeFetch(input, init);
      var gzUrl = new URL(url.href);
      gzUrl.pathname += ".gz";
      var opts = Object.assign({}, init || {});
      if (isRequest) {
        if (!opts.signal) opts.signal = input.signal;
        if (!opts.cache) opts.cache = input.cache;
        if (!opts.headers) opts.headers = input.headers;
      }
      if (method === "HEAD") {                                 // Existenzprüfung (z. B. Dekadenrekorde)
        opts.method = "HEAD";
        return nativeFetch(gzUrl.href, opts).then(function (res) {
          if (!res.ok) return nativeFetch(input, init);
          var h = new Headers(res.headers);
          h.set("content-type", "application/json; charset=utf-8");
          h.delete("content-length");
          h.delete("content-encoding");
          return new Response(null, {status: 200, statusText: "OK", headers: h});
        });
      }
      return nativeFetch(gzUrl.href, opts).then(function (res) {
        if (!res.ok) return nativeFetch(input, init);          // Rückfall: Originaldatei
        return res.arrayBuffer().then(function (buf) {
          var bytes = new Uint8Array(buf, 0, Math.min(2, buf.byteLength));
          var gz = bytes.length === 2 && bytes[0] === 0x1f && bytes[1] === 0x8b;
          var body = gz ? new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip")) : buf;
          var headers = new Headers(res.headers);
          headers.set("content-type", "application/json; charset=utf-8");
          headers.delete("content-length");
          headers.delete("content-encoding");
          return new Response(body, {status: 200, statusText: "OK", headers: headers});
        });
      });
    } catch (e) {
      return nativeFetch(input, init);
    }
  };
})();
"""


def compress_file(path: Path) -> tuple[int, int]:
    raw = path.read_bytes()
    packed = gzip.compress(raw, compresslevel=9, mtime=0)
    path.with_name(path.name + ".gz").write_bytes(packed)
    path.unlink()
    return len(raw), len(packed)


def inject(html_path: Path) -> bool:
    text = html_path.read_text(encoding="utf-8")
    if LOADER_NAME in text:
        return False
    m = HEAD_RE.search(text)
    if not m:
        return False
    text = text[: m.end()] + "\n" + LOADER_TAG + text[m.end():]
    html_path.write_text(text, encoding="utf-8")
    return True


def run(root: Path) -> dict:
    dirs, files = [], []
    before = after = count = 0
    for rel in GZIP_DIRS:
        d = root / rel
        if not d.is_dir():
            continue
        found = sorted(d.rglob("*.json"))
        if found:
            dirs.append(rel)
        for p in found:
            a, b = compress_file(p)
            before, after, count = before + a, after + b, count + 1
    for pattern in GZIP_FILE_GLOBS:
        for p in sorted(root.glob(pattern)):
            if p.is_file() and p.stat().st_size >= MIN_FILE_BYTES:
                rel = p.relative_to(root).as_posix()
                a, b = compress_file(p)
                files.append(rel)
                before, after, count = before + a, after + b, count + 1

    config = json.dumps({"dirs": dirs, "files": files}, separators=(",", ":"))
    (root / LOADER_NAME).write_text(LOADER_JS.replace("__CONFIG__", config), encoding="utf-8")
    injected = sum(inject(p) for p in sorted(root.glob("*.html")))
    return {"files": count, "before": before, "after": after, "dirs": dirs, "single": files, "html": injected}


def site_size(root: Path) -> int:
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("_site"))
    ap.add_argument("--warn-mb", type=float, default=900.0, help="Warnung ab dieser Artefaktgröße")
    args = ap.parse_args()
    stats = run(args.root)
    total = site_size(args.root)
    mb = lambda n: n / 1048576  # noqa: E731
    print(f"JSON vorkomprimiert: {stats['files']} Dateien, {mb(stats['before']):.0f} MB -> {mb(stats['after']):.0f} MB; "
          f"Loader in {stats['html']} HTML-Seiten")
    print(f"Pages-Artefakt: {mb(total):.0f} MB (GitHub-Limit 1024 MB)")
    if mb(total) > args.warn_mb:
        print(f"::warning title=Pages-Artefakt groß::{mb(total):.0f} MB – GitHub Pages erlaubt höchstens 1 GB.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
