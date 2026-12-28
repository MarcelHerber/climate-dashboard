/* Stationsarchiv: Monatswerte der DWD-Stationen (Temperatur, Niederschlag, Sonnenschein)
   im Aufbau des Gebietsmittel-Archivs. Daten: station_archive_index.json,
   station_archive/<ID>.json, station_archive_recent.json (scripts/build_station_archive.py). */
(() => {
  'use strict';
  const PARAMS = {
    temp: { label: 'Temperatur', unit: '°C', min: -4, max: 4, neutral: 0, colors: ['#17458f', '#2767be', '#81b0e6', '#c9ddf4', '#f5f5f5', '#ffaaaa', '#ff5050', '#e00000', '#990000'], up: '#d1495b', down: '#3f7cc4', upLabel: 'Wärmer als Mittel', downLabel: 'Kälter als Mittel' },
    rain: { label: 'Niederschlag', unit: 'mm', min: 0, max: 200, neutral: 100, colors: ['#493021', '#765440', '#a28b79', '#d7c9be', '#f5f5f5', '#d2ebc5', '#8acb80', '#359e50', '#126030'], up: '#3a9a5b', down: '#b07a4f', upLabel: 'Nasser als Mittel', downLabel: 'Trockener als Mittel' },
    sun: { label: 'Sonnenschein', unit: 'h', min: 50, max: 150, neutral: 100, colors: ['#303030', '#616161', '#999999', '#d2d2d2', '#f5f5f5', '#ffeb94', '#ffc13d', '#f68b22', '#b91c1c'], up: '#e8a317', down: '#8a8f99', upLabel: 'Sonniger als Mittel', downLabel: 'Trüber als Mittel' },
  };
  const MONTHS = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'];
  const PERIODS = [...MONTHS.map((label, i) => [String(i + 1).padStart(2, '0'), label]), ['winter', 'Winter'], ['spring', 'Frühling'], ['summer', 'Sommer'], ['autumn', 'Herbst'], ['year', 'Jahr']];
  const YEAR_COLORS = ['#17365b', '#d1495b', '#2e86ab', '#e8a317', '#3a9a5b', '#8e5ea2', '#6c757d', '#c2185b'];
  const finite = (v) => typeof v === 'number' && Number.isFinite(v);
  const dateKey = (y, m) => `${y}-${String(m).padStart(2, '0')}`;
  const daysIn = (y, m) => new Date(y, m, 0).getDate();
  function keys(year, period) {
    if (/^(0[1-9]|1[0-2])$/.test(period)) return [[year, Number(period)]];
    if (period === 'winter') return [[year - 1, 12], [year, 1], [year, 2]];
    const months = { spring: [3, 4, 5], summer: [6, 7, 8], autumn: [9, 10, 11], year: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12] }[period] || [];
    return months.map((m) => [year, m]);
  }
  function valueFor(byDate, year, period, param) {
    const slots = keys(year, period); if (!slots.length) return null;
    let sum = 0, weight = 0;
    for (const [y, m] of slots) {
      const v = byDate.get(dateKey(y, m))?.[param];
      if (!finite(v)) return null;
      const w = param === 'temp' ? daysIn(y, m) : 1;
      sum += v * w; weight += w;
    }
    return param === 'temp' ? sum / weight : sum;
  }
  function referenceMean(byDate, period, param, start) {
    const vals = [];
    for (let y = start; y < start + 30; y++) { const v = valueFor(byDate, y, period, param); if (finite(v)) vals.push(v); }
    return vals.length >= 29 ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
  }
  function anomaly(value, normal, param) {
    if (!finite(value) || !finite(normal)) return null;
    if (param === 'temp') return value - normal;
    return normal > 0 ? (value / normal) * 100 : null;
  }
  function colorFor(value, param) {
    if (!finite(value)) return null;
    const p = PARAMS[param];
    return p.colors[Math.max(0, Math.min(8, Math.round(((value - p.min) / (p.max - p.min)) * 8)))];
  }
  /* Vorläufige Werte: bestätigte Monate plus vorläufige Monatswerte aus Tageswerten */
  function liveFor(byDate, live, year, period, param) {
    const slots = keys(year, period); if (!slots.length) return null;
    let sum = 0, weight = 0, anyLive = false, complete = true, through = '', days = 0;
    for (const [y, m] of slots) {
      const k = dateKey(y, m), conf = byDate.get(k)?.[param];
      if (finite(conf)) { const w = param === 'temp' ? daysIn(y, m) : 1; sum += conf * w; weight += w; continue; }
      const row = live.get(k);
      if (!row || !finite(row[param])) return null;
      anyLive = true;
      const n = row[`${param}_days`] || 0;
      if (n < row.month_days) complete = false;
      through = row.through || through; days = n;
      if (param === 'temp') { sum += row[param] * n; weight += n; } else { sum += row[param]; weight += 1; }
    }
    if (!anyLive || !weight) return null;
    return { value: param === 'temp' ? sum / weight : sum, complete, through, days, single: slots.length === 1 };
  }
  const api = { keys, valueFor, referenceMean, anomaly, colorFor, liveFor };
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (typeof window === 'undefined' || typeof document === 'undefined') return;

  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
  const format = (v, d = 1) => (finite(v) ? v.toLocaleString('de-DE', { minimumFractionDigits: d, maximumFractionDigits: d }) : '–');
  const fmtAnomaly = (v, p) => (finite(v) ? (p === 'temp' ? `${v > 0 ? '+' : ''}${format(v)} K` : `${format(v, 0)} %`) : '–');
  const fmtValue = (v, p) => (finite(v) ? `${format(v)} ${PARAMS[p].unit}` : '–');
  const dateDe = (iso) => (iso ? `${iso.slice(8, 10)}.${iso.slice(5, 7)}.` : '');
  const norm = (s) => String(s).toLowerCase().replace(/ß/g, 'ss').normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const labelFor = (key) => PERIODS.find((p) => p[0] === key)?.[1] || key;
  const store = {
    get: (k) => { try { return new URLSearchParams(location.search).get('s_sa' + k) ?? localStorage.getItem('sa_' + k); } catch (e) { return null; } },
    set: (k, v) => { try { localStorage.setItem('sa_' + k, String(v)); } catch (e) {} if (typeof persistDashboardState === 'function') try { persistDashboardState('sa' + k, String(v)); } catch (e) {} },
  };

  let INDEX = null, RECENT = null, stations = [], byId = new Map(), cache = new Map();
  let st = null, byDate = new Map(), live = new Map(), years = [], params = [];
  let year = null, start = 1991, selected = '01', compareYear = null, means = new Map(), tableParam = 'temp';
  let barParam = 'temp', barMode = 'anomaly', barModeEff = 'anomaly', barYears = [], tsParam = 'temp', tsPeriod = 'year', tsRolling = 5;
  let barChart = null, tsChart = null, bound = false, loading = null;

  async function getJSON(url) { const r = await fetch(url, { cache: 'no-cache' }); if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`); return r.json(); }

  function meanFor(key, p) { return means.get(`${key}:${p}`); }
  function recalc() { means = new Map(); for (const [key] of PERIODS) for (const p of params) means.set(`${key}:${p}`, referenceMean(byDate, key, p, start)); }
  function valueCell(y, key, p) {
    const official = valueFor(byDate, y, key, p), normal = meanFor(key, p);
    const lv = finite(official) ? null : liveFor(byDate, live, y, key, p);
    const value = lv ? lv.value : official;
    let d = anomaly(value, normal, p);
    if (lv && p !== 'temp' && !lv.complete) d = null;               // Teilsummen nicht mit Monatsmittel vergleichen
    if (lv && p === 'temp' && !lv.single && !lv.complete) d = null;
    return { value, normal, d, live: lv };
  }
  function rankFor(y, key, p) {
    const v = valueFor(byDate, y, key, p); if (!finite(v)) return null;
    const vals = years.map((yy) => valueFor(byDate, yy, key, p)).filter(finite);
    return { rank: vals.filter((x) => x > v).length + 1, count: vals.length };
  }
  function fg(hex) { const rgb = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)); return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2] > 0.179 ? '#151515' : '#fff'; }
  function paint(node, d, p, value) { const c = colorFor(d, p); if (c) { node.style.backgroundColor = c; node.style.color = fg(c); } else if (finite(value)) node.classList.add('sa-plain'); else node.classList.add('ga-missing'); }
  function markLive(node) { node.style.outline = '1px dashed currentColor'; node.style.outlineOffset = '-2px'; }
  const liveLabel = (lv) => (lv ? `vorläufig aus Tageswerten${lv.through ? ' bis ' + dateDe(lv.through) : ''}${lv.single ? ' · ' + lv.days + (lv.days === 1 ? ' Messtag' : ' Messtage') : ''}${lv.complete ? '' : ' (Monat unvollständig)'}` : '');
  const cellText = (c, p) => (c.live ? (finite(c.d) ? fmtAnomaly(c.d, p) : fmtValue(c.value, p)) + '*' : fmtAnomaly(c.d, p));
  function optionList(target, items, value) { target.replaceChildren(...items.map(([v, l]) => { const o = el('option', '', l); o.value = String(v); return o; })); if (value !== undefined) target.value = String(value); }
  function legend(target, p) {
    const item = el('div', 'ga-legend'); item.appendChild(el('strong', '', PARAMS[p].label));
    const scale = el('div', 'ga-scale'); for (const c of PARAMS[p].colors) { const s = el('span'); s.style.backgroundColor = c; scale.appendChild(s); } item.appendChild(scale);
    const labels = el('div', 'ga-scale-labels'); for (const v of [PARAMS[p].min, PARAMS[p].neutral, PARAMS[p].max]) labels.appendChild(el('span', '', p === 'temp' ? `${v > 0 ? '+' : ''}${v} K` : `${v} %`)); item.appendChild(labels);
    target.appendChild(item);
  }

  /* ---------- Station laden ---------- */
  let requestNumber = 0;
  async function loadStation(id) {
    const request = ++requestNumber;
    const s = byId.get(id); if (!s) return;
    $('saStatus').textContent = `${s.name} wird geladen …`;
    let arch = cache.get(id);
    if (!arch) {
      try {
        arch = s.archive ? await getJSON(`station_archive/${id}.json`) : { start: null };
        cache.set(id, arch);
      } catch (error) {
        if (request !== requestNumber) return;
        if (!st) throw error;
        $('saState').value = st.state;
        fillStations();
        $('saStatus').textContent = `${s.name} konnte nicht geladen werden. Angezeigt wird weiterhin ${st.name}. ${error.message}`;
        return;
      }
    }
    if (request !== requestNumber) return;
    st = s; byDate = new Map(); live = new Map();
    const addArrays = (obj) => { if (!obj || !obj.start) return; for (const p of ['temp', 'rain', 'sun']) (obj[p] || []).forEach((v, i) => { if (v == null) return; const [y0, m0] = obj.start.split('-').map(Number); const k = y0 * 12 + m0 - 1 + i; const key = dateKey(Math.floor(k / 12), (k % 12) + 1); const row = byDate.get(key) || {}; row[p] = v; byDate.set(key, row); }); };
    addArrays(arch);
    const rec = RECENT.stations[id] || {};
    addArrays(rec.confirmed);
    for (const [k, row] of Object.entries(rec.provisional || {})) live.set(k, row);
    params = ['temp', 'rain', 'sun'].filter((p) => [...byDate.values()].some((r) => finite(r[p])) || [...live.values()].some((r) => finite(r[p])));
    const allKeys = [...byDate.keys(), ...live.keys()].sort();
    const y0 = Number(allKeys[0].slice(0, 4)), y1 = Number(allKeys.at(-1).slice(0, 4));
    years = []; for (let y = y0; y <= y1; y++) years.push(y);
    if (!years.includes(year)) year = y1;
    compareYear = years.includes(compareYear) && compareYear !== year ? compareYear : years.filter((y) => y < year).at(-1) ?? year;
    if (allKeys.length && !byDate.has(dateKey(year, Number(selected))) && !live.has(dateKey(year, Number(selected)))) {
      const lastKey = allKeys.filter((k) => k.startsWith(String(year))).at(-1); if (lastKey) selected = lastKey.slice(5);
    }
    if (!params.includes(barParam)) barParam = params[0];
    if (!params.includes(tsParam)) tsParam = params[0];
    if (!params.includes(tableParam)) tableParam = params[0];
    barYears = barYears.filter((y) => years.includes(y)); if (!barYears.length) barYears = [year];
    store.set('state', $('saState').value);
    store.set('station', id);
    renderAll();
  }

  /* ---------- Darstellung ---------- */
  function renderHeader() {
    const s = st;
    $('saStationTitle').textContent = `${s.name} (${s.id})`;
    const netTxt = s.net === 'KL' ? 'Klimastation' : 'Niederschlagsstation';
    const liveMonths = [...live.keys()].sort();
    $('saStationInfo').textContent = `${s.state} · ${s.height} m · ${netTxt} · Monatswerte ${years[0]}–${years.at(-1)} · ${params.map((p) => PARAMS[p].label).join(', ')}${liveMonths.length ? ` · vorläufig: ${liveMonths.map((k) => MONTHS[Number(k.slice(5)) - 1].slice(0, 3) + ' ' + k.slice(0, 4)).join(', ')}` : ''}`;
    optionList($('saYear'), [...years].reverse().map((y) => [y, y]), year);
    optionList($('saCompareYear'), [...years].reverse().map((y) => [y, y]), compareYear);
    for (const id of ['saBarParam', 'saTsParam', 'saTableParam']) optionList($(id), params.map((p) => [p, PARAMS[p].label]));
    $('saBarParam').value = barParam; $('saTsParam').value = tsParam; $('saTableParam').value = tableParam;
    const legends = $('saLegends'); legends.replaceChildren(); for (const p of params) legend(legends, p);
    const missingRef = params.filter((p) => !finite(meanFor('year', p)) && !PERIODS.slice(0, 12).some(([k]) => finite(meanFor(k, p))));
    $('saRefNote').textContent = missingRef.length ? `Für ${missingRef.map((p) => PARAMS[p].label).join(', ')} fehlen im Zeitraum ${start}–${start + 29} zu viele Jahre: Es werden Messwerte ohne Abweichung gezeigt.` : '';
  }
  function periodCard(key, name) {
    const b = el('button', 'ga-period'); b.type = 'button'; b.dataset.period = key; b.setAttribute('aria-pressed', String(selected === key));
    b.appendChild(el('strong', 'ga-month-name', name));
    for (const p of params) {
      const c = valueCell(year, key, p), band = el('span', 'ga-band');
      paint(band, c.d, p, c.value);
      band.append(el('span', 'ga-abbr', { temp: 'T', rain: 'N', sun: 'S' }[p]), el('b', '', finite(c.d) || c.live ? cellText(c, p) : finite(c.value) ? fmtValue(c.value, p) : '–'));
      if (c.live) markLive(band);
      band.title = `${PARAMS[p].label}: ${fmtValue(c.value, p)} · ${fmtAnomaly(c.d, p)}${c.live ? ' · ' + liveLabel(c.live) : ''}`;
      b.appendChild(band);
    }
    b.addEventListener('click', () => { selected = key; renderCards(); renderDetail(); });
    return b;
  }
  function renderCards() {
    $('saMonths').replaceChildren(...PERIODS.slice(0, 12).map((x) => periodCard(...x)));
    $('saSeasons').replaceChildren(...PERIODS.slice(12).map((x) => periodCard(...x)));
    $('saYearHeading').textContent = `${st.name} · ${year} · ${start}–${start + 29}`;
  }
  function renderDetail() {
    $('saDetailHeading').textContent = `${labelFor(selected)} ${year}`;
    const host = $('saDetail'); host.replaceChildren();
    for (const p of params) {
      const c = valueCell(year, selected, p), rank = rankFor(year, selected, p);
      const card = el('article', 'ga-detail-card'); card.appendChild(el('strong', '', PARAMS[p].label));
      const band = el('div', 'ga-detail-value', finite(c.d) || c.live ? cellText(c, p) : fmtValue(c.value, p)); paint(band, c.d, p, c.value); card.appendChild(band);
      card.appendChild(el('div', 'ga-absolute', `${c.live ? 'Vorläufig' : 'Messwert'}: ${fmtValue(c.value, p)}`));
      card.appendChild(el('div', 'ga-muted', `Klimamittel ${start}–${start + 29}: ${fmtValue(c.normal, p)}`));
      if (c.live) card.appendChild(el('div', 'ga-muted', liveLabel(c.live)));
      card.appendChild(el('div', 'ga-muted', c.live ? 'Nicht im bestätigten Ranking' : rank ? `Rang ${rank.rank} von ${rank.count} (höchste zuerst)` : 'Keine vollständigen Messwerte'));
      if (compareYear !== null) { const o = valueCell(compareYear, selected, p); card.appendChild(el('div', 'ga-muted', `${compareYear}: ${fmtValue(o.value, p)} · ${fmtAnomaly(o.d, p)}`)); }
      host.appendChild(card);
    }
  }
  function renderTable() {
    const p = tableParam, head = $('saTableHead'), body = $('saTableBody');
    const tr0 = el('tr'); tr0.appendChild(el('th', '', 'Jahr'));
    for (const [key, label] of PERIODS) { const h = el('th', '', /^\d/.test(key) ? label.slice(0, 3) : label); h.title = label; tr0.appendChild(h); }
    head.replaceChildren(tr0);
    const frag = document.createDocumentFragment();
    for (const y of [...years].reverse()) {
      const tr = el('tr'); const th = el('th', '', String(y)); th.scope = 'row'; tr.appendChild(th);
      for (const [key] of PERIODS) {
        const c = valueCell(y, key, p), td = el('td');
        const txt = finite(c.d) || c.live ? cellText(c, p) : finite(c.value) ? fmtValue(c.value, p) : '–';
        const b = el('button', 'ga-table-cell', txt); b.type = 'button'; paint(b, c.d, p, c.value); if (c.live) markLive(b);
        b.title = `${labelFor(key)} ${y}: ${fmtValue(c.value, p)}${c.live ? ' · ' + liveLabel(c.live) : ''}`;
        b.addEventListener('click', () => { year = y; selected = key; $('saYear').value = String(y); store.set('year', y); renderCards(); renderDetail(); $('saYearHeading').scrollIntoView({ block: 'start', behavior: 'smooth' }); });
        td.appendChild(b); tr.appendChild(td);
      }
      frag.appendChild(tr);
    }
    body.replaceChildren(frag);
    $('saTableLegend').replaceChildren(); legend($('saTableLegend'), p);
    $('saTableCaption').textContent = `${PARAMS[p].label} · ${st.name} · ${start}–${start + 29} · ${years[0]}–${years.at(-1)}`;
  }

  /* ---------- Diagramme ---------- */
  function hatch(color) {
    const c = document.createElement('canvas'); c.width = c.height = 8; const g = c.getContext('2d');
    g.fillStyle = '#ffffff'; g.fillRect(0, 0, 8, 8); g.strokeStyle = color; g.lineWidth = 2.2;
    g.beginPath(); g.moveTo(-2, 10); g.lineTo(10, -2); g.moveTo(-2, 2); g.lineTo(2, -2); g.moveTo(6, 10); g.lineTo(10, 6); g.stroke();
    return g.createPattern(c, 'repeat');
  }
  const baseOptions = (yTitle) => ({
    responsive: true, maintainAspectRatio: false, animation: false,
    plugins: { legend: { display: true, position: 'bottom', labels: { boxWidth: 12, usePointStyle: true } }, datalabels: { display: false }, zoom: undefined },
    scales: { x: { grid: { display: false } }, y: { title: { display: true, text: yTitle }, grid: { color: '#e9eef4' } } },
  });
  function barValue(y, m, p) {
    const c = valueCell(y, String(m).padStart(2, '0'), p);
    if (barModeEff === 'anomaly') { if (!finite(c.d)) return { v: null, c }; return { v: p === 'temp' ? c.d : c.d - 100, c }; }
    return { v: finite(c.value) ? c.value : null, c };
  }
  function renderBarYears() {
    const host = $('saBarYears'); host.replaceChildren();
    barYears.sort((a, b) => b - a).forEach((y, i) => {
      const chip = el('button', 'sa-chip'); chip.type = 'button'; chip.textContent = `${y} ×`; chip.title = `${y} entfernen`;
      chip.style.borderColor = barYears.length > 1 ? YEAR_COLORS[i % YEAR_COLORS.length] : '#9fb0c4';
      chip.addEventListener('click', () => { barYears = barYears.filter((x) => x !== y); if (!barYears.length) barYears = [year]; renderBars(); });
      host.appendChild(chip);
    });
    optionList($('saBarAdd'), [['', 'Jahr hinzufügen …'], ...[...years].reverse().filter((y) => !barYears.includes(y)).map((y) => [y, y])], '');
  }
  function renderBars() {
    if (typeof Chart === 'undefined') return;
    renderBarYears();
    const noRef = !MONTHS.some((_, m) => finite(meanFor(String(m + 1).padStart(2, '0'), barParam)));
    barModeEff = noRef ? 'value' : barMode;                       // ohne Klimamittel keine Abweichung: Messwerte zeigen
    const p = barParam, labels = MONTHS.map((m) => m.slice(0, 3));
    const unit = barModeEff === 'anomaly' ? (p === 'temp' ? 'K' : '% Abweichung') : PARAMS[p].unit;
    const single = barYears.length === 1;
    const ds = barYears.map((y, i) => {
      const pts = Array.from({ length: 12 }, (_, m) => barValue(y, m + 1, p));
      const base = YEAR_COLORS[i % YEAR_COLORS.length];
      const colors = pts.map(({ v, c }) => {
        const col = single ? (barModeEff === 'anomaly' ? (v >= 0 ? PARAMS[p].up : PARAMS[p].down) : (finite(c.d) ? (p === 'temp' ? (c.d >= 0 ? PARAMS[p].up : PARAMS[p].down) : (c.d >= 100 ? PARAMS[p].up : PARAMS[p].down)) : '#9fb0c4')) : base;
        return c.live ? hatch(col) : col;
      });
      return { type: 'bar', label: String(y) + (pts.some((x) => x.c.live) ? ' (schraffiert vorläufig)' : ''), data: pts.map((x) => x.v), backgroundColor: colors, borderColor: single ? colors.map((c) => (typeof c === 'string' ? c : '#555')) : base, borderWidth: single ? 0 : 1, borderRadius: 2, order: 2 };
    });
    if (barModeEff === 'value' && !noRef) {
      ds.push({ type: 'line', label: `Mittel ${start}–${start + 29}`, data: Array.from({ length: 12 }, (_, m) => { const v = meanFor(String(m + 1).padStart(2, '0'), p); return finite(v) ? v : null; }), borderColor: '#17365b', borderDash: [6, 4], pointRadius: 2, borderWidth: 2, fill: false, order: 1 });
    }
    const opts = baseOptions(unit);
    opts.plugins.tooltip = { callbacks: { label: (it) => { const v = it.raw; if (!finite(v)) return `${it.dataset.label}: –`; return `${it.dataset.label}: ${barModeEff === 'anomaly' ? (p === 'temp' ? fmtAnomaly(v, 'temp') : `${v > 0 ? '+' : ''}${format(v, 0)} %`) : fmtValue(v, p)}`; } } };
    if (barChart) barChart.destroy();
    barChart = new Chart($('saBarChart'), { type: 'bar', data: { labels, datasets: ds }, options: opts });
    $('saBarTitle').textContent = `${st.name}: ${PARAMS[p].label} ${barYears.slice().sort((a, b) => a - b).join(', ')} · ${barModeEff === 'anomaly' ? `Abweichung vom Monatsmittel ${start}–${start + 29}` : 'Monatswerte'}${noRef && barMode === 'anomaly' ? ` (kein Klimamittel ${start}–${start + 29}, daher Messwerte)` : ''}`;
  }
  function renderTs() {
    if (typeof Chart === 'undefined') return;
    const p = tsParam, normal = meanFor(tsPeriod, p);
    const rows = years.map((y) => { const c = valueCell(y, tsPeriod, p); return { y, v: finite(c.value) && (!c.live || c.live.complete || p === 'temp') ? c.value : null, c }; });
    const labels = rows.map((r) => String(r.y));
    const colors = rows.map(({ v, c }) => { const col = !finite(normal) || !finite(v) ? '#7d93ad' : v >= normal ? PARAMS[p].up : PARAMS[p].down; return c.live ? hatch(col) : col; });
    const roll = rows.map((r, i) => { if (!tsRolling) return null; const win = rows.slice(Math.max(0, i - tsRolling + 1), i + 1).map((x) => x.v).filter(finite); const conf = rows.slice(Math.max(0, i - tsRolling + 1), i + 1).filter((x) => !x.c.live); return i >= tsRolling - 1 && win.length >= tsRolling - 1 && conf.length === Math.min(tsRolling, i + 1) ? win.reduce((a, b) => a + b, 0) / win.length : null; });
    const ds = [
      { type: 'bar', label: PARAMS[p].label, data: rows.map((r) => r.v), backgroundColor: colors, borderWidth: 0, order: 3, categoryPercentage: 0.9, barPercentage: 0.9 },
    ];
    if (tsRolling) ds.push({ type: 'line', label: `${tsRolling}-jähriges gleitendes Mittel`, data: roll, borderColor: '#33506f', borderDash: [2, 3], borderWidth: 2, pointRadius: 0, spanGaps: false, order: 1 });
    if (finite(normal)) ds.push({ type: 'line', label: `Mittel ${start}–${start + 29}`, data: rows.map(() => normal), borderColor: '#111', borderDash: [6, 4], borderWidth: 1.6, pointRadius: 0, order: 2 });
    const opts = baseOptions(PARAMS[p].unit);
    if (p === 'temp' && rows.some((r) => finite(r.v))) { const vals = rows.map((r) => r.v).filter(finite); opts.scales.y.min = Math.floor(Math.min(...vals) - 0.5); opts.scales.y.max = Math.ceil(Math.max(...vals) + 0.5); }
    opts.scales.x.ticks = { maxRotation: 0, autoSkip: true, maxTicksLimit: 16 };
    opts.plugins.tooltip = { callbacks: { label: (it) => (finite(it.raw) ? `${it.dataset.label}: ${fmtValue(it.raw, p)}` : `${it.dataset.label}: –`) } };
    if (tsChart) tsChart.destroy();
    tsChart = new Chart($('saTsChart'), { type: 'bar', data: { labels, datasets: ds }, options: opts });
    $('saTsTitle').textContent = `${st.name}: ${labelFor(tsPeriod)} – ${PARAMS[p].label}`;
    $('saTsLegend').innerHTML = finite(normal)
      ? `<span><i style="background:${PARAMS[p].up}"></i>${PARAMS[p].upLabel}</span><span><i style="background:${PARAMS[p].down}"></i>${PARAMS[p].downLabel}</span><span>schraffiert: vorläufig</span>`
      : `<span>Kein Klimamittel ${start}–${start + 29} (weniger als 29 Jahre) · schraffiert: vorläufig</span>`;
  }

  /* ---------- Export ---------- */
  function download(name, blob) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500); }
  const fileBase = () => `stationsarchiv_${st.id}_${norm(st.name).replace(/[^a-z0-9]+/g, '-')}`;
  const csvNumber = (v) => (finite(v) ? Number(v.toFixed(6)).toString().replace('.', ',') : '');
  function exportCsv() {
    const lines = ['Station;ID;Referenz;Parameter;Jahr;Zeitraum;Messwert;Klimamittel;Abweichung (K oder % vom Mittel);vorläufig'];
    for (const y of years) for (const [key, label] of PERIODS) for (const p of [tableParam]) {
      const c = valueCell(y, key, p);
      lines.push([st.name, st.id, `${start}–${start + 29}`, PARAMS[p].label, y, label, csvNumber(c.value), csvNumber(c.normal), csvNumber(c.d), c.live ? 'ja' : ''].join(';'));
    }
    download(`${fileBase()}_${tableParam}.csv`, new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' }));
  }
  function exportChart(chart, suffix) {
    if (!chart) return;
    const src = chart.canvas, c = document.createElement('canvas'); c.width = src.width; c.height = src.height;
    const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(src, 0, 0);
    c.toBlob((b) => download(`${fileBase()}_${suffix}.png`, b), 'image/png');
  }

  /* ---------- Auswahl ---------- */
  function fillStations() {
    const state = $('saState').value;
    const list = stations.filter((s) => !state || s.state === state).sort((a, b) => a.name.localeCompare(b.name, 'de'));
    optionList($('saStation'), list.map((s) => [s.id, `${s.name}${s.net === 'RR' ? ' (N)' : ''} · ${s.first.slice(0, 4)}–${s.last.slice(0, 4)}`]), st && list.some((s) => s.id === st.id) ? st.id : undefined);
  }
  function search() {
    const q = norm($('saSearch').value.trim()), ul = $('saHits');
    if (q.length < 2) { ul.replaceChildren(); return; }
    const hits = stations.filter((s) => s.key.includes(q) || s.id.includes(q)).sort((a, b) => a.key.indexOf(q) - b.key.indexOf(q) || (b.net === 'KL') - (a.net === 'KL') || b.span - a.span).slice(0, 12);
    ul.replaceChildren(...(hits.length ? hits.map((s) => { const li = el('li'); const b = el('button', '', ''); b.type = 'button'; b.append(el('span', '', s.name), el('small', '', ` ${s.state} · ${s.height} m · ${s.net === 'KL' ? 'Klima' : 'Niederschlag'} · ${s.first.slice(0, 4)}–${s.last.slice(0, 4)}`)); b.addEventListener('click', () => { ul.replaceChildren(); $('saSearch').value = ''; $('saState').value = s.state; fillStations(); $('saStation').value = s.id; loadStation(s.id); }); li.appendChild(b); return li; }) : [el('li', 'ga-muted', 'Keine Station gefunden')]));
  }
  function bind() {
    if (bound) return; bound = true;
    $('saState').addEventListener('change', () => { fillStations(); const first = $('saStation').value; if (first) loadStation(first); });
    $('saStation').addEventListener('change', (e) => loadStation(e.target.value));
    $('saSearch').addEventListener('input', search);
    $('saYear').addEventListener('change', (e) => { year = Number(e.target.value); store.set('year', year); renderCards(); renderDetail(); });
    $('saCompareYear').addEventListener('change', (e) => { compareYear = Number(e.target.value); renderDetail(); });
    $('saReference').addEventListener('change', (e) => { start = Number(e.target.value); store.set('ref', start); renderAll(); });
    $('saPrev').addEventListener('click', () => { const i = years.indexOf(year); if (i > 0) { year = years[i - 1]; $('saYear').value = year; store.set('year', year); renderCards(); renderDetail(); } });
    $('saNext').addEventListener('click', () => { const i = years.indexOf(year); if (i < years.length - 1) { year = years[i + 1]; $('saYear').value = year; store.set('year', year); renderCards(); renderDetail(); } });
    $('saBarParam').addEventListener('change', (e) => { barParam = e.target.value; renderBars(); });
    $('saBarMode').addEventListener('change', (e) => { barMode = e.target.value; renderBars(); });
    $('saBarAdd').addEventListener('change', (e) => { const y = Number(e.target.value); if (y && !barYears.includes(y)) { barYears.push(y); if (barYears.length > 8) barYears.shift(); renderBars(); } });
    for (const n of [1, 3, 5]) $(`saBarLast${n}`).addEventListener('click', () => { barYears = years.slice(-n); renderBars(); });
    $('saTsParam').addEventListener('change', (e) => { tsParam = e.target.value; renderTs(); });
    $('saTsPeriod').addEventListener('change', (e) => { tsPeriod = e.target.value; renderTs(); });
    $('saTsRolling').addEventListener('change', (e) => { tsRolling = Number(e.target.value); renderTs(); });
    $('saTableParam').addEventListener('change', (e) => { tableParam = e.target.value; renderTable(); });
    $('saCsv').addEventListener('click', exportCsv);
    $('saBarPng').addEventListener('click', () => exportChart(barChart, 'jahresverlauf'));
    $('saTsPng').addEventListener('click', () => exportChart(tsChart, 'zeitverlauf'));
  }
  function renderAll() {
    recalc(); renderHeader(); renderCards(); renderDetail(); renderBars(); renderTs(); renderTable();
    const prov = RECENT.provisional_through ? ` · vorläufige Werte aus Tageswerten bis ${dateDe(RECENT.provisional_through)}${RECENT.provisional_through.slice(0, 4)}` : '';
    $('saStatus').textContent = `${stations.length.toLocaleString('de-DE')} Stationen · bestätigte Monatswerte bis ${MONTHS[Number(INDEX.complete_through.slice(5)) - 1]} ${INDEX.complete_through.slice(0, 4)}${prov} · * vorläufig, bei Teilmonaten Niederschlag und Sonne ohne Abweichung`;
  }

  async function init() {
    INDEX = await getJSON('station_archive_index.json');
    RECENT = await getJSON('station_archive_recent.json');
    if (RECENT.complete_through && RECENT.complete_through > INDEX.complete_through) INDEX.complete_through = RECENT.complete_through;
    const c = INDEX.columns;
    stations = INDEX.stations.map((r) => { const o = Object.fromEntries(c.map((k, i) => [k, r[i]])); o.key = norm(o.name); o.span = Number(o.last.slice(0, 4)) - Number(o.first.slice(0, 4)); return o; });
    byId = new Map(stations.map((s) => [s.id, s]));
    const states = [...new Set(stations.map((s) => s.state))].sort((a, b) => a.localeCompare(b, 'de'));
    optionList($('saState'), [['', 'Alle Bundesländer'], ...states.map((s) => [s, s])], '');
    start = Number(store.get('ref')) || 1991; $('saReference').value = String(start);
    const want = byId.get(store.get('station')) || byId.get('03987') || stations[0];
    $('saState').value = store.get('state') ?? want.state;
    if (![...$('saState').options].some((o) => o.value === $('saState').value)) $('saState').value = '';
    const yr = Number(store.get('year')); if (yr) year = yr;
    bind(); fillStations();
    if (![...$('saStation').options].some((o) => o.value === want.id)) { $('saState').value = ''; fillStations(); }
    $('saStation').value = want.id;
    await loadStation(want.id);
  }
  window.ensureStationArchiveLoaded = function () {
    const root = $('stationArchive'); if (!root) return;
    if (root.classList.contains('tab-content') && !root.classList.contains('active')) return;
    if (!loading) loading = init().catch((e) => { loading = null; $('saStatus').textContent = 'Stationsarchiv konnte nicht geladen werden: ' + e.message; });
    else if (st) { barChart?.resize(); tsChart?.resize(); }
    return loading;
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => window.ensureStationArchiveLoaded());
  else window.ensureStationArchiveLoaded();
})();
