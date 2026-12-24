/* Radiosonden-Klimatologie: Jahresverlauf mit Perzentilen, Tagesrekorden und aktuellen Aufstiegen.
   Daten: radiosonden/index.json, radiosonden/aktuell.json, radiosonden/klima_<WMO>.json
   (erzeugt von scripts/build_radiosonde_climatology.py aus IGRA 2.2). */
(() => {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const MON = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
  const MONL = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
  const DAYS = [];
  for (let i = 0; i < 366; i++) { const d = new Date(Date.UTC(2000, 0, 1 + i)); DAYS.push({ m: d.getUTCMonth(), d: d.getUTCDate() }); }
  const doyIdx = (m, d) => Math.round((Date.UTC(2000, m, d) - Date.UTC(2000, 0, 1)) / 864e5);
  const dayLabel = (i) => `${DAYS[i].d}. ${MON[DAYS[i].m]}`;
  const dateDe = (iso) => (iso ? `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}` : "–");
  const S = { idx: null, akt: null, dwd: null, prof: null, snd: null, pickedPressure: null, clim: {}, wmo: null, p: "pw", h: "12", year: null, zoom: "year" };
  let chart = null;

  const store = { get(k) { try { return localStorage.getItem("rs_" + k); } catch (e) { return null; } },
                  set(k, v) { try { localStorage.setItem("rs_" + k, v); } catch (e) {} } };

  async function getJSON(url) {
    const r = await fetch(url, { cache: "no-cache" });
    if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
    return r.json();
  }
  const meta = () => S.idx.params[S.p];
  function fmt(v, dec) {
    if (v == null || Number.isNaN(v)) return "–";
    return Number(v).toLocaleString("de-DE", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  }
  const unitTxt = () => (meta().unit ? " " + meta().unit : "");
  const val = (v) => fmt(v, meta().dec) + unitTxt();

  function station() { return S.idx.stations.find((s) => s.wmo === S.wmo); }

  async function loadClim(wmo) {
    // Beide Ansichten teilen auch die laufende Anfrage.
    if (!S.clim[wmo]) {
      S.clim[wmo] = getJSON(`radiosonden/klima_${wmo}.json`).catch((err) => {
        delete S.clim[wmo];
        throw err;
      });
    }
    return S.clim[wmo];
  }

  /* Werte des gewählten Jahres und letzter Aufstieg: IGRA (aktuell.json) und vorläufige DWD-Meldungen */
  function recentFor(year) {
    const rec = S.akt.stations[S.wmo];
    const out = new Array(366).fill(null);
    const dw = new Array(366).fill(null);
    let last = null;
    const rows = (S.dwd && S.dwd.stations && S.dwd.stations[S.wmo]) || {};
    for (const [key, vals] of Object.entries(rows)) {
      if (key.slice(11, 13) !== S.h || vals[S.p] == null) continue;
      const iso = key.slice(0, 10);
      if (!last || iso > last.date) last = { date: iso, v: vals[S.p], dwd: true };
      if (+iso.slice(0, 4) === year) dw[doyIdx(+iso.slice(5, 7) - 1, +iso.slice(8, 10))] = vals[S.p];
    }
    if (!rec) return { out, dw, last };
    const arr = (rec.values[S.p] || {})[S.h] || [];
    const start = new Date(rec.start + "T00:00:00Z");
    arr.forEach((v, i) => {
      if (v == null) return;
      const d = new Date(start.getTime() + i * 864e5);
      const iso = d.toISOString().slice(0, 10);
      if (!last || iso >= last.date) last = { date: iso, v, dwd: false };
      if (d.getUTCFullYear() === year) {
        const j = doyIdx(d.getUTCMonth(), d.getUTCDate());
        out[j] = v;
        dw[j] = null;
      }
    });
    return { out, dw, last };
  }

  function classify(v, c, i) {
    if (v == null || c.p10[i] == null) return { txt: "–", cls: "" };
    if (c.max[i] != null && v > c.max[i]) return { txt: "über dem bisherigen Tagesrekord", cls: "hot" };
    if (c.min[i] != null && v < c.min[i]) return { txt: "unter dem bisherigen Tagesrekord", cls: "cold" };
    if (v > c.p90[i]) return { txt: "sehr hoch (über 90. Perzentil)", cls: "hot" };
    if (v > c.p75[i]) return { txt: "hoch (75.–90. Perzentil)", cls: "hot" };
    if (v >= c.p25[i]) return { txt: "im üblichen Bereich", cls: "" };
    if (v >= c.p10[i]) return { txt: "niedrig (10.–25. Perzentil)", cls: "cold" };
    return { txt: "sehr niedrig (unter 10. Perzentil)", cls: "cold" };
  }

  function kpi(label, value, small, cls) {
    return `<div class="kpi"><span>${esc(label)}</span><b class="${cls || ""}">${esc(value)}</b>${small ? `<small>${esc(small)}</small>` : ""}</div>`;
  }

  async function render() {
    const st = station();
    let clim;
    try { clim = await loadClim(st.wmo); } catch (e) {
      if (st.wmo !== S.wmo) return;
      $("status").textContent = "Klimatologie konnte nicht geladen werden: " + e.message;
      $("kpis").innerHTML = $("topTable").innerHTML = $("monthTable").innerHTML = "";
      $("paramInfo").textContent = "";
      if (chart) { chart.destroy(); chart = null; }
      return;
    }
    if (st.wmo !== S.wmo) return;
    const c = (clim.params[S.p] || {})[S.h];
    const m = meta();
    $("paramInfo").textContent = `${m.label}${m.unit ? " (" + m.unit + ")" : ""}: ${m.info}. Bänder aus ±${S.idx.window_days} Kalendertagen aller Jahre.`;
    if (!c) {
      $("status").textContent = `Für ${st.name}, ${S.h} UTC gibt es zu diesem Kennwert zu wenige Aufstiege.`;
      $("kpis").innerHTML = ""; if (chart) { chart.destroy(); chart = null; }
      $("topTable").innerHTML = ""; $("monthTable").innerHTML = "";
      return;
    }
    const { out: yr, dw, last } = recentFor(S.year);
    $("status").textContent = `${st.name} (${st.elev} m) · ${S.h} UTC · Klimatologie ${c.years[0]}–${c.years[1]} aus ${c.count.toLocaleString("de-DE")} Aufstiegen · Stand ${dateDe((clim.generated_at || "").slice(0, 10))}` + (S.dwd ? "" : " · DWD-Meldungen derzeit nicht verfügbar");

    const li = last ? doyIdx(+last.date.slice(5, 7) - 1, +last.date.slice(8, 10)) : null;
    const k = [];
    if (last) {
      const cl = classify(last.v, c, li);
      k.push(kpi(`Letzter Aufstieg ${S.h} UTC`, val(last.v), `${dateDe(last.date)} · ${last.dwd ? "DWD-Meldung, vorläufig" : "IGRA"}`));
      k.push(kpi("Einordnung", cl.txt, `für den ${DAYS[li].d}. ${MONL[DAYS[li].m]}`, cl.cls));
      k.push(kpi(`Mittel am ${DAYS[li].d}. ${MON[DAYS[li].m]}`, val(c.mean[li]), `Mittlere 50 % der Aufstiege zwischen ${fmt(c.p25[li], m.dec)} und ${fmt(c.p75[li], m.dec)}`));
      k.push(kpi(`Tagesrekorde ${DAYS[li].d}. ${MON[DAYS[li].m]}`, `${fmt(c.max[li], m.dec)} / ${fmt(c.min[li], m.dec)}`,
        `hoch ${c.maxY[li] ?? "–"}, tief ${c.minY[li] ?? "–"}`));
    } else {
      k.push(kpi(`Letzter Aufstieg ${S.h} UTC`, "–", "keine Werte in den letzten 400 Tagen"));
    }
    const allMax = c.records.max[0], allMin = c.records.min[0];
    k.push(kpi("Rekord seit Messbeginn", `${fmt(allMax[2], m.dec)} / ${fmt(allMin[2], m.dec)}`, `hoch ${dateDe(allMax[0])}, tief ${dateDe(allMin[0])}`));
    $("kpis").innerHTML = k.join("");

    drawChart(c, yr, dw, li);
    renderTables(c);
  }

  function drawChart(c, yr, dw, li) {
    const m = meta();
    const labels = DAYS.map((_, i) => i);
    const line = (data, color, extra) => Object.assign({ data, borderColor: color, backgroundColor: color, pointRadius: 0, borderWidth: 0, spanGaps: true, tension: 0.2 }, extra || {});
    const ds = [
      line(c.p10, "rgba(0,0,0,0)", { label: "10. Perzentil", order: 11 }),
      line(c.p90, "rgba(0,0,0,0)", { label: "90. Perzentil", fill: "-1", backgroundColor: "#d9e6f3", order: 10 }),
      line(c.p25, "rgba(0,0,0,0)", { label: "25. Perzentil", order: 9 }),
      line(c.p75, "rgba(0,0,0,0)", { label: "75. Perzentil", fill: "-1", backgroundColor: "#9fbfdf", order: 8 }),
      line(c.mean, "#17365b", { label: "Mittel", borderWidth: 2, order: 5 }),
      { label: "Tagesrekord hoch", data: c.max, showLine: false, pointRadius: 1.8, pointHoverRadius: 4, borderColor: "#bf423f", backgroundColor: "#bf423f", order: 3 },
      { label: "Tagesrekord tief", data: c.min, showLine: false, pointRadius: 1.8, pointHoverRadius: 4, borderColor: "#236ab4", backgroundColor: "#236ab4", order: 3 },
      { label: `DWD-Meldung ${S.year} (vorläufig)`, data: dw, showLine: false, pointRadius: 3.6, pointHoverRadius: 6, pointStyle: "rectRot",
        borderColor: "#8a3b00", backgroundColor: "#fff", pointBorderWidth: 1.6, order: 0 },
      { label: `Aufstiege ${S.year}`, data: yr, borderColor: "rgba(240,138,36,.45)", backgroundColor: "#f08a24", pointBackgroundColor: "#f08a24", pointBorderColor: "#f08a24", pointRadius: 2.6, pointHoverRadius: 5, borderWidth: 1, spanGaps: false, tension: 0, order: 1 },
    ];
    let xmin = 0, xmax = 365;
    if (S.zoom === "near") { const ctr = li ?? doyIdx(new Date().getMonth(), new Date().getDate()); xmin = Math.max(0, ctr - 42); xmax = Math.min(365, ctr + 42); }
    const years = { 5: c.maxY, 6: c.minY };
    const opts = {
      responsive: true, maintainAspectRatio: false, animation: false, parsing: true, normalized: true,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          filter: (it) => it.raw && it.raw.y != null,
          callbacks: {
            title: (items) => dayLabel(items[0].dataIndex),
            label: (it) => {
              const y = years[it.datasetIndex] ? ` (${years[it.datasetIndex][it.dataIndex]})` : "";
              return `${it.dataset.label}: ${fmt(it.raw.y, m.dec)}${m.unit ? " " + m.unit : ""}${y}`;
            },
          },
          itemSort: (a, b) => b.datasetIndex - a.datasetIndex,
        },
      },
      scales: {
        x: { type: "linear", min: xmin, max: xmax, grid: { color: (ctx) => (DAYS[ctx.tick && ctx.tick.value] || {}).d === 1 ? "#e3e9f0" : "transparent" },
             ticks: { stepSize: 1, autoSkip: false, maxRotation: 0, callback(v) {
               const day = DAYS[v];
               if (!day) return "";
               const near = S.zoom === "near";
               const compact = this.chart.width < 460;
               if (day.d === 1) return near || !compact || day.m % 2 === 0 ? MON[day.m] : "";
               if (!near || day.d > 22) return "";
               return (day.d - 1) % (compact ? 14 : 7) === 0 ? String(day.d) : "";
             } } },
        y: { title: { display: !!m.unit, text: m.unit }, grid: { color: "#eef2f6" } },
      },
    };
    const data = { labels, datasets: ds.map((d) => Object.assign(d, { data: d.data.map((v, i) => ({ x: i, y: v })) })) };
    if (chart) chart.destroy();
    chart = new Chart($("chart"), { type: "line", data, options: opts });
  }

  function renderTables(c) {
    const m = meta();
    const row = (r) => (r ? [`${dateDe(r[0])} ${String(r[1]).padStart(2, "0")} UTC`, fmt(r[2], m.dec)] : ["", ""]);
    let html = "";
    for (let i = 0; i < Math.max(c.records.max.length, c.records.min.length); i++) {
      const a = row(c.records.max[i]), b = row(c.records.min[i]);
      html += `<tr><td>${i + 1}</td><td class="date">${esc(a[0])}</td><td class="num">${esc(a[1])}</td><td class="date">${esc(b[0])}</td><td class="num">${esc(b[1])}</td></tr>`;
    }
    $("topTable").innerHTML = html;
    $("topTitle").textContent = `Höchste und tiefste Werte, ${m.label} ${S.h} UTC${m.unit ? " (" + m.unit + ")" : ""}`;
    let mh = "";
    for (let mth = 1; mth <= 12; mth++) {
      const r = c.records.months[mth];
      if (!r) { mh += `<tr><td>${MONL[mth - 1]}</td><td colspan="4" class="small">keine Werte</td></tr>`; continue; }
      mh += `<tr><td>${MONL[mth - 1]}</td><td class="num">${esc(fmt(r[0][2], m.dec))}</td><td class="date">${esc(dateDe(r[0][0]))}</td><td class="num">${esc(fmt(r[1][2], m.dec))}</td><td class="date">${esc(dateDe(r[1][0]))}</td></tr>`;
    }
    $("monthTable").innerHTML = mh;
  }

  /* ---------- Aufstieg im Detail (Skew-T) ---------- */
  const sndHint = $("sndReadout").textContent;
  function sndRows() { return ((S.prof || {}).stations || {})[S.wmo] || []; }
  function fillSndTimes() {
    const rows = sndRows();
    $("sndTitle").textContent = "Aufstieg im Detail · " + station().name;
    $("sndContent").hidden = !rows.length;
    $("sndEmpty").hidden = !!rows.length;
    $("sndEmpty").textContent = "Für diese Station ist derzeit kein Profil verfügbar.";
    $("sndTime").innerHTML = rows.map((r, i) => `<option value="${i}">${esc(dateDe(r.time.slice(0, 10)))} ${esc(r.time.slice(11, 13))} UTC</option>`).join("");
    S.pickedPressure = null;
    S.snd = rows.length ? 0 : null;
    if (S.snd != null) $("sndTime").value = String(S.snd);
  }
  async function renderSnd() {
    const rows = sndRows();
    if (S.snd == null || !rows[S.snd]) return;
    const r = rows[S.snd], st = station();
    $("sndReadout").textContent = sndHint;
    $("sndVals").replaceChildren();
    $("skewt").setAttribute("aria-label", `Skew-T für ${st.name}, ${dateDe(r.time)} um ${r.time.slice(11, 13)} UTC`);
    $("sndSource").textContent = r.source === "DWD" ? "DWD · TEMP-Meldung, vorläufig" : "NOAA · IGRA";
    const fmtS = (v, d, u) => (v == null ? "–" : fmt(v, d) + u);
    const shaded = window.SkewT.draw($("skewt"), r.lev, {
      id: "1",
      selectedPressure: S.pickedPressure,
      vals: r.vals,
      source: r.source,
      onHover: (row) => {
        S.pickedPressure = row ? row.p : null;
        $("sndReadout").textContent = row
          ? `${fmt(row.p, 0)} hPa · ${row.z == null ? "–" : fmt(row.z, 0) + " m"} · T ${fmtS(row.t, 1, " °C")} · Td ${fmtS(row.td, 1, " °C")} · Wind ${row.wd == null || row.ws == null ? "–" : row.wd + "° / " + fmt(row.ws, 1) + " m/s (" + fmt(row.ws / 0.514444, 0) + " kn)"}`
          : sndHint;
      },
    });
    const missing = ["cape", "cin"].filter(k => r.vals[k] && !shaded.has(k));
    $("sndNote").hidden = !missing.length;
    $("sndNote").textContent = missing.length
      ? `Für ${missing.join(" und ").toUpperCase()} lässt sich aus diesem Profil keine eindeutige Fläche bestimmen. Die Werte stehen in der Tabelle.`
      : "";
    const clim = await loadClim(st.wmo).catch(() => null);
    if (st.wmo !== S.wmo || r !== sndRows()[S.snd]) return;
    const hh = r.time.slice(11, 13), di = doyIdx(+r.time.slice(5, 7) - 1, +r.time.slice(8, 10));
    $("sndVals").innerHTML = Object.entries(S.idx.params).map(([k, m]) => {
      const v = r.vals[k];
      const c = clim && (clim.params[k] || {})[hh];
      const cl = c && v != null ? classify(v, c, di) : { txt: "–", cls: "" };
      return `<tr><td>${esc(m.label)}</td><td class="num">${esc(v == null ? "–" : fmt(v, m.dec) + (m.unit ? " " + m.unit : ""))}</td><td class="${cl.cls === "hot" ? "hot" : cl.cls === "cold" ? "cold" : ""}">${esc(cl.txt)}</td></tr>`;
    }).join("");
  }

  function renderStations() {
    const lastDwd = (wmo) => {
      const keys = Object.keys(((S.dwd || {}).stations || {})[wmo] || {}).sort();
      return keys.length ? `${dateDe(keys[keys.length - 1].slice(0, 10))} ${keys[keys.length - 1].slice(11, 13)} UTC` : "–";
    };
    $("stationTable").innerHTML = S.idx.stations.slice().sort((a, b) => a.name.localeCompare(b.name, "de")).map((s) =>
      `<tr><td>${esc(s.name)}</td><td>${esc(s.wmo)}</td><td class="num">${esc(s.elev)} m</td><td class="date">${esc(dateDe(s.first))}</td><td class="date">${esc(dateDe(s.last[0]))} ${esc(String(s.last[1]).padStart(2, "0"))} UTC</td><td class="date">${esc(lastDwd(s.wmo))}</td><td class="num">${esc(s.soundings.toLocaleString("de-DE"))}</td></tr>`).join("");
  }

  function bindSeg(id, key, attr) {
    $(id).addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      S[key] = b.dataset[attr]; store.set(key, S[key]);
      for (const x of $(id).children) x.classList.toggle("active", x === b);
      render();
    });
  }

  async function init() {
    try {
      [S.idx, S.akt, S.dwd, S.prof] = await Promise.all([
        getJSON("radiosonden/index.json"), getJSON("radiosonden/aktuell.json"),
        getJSON("radiosonden/aktuell_dwd.json").catch(() => null),
        getJSON("radiosonden/profile.json").catch(() => null),
      ]);
    } catch (e) { $("status").textContent = "Daten konnten nicht geladen werden: " + e.message; return; }
    const sts = S.idx.stations.slice().sort((a, b) => a.name.localeCompare(b.name, "de"));
    $("station").innerHTML = sts.map((s) => `<option value="${esc(s.wmo)}">${esc(s.name)} (${esc(s.wmo)})</option>`).join("");
    $("param").innerHTML = Object.entries(S.idx.params).map(([k, p]) => `<option value="${esc(k)}">${esc(p.label)}</option>`).join("");
    const nowY = new Date().getUTCFullYear();
    const firstY = Math.min(...Object.values(S.akt.stations).map((r) => +r.start.slice(0, 4)));
    const ys = []; for (let y = nowY; y >= firstY; y--) ys.push(y);
    $("year").innerHTML = ys.map((y) => `<option>${y}</option>`).join("");
    S.wmo = sts.some((s) => s.wmo === store.get("wmo")) ? store.get("wmo") : (sts.find((s) => s.wmo === "10393") || sts[0]).wmo;
    S.p = S.idx.params[store.get("p")] ? store.get("p") : "pw";
    S.h = store.get("h") === "00" ? "00" : "12";
    S.year = nowY;
    $("station").value = S.wmo; $("param").value = S.p; $("year").value = S.year;
    for (const x of $("hour").children) x.classList.toggle("active", x.dataset.h === S.h);
    $("station").addEventListener("change", (e) => { S.wmo = e.target.value; store.set("wmo", S.wmo); render(); fillSndTimes(); renderSnd(); });
    $("sndTime").addEventListener("change", (e) => { S.snd = +e.target.value; S.pickedPressure = null; renderSnd(); });
    let skewW = $("skewt").clientWidth;
    const skewObs = new ResizeObserver(() => { const w = $("skewt").clientWidth; if (Math.abs(w - skewW) > 4) { skewW = w; renderSnd(); } });
    skewObs.observe($("skewt"));
    $("param").addEventListener("change", (e) => { S.p = e.target.value; store.set("p", S.p); render(); });
    $("year").addEventListener("change", (e) => { S.year = +e.target.value; render(); });
    bindSeg("hour", "h", "h");
    bindSeg("zoom", "zoom", "z");
    renderStations();
    fillSndTimes(); renderSnd();
    $("footer").innerHTML = `Quelle: <a href="https://www.ncei.noaa.gov/products/weather-balloon/integrated-global-radiosonde-archive">NOAA NCEI, Integrated Global Radiosonde Archive (IGRA 2.2)</a> · aktuelle Werte berechnet ${esc(dateDe(S.akt.generated_at.slice(0, 10)))}${S.dwd ? ` · <a href="https://opendata.dwd.de/weather/weather_reports/radiosonde/">DWD Open Data, TEMP-Meldungen</a>, Stand ${esc(dateDe((S.dwd.generated_at || "").slice(0, 10)))} ${esc((S.dwd.generated_at || "").slice(11, 16))} UTC` : ""}`;
    render();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
