(() => {
  "use strict";

  // Use the small same-origin Pages copy first; avoid cross-origin fetch stalls
  // for the first map. Remote sources are retained for independent updates.
  const DATA_LOCAL_URL = "./data/mosmix/mosmix_ttt.json";
  const DATA_COMPRESSED_URL = "./data/mosmix/mosmix_ttt.json.gz";
  const DATA_URL = "https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/mosmix-data/data/mosmix/mosmix_ttt.json";
  // A second CDN prevents a blocked raw.githubusercontent.com request from
  // leaving the MOSMIX section in an endless loading state.
  const DATA_BACKUP_URL = "https://cdn.jsdelivr.net/gh/MarcelHerber/climate-dashboard@mosmix-data/data/mosmix/mosmix_ttt.json";
  const DATA_TIMEOUT_MS = 15000;
  const MANIFEST_URL = "./data/mosmix/manifest.json";
  const MANIFEST_BACKUP_URL = "https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/mosmix-data/data/mosmix/manifest.json";
  const MAP_BACKUP_BASE = "https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/mosmix-data/data/mosmix/";
  const MAP_BASE = "./data/mosmix/";
  const DETAIL_BASE = "https://raw.githubusercontent.com/MarcelHerber/climate-dashboard/mosmix-data/data/mosmix/stations/";
  const STATES_URL = "https://raw.githubusercontent.com/isellsoap/deutschlandGeoJSON/main/2_bundeslaender/4_niedrig.geo.json";
  const TAB_ID = "mosmix";

  let data = null;
  let map = null;
  let markerLayer = null;
  let sliderIndex = 0;
  let playTimer = null;
  let sliderDebounceTimer = null;
  let loaded = false;
  let mapMode = "hourly";
  let extremaFrames = [];
  let statesGeo = null;
  let extremaGeoRef=null;
  const extremaStateCache=new Map();
  let selectedStationKey = null;
  let meteogramCharts = [];
  let currentDetail = null;
  let comparePreviousRun = false;
  let secondaryDetail = null;
  let secondaryStation = null;
  let selectedStation = null;
  let rainPeriod = "1";
  let gustPeriod = "1";
  const RAIN_PERIODS = {"1":"RR1c","3":"RR3c","6":"RR6c","12":"RRhc","24":"RRdc"};
  const GUST_PERIODS = {"1":"FX1","3":"FX3","12":"FXh"};
  const MAP_VARIANTS = {
    rain:[["rain1","1 Stunde"],["rain3","3 Stunden"],["rain6","6 Stunden"],["rain12","12 Stunden"],["rain24","24 Stunden (gleitend)"],["rainDay","Kalendertag (Summe RR1c)"]],
    gust:[["gust1","1 Stunde"],["gust3","3 Stunden"],["gust12","12 Stunden"],["gustDay","Kalendertag (Maximum FX1)"]],
    cloud:[["cloudN","Gesamt"],["cloudNeff","Effektiv"],["cloudNl","Tief"],["cloudNm","Mittel"],["cloudNh","Hoch"]],
    fog:[["visibility","Sichtweite (km)"],["lowVis","P(Sicht < 1 km)"],["fog1","P(Nebel) 1 h"],["fog6","P(Nebel) 6 h"]],
    snow:[["snow1","Schnee-Wasseräquivalent 1 h"],["snow3","Schnee-Wasseräquivalent 3 h"],["snowProb","P(fester Niederschlag) 1 h"]],
    thunder:[["thunder1","P(Gewitter) 1 h"],["thunder6","P(Gewitter) 6 h"],["conv1","P(Konvektion) 1 h"]],
    weather:[["weatherCode","Signifikantes Wetter (ww)"]]
  };
  let mapVariant = "rain1";
  let mapRequestSequence = 0;
  const mapChunkCache = new Map();
  const detailCache = new Map();

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function(ch) {
      return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch];
    });
  }

  function fmtTime(iso) {
    if (!iso) return "–";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return new Intl.DateTimeFormat("de-DE", {
      timeZone: "Europe/Berlin",
      day: "2-digit", month: "2-digit", year: "numeric",
      hour: "2-digit", minute: "2-digit"
    }).format(d) + " Uhr";
  }

  function colorForTemp(t) {
    if (!Number.isFinite(t)) return "#9ca3af";
    const stops = [
      [-25,"#4b0082"],[-15,"#335dff"],[-10,"#2b8cbe"],[-5,"#41b6c4"],
      [0,"#7fcdbb"],[5,"#c7e9b4"],[10,"#ffffbf"],[15,"#fed976"],
      [20,"#fd8d3c"],[25,"#f03b20"],[30,"#bd0026"],[35,"#7f0000"]
    ];
    let best = stops[0][1];
    for (const stop of stops) {
      if (t >= stop[0]) best = stop[1];
      else break;
    }
    return best;
  }

  function colorForSun(value) {
    if (!Number.isFinite(value)) return "#9ca3af";
    const t=Math.max(0,Math.min(24,value));
    // Daily sunshine hours: continuous palette from overcast to long sunshine.
    const stops=[[0,"#94a3b8"],[1,"#c2dce3"],[2,"#b8e1d4"],[4,"#f7e8a0"],
      [6,"#fbd16a"],[8,"#f6a63a"],[10,"#ea732f"],[12,"#d9542e"],
      [16,"#b13a4a"],[24,"#772260"]];
    let a=stops[0],b=stops[stops.length-1];
    for(let i=0;i<stops.length-1;i++){
      if(t<=stops[i+1][0]){a=stops[i];b=stops[i+1];break;}
    }
    const fraction=(t-a[0])/(b[0]-a[0]||1);
    const mix=(idx)=>Math.round(
      parseInt(a[1].slice(idx,idx+2),16)*(1-fraction)+
      parseInt(b[1].slice(idx,idx+2),16)*fraction).toString(16).padStart(2,"0");
    return "#"+mix(1)+mix(3)+mix(5);
  }

  function textColor(bg) {
    const hex = bg.replace("#","");
    const r = parseInt(hex.slice(0,2),16);
    const g = parseInt(hex.slice(2,4),16);
    const b = parseInt(hex.slice(4,6),16);
    return (0.299*r + 0.587*g + 0.114*b) > 160 ? "#111827" : "#ffffff";
  }

  function addCss() {
    if (document.getElementById("mosmix-style")) return;
    const style = document.createElement("style");
    style.id = "mosmix-style";
    style.textContent = [
      ".mosmix-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:14px}",
      ".mosmix-card{background:#fff;border:1px solid var(--border);border-radius:9px;box-shadow:var(--shadow);padding:16px}",
      ".mosmix-controls{display:flex;flex-wrap:wrap;gap:12px;align-items:end}.mosmix-mode-group{flex:0 0 auto}.mosmix-slider-wrap{flex:1 1 260px}",
      ".mosmix-mode-group{display:flex;flex-wrap:wrap;border:1px solid #cbd5df;border-radius:8px;overflow:hidden;background:#fff}",
      ".mosmix-mode-button{appearance:none;border:0;border-right:1px solid #dbe2e8;background:#fff;color:#334155;padding:9px 12px;font-weight:750;cursor:pointer;white-space:nowrap}",
      ".mosmix-mode-button:last-child{border-right:0}",
      ".mosmix-mode-button.active{background:#10213d;color:#fff}",
      ".mosmix-mode-button:disabled{opacity:.4;cursor:not-allowed;background:#edf2f5}",
      ".mosmix-map-variant{display:flex;gap:8px;align-items:center;color:#475569;font-size:12px;font-weight:700}",
      ".mosmix-map-variant select{padding:8px;border:1px solid #cbd5df;background:#fff;color:#172033;border-radius:7px}",
      ".mosmix-map-variant[hidden]{display:none!important}",
      ".mosmix-download-button{background:#10213d;color:#fff;border-color:#10213d}",
      ".mosmix-slider-wrap label{display:flex;justify-content:space-between;gap:12px;font-size:13px;font-weight:700;color:#334155;margin-bottom:7px}",
      ".mosmix-slider{width:100%}",
      ".mosmix-button{appearance:none;border:1px solid #cbd5df;border-radius:7px;background:#fff;color:#172033;padding:9px 13px;font-weight:700;cursor:pointer}",
      ".mosmix-button:hover{background:#f5f8fa}",
      ".mosmix-map{height:650px;border:1px solid #d5dde4;border-radius:9px;overflow:hidden;background:#eef2f5}",
      ".mosmix-map .leaflet-control-attribution{font-size:9px}",
      ".mosmix-topline{display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;margin-bottom:12px}",
      ".mosmix-topline-actions{display:flex;align-items:center;justify-content:flex-end;flex-wrap:wrap;gap:10px}",
      ".mosmix-topline-actions .mosmix-button{padding:6px 10px;font-size:12px}",
      ".mosmix-status{font-size:13px;color:#475569}.mosmix-status strong{color:#0f172a}",
      ".mosmix-legend{display:flex;flex-wrap:wrap;gap:5px 9px;align-items:center;margin-top:11px;font-size:11px;color:#64748b}",
      ".mosmix-legend span{display:inline-flex;align-items:center;gap:4px}.mosmix-legend i{display:inline-block;width:18px;height:10px;border:1px solid rgba(0,0,0,.16);border-radius:2px}",
      ".mosmix-note{margin:10px 0 0;color:#64748b;font-size:12px;line-height:1.5}",
      ".mosmix-extrema-controls{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;margin:0 0 10px;font-size:13px}.mosmix-extrema-controls label{display:inline-flex;align-items:center;gap:6px;cursor:pointer}.mosmix-extrema-controls input{accent-color:#172033}.mosmix-extrema-status{flex:1 1 100%;font-size:12px;color:inherit}.mosmix-extreme-icon{background:transparent!important;border:0!important}.mosmix-extreme-dot{box-sizing:border-box;border:3px solid #111;border-radius:50%;box-shadow:0 0 0 1.5px #fff;display:flex;align-items:center;justify-content:center;position:relative;font-size:10px;font-weight:900;line-height:1}.mosmix-extreme-dot.min{border-style:dashed}.mosmix-extreme-dot.national{outline:2px solid #111;outline-offset:2px}.mosmix-extreme-dot b{background:#fff;color:#111;border-radius:3px;padding:1px 3px;position:absolute;top:-9px;left:100%;white-space:nowrap;font-size:10px;box-shadow:0 0 0 1px #111}",
      ".mosmix-point-label{background:transparent!important;border:0!important}",
      ".mosmix-point-label>div{min-width:34px;padding:3px 5px;border:1px solid rgba(0,0,0,.35);border-radius:5px;font-size:11px;font-weight:800;text-align:center;box-shadow:0 1px 4px rgba(0,0,0,.22)}",
      ".mosmix-meteogram-card h3{margin:0 0 4px;font-size:20px}.mosmix-meteogram-card p{margin:0}",
      ".mosmix-meteogram-head{display:flex;flex-wrap:wrap;justify-content:space-between;gap:14px;align-items:flex-end;margin-bottom:12px}",
      ".mosmix-station-search{display:flex;gap:7px;align-items:center;flex-wrap:wrap}.mosmix-station-search input{min-width:280px;padding:9px 10px;border:1px solid #bcc6cf;border-radius:7px;font:inherit}",
      ".mosmix-meteogram-status{margin:0 0 12px;padding:10px 12px;border-radius:7px;background:#f5f8fa;border:1px solid #dde4e9;color:#475569;font-size:12px}",
      ".mosmix-meteogram-actions{display:flex;align-items:center;justify-content:flex-start;flex-wrap:wrap;gap:8px;margin:0 0 12px}",
      ".mosmix-chart-toolbar{display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:8px 0 12px;font-size:12px;color:#475569}",
      ".mosmix-chart-toolbar select{padding:6px 8px;border:1px solid #cbd5df;border-radius:6px}",
      ".mosmix-chart-toolbar label{display:flex;gap:5px;align-items:center}",
      ".mosmix-meteogram-actions .mosmix-button{font-size:12px;padding:7px 11px}",
      ".mosmix-button:disabled,.mosmix-period-button:disabled{opacity:.42;cursor:not-allowed}",
      ".mosmix-period-head{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px;margin-bottom:7px}",
      ".mosmix-period-head h4{margin:0!important}",
      ".mosmix-period-group{display:flex;flex-wrap:wrap;gap:3px;align-items:center}",
      ".mosmix-period-button{border:1px solid #cbd5df;border-radius:5px;background:#fff;color:#334155;font-size:11px;font-weight:700;line-height:1.2;padding:5px 7px;cursor:pointer}",
      ".mosmix-period-button.active{background:#10213d;color:#fff;border-color:#10213d}",
      ".mosmix-period-hint{font-size:10px;color:#64748b;margin:0 0 4px}",
      ".mosmix-export-status{font-size:11px;color:#475569;flex:0 0 100%;margin-right:0}",
      ".mosmix-chart-export-actions{display:flex;justify-content:flex-start;align-items:center;gap:7px;flex-wrap:wrap;margin:4px 0 8px;padding:0;border:0}",
      ".mosmix-chart-export-actions .mosmix-button{padding:5px 9px;font-size:11px;font-weight:650;line-height:1.4}",
      ".mosmix-chart-export-actions .mosmix-button:focus-visible{outline:2px solid #2478b5;outline-offset:2px}",
      ".mosmix-chart-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}",
      ".mosmix-chart-card.mosmix-chart-wide{grid-column:1/-1}",
      ".mosmix-chart-wrap.mosmix-chart-short{height:230px}",
      ".mosmix-meteogram-card,.mosmix-chart-grid,.mosmix-chart-card{min-width:0;max-width:100%}",
      ".mosmix-chart-card{display:flex;flex-direction:column;border:1px solid #dce3e8;border-radius:8px;padding:10px 12px;background:#fff}.mosmix-chart-card h4{margin:0 0 7px;font-size:13px;color:#334155}",
      ".mosmix-chart-card>h4,.mosmix-chart-card>.mosmix-period-head{order:0}",
      ".mosmix-chart-card>.mosmix-period-hint{order:1}",
      ".mosmix-chart-card>.mosmix-chart-export-actions{order:2}",
      ".mosmix-chart-card>.mosmix-chart-wrap{order:3}",
      ".mosmix-chart-wrap{position:relative;height:280px}.mosmix-chart-wrap canvas{width:100%!important;height:100%!important}",
      "@media(max-width:900px){.mosmix-chart-grid{grid-template-columns:1fr}.mosmix-station-search{width:100%}.mosmix-station-search input{min-width:0;flex:1}}",
      // The 11 mode buttons formed a max-content flex item (~1000px) on 390px phones.
      // A bounded grid wraps every mode without widening the document.
      "@media(max-width:900px){.mosmix-grid,.mosmix-card,.mosmix-meteogram-card,.mosmix-controls,.mosmix-chart-grid,.mosmix-chart-card,.mosmix-chart-toolbar,.mosmix-meteogram-head{min-width:0;max-width:100%;box-sizing:border-box}.mosmix-mode-group{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));flex:0 1 100%;width:100%;min-width:0;max-width:100%}.mosmix-mode-button{min-width:0;min-height:40px;padding:8px 5px;white-space:normal;overflow-wrap:anywhere}.mosmix-chart-toolbar label,.mosmix-meteogram-head>div{min-width:0;max-width:100%;flex-wrap:wrap}.mosmix-chart-toolbar select,.mosmix-chart-toolbar input,.mosmix-station-search input{min-width:0!important;max-width:100%}.mosmix-chart-export-actions{min-width:0;max-width:100%;flex-wrap:wrap}}",
      "@media(max-width:350px){.mosmix-mode-group{grid-template-columns:repeat(2,minmax(0,1fr))}}",
      "@media(max-width:1050px){.mosmix-controls{grid-template-columns:1fr 1fr 1fr}.mosmix-mode-group,.mosmix-slider-wrap{grid-column:1/-1}}",
      "@media(max-width:800px){.mosmix-controls{grid-template-columns:1fr 1fr}.mosmix-mode-group,.mosmix-slider-wrap{grid-column:1/-1}.mosmix-map{height:540px}.mosmix-chart-wrap{height:250px}.mosmix-download-button{grid-column:1/-1}}" 
    ].join("");
    document.head.appendChild(style);
  }

  function sectionHtml() {
    return [
      '<div id="mosmix" class="tab-content">',
      '<div class="section-header">',
      '<h2>DWD MOSMIX – Vorhersagekarte</h2>',
      '<p>MOSMIX-L Punktvorhersagen: stündliche 2-m-Temperatur (TTT), originales 12-h-Maximum TX (18 UTC), Minimum TN (06 UTC) und Tagessonnenschein (SunD1). <a href="./mosmix.html">Schlanke MOSMIX-Einzelansicht öffnen</a></p>',
      '<div class="section-status" id="mosmixSectionStatus">Daten werden geladen …</div>',
      '</div>',
      '<div class="mosmix-grid">',
      '<div class="mosmix-card">',
      '<div class="mosmix-topline"><div class="mosmix-status" id="mosmixRunInfo">MOSMIX-L wird geladen …</div><div class="mosmix-topline-actions"><div class="mosmix-status" id="mosmixValidInfo"></div><div class="mosmix-status" id="mosmixQualityStatus"></div><button class="mosmix-button" id="mosmixReload" type="button" title="Aktuellsten DWD MOSMIX-L Lauf vom Datenserver laden">Neuen Lauf laden ↻</button></div></div>',
      '<div class="mosmix-controls">',
      '<div class="mosmix-mode-group"><button class="mosmix-mode-button active" data-mosmix-mode="hourly" type="button">Stündlich</button><button class="mosmix-mode-button" data-mosmix-mode="tmax" type="button" title="MOSMIX TX: Maximum der letzten 12 Stunden bis 18 UTC">Tmax (12 h)</button><button class="mosmix-mode-button" data-mosmix-mode="tmin" type="button" title="MOSMIX TN: Minimum der letzten 12 Stunden bis 06 UTC">Tmin (12 h)</button><button class="mosmix-mode-button" data-mosmix-mode="climateRange" type="button">Tagesgang (Klimatag ≈)</button><button class="mosmix-mode-button" data-mosmix-mode="sun" type="button" title="SunD1-Summe pro vollständigem Kalendertag (Ortszeit Deutschland)">Sonne (Tag)</button><button class="mosmix-mode-button" data-mosmix-mode="rain" type="button">Niederschlag</button><button class="mosmix-mode-button" data-mosmix-mode="gust" type="button">Böen</button><button class="mosmix-mode-button" data-mosmix-mode="cloud" type="button">Wolken</button><button class="mosmix-mode-button" data-mosmix-mode="fog" type="button">Sicht / Nebel</button><button class="mosmix-mode-button" data-mosmix-mode="snow" type="button">Schnee</button><button class="mosmix-mode-button" data-mosmix-mode="thunder" type="button">Gewitter</button><button class="mosmix-mode-button" data-mosmix-mode="weather" type="button">Wettercode</button></div><label class="mosmix-map-variant" id="mosmixMapVariantWrap" hidden>Zeitraum / Höhe <select id="mosmixMapVariant"></select></label>',
      '<div class="mosmix-slider-wrap"><label><span id="mosmixSliderTitle">Vorhersagezeitpunkt</span><strong id="mosmixSliderLabel">–</strong></label><input id="mosmixSlider" class="mosmix-slider" type="range" min="0" max="0" step="1" value="0"></div>',
      '<button id="mosmixPlay" class="mosmix-button" type="button">▶ Animation</button>',
      '<button id="mosmixNow" class="mosmix-button" type="button">Nächster Termin</button>',
      '<button id="mosmixAreaDownload" class="mosmix-button mosmix-download-button" type="button">⬇ Flächenkarte PNG</button>',
      '</div></div>',
      '<div class="mosmix-card">',
      '<div class="mosmix-extrema-controls" role="group" aria-label="Stations-Extremwerte"><label><input id="mosmixExtremeDE" type="checkbox"> Deutschlandextreme</label><label><input id="mosmixExtremeStates" type="checkbox"> Bundeslandextreme</label><label>Markierung <select id="mosmixExtremeKind"><option value="both">Maximum und Minimum</option><option value="max">Nur Maximum</option><option value="min">Nur Minimum</option></select></label><span id="mosmixExtremeStatus" class="mosmix-extrema-status" aria-live="polite"></span></div>',
      '<div id="mosmixMap" class="mosmix-map"></div>',
      '<div id="mosmixLegend" class="mosmix-legend"></div>',
      '<p class="mosmix-note">Sichtweite (VV) wird in km gezeigt. Nebel und Gewitter sind Eintrittswahrscheinlichkeiten, Schneeniederschlag ist das Wasseräquivalent in mm – keine Schneehöhe. Signifikantes Wetter (ww) wird als kategorischer Code gezeigt (nicht interpoliert); Codes unter 40 sind nur eingeschränkt meteorologisch interpretierbar. Nicht vorhandene DWD-Originalwerte werden ausgeblendet.</p>',
      '<p class="mosmix-note">Quelle: Deutscher Wetterdienst (DWD), MOSMIX-L. Stündlich = TTT (2 m), Tmax = originales TX der letzten 12 Stunden bis 18 UTC, Tmin = originales TN bis 06 UTC. Regen- und Böenintervalle sind eigenständige Originalparameter (RR1c, RR3c usw.); der Kalendertag ist ausdrücklich eine abgeleitete Summe der RR1c-Stundenwerte beziehungsweise ein Maximum der FX1-Stundenwerte. Sonne (Tag) addiert SunD1 für vollständig abgedeckte lokale Kalendertage (Europe/Berlin). Unvollständige Tage und fehlende Werte bleiben ausgeblendet. DWD weist auf Ungenauigkeiten von SunD1 nahe Sonnenauf- und -untergang hin. Flächenkarten werden interpoliert und sind keine amtlichen DWD-Rasterkarten.</p>',
      '</div>',
      '<div class="mosmix-card mosmix-meteogram-card">',
      '<div class="mosmix-meteogram-head">',
      '<div><h3>MOSMIX-Meteogramm</h3><p class="mosmix-note">Station suchen oder einen Punkt in der Karte anklicken.</p></div>',
      '<div class="mosmix-station-search"><input id="mosmixStationSearch" list="mosmixStationList" type="search" placeholder="z. B. Frankfurt, Saarbrücken …" autocomplete="off"><datalist id="mosmixStationList"></datalist><button id="mosmixStationButton" class="mosmix-button" type="button">Diagramm anzeigen</button></div>',
      '</div>',
      '<div id="mosmixMeteogramStatus" class="mosmix-meteogram-status">Noch keine Station ausgewählt.</div>',
      '<div class="mosmix-chart-toolbar"><label>Zweite Station <input id="mosmixCompareStationSearch" list="mosmixStationList" type="search" placeholder="z. B. Saarbrücken" style="min-width:170px;padding:7px;border:1px solid #cbd5df;border-radius:6px"><button class="mosmix-button" id="mosmixCompareStationBtn" type="button">Station vergleichen</button><button class="mosmix-button" id="mosmixClearComparison" type="button" disabled>Vergleich entfernen</button></label><span id="mosmixSecondStationStatus"></span></div>',
      '<div class="mosmix-chart-toolbar"><label>Diagrammzeitraum <select id="mosmixDiagramRange"><option value="all">Alle Tage</option><option value="72">Ab jetzt · 3 Tage</option><option value="120">Ab jetzt · 5 Tage</option></select></label><label><input type="checkbox" id="mosmixComparePrevious" disabled> Vorherigen Lauf vergleichen (Temperatur, TX/TN)</label><span id="mosmixCompareStatus">Vorheriger Lauf noch nicht geladen</span></div>',
      '<div class="mosmix-meteogram-actions"><span class="mosmix-export-status" id="mosmixExportStatus" role="status">Export für ausgewählte Station</span><button class="mosmix-button" id="mosmixDiagramPng" type="button" disabled>⬇ Alle Diagramme PNG</button><button class="mosmix-button" id="mosmixDiagramPdf" type="button" disabled title="Sechs Seiten mit unabhängigen, editierbaren Vektorpfaden">⬇ Alle Diagramme PDF (Vektor)</button></div>',
      '<div class="mosmix-chart-grid">',
      '<div class="mosmix-chart-card"><h4>Temperatur &amp; Taupunkt</h4><div class="mosmix-chart-wrap"><canvas id="mosmixTempChart"></canvas></div><div class="mosmix-chart-export-actions" role="group" aria-label="Temperatur und Taupunkt herunterladen"><button class="mosmix-button" data-mosmix-export-chart="temp" data-mosmix-export-format="png" type="button" disabled title="Nur dieses Diagramm als PNG exportieren">⬇ PNG</button><button class="mosmix-button" data-mosmix-export-chart="temp" data-mosmix-export-format="pdf" type="button" disabled title="Nur dieses Diagramm als PDF exportieren">⬇ PDF (Vektor)</button><button class="mosmix-button" data-mosmix-export-chart="temp" data-mosmix-export-format="svg" type="button" disabled title="Benannte Einzelkurven als SVG-Vektorgruppen für Illustrator und After Effects">⬇ SVG</button></div></div>',
      '<div class="mosmix-chart-card"><div class="mosmix-period-head"><h4>Niederschlag &amp; Bewölkung</h4><div class="mosmix-period-group" role="group" aria-label="Niederschlagssumme Zeitraum"><button class="mosmix-period-button active" data-mosmix-period="rain" data-hours="1" type="button">1 h</button><button class="mosmix-period-button" data-mosmix-period="rain" data-hours="3" type="button">3 h</button><button class="mosmix-period-button" data-mosmix-period="rain" data-hours="6" type="button">6 h</button><button class="mosmix-period-button" data-mosmix-period="rain" data-hours="12" type="button">12 h</button><button class="mosmix-period-button" data-mosmix-period="rain" data-hours="24" type="button">24 h</button></div></div><div class="mosmix-period-hint" id="mosmixRainPeriodInfo">DWD-Niederschlagssumme der letzten 1 Stunde</div><div class="mosmix-chart-wrap"><canvas id="mosmixRainChart"></canvas></div><div class="mosmix-chart-export-actions" role="group" aria-label="Niederschlag und Bewölkung herunterladen"><button class="mosmix-button" data-mosmix-export-chart="rain" data-mosmix-export-format="png" type="button" disabled title="Nur dieses Diagramm als PNG exportieren">⬇ PNG</button><button class="mosmix-button" data-mosmix-export-chart="rain" data-mosmix-export-format="pdf" type="button" disabled title="Nur dieses Diagramm als PDF exportieren">⬇ PDF (Vektor)</button><button class="mosmix-button" data-mosmix-export-chart="rain" data-mosmix-export-format="svg" type="button" disabled title="Benannte Einzelkurven als SVG-Vektorgruppen für Illustrator und After Effects">⬇ SVG</button></div></div>',
      '<div class="mosmix-chart-card"><div class="mosmix-period-head"><h4>Wind &amp; Böen</h4><div class="mosmix-period-group" role="group" aria-label="Windböen Maximum Zeitraum"><button class="mosmix-period-button active" data-mosmix-period="gust" data-hours="1" type="button">1 h</button><button class="mosmix-period-button" data-mosmix-period="gust" data-hours="3" type="button">3 h</button><button class="mosmix-period-button" data-mosmix-period="gust" data-hours="12" type="button">12 h</button></div></div><div class="mosmix-period-hint" id="mosmixGustPeriodInfo">Maximale DWD-Windböe der letzten 1 Stunde</div><div class="mosmix-period-hint">Tagesmaximalböe: höchster verfügbarer Wert aus allen Originalintervallen (vollständig innerhalb des Kalendertags MEZ/MESZ).</div><div class="mosmix-chart-wrap"><canvas id="mosmixWindChart"></canvas></div><div class="mosmix-chart-export-actions" role="group" aria-label="Wind und Böen herunterladen"><button class="mosmix-button" data-mosmix-export-chart="wind" data-mosmix-export-format="png" type="button" disabled title="Nur dieses Diagramm als PNG exportieren">⬇ PNG</button><button class="mosmix-button" data-mosmix-export-chart="wind" data-mosmix-export-format="pdf" type="button" disabled title="Nur dieses Diagramm als PDF exportieren">⬇ PDF (Vektor)</button><button class="mosmix-button" data-mosmix-export-chart="wind" data-mosmix-export-format="svg" type="button" disabled title="Benannte Einzelkurven als SVG-Vektorgruppen für Illustrator und After Effects">⬇ SVG</button></div></div>',
      '<div class="mosmix-chart-card"><h4>Luftdruck</h4><div class="mosmix-chart-wrap"><canvas id="mosmixPressureChart"></canvas></div><div class="mosmix-chart-export-actions" role="group" aria-label="Luftdruck herunterladen"><button class="mosmix-button" data-mosmix-export-chart="pressure" data-mosmix-export-format="png" type="button" disabled title="Nur dieses Diagramm als PNG exportieren">⬇ PNG</button><button class="mosmix-button" data-mosmix-export-chart="pressure" data-mosmix-export-format="pdf" type="button" disabled title="Nur dieses Diagramm als PDF exportieren">⬇ PDF (Vektor)</button><button class="mosmix-button" data-mosmix-export-chart="pressure" data-mosmix-export-format="svg" type="button" disabled title="Benannte Einzelkurven als SVG-Vektorgruppen für Illustrator und After Effects">⬇ SVG</button></div></div>',
      '<div class="mosmix-chart-card"><h4>Sonnenschein pro Stunde &amp; Globalstrahlung</h4><div class="mosmix-period-hint">SunD1-Stundenbalken (Minuten), gleitende 24-h-Summe (Stunden) und optionale Globalstrahlung. Tagesbeschriftung: Prognose / astronomisch mögliche Dauer (Anteil in %), vollständiger Kalendertag.</div><div class="mosmix-chart-wrap"><canvas id="mosmixSunChart"></canvas></div><div class="mosmix-chart-export-actions" role="group" aria-label="Stündlicher Sonnenschein herunterladen"><button class="mosmix-button" data-mosmix-export-chart="sun" data-mosmix-export-format="png" type="button" disabled title="Nur dieses Diagramm als PNG exportieren">⬇ PNG</button><button class="mosmix-button" data-mosmix-export-chart="sun" data-mosmix-export-format="pdf" type="button" disabled title="Nur dieses Diagramm als PDF exportieren">⬇ PDF (Vektor)</button><button class="mosmix-button" data-mosmix-export-chart="sun" data-mosmix-export-format="svg" type="button" disabled title="Benannte Einzelkurven als SVG-Vektorgruppen für Illustrator und After Effects">⬇ SVG</button></div></div>',
      '<div class="mosmix-chart-card mosmix-chart-wide"><h4>Sonnenscheindauer pro Tag</h4><div class="mosmix-period-hint">Balken in Stunden für vollständige Kalendertage (00–24 Uhr Europe/Berlin). Beschriftung: Prognose / astronomisch mögliche Dauer (Anteil in %; ohne Horizontabschattung). Unvollständige Prognosetage und fehlende Werte werden nicht als Null dargestellt.</div><div class="mosmix-chart-wrap mosmix-chart-short"><canvas id="mosmixSunDailyChart"></canvas></div><div class="mosmix-chart-export-actions" role="group" aria-label="Täglicher Sonnenschein herunterladen"><button class="mosmix-button" data-mosmix-export-chart="sunDaily" data-mosmix-export-format="png" type="button" disabled title="Nur dieses Diagramm als PNG exportieren">⬇ PNG</button><button class="mosmix-button" data-mosmix-export-chart="sunDaily" data-mosmix-export-format="pdf" type="button" disabled title="Nur dieses Diagramm als PDF exportieren">⬇ PDF (Vektor)</button><button class="mosmix-button" data-mosmix-export-chart="sunDaily" data-mosmix-export-format="svg" type="button" disabled title="Benannte Einzelkurven als SVG-Vektorgruppen für Illustrator und After Effects">⬇ SVG</button></div></div>',
      '</div>',
      '<p class="mosmix-note">TTT zeigt stündliche 2-m-Temperaturwerte. TX/TN sind eigenständige 12-h-Extremprognosen. Niederschlag: originale DWD-Summen, Böen: originale DWD-Maxima (jeweils rückblickender Zeitraum bis zum Gültigkeitstermin). Wind in km/h, Niederschlag in mm. Ausgegraute Zeiträume sind im geladenen Lauf nicht verfügbar.</p>',
      '</div></div></div>'
    ].join("");
  }

  function addNavigation() {
    if (document.querySelector('[data-mosmix-nav="1"]')) return;

    // MOSMIX steht im Menü „Wetter & Vorhersage“ (Abschnitt Prognose), direkt hinter dem Monatsausblick.
    const menu = document.querySelector('.nav-dropdown[data-nav-group="forecast"] .nav-dropdown-menu');
    if (menu) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "tab-button";
      btn.dataset.navGroup = "forecast";
      btn.dataset.mosmixNav = "1";
      btn.textContent = "DWD MOSMIX";
      btn.setAttribute("onclick", "switchTab('mosmix')");
      btn.addEventListener("click", function(){ setTimeout(init,0); });

      const anchor = menu.querySelector('[onclick*="state-monthly-ensemble"]');
      if (anchor && anchor.parentNode === menu) menu.insertBefore(btn, anchor.nextSibling);
      else menu.appendChild(btn);
    }

    const mobile = document.querySelector(".mobile-tab-navigation select");
    if (mobile && !mobile.querySelector('option[value="mosmix"]')) {
      const opt = document.createElement("option");
      opt.value = TAB_ID;
      opt.textContent = "DWD MOSMIX";
      mobile.appendChild(opt);
      mobile.addEventListener("change", function() {
        if (mobile.value === TAB_ID) setTimeout(init, 0);
      });
    }
  }

  function addSection() {
    const existing = document.getElementById(TAB_ID);
    // A lightweight placeholder preserves deep links and the navigation menu
    // before this large optional module is downloaded.
    if (existing && existing.dataset.mosmixLazyShell !== "1") return;
    const main = document.querySelector(".dashboard-main") || document.body;
    const footer = main.querySelector(".dashboard-footer");
    const wrapper = document.createElement("div");
    wrapper.innerHTML = sectionHtml();
    const node = wrapper.firstElementChild;
    if (existing) {
      const active = existing.classList.contains("active");
      existing.replaceWith(node);
      if (active) node.classList.add("active");
    } else if (footer) main.insertBefore(node, footer);
    else main.appendChild(node);
  }

  async function fetchMosmixSource(url, forceRefresh) {
    const controller = new AbortController();
    const timer = setTimeout(function(){controller.abort();},DATA_TIMEOUT_MS);
    try {
      // Raw GitHub already sends short-lived cache headers. Use browser cache
      // for normal entry; the explicit reload button bypasses that cache.
      const response = await fetch(url, {
        cache:forceRefresh?"no-store":"default",signal:controller.signal
      });
      if(!response.ok)throw new Error("HTTP "+response.status);
      let json;
      if(url===DATA_COMPRESSED_URL){
        if(typeof DecompressionStream==="undefined"||!response.body)
          throw new Error("Dieser Browser unterstützt keinen komprimierten Datenstream");
        const stream=response.body.pipeThrough(new DecompressionStream("gzip"));
        json=await new Response(stream).json();
      } else {
        json=await response.json();
      }
      if(!Array.isArray(json.timesteps)||!Array.isArray(json.stations)||
         !json.timesteps.length||!json.stations.length){
        throw new Error("Ungültiger oder leerer MOSMIX-Datensatz");
      }
      return json;
    } finally {
      clearTimeout(timer);
    }
  }

  async function loadData(forceRefresh) {
    const status=document.getElementById("mosmixSectionStatus");
    // A few hundred KB of metadata, followed by just the chosen day's layer.
    // The data branch is the fallback if Pages has not yet been redeployed.
    for(const source of (forceRefresh?[MANIFEST_BACKUP_URL,MANIFEST_URL]:[MANIFEST_URL,MANIFEST_BACKUP_URL])){
      const remote=source===MANIFEST_BACKUP_URL;
      const controller=new AbortController();
      const timer=setTimeout(()=>controller.abort(),9000);
      try {
        if(status)status.textContent="Lade kompakten MOSMIX-Katalog ("+
          (remote?"Datenserver":"Website")+") …";
        const response=await fetch(source,{
          cache:remote||forceRefresh?"no-store":"default",signal:controller.signal
        });
        if(!response.ok)continue;
        const manifest=await response.json();
        if(manifest.schema!==2||!Array.isArray(manifest.stations)||
           manifest.stations.length<=100||!Array.isArray(manifest.timesteps)||
           !manifest.modes?.hourly?.length)continue;
        manifest._split=true;
        manifest._mosmixSource=remote?"Datenserver (Tagespakete)":"Website (Tagespakete)";
        manifest._mapsBase=remote?MAP_BACKUP_BASE:MAP_BASE;
        return manifest;
      }catch(error){
        console.warn("MOSMIX Tageskatalog nicht erreichbar:",source,error);
      }finally{clearTimeout(timer);}
    }
    const endpoints=forceRefresh ? [DATA_URL,DATA_BACKUP_URL,DATA_COMPRESSED_URL,DATA_LOCAL_URL] :
      [DATA_COMPRESSED_URL,DATA_LOCAL_URL,DATA_URL,DATA_BACKUP_URL];
    const errors=[];
    for(let i=0;i<endpoints.length;i++){
      const url=endpoints[i];
      const name=url===DATA_COMPRESSED_URL?"Website (komprimiert)":
        url===DATA_LOCAL_URL?"Website":url===DATA_URL?"GitHub":"Ersatzquelle";
      if(status)status.textContent="Lade Deutschland-MOSMIX-Daten ("+name+") …";
      try {
        const result=await fetchMosmixSource(url,!!forceRefresh);
        result._mosmixFallback=url===DATA_BACKUP_URL;
        result._mosmixSource=name;
        return result;
      } catch(error) {
        errors.push(name+": "+
          (error.name==="AbortError"?"Zeitüberschreitung":error.message));
      }
    }
    throw new Error("Keine MOSMIX-Quelle erreichbar. "+errors.join("; "));
  }

  async function loadStates() {
    try {
      const response = await fetch(STATES_URL, {cache:"force-cache"});
      if (!response.ok) return;
      const geo = await response.json();
      statesGeo = geo;
      L.geoJSON(geo, {
        style: {color:"#55616d",weight:1,opacity:.85,fillOpacity:0}
      }).addTo(map);
      if(data&&markerLayer)renderCurrentMap();
    } catch (err) {
      const status=document.getElementById("mosmixExtremeStatus");if(status)status.textContent="Bundesländergrenzen nicht verfügbar; Extremwerte werden nicht geschätzt.";
      console.warn("MOSMIX Bundesländergrenzen:", err);
    }
  }


  let leafletLoadPromise=null;

  function ensureLeaflet(){
    if(window.L?.map)return Promise.resolve();
    if(leafletLoadPromise)return leafletLoadPromise;
    const status=document.getElementById("mosmixSectionStatus");
    if(status)status.textContent="MOSMIX-Daten vorhanden. Lade lokale Kartenbibliothek …";
    leafletLoadPromise=new Promise(function(resolve,reject){
      const primary=document.getElementById("dashboardLeafletScript");
      let script=primary;
      let finished=false;
      let timer;
      const fail=message=>{
        if(finished)return;
        finished=true;
        clearInterval(timer);
        const error=new Error(message);
        if(status)status.textContent=message;
        console.error("[MOSMIX] "+message,error);
        reject(error);
      };
      if(!primary){
        if(!document.getElementById("mosmix-leaflet-css")){
          const css=document.createElement("link");
          css.id="mosmix-leaflet-css";
          css.rel="stylesheet";
          css.href="./vendor/leaflet/1.9.4/dist/leaflet.css";
          document.head.appendChild(css);
        }
        script=document.createElement("script");
        script.id="mosmix-leaflet-local";
        script.src="./vendor/leaflet/1.9.4/dist/leaflet.js";
        script.async=true;
        script.onerror=()=>fail("Kartenbibliothek fehlt oder ist nicht erreichbar: vendor/leaflet/1.9.4/dist/leaflet.js");
        document.head.appendChild(script);
      }
      const start=Date.now();
      timer=setInterval(()=>{
        if(finished)return;
        if(window.L?.map){
          finished=true;
          clearInterval(timer);
          resolve();
        }else if(script?.dataset.failed==="1"){
          fail("Kartenbibliothek fehlt oder ist nicht erreichbar: vendor/leaflet/1.9.4/dist/leaflet.js");
        }else if(Date.now()-start>=10000){
          fail("Lokale Kartenbibliothek wurde nicht rechtzeitig geladen: vendor/leaflet/1.9.4/dist/leaflet.js");
        }
      },100);
    }).finally(function(){leafletLoadPromise=null;});
    return leafletLoadPromise;
  }

  // Standalone view does not load heavy chart/PDF libraries until needed.
  let chartLoadPromise=null;
  let pdfLoadPromise=null;
  function loadLibrary(url,label){
    return new Promise(function(resolve,reject){
      const script=document.createElement("script");
      script.src=url;script.async=true;
      let finished=false;
      const timer=setTimeout(function(){
        finish(new Error(label+" nach 12 Sekunden nicht erreichbar."));
      },12000);
      function finish(error){
        if(finished)return;
        finished=true;
        clearTimeout(timer);
        script.onload=null;script.onerror=null;
        if(error)reject(error);else resolve();
      }
      script.onload=function(){finish();};
      script.onerror=function(){console.error("[MOSMIX] "+label+" konnte nicht geladen werden: "+url);finish(new Error(label+" konnte nicht geladen werden."));};
      document.head.appendChild(script);
    });
  }
  function ensureCharts(){
    if(window.Chart)return Promise.resolve();
    if(!chartLoadPromise)chartLoadPromise=loadLibrary(
      "./vendor/chart.js/4.4.1/dist/chart.umd.min.js",
      "Chart.js").then(function(){
        if(!window.Chart)throw new Error("Chart.js konnte nicht initialisiert werden.");
      }).finally(function(){chartLoadPromise=null;});
    return chartLoadPromise;
  }
  function ensurePdfLibrary(){
    if(window.jspdf?.jsPDF)return Promise.resolve();
    if(!pdfLoadPromise)pdfLoadPromise=loadLibrary(
      "./vendor/jspdf/4.2.1/dist/jspdf.umd.min.js",
      "PDF-Bibliothek").then(function(){
        if(!window.jspdf?.jsPDF)throw new Error("PDF-Bibliothek konnte nicht initialisiert werden.");
      }).finally(function(){pdfLoadPromise=null;});
    return pdfLoadPromise;
  }

  let vectorLoadPromise=null;
  function ensureVectorExport(){
    if(window.MosmixVectorExport)return Promise.resolve();
    if(!vectorLoadPromise)vectorLoadPromise=loadLibrary(
      "./mosmix_vector_export.js?v=20261117-export-visible",
      "MOSMIX-Vektorexport").then(function(){
        if(!window.MosmixVectorExport)
          throw new Error("MOSMIX-Vektorexport konnte nicht initialisiert werden.");
      }).finally(function(){vectorLoadPromise=null;});
    return vectorLoadPromise;
  }

  function makeMap() {
    if (map) return;
    map = L.map("mosmixMap", {
      center:[51.05,10.35],
      zoom:6,
      minZoom:2,
      maxZoom:11,
      preferCanvas:true
    });
    markerLayer = L.layerGroup().addTo(map);
    loadStates();
    setTimeout(function(){ map.invalidateSize(); }, 100);
  }

  function chooseInitialIndex() {
    const now = Date.now();
    let best = 0;
    for (let i=0; i<data.timesteps.length; i++) {
      if (new Date(data.timesteps[i]).getTime() >= now) {
        best = i;
        break;
      }
      best = i;
    }
    return best;
  }

  function mapKey(){
    return MAP_VARIANTS[mapMode] ? mapVariant : mapMode;
  }
  function mapUnit(){
    if(mapMode==="climateRange")return "K";
    if(mapMode==="sun")return "h";
    if(mapMode==="rain")return "mm";
    if(mapMode==="gust")return "km/h";
    if(mapMode==="cloud")return "%";
    if(mapMode==="fog")return mapVariant==="visibility"?"km":"%";
    if(mapMode==="snow")return mapVariant==="snowProb"?"%":"mm";
    if(mapMode==="thunder")return "%";
    if(mapMode==="weather")return "Code";
    return "°C";
  }
  function colorForMap(value){
    if(mapMode==="climateRange")return thresholdColor(value,[[0,"#dbeafe"],[3,"#82b7e5"],[6,"#52a695"],[9,"#d5ca59"],[12,"#f0a243"],[15,"#e85e36"],[18,"#b91f36"],[21,"#77245e"]]);
    if(mapMode==="sun")return colorForSun(value);
    if(mapMode==="rain"){
      const stops=[[0,"#e7edf3"],[0.1,"#b8e2f7"],[1,"#64b2e3"],[3,"#247bbf"],[8,"#135095"],[15,"#6937a7"],[30,"#a3276e"],[60,"#e83345"]];
      return thresholdColor(value,stops);
    }
    if(mapMode==="gust")return thresholdColor(value,[[0,"#b8d9cb"],[20,"#9dd5ae"],[40,"#f3e18e"],[60,"#edab46"],[80,"#eb6d31"],[100,"#c52d37"],[120,"#8a32a0"],[150,"#512566"]]);
    if(mapMode==="cloud")return thresholdColor(value,[[0,"#fcfcfd"],[10,"#eff1f4"],[25,"#d4d9df"],[50,"#a3acb6"],[75,"#687485"],[90,"#414d60"],[100,"#263244"]]);
    if(mapMode==="fog"&&mapVariant==="visibility")
      return thresholdColor(value,[[0,"#8f2332"],[.2,"#bd4051"],[.5,"#e67e52"],[1,"#f1b65a"],[2,"#f6de8c"],[5,"#b3d9b6"],[10,"#70b8ca"],[20,"#4d91bc"]]);
    if((mapMode==="fog")||(mapMode==="snow"&&mapVariant==="snowProb")||mapMode==="thunder")
      return thresholdColor(value,[[0,"#eef2f7"],[1,"#d8e9f8"],[5,"#accdef"],[10,"#80b2e1"],[20,"#4d83c8"],[40,"#6055b0"],[60,"#943a9f"],[80,"#c62c69"],[100,"#9d1736"]]);
    if(mapMode==="snow")
      return thresholdColor(value,[[0,"#f5f7fb"],[.1,"#d9ebfa"],[.5,"#b0d5f0"],[1,"#78afe0"],[2,"#4b84c7"],[5,"#3459a8"],[10,"#6a3996"],[20,"#a12672"]]);
    if(mapMode==="weather")
      return thresholdColor(value,[[0,"#e1e5e9"],[40,"#bfc8ce"],[50,"#92c5e3"],[60,"#2979ad"],[70,"#8c9de0"],[80,"#279f9b"],[90,"#a64684"]]);
    return colorForTemp(value);
  }
  function thresholdColor(value,stops){
    if(!Number.isFinite(value))return "#9ca3af";
    let color=stops[0][1];
    for(const [limit,next] of stops){if(value>=limit)color=next;else break;}
    return color;
  }
  function renderLegend() {
    const values=mapMode==="climateRange"?[0,3,6,9,12,15,18,21]:mapMode==="sun"?[0,1,2,4,6,8,10,12,16,24]:
      mapMode==="rain"?[0,.1,1,3,8,15,30,60]:
      mapMode==="gust"?[0,20,40,60,80,100,120,150]:
      mapMode==="cloud"?[0,10,25,50,75,90,100]:
      mapMode==="fog"&&mapVariant==="visibility"?[0,.2,.5,1,2,5,10,20]:
      mapMode==="fog"||mapMode==="thunder"||mapMode==="snow"&&mapVariant==="snowProb"?[0,1,5,10,20,40,60,80,100]:
      mapMode==="snow"?[0,.1,.5,1,2,5,10,20]:
      mapMode==="weather"?[0,40,50,60,70,80,90]:
      [-15,-10,-5,0,5,10,15,20,25,30,35];
    const unit=mapUnit();
    document.getElementById("mosmixLegend").innerHTML = values.map(function(v) {
      return '<span><i style="background:' + colorForMap(v) + '"></i>' + v + (unit==="°C"?"°":" "+unit) + '</span>';
    }).join("");
  }

  function popupHtml(station, value, valid, kind, extrema) {
    if(kind==="climateRange"){
      const num=v=>v.toFixed(1).replace(".",",");
      return "<strong>"+esc(station.name)+"</strong><br>Tagesgang: <strong>"+num(value)+" K</strong><br>"+
        (extrema?("Tmax: "+num(extrema[1])+" °C · Tmin: "+num(extrema[0])+" °C<br>Methode: "+esc(extrema[2]==="TX/TN"?"Original TX/TN":"TX/TN 06–18 UTC + TTT-Randstunden")+"<br>"):"")+
        "Klimatag ≈ "+esc(valid)+" · 00–24 UTC (01–01 MEZ; +10 min)";
    }
    const daily=MAP_VARIANTS[kind]&&mapVariant.endsWith("Day");
    const label=kind==="fog"?(mapVariant==="visibility"?"Sichtweite":"Nebel-/Sichtwahrscheinlichkeit") :
      kind==="snow"?(mapVariant==="snowProb"?"Wahrscheinlichkeit fester Niederschlag":"Schneeniederschlag (Wasseräquivalent)") :
      kind==="thunder"?"Gewitter-/Konvektionswahrscheinlichkeit" :
      kind==="weather"?"Signifikantes Wetter, DWD-Code" :
      kind==="rain" ? (daily?"Tagesniederschlag · Summe RR1c":"Niederschlag · Originalintervall") :
      kind==="gust" ? (daily?"Tagesmaximalböe · Maximum FX1":"Maximalböe · Originalintervall") :
      kind==="cloud" ? "Bedeckungsgrad · Modellzeitpunkt" :
      kind==="tmax" ? "TX · Maximum der letzten 12 h" :
      kind==="tmin" ? "TN · Minimum der letzten 12 h" :
      kind==="sun" ? "SunD1 · Sonnenscheindauer am Kalendertag" : "TTT · Temperatur 2 m";
    return '<strong>' + esc(station.name) + '</strong><br>' +
      'MOSMIX-ID: ' + esc(station.id) + '<br>' +
      esc(label)+': <strong>' + value.toFixed(1).replace(".", ",") + ' '+esc(kind==="rain"?"mm":kind==="gust"?"km/h":kind==="cloud"?"%":kind==="fog"?(mapVariant==="visibility"?"km":"%"):kind==="snow"?(mapVariant==="snowProb"?"%":"mm"):kind==="thunder"?"%":kind==="weather"?"Code":kind==="sun"?"h":"°C")+'</strong><br>' +
      (kind==="sun"||daily ? 'Kalendertag: '+esc(valid) : 'Gültig: '+esc(fmtTime(valid)));
  }


  function stationDisplay(station) {
    return station.name + " (" + station.id + ")";
  }

  function populateStationSearch() {
    const list = document.getElementById("mosmixStationList");
    if (!list || !data) return;
    list.innerHTML = "";
    const frag = document.createDocumentFragment();
    data.stations.forEach(function(station) {
      const option = document.createElement("option");
      option.value = stationDisplay(station);
      frag.appendChild(option);
    });
    list.appendChild(frag);
  }

  function findStation(query) {
    const q = String(query || "").trim().toLocaleLowerCase("de-DE");
    if (!q || !data) return null;

    let station = data.stations.find(function(s) {
      return stationDisplay(s).toLocaleLowerCase("de-DE") === q;
    });
    if (station) return station;

    station = data.stations.find(function(s) {
      return String(s.id).toLocaleLowerCase("de-DE") === q ||
        String(s.name).toLocaleLowerCase("de-DE") === q;
    });
    if (station) return station;

    return data.stations.find(function(s) {
      return String(s.name).toLocaleLowerCase("de-DE").includes(q) ||
        String(s.id).toLocaleLowerCase("de-DE").includes(q);
    }) || null;
  }

  function rollingSunshine24h(values){
    if(!Array.isArray(values))return [];
    return values.map(function(_v,i){
      if(i<23)return null;
      const window=values.slice(i-23,i+1);
      if(window.length!==24||window.some(v=>!Number.isFinite(v)))return null;
      return Math.round(window.reduce((a,b)=>a+b,0)/60*10)/10;
    });
  }

  // A SunD1 sample represents the preceding hour. Midnight hour-end
  // belongs to the previous day; UTC elapsed time handles DST 23/25h days.
  function sunDayFramesFromTimesteps(timesteps) {
    const days=new Map();
    (timesteps||[]).forEach(function(iso,index){
      const end=Date.parse(iso);
      if(!Number.isFinite(end))return;
      const parts=berlinDateParts(new Date(end-1).toISOString());
      if(!parts)return;
      const key=dateKey(parts.year,parts.month,parts.day,0);
      if(!days.has(key))days.set(key,[]);
      days.get(key).push({index:index,end:end});
    });
    return [...days].map(function(entry){
      const key=entry[0],rows=entry[1];
      const first=rows[0].end,last=rows[rows.length-1].end;
      const begin=berlinDateParts(new Date(first-3600000).toISOString());
      const finish=berlinDateParts(new Date(last).toISOString());
      if(!begin||!finish||begin.hour!==0||finish.hour!==0||
         dateKey(begin.year,begin.month,begin.day,0)!==key||
         dateKey(finish.year,finish.month,finish.day,0)!==dateKey(begin.year,begin.month,begin.day,1)||
         rows.some(function(row,i){return i>0&&row.end-rows[i-1].end!==3600000;}))return null;
      const label=new Intl.DateTimeFormat("de-DE",{
        timeZone:"UTC",weekday:"short",day:"2-digit",month:"2-digit",year:"numeric"
      }).format(new Date(key+"T12:00:00Z"));
      return {key:key,label:label,indices:rows.map(row=>row.index),kind:"sunDay"};
    }).filter(Boolean);
  }

  function sunDayValue(values,frame) {
    if(!Array.isArray(values)||!frame||!Array.isArray(frame.indices))return null;
    let minutes=0;
    for(const index of frame.indices){
      const value=values[index];
      if(!Number.isFinite(value)||value<0||value>60)return null;
      minutes+=value;
    }
    return Math.round(minutes/60*10)/10;
  }

  // Astronomical sunrise/sunset at the station, standard apparent horizon
  // (-0.833° solar altitude); no terrain, cloud or local horizon corrections.
  function possibleSunHours(key,station){
    const lat=station?.lat,lon=station?.lon;
    if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return null;
    const date=new Date(key+"T12:00:00Z"),year=date.getUTCFullYear();
    const days=(Date.UTC(year+1,0,1)-Date.UTC(year,0,1))/86400000;
    const doy=(Date.UTC(year,date.getUTCMonth(),date.getUTCDate())-Date.UTC(year,0,1))/86400000+1;
    const g=2*Math.PI/days*(doy-1-lon/360);
    const decl=.006918-.399912*Math.cos(g)+.070257*Math.sin(g)-.006758*Math.cos(2*g)+.000907*Math.sin(2*g)-.002697*Math.cos(3*g)+.00148*Math.sin(3*g);
    const phi=lat*Math.PI/180;
    const cosH=(Math.sin(-.833*Math.PI/180)-Math.sin(phi)*Math.sin(decl))/(Math.cos(phi)*Math.cos(decl));
    if(cosH>=1)return 0;if(cosH<=-1)return 24;
    return 24*Math.acos(cosH)/Math.PI;
  }

  function sunshineDayLabels(values,frames,station){
    const format=v=>v.toFixed(1).replace('.',',');
    return frames.map((frame,dayIndex)=>{
      const hours=sunDayValue(values,frame);
      if(hours===null)return null;
      const exactHours=frame.indices.reduce((sum,i)=>sum+values[i],0)/60;
      const possibleHours=possibleSunHours(frame.key,station);
      const percent=possibleHours>0?Math.round(100*exactHours/possibleHours):null;
      const first=format(hours),second=possibleHours===null?null:format(possibleHours);
      const compact=second===null?first+" h":first+" / "+second+" h";
      const pct=percent===null?"":" ("+percent+" %)";
      return {dayIndex,index:(frame.indices[0]+frame.indices.at(-1))/2,
        start:frame.indices[0],end:frame.indices.at(-1),hours,possibleHours,percent,
        text:compact+pct,lines:[compact,...(pct?[pct.trim()]:[])],
        narrowLines:second===null?[first+" h"]:[first+" h","/ "+second+" h",...(pct?[pct.trim()]:[])]};
    }).filter(Boolean);
  }

  // Scale to the longest possible daylight duration in the selected dates;
  // never clip original forecast values (including a comparison station).
  function dailySunAxisMaximum(frames,stations,series,start=0,end=frames.length-1){
    let daylight=null,forecast=0;
    for(let i=Math.max(0,start);i<=Math.min(end,frames.length-1);i++){
      for(const station of stations){
        const possible=possibleSunHours(frames[i].key,station);
        if(Number.isFinite(possible))daylight=Math.max(daylight??0,possible);
      }
      for(const values of series){
        if(Number.isFinite(values[i]))forecast=Math.max(forecast,values[i]);
      }
    }
    return Math.max(1,Math.ceil(Math.max(daylight??12,forecast)));
  }

  // Gust parameters are maxima over the preceding interval, not point
  // observations. Only intervals contained in the local calendar day count.
  function gustDayLabels(parameters,frames){
    const durations=[["FX1",1],["FX3",3],["FX6",6],["FXh",12]];
    return frames.map((frame,dayIndex)=>{
      const indices=frame.indices,covered=new Array(indices.length).fill(false);
      let best=-Infinity,source=null;
      for(const [field,hours] of durations){
        const values=parameters[field];if(!Array.isArray(values))continue;
        for(let offset=hours-1;offset<indices.length;offset++){
          const value=values[indices[offset]];
          if(!Number.isFinite(value)||value<0)continue;
          for(let j=offset-hours+1;j<=offset;j++)covered[j]=true;
          if(value>best){best=value;source=field;}
        }
      }
      if(!covered.every(Boolean)||!Number.isFinite(best))return null;
      const text=Math.round(best)+" km/h";
      return {dayIndex,index:(indices[0]+indices.at(-1))/2,start:indices[0],end:indices.at(-1),
        value:best,source,text,lines:[text],narrowLines:[String(Math.round(best)),"km/h"]};
    }).filter(Boolean);
  }

  function buildSunFrames(){
    return sunDayFramesFromTimesteps(data.timesteps).map(function(frame){
      frame.valuesByKey=new Map();
      data.stations.forEach(function(station){
        const value=sunDayValue(station.sun1,frame);
        if(value!==null)frame.valuesByKey.set(station.key,value);
      });
      return frame;
    }).filter(frame=>frame.valuesByKey.size>0);
  }

  function destroyMeteogramCharts() {
    meteogramCharts.forEach(function(chart) {
      try { chart.destroy(); } catch (_) {}
    });
    meteogramCharts = [];
  }

  function meteogramLabels() {
    return data.timesteps.map(function(iso) {
      const d = new Date(iso);
      if (Number.isNaN(d.getTime())) return iso;
      const weekday = new Intl.DateTimeFormat("de-DE", {
        timeZone:"Europe/Berlin", weekday:"short"
      }).format(d);
      const date = new Intl.DateTimeFormat("de-DE", {
        timeZone:"Europe/Berlin", day:"2-digit", month:"2-digit"
      }).format(d);
      const hour = new Intl.DateTimeFormat("de-DE", {
        timeZone:"Europe/Berlin", hour:"2-digit", hour12:false
      }).format(d);
      return weekday + " " + date + " " + hour + " Uhr";
    });
  }

  function compass(deg) {
    if (!Number.isFinite(deg)) return "";
    const dirs = ["N","NO","O","SO","S","SW","W","NW"];
    return dirs[Math.round((((deg % 360) + 360) % 360) / 45) % 8];
  }

  function berlinDateParts(iso) {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return null;
    const parts = new Intl.DateTimeFormat("en-CA", {
      timeZone:"Europe/Berlin",
      year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",hourCycle:"h23"
    }).formatToParts(d);
    const get = function(type) {
      const hit = parts.find(function(part){ return part.type === type; });
      return hit ? hit.value : "";
    };
    return {
      year:Number(get("year")),
      month:Number(get("month")),
      day:Number(get("day")),
      hour:Number(get("hour"))
    };
  }

  function dateKey(year,month,day,addDays) {
    const d = new Date(Date.UTC(year, month - 1, day + (addDays || 0), 12));
    return [
      d.getUTCFullYear(),
      String(d.getUTCMonth() + 1).padStart(2,"0"),
      String(d.getUTCDate()).padStart(2,"0")
    ].join("-");
  }

  // Place all midnight marks using the plotted MOSMIX timestep index, not
  // Chart.js category tick ordinals. This also holds when the 3/5-day views
  // set x.min/x.max, and across CET/CEST clock changes.
  const mosmixBerlinMidnightPlugin = {
    id:"mosmixBerlinMidnight",
    afterDraw:function(chart) {
      if (!chart.options?.plugins?.mosmixBerlinMidnight || !data?.timesteps?.length) return;
      const xAxis=chart.scales?.x, area=chart.chartArea;
      if (!xAxis || !area) return;
      const first=Math.max(0,Math.ceil(xAxis.min));
      const last=Math.min(data.timesteps.length-1,Math.floor(xAxis.max));
      const ctx=chart.ctx;
      ctx.save();
      ctx.font="11px Arial";
      ctx.textAlign="center";
      ctx.textBaseline="alphabetic";
      for(let i=first;i<=last;i++){
        const time=berlinDateParts(data.timesteps[i]);
        if(!time || time.hour!==0)continue;
        const x=xAxis.getPixelForValue(i);
        if(!Number.isFinite(x) || x<area.left-0.5 || x>area.right+0.5)continue;
        ctx.strokeStyle="rgba(100,116,139,.42)";
        ctx.lineWidth=1.25;
        ctx.beginPath();
        ctx.moveTo(Math.round(x)+0.5,area.top);
        ctx.lineTo(Math.round(x)+0.5,area.bottom);
        ctx.stroke();
        // Only omit edge-clipped text; never shift the date away from its line.
        if(x<area.left+34 || x>area.right-34)continue;
        const weekday=new Intl.DateTimeFormat("de-DE",{
          timeZone:"Europe/Berlin",weekday:"short"
        }).format(new Date(data.timesteps[i])).replace(/\.$/,"");
        ctx.fillStyle="#64748b";
        ctx.fillText(weekday+" "+String(time.day).padStart(2,"0")+"."+
          String(time.month).padStart(2,"0")+".",x,area.bottom+15);
        ctx.fillText("00 Uhr",x,area.bottom+28);
      }
      ctx.restore();
    }
  };
  const mosmixSunDayLabelPlugin={
    id:"mosmixSunDayLabels",
    afterDatasetsDraw(chart){
      // Native canvas labels: also work in the standalone view and offscreen PNG
      // exports, even when ChartDataLabels is not loaded.
      const extremes=chart.data?.datasets||[],area=chart.chartArea,ctx=chart.ctx;
      if(area&&ctx&&chart.scales.x){
        const axis=chart.scales.x;
        const dayWidth=(area.right-area.left)*24/Math.max(24,axis.max-axis.min+1);
        extremes.forEach((dataset,i)=>{
          const kind=dataset.mosmixExtreme;
          if((kind!=="TX"&&kind!=="TN")||!chart.isDatasetVisible(i))return;
          const points=chart.getDatasetMeta(i).data;
          const size=dayWidth<65?9:10;
          ctx.save();ctx.font="700 "+size+"px Arial";ctx.textAlign="center";ctx.textBaseline="middle";
          dataset.data.forEach((value,j)=>{
            if(!Number.isFinite(value)||j<axis.min||j>axis.max)return;
            const p=points[j];if(!p||p.skip||!Number.isFinite(p.x)||!Number.isFinite(p.y)||p.x<area.left||p.x>area.right)return;
            const number=value.toFixed(1).replace(".",",");
            const label=dayWidth<65?number:kind+" "+number+" °C";
            const w=ctx.measureText(label).width+8,h=size+6;
            const x=Math.max(area.left+w/2,Math.min(area.right-w/2,p.x));
            const y=Math.max(area.top+h/2,Math.min(area.bottom-h/2,p.y+(kind==="TX"?-1:1)*(h/2+7)));
            ctx.fillStyle="rgba(255,255,255,.94)";ctx.fillRect(x-w/2,y-h/2,w,h);
            ctx.strokeStyle="rgba(100,116,139,.25)";ctx.strokeRect(x-w/2,y-h/2,w,h);
            ctx.fillStyle=kind==="TX"?"#a5271f":"#1f5f99";ctx.fillText(label,x,y);
          });
          ctx.restore();
        });
      }
      const wind=chart.data?.datasets?.[1]?.mosmixWindLabels;
      const ds=chart.data?.datasets?.[wind?1:0],records=wind||ds?.mosmixSunLabels;
      if(!records?.length||!chart.isDatasetVisible(wind?1:0))return;
      const axis=chart.scales.x;
      if(!axis||!area||!ctx)return;
      const daily=ds.mosmixSunDaily===true;
      const pixels=area.right-area.left;
      const width=daily?pixels/Math.max(1,axis.max-axis.min+1):pixels*24/Math.max(24,axis.max-axis.min+1);
      const size=width<45?9:width<80?10:12,lineHeight=size+2;
      ctx.save();ctx.font="600 "+size+"px Arial";ctx.textAlign="center";ctx.textBaseline="alphabetic";
      ctx.fillStyle=wind?"#d97706":chart.options.color||"#334155";
      for(const r of records){
        const index=daily?r.dayIndex:r.index;
        if(daily?(index<axis.min||index>axis.max):(r.start<axis.min||r.end>axis.max))continue;
        const x=axis.getPixelForValue(index);
        if(!Number.isFinite(x)||x<area.left||x>area.right)continue;
        const lines=width>=120?[r.text]:width>=65?r.lines:r.narrowLines;
        const y=daily?Math.max(area.top+size+3,chart.scales.y.getPixelForValue(r.hours)-lines.length*lineHeight-3):area.top+size+5;
        lines.forEach((line,i)=>ctx.fillText(line,x,y+i*lineHeight,Math.max(8,width-3)));
      }
      ctx.restore();
    }
  };
  let mosmixMidnightPluginRegistered=false;

  function baseChartOptions(yTitle) {
    return {
      responsive:true,
      maintainAspectRatio:false,
      animation:false,
      interaction:{mode:"index",intersect:false},
      layout:{padding:{bottom:36}},
      plugins:{
        legend:{display:true,labels:{boxWidth:18,usePointStyle:true}},
        tooltip:{enabled:true},
        datalabels:{display:false},
        mosmixBerlinMidnight:true
      },
      scales:{
        x:{
          ticks:{display:false},
          grid:{display:false},
          border:{display:false}
        },
        y:{title:{display:true,text:yTitle}}
      }
    };
  }

  function hasMeteogramValues(detail, param) {
    const values = detail && detail.parameters && detail.parameters[param];
    return Array.isArray(values) && values.some(Number.isFinite);
  }

  function syncMeteogramPeriods(detail) {
    if (!hasMeteogramValues(detail, RAIN_PERIODS[rainPeriod])) {
      rainPeriod = Object.keys(RAIN_PERIODS).find(function(h){ return hasMeteogramValues(detail, RAIN_PERIODS[h]); }) || "1";
    }
    if (!hasMeteogramValues(detail, GUST_PERIODS[gustPeriod])) {
      gustPeriod = Object.keys(GUST_PERIODS).find(function(h){ return hasMeteogramValues(detail, GUST_PERIODS[h]); }) || "1";
    }
    document.querySelectorAll("[data-mosmix-period]").forEach(function(button) {
      const isRain = button.dataset.mosmixPeriod === "rain";
      const selected = isRain ? rainPeriod : gustPeriod;
      const field = (isRain ? RAIN_PERIODS : GUST_PERIODS)[button.dataset.hours];
      button.disabled = !hasMeteogramValues(detail, field);
      button.classList.toggle("active",button.dataset.hours===selected);
      button.setAttribute("aria-pressed",String(button.dataset.hours===selected));
      button.title = button.disabled ? "Für diese Station bzw. diesen MOSMIX-Lauf nicht verfügbar" : "";
    });
    const rainInfo = document.getElementById("mosmixRainPeriodInfo");
    if (rainInfo) rainInfo.textContent = "DWD-Niederschlagssumme, letzte "+rainPeriod+" h · "+RAIN_PERIODS[rainPeriod];
    const gustInfo = document.getElementById("mosmixGustPeriodInfo");
    if (gustInfo) gustInfo.textContent = "Maximale DWD-Windböe, letzte "+gustPeriod+" h · "+GUST_PERIODS[gustPeriod];
  }

  function selectMeteogramPeriod(kind, hours) {
    if (!currentDetail) return;
    const fields = kind === "rain" ? RAIN_PERIODS : kind === "gust" ? GUST_PERIODS : null;
    if (!fields || !fields[hours] || !hasMeteogramValues(currentDetail, fields[hours])) return;
    if (kind === "rain") rainPeriod = hours;
    else gustPeriod = hours;
    syncMeteogramPeriods(currentDetail);
    const chart = meteogramCharts[kind === "rain" ? 1 : 2];
    if (!chart) return;
    const ds = chart.data.datasets[kind === "rain" ? 0 : 1];
    ds.data = currentDetail.parameters[fields[hours]];
    ds.label = kind === "rain" ? hours+"-h-Niederschlagssumme" : hours+"-h-Maximalböe";
    if(secondaryDetail){
      const second=chart.data.datasets.find(item=>item.label?.startsWith(secondaryStation.name+" · "));
      if(second){
        second.data=secondaryDetail.parameters?.[fields[hours]]||[];
        second.label=secondaryStation.name+" · "+hours+" h "+(kind==="rain"?"Regen":"Böen");
      }
    }
    chart.update("none");
  }

  function createMeteogram(detail) {
    if (!window.Chart) throw new Error("Chart.js ist nicht verfügbar.");
    if(!mosmixMidnightPluginRegistered){
      window.Chart.register(mosmixBerlinMidnightPlugin,mosmixSunDayLabelPlugin);
      mosmixMidnightPluginRegistered=true;
    }
    destroyMeteogramCharts();

    currentDetail = detail;
    syncMeteogramPeriods(detail);
    const p = detail.parameters || {};
    const labels = meteogramLabels();
    const commonLine = {pointRadius:0,pointHoverRadius:3,borderWidth:2,tension:.18,spanGaps:true};

    const officialTX=(p.TX||[]).map(function(v,i){
      return new Date(data.timesteps[i]).getUTCHours()===18 && Number.isFinite(v) ? v : null;
    });
    const officialTN=(p.TN||[]).map(function(v,i){
      return new Date(data.timesteps[i]).getUTCHours()===6 && Number.isFinite(v) ? v : null;
    });
    const previous=detail.previous;
    const validPrevious=previous&&previous.issue_time!==data.issue_time&&
      Array.isArray(previous.timesteps)&&Array.isArray(previous.TTT);
    const beforeIndex=validPrevious?new Map(previous.timesteps.map((iso,i)=>[iso,i])):null;
    const previousSeries=function(field){
      if(!validPrevious)return [];
      return data.timesteps.map(function(iso){
        const index=beforeIndex.get(iso);
        if(index===undefined)return null;
        const value=field==="TTT"?previous.TTT[index]:
          (previous[field]||{})[String(index)];
        return Number.isFinite(value)?value:null;
      });
    };
    const tempOptions = baseChartOptions("°C");

    meteogramCharts.push(new Chart(document.getElementById("mosmixTempChart"), {
      type:"line",
      data:{labels:labels,datasets:[
        Object.assign({},commonLine,{
          label:"Temperatur",
          data:p.TTT || [],
          borderColor:"#c62828",
          backgroundColor:"rgba(198,40,40,.08)",
          pointRadius:0,
          pointHoverRadius:4
        }),
        Object.assign({label:"Taupunkt",data:p.Td || [],borderColor:"#1769c2",backgroundColor:"rgba(23,105,194,.08)"},commonLine),
        {label:"TX 12 h · 18 UTC",data:officialTX,mosmixExtreme:"TX",showLine:false,pointRadius:3.5,
         pointHoverRadius:5,pointStyle:"triangle",borderColor:"#a5271f",backgroundColor:"#a5271f"},
        {label:"TN 12 h · 06 UTC",data:officialTN,mosmixExtreme:"TN",showLine:false,pointRadius:3.5,
         pointHoverRadius:5,pointStyle:"rectRot",borderColor:"#1f5f99",backgroundColor:"#1f5f99"},
        Object.assign({label:"Vorheriger Lauf · Temperatur",data:previousSeries("TTT"),
         borderColor:"#a45e5e",borderDash:[6,4],pointRadius:0,
         hidden:!comparePreviousRun||!validPrevious},commonLine),
        {label:"Vorheriger Lauf · TX",data:previousSeries("TX"),showLine:false,
         pointRadius:3,pointStyle:"triangle",borderColor:"#ad6c62",backgroundColor:"#ad6c62",
         hidden:!comparePreviousRun||!validPrevious},
        {label:"Vorheriger Lauf · TN",data:previousSeries("TN"),showLine:false,
         pointRadius:3,pointStyle:"rectRot",borderColor:"#688ba8",backgroundColor:"#688ba8",
         hidden:!comparePreviousRun||!validPrevious}
      ]},
      options:tempOptions
    }));

    const rainOptions = baseChartOptions("mm");
    rainOptions.scales.y.beginAtZero = true;
    rainOptions.scales.yCloud = {
      position:"right",min:0,max:100,
      title:{display:true,text:"Bewölkung (%)"},
      grid:{drawOnChartArea:false}
    };
    meteogramCharts.push(new Chart(document.getElementById("mosmixRainChart"), {
      data:{labels:labels,datasets:[
        {type:"bar",label:rainPeriod+"-h-Niederschlagssumme",data:p[RAIN_PERIODS[rainPeriod]] || [],yAxisID:"y",backgroundColor:"rgba(23,105,194,.58)",borderWidth:0,barPercentage:.9,categoryPercentage:1},
        Object.assign({type:"line",label:"Bewölkung",data:p.N || [],yAxisID:"yCloud",borderColor:"#64748b",backgroundColor:"rgba(100,116,139,.06)"},commonLine)
      ]},
      options:rainOptions
    }));

    const windOptions = baseChartOptions("km/h");
    const dailyGusts=gustDayLabels(p,sunDayFramesFromTimesteps(data.timesteps));
    windOptions.scales.y.beginAtZero = true;
    windOptions.plugins.tooltip.callbacks = {
      afterBody:function(items) {
        if (!items || !items.length) return "";
        const i = items[0].dataIndex;
        const dd = p.DD && p.DD[i];
        return Number.isFinite(dd) ? "Windrichtung: " + Math.round(dd) + "° (" + compass(dd) + ")" : "";
      }
    };
    meteogramCharts.push(new Chart(document.getElementById("mosmixWindChart"), {
      type:"line",
      data:{labels:labels,datasets:[
        Object.assign({label:"Wind",data:p.FF || [],borderColor:"#15806c",backgroundColor:"rgba(21,128,108,.06)"},commonLine),
        Object.assign({label:gustPeriod+"-h-Maximalböe",data:p[GUST_PERIODS[gustPeriod]] || [],borderColor:"#d97706",backgroundColor:"rgba(217,119,6,.06)",borderDash:[5,3],mosmixWindLabels:dailyGusts},commonLine)
      ]},
      options:windOptions
    }));

    meteogramCharts.push(new Chart(document.getElementById("mosmixPressureChart"), {
      type:"line",
      data:{labels:labels,datasets:[
        Object.assign({label:"Luftdruck",data:p.PPPP || [],borderColor:"#4f46e5",backgroundColor:"rgba(79,70,229,.06)"},commonLine)
      ]},
      options:baseChartOptions("hPa")
    }));
    const sunOptions=baseChartOptions("Sonnenschein (Minuten pro Stunde)");
    sunOptions.scales.y.min=0;
    sunOptions.scales.y.max=60;
    sunOptions.scales.y24={type:"linear",position:"right",min:0,max:24,
      title:{display:true,text:"24-h-Sonnenschein (h)"},
      grid:{drawOnChartArea:false}};
    sunOptions.scales.rad={type:"linear",display:false,position:"right",min:0,
      grid:{drawOnChartArea:false}};
    const sunshine=p.SunD1||[];
    const radiation=p.Rad1h||[];
    const dayFrames=sunDayFramesFromTimesteps(data.timesteps);
    const sunshineLabels=sunshineDayLabels(sunshine,dayFrames,selectedStation);
    meteogramCharts.push(new Chart(document.getElementById("mosmixSunChart"),{
      type:"bar",data:{labels:labels,datasets:[
        {label:"Sonnenschein letzte 1 h (min)",data:sunshine,
         yAxisID:"y",backgroundColor:"rgba(238,175,26,.68)",borderWidth:0,mosmixSunLabels:sunshineLabels},
        Object.assign({type:"line",label:"Gleitende 24-h-Sonnenscheindauer (h)",
         data:rollingSunshine24h(sunshine),yAxisID:"y24",borderColor:"#c65a14",
         backgroundColor:"rgba(198,90,20,.07)"},commonLine),
        Object.assign({type:"line",label:"Globalstrahlung (kJ/m², 1 h)",
         data:radiation,yAxisID:"rad",hidden:true,borderColor:"#7751ad"},commonLine)
      ]},options:sunOptions
    }));
    const dayValues=dayFrames.map(frame=>sunDayValue(sunshine,frame));
    const dayOptions=baseChartOptions("Sonnenscheindauer (h pro Tag)");
    dayOptions.plugins.legend.display=false;
    dayOptions.plugins.mosmixBerlinMidnight=false;
    dayOptions.layout.padding.bottom=0;
    dayOptions.scales.y.min=0;
    dayOptions.scales.y.max=dailySunAxisMaximum(dayFrames,[selectedStation],[dayValues]);
    dayOptions.scales.y.ticks={stepSize:1};
    dayOptions.scales.x={ticks:{autoSkip:true,maxTicksLimit:10,minRotation:0,maxRotation:0},
      grid:{display:false}};
    meteogramCharts.push(new Chart(document.getElementById("mosmixSunDailyChart"),{
      type:"bar",data:{
        labels:dayFrames.map(frame=>frame.label.slice(0,-4)),
        datasets:[{label:"Sonnenschein pro Tag (h)",data:dayValues,
          backgroundColor:dayValues.map(value=>Number.isFinite(value)?colorForSun(value):"#cbd5e1"),
          borderRadius:4,maxBarThickness:44,mosmixSunLabels:sunshineLabels,mosmixSunDaily:true}]
      },options:dayOptions
    }));
    if(secondaryDetail && secondaryDetail.issue_time===data.issue_time)
      addSecondaryMeteogramDatasets(secondaryDetail);
    const toggle=document.getElementById("mosmixComparePrevious");
    const status=document.getElementById("mosmixCompareStatus");
    if(toggle){toggle.disabled=!validPrevious;toggle.checked=validPrevious&&comparePreviousRun;}
    if(status)status.textContent=validPrevious?
      "Vorheriger Lauf: "+fmtTime(previous.issue_time)+" · gleiche UTC-Termine":
      "Kein archivierter Vorlauf verfügbar.";
    applyMeteogramRange();
    setMeteogramExportReady(true);
  }

  function addSecondaryMeteogramDatasets(other){
    if(meteogramCharts.length!==6)return;
    const p=other.parameters||{};
    const label=secondaryStation?.name||other.name||"Zweite Station";
    const line=(values,title,yAxisID)=>({
      label:label+" · "+title,data:values||[],
      type:"line",borderColor:"#855bb6",backgroundColor:"transparent",
      borderDash:[5,3],borderWidth:1.8,pointRadius:0,pointHoverRadius:3,
      yAxisID:yAxisID||"y",tension:.12,spanGaps:false
    });
    const charts=meteogramCharts;
    charts[0].data.datasets.push(line(p.TTT,"Temperatur"));
    charts[0].data.datasets.push({...line(p.Td,"Taupunkt"),borderColor:"#5294bd"});
    charts[1].data.datasets.push(line(p[RAIN_PERIODS[rainPeriod]],rainPeriod+" h Regen"));
    charts[2].data.datasets.push(line(p.FF,"Wind"));
    charts[2].data.datasets.push({...line(p[GUST_PERIODS[gustPeriod]],gustPeriod+" h Böen"),borderColor:"#e68a30"});
    charts[3].data.datasets.push(line(p.PPPP,"Luftdruck"));
    charts[4].data.datasets.push(line(p.SunD1,"Sonnenschein/h"));
    const frames=sunDayFramesFromTimesteps(data.timesteps);
    charts[5].data.datasets.push(line(frames.map(frame=>sunDayValue(p.SunD1||[],frame)),"Sonne/Tag"));
    charts.forEach(chart=>chart.update("none"));
  }

  async function compareStation(){
    const status=document.getElementById("mosmixSecondStationStatus");
    const input=document.getElementById("mosmixCompareStationSearch");
    const other=findStation(input?.value);
    const primaryKey=selectedStationKey;
    if(!currentDetail){if(status)status.textContent="Erst Hauptstation auswählen.";return;}
    if(!other){if(status)status.textContent="Zweite Station nicht gefunden.";return;}
    if(other.key===selectedStationKey){if(status)status.textContent="Bitte eine andere Station wählen.";return;}
    if(status)status.textContent="Lade Vergleich "+other.name+" …";
    try{
      const detail=await loadStationDetail(other);
      if(primaryKey!==selectedStationKey||!currentDetail)return;
      if(detail.issue_time!==data.issue_time)throw Error("Prognoseläufe stimmen nicht überein.");
      secondaryStation=other;
      secondaryDetail=detail;
      createMeteogram(currentDetail);
      if(status)status.textContent="Vergleich aktiv: "+other.name+" · gleicher MOSMIX-Lauf";
      document.getElementById("mosmixClearComparison").disabled=false;
    }catch(error){
      if(status)status.textContent="Stationsvergleich fehlgeschlagen: "+error.message;
    }
  }

  function clearStationComparison(){
    secondaryDetail=null;secondaryStation=null;
    const status=document.getElementById("mosmixSecondStationStatus");
    if(status)status.textContent="Vergleich entfernt.";
    document.getElementById("mosmixClearComparison").disabled=true;
    if(currentDetail)createMeteogram(currentDetail);
  }

  function applyMeteogramRange(){
    if(!data||!meteogramCharts.length)return;
    const range=document.getElementById("mosmixDiagramRange")?.value||"all";
    const hours=Number(range);
    let first=undefined,last=undefined;
    if(Number.isFinite(hours)&&hours>0){
      const now=Date.now();
      first=data.timesteps.findIndex(iso=>Date.parse(iso)>=now);
      if(first<0)first=Math.max(0,data.timesteps.length-1);
      last=Math.min(data.timesteps.length-1,first+hours);
    }
    meteogramCharts.slice(0,5).forEach(function(chart){
      chart.options.scales.x.min=first;
      chart.options.scales.x.max=last;
      chart.update("none");
    });
    const daily=meteogramCharts[5];
    if(daily){
      const frames=sunDayFramesFromTimesteps(data.timesteps);
      const start=first===undefined?undefined:frames.findIndex(f=>f.indices.at(-1)>=first);
      const end=last===undefined?undefined:frames.findLastIndex(f=>f.indices[0]<=last);
      daily.options.scales.x.min=start>=0?start:undefined;
      daily.options.scales.x.max=end>=0?end:undefined;
      const visible=daily.data.datasets.map((ds,i)=>({ds,i})).filter(({i})=>daily.isDatasetVisible(i));
      daily.options.scales.y.max=dailySunAxisMaximum(frames,
        visible.map(({i})=>i===0?selectedStation:secondaryStation),
        visible.map(({ds})=>ds.data),start>=0?start:0,end>=0?end:frames.length-1);
      daily.update("none");
    }
  }

  function setMeteogramExportReady(ready) {
    ["mosmixDiagramPng","mosmixDiagramPdf"].forEach(function(id) {
      const el = document.getElementById(id);
      if (el) el.disabled = !ready;
    });
    document.querySelectorAll("[data-mosmix-export-chart]").forEach(function(button) {
      button.disabled = !ready;
    });
  }

  function meteogramExportMeta() {
    const station = selectedStation || (data && data.stations.find(function(s){return s.key === selectedStationKey;}));
    return {
      station:station ? station.name : "MOSMIX",
      issue:fmtTime(data && data.issue_time),
      filename:"mosmix_"+(station ? station.name : "station").replace(/[^a-zA-Z0-9äöüÄÖÜß._-]+/g,"_")+
        "_"+String(data && data.issue_time || "lauf").replace(/[^a-zA-Z0-9]+/g,"").slice(0,18)
    };
  }

  // Both export modes re-render offscreen with the user's visible series only.
  function meteogramExportTitle(key,chart){
    const names=chart.data.datasets.filter((_,i)=>chart.isDatasetVisible(i)).map(ds=>String(ds.label||""));
    const has=pattern=>names.some(name=>pattern.test(name));
    const join=parts=>parts.filter(Boolean).join(" und ");
    let title="";
    if(key==="temp")title=join([has(/Temperatur|\bTX\b|\bTN\b/i)&&"Temperatur",has(/Taupunkt/i)&&"Taupunkt"]);
    else if(key==="rain"){
      const rain=has(/Niederschlag|Regen/i),cloud=has(/Bewölkung/i);
      title=join([rain&&"Niederschlag",cloud&&"Bewölkung"])+(rain?" · "+rainPeriod+" h":"");
    }else if(key==="wind"){
      const wind=has(/\bWind\b/i),gust=has(/Böe/i);
      title=join([wind&&"Wind",gust&&"maximale Böen"])+(gust?" · "+gustPeriod+" h":"");
      if(title.startsWith("maximale"))title="M"+title.slice(1);
    }else if(key==="pressure")title=has(/Luftdruck/i)?"Luftdruck":"";
    else if(key==="sun")title=join([has(/Sonnenschein letzte|Sonnenschein\/h/i)&&"Stündlicher Sonnenschein",
      has(/24-h-Sonnenscheindauer/i)&&"24-h-Sonnenscheindauer",has(/Globalstrahlung/i)&&"Globalstrahlung"]);
    else if(key==="sunDaily"&&names.length)title="Sonnenscheindauer pro Kalendertag (h)";
    return title||names.filter(Boolean).join(" · ")||"Keine sichtbaren Datenreihen";
  }

  function highResolutionMeteogramSource(spec, source) {
    const chart = meteogramCharts.find(function(item){return item.canvas === source;});
    if (!chart || !window.Chart) throw new Error("Diagramm kann nicht exportiert werden.");
    const offscreen = document.createElement("canvas");
    offscreen.width = 1540;
    offscreen.height = spec[0] === "sunDaily" ? 440 : 585;
    let copyChart = null;
    try {
      const options = chart.config._config?.options || chart.config.options || {};
      const scales = Object.fromEntries(Object.entries(options.scales || {}).map(function(entry) {
        const key=entry[0],value=entry[1] || {},ticks=value.ticks || {};
        return [key,Object.assign({},value,{
          ticks:Object.assign({},ticks,{
            maxTicksLimit:Math.max(Number(ticks.maxTicksLimit) || 0,key === "x" ? 14 : 8),
            maxRotation:key === "x" ? 35 : (ticks.maxRotation ?? 0)
          })
        })];
      }));
      const displayX = chart.options?.scales?.x;
      if (displayX) {
        scales.x = Object.assign({}, scales.x || {}, {
          min:displayX.min,
          max:displayX.max
        });
      }
      const activeAxes=new Set(chart.data.datasets.filter((_,i)=>chart.isDatasetVisible(i)).map(ds=>ds.yAxisID||"y"));
      for(const [key,scale] of Object.entries(scales)){
        if(key!=="x"&&!activeAxes.has(key))scale.display=false;
      }
      const legend=options.plugins?.legend||{},legendLabels=legend.labels||{};
      copyChart = new window.Chart(offscreen, {
        type:chart.config.type,
        data:{
          labels:Array.isArray(chart.data.labels) ? chart.data.labels.slice() : chart.data.labels,
          datasets:chart.data.datasets.map(function(dataset,index) {
            return Object.assign({}, dataset, {hidden:!chart.isDatasetVisible(index)});
          })
        },
        options:Object.assign({}, options, {
          responsive:false,
          maintainAspectRatio:false,
          animation:false,
          devicePixelRatio:2,
          events:[],
          // The offscreen export must not inherit mobile-only Chart.js styling.
          plugins:Object.assign({},options.plugins || {},{climateMobileLegibilityV1:false,
            legend:Object.assign({},legend,{labels:Object.assign({},legendLabels,{
              filter:(item,data)=>chart.isDatasetVisible(item.datasetIndex)&&
                (typeof legendLabels.filter!=="function"||legendLabels.filter(item,data))
            })})}),
          scales:scales
        })
      });
      copyChart.update("none");
      const snapshot = document.createElement("canvas");
      snapshot.width = offscreen.width;
      snapshot.height = offscreen.height;
      snapshot.getContext("2d").drawImage(offscreen,0,0,snapshot.width,snapshot.height);
      return snapshot;
    } catch(error) {
      throw new Error("MOSMIX-Diagrammexport fehlgeschlagen: "+error.message);
    } finally {
      if (copyChart) copyChart.destroy();
    }
  }

  function meteogramExportSections(onlyKey) {
    if (!currentDetail || meteogramCharts.length !== 6)
      throw new Error("Bitte zuerst eine Station mit sechs Diagrammen laden.");
    const specs = [
      ["temp","mosmixTempChart","Temperatur und Taupunkt"],
      ["rain","mosmixRainChart","Niederschlag und Bewölkung · "+rainPeriod+" h"],
      ["wind","mosmixWindChart","Wind und maximale Böen · "+gustPeriod+" h"],
      ["pressure","mosmixPressureChart","Luftdruck"],
      ["sun","mosmixSunChart","Stündlicher Sonnenschein und Globalstrahlung · SunD1 / Rad1h"],
      ["sunDaily","mosmixSunDailyChart","Sonnenscheindauer pro Kalendertag (h)"]
    ];
    const chosen = onlyKey ? specs.filter(function(spec){return spec[0] === onlyKey;}) : specs.filter(spec=>spec[0]!=="sunDaily");
    if (!chosen.length) throw new Error("Unbekanntes MOSMIX-Diagramm.");
    const selected = chosen.filter(spec=>{
      const chart=meteogramCharts.find(item=>item.canvas===document.getElementById(spec[1]));
      return chart?.data.datasets.some((_,i)=>chart.isDatasetVisible(i));
    });
    if (!selected.length) throw new Error("Keine sichtbaren Datenreihen.");
    return selected.map(function(spec) {
      const original = document.getElementById(spec[1]);
      if (!original || !original.width || !original.height)
        throw new Error("Diagramm noch nicht fertig gezeichnet.");
      const chart=meteogramCharts.find(item=>item.canvas===original);
      const title=meteogramExportTitle(spec[0],chart);
      const source = highResolutionMeteogramSource(spec,original);
      const width = onlyKey ? 1600 : 1100;
      const pad = 24, innerWidth = width - 2*pad;
      const plotHeight = Math.round(innerWidth * source.height / source.width);
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = plotHeight + 74;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0,0,canvas.width,canvas.height);
      ctx.font = "700 24px Arial";
      ctx.fillStyle = "#172033";
      ctx.fillText(title,pad,33,width-2*pad);
      ctx.strokeStyle = "#e2e8f0";
      ctx.beginPath();ctx.moveTo(pad,51);ctx.lineTo(width-pad,51);ctx.stroke();
      ctx.drawImage(source,pad,65,innerWidth,plotHeight);
      canvas.mosmixExportTitle = title;
      canvas.mosmixExportKey = spec[0];
      return canvas;
    });
  }

  function exportCombinedPng() {
    const sections = meteogramExportSections();
    const meta = meteogramExportMeta();
    const width = 1100, gap = 15, pad = 25, header = 118, footer = 81;
    const height = header + footer + pad + sections.reduce(function(n,c){return n+c.height+gap;},0);
    const out = document.createElement("canvas");
    out.width = width;out.height = height;
    const ctx = out.getContext("2d");
    ctx.fillStyle = "#fff";ctx.fillRect(0,0,width,height);
    ctx.fillStyle = "#0f172a";ctx.font = "bold 31px Arial";
    ctx.fillText("DWD MOSMIX-L · Meteogramme",pad,47);
    ctx.fillStyle = "#475569";ctx.font = "19px Arial";
    ctx.fillText(meta.station+" · Lauf "+meta.issue,pad,83);
    let y = header;
    sections.forEach(function(section){ ctx.drawImage(section,0,y);y+=section.height+gap; });
    ctx.fillStyle = "#64748b";ctx.font = "16px Arial";
    ctx.fillText("Quelle: DWD MOSMIX-L · Rohzeiten UTC (Z), 00-Uhr-Marken MEZ/MESZ",pad,height-49);
    ctx.fillText("Erstellt: "+new Date().toLocaleString("de-DE")+
      " · Climate Dashboard Deutschland",pad,height-25);
    const link = document.createElement("a");
    link.download = meta.filename+".png";
    link.href = out.toDataURL("image/png");
    document.body.appendChild(link);link.click();link.remove();
  }

  // PDFs and SVGs use native independent vector objects, never chart PNGs.
  function vectorMeteogramEntries(onlyKey) {
    if(!currentDetail || meteogramCharts.length!==6)
      throw new Error("Bitte zuerst eine Station mit sechs Diagrammen laden.");
    const specs=[
      ["temp",0,"Temperatur und Taupunkt"],
      ["rain",1,"Niederschlag und Bewölkung · "+rainPeriod+" h"],
      ["wind",2,"Wind und maximale Böen · "+gustPeriod+" h"],
      ["pressure",3,"Luftdruck"],
      ["sun",4,"Stündlicher Sonnenschein und Globalstrahlung · SunD1 / Rad1h"],
      ["sunDaily",5,"Sonnenscheindauer pro Kalendertag (h)"]
    ];
    const chosen=onlyKey ? specs.filter(item=>item[0]===onlyKey) : specs.filter(item=>item[0]!=="sunDaily");
    if(!chosen.length)throw new Error("Unbekanntes MOSMIX-Diagramm.");
    const visible=chosen.filter(item=>meteogramCharts[item[1]]?.data.datasets.some((_,i)=>meteogramCharts[item[1]].isDatasetVisible(i)));
    if(!visible.length)throw new Error("Keine sichtbaren Datenreihen.");
    return visible.map(function(item){
      const chart=meteogramCharts[item[1]];
      if(!chart||!chart.scales?.x||!chart.scales?.y)
        throw new Error("Diagramm noch nicht fertig gezeichnet.");
      return {key:item[0],title:meteogramExportTitle(item[0],chart),chart:chart};
    });
  }

  function mosmixVectorScene(entry,meta){
    return window.MosmixVectorExport.buildScene(entry.chart,{
      key:entry.key,title:entry.title,station:meta.station,issue:meta.issue,
      range:singleMeteogramLabel(),timesteps:data.timesteps
    });
  }

  function exportCombinedPdf() {
    if(!window.jspdf?.jsPDF || !window.MosmixVectorExport)
      throw new Error("Vektor-PDF-Bibliotheken sind nicht geladen.");
    const meta=meteogramExportMeta();
    const entries=vectorMeteogramEntries();
    const pdf=new window.jspdf.jsPDF({orientation:"landscape",unit:"mm",format:"a4"});
    entries.forEach(function(entry,i){
      if(i)pdf.addPage("a4","landscape");
      window.MosmixVectorExport.drawPdf(pdf,mosmixVectorScene(entry,meta));
    });
    pdf.save(meta.filename+".pdf");
  }

  function singleMeteogramFilename(meta, section) {
    return meta.filename+"_"+section.mosmixExportKey;
  }

  function singleMeteogramLabel() {
    const menu = document.getElementById("mosmixDiagramRange");
    return menu?.selectedOptions?.[0]?.textContent?.trim() || "Alle Tage";
  }

  function exportSinglePng(which) {
    const section = meteogramExportSections(which)[0];
    const meta = meteogramExportMeta();
    const pad = 34, top = 140, bottom = 94;
    const out = document.createElement("canvas");
    out.width = section.width;
    out.height = top + section.height + bottom;
    const ctx = out.getContext("2d");
    ctx.fillStyle = "#ffffff";ctx.fillRect(0,0,out.width,out.height);
    ctx.fillStyle = "#0f172a";ctx.font = "bold 33px Arial";
    ctx.fillText("DWD MOSMIX-L · "+section.mosmixExportTitle,pad,48,out.width-2*pad);
    ctx.fillStyle = "#475569";ctx.font = "20px Arial";
    ctx.fillText(meta.station+" · Lauf "+meta.issue,pad,85,out.width-2*pad);
    ctx.font = "18px Arial";
    ctx.fillText("Diagrammzeitraum: "+singleMeteogramLabel(),pad,113,out.width-2*pad);
    ctx.drawImage(section,0,top);
    ctx.fillStyle = "#64748b";ctx.font = "18px Arial";
    ctx.fillText("Quelle: DWD MOSMIX-L · Rohzeiten UTC (Z), 00-Uhr-Marken MEZ/MESZ",pad,out.height-54,out.width-2*pad);
    ctx.fillText("Erstellt: "+new Date().toLocaleString("de-DE")+
      " · Climate Dashboard Deutschland",pad,out.height-28,out.width-2*pad);
    const link = document.createElement("a");
    link.download = singleMeteogramFilename(meta,section)+".png";
    link.href = out.toDataURL("image/png");
    document.body.appendChild(link);link.click();link.remove();
  }

  function exportSinglePdf(which) {
    if(!window.jspdf?.jsPDF || !window.MosmixVectorExport)
      throw new Error("Vektor-PDF-Bibliotheken sind nicht geladen.");
    const meta=meteogramExportMeta();
    const entry=vectorMeteogramEntries(which)[0];
    const pdf=new window.jspdf.jsPDF({orientation:"landscape",unit:"mm",format:"a4"});
    window.MosmixVectorExport.drawPdf(pdf,mosmixVectorScene(entry,meta));
    pdf.save(meta.filename+"_"+which+".pdf");
  }

  function exportSingleSvg(which) {
    if(!window.MosmixVectorExport)throw new Error("SVG-Export noch nicht geladen.");
    const meta=meteogramExportMeta();
    const entry=vectorMeteogramEntries(which)[0];
    const scene=mosmixVectorScene(entry,meta);
    window.MosmixVectorExport.downloadSvg(
      window.MosmixVectorExport.toSvg(scene),meta.filename+"_"+which
    );
  }

  async function downloadMeteogram(format, onlyKey) {
    const status = document.getElementById("mosmixExportStatus");
    try {
      if (format === "pdf") {
        if(status)status.textContent="Echte Vektor-PDF erstellen …";
        await Promise.all([ensurePdfLibrary(),ensureVectorExport()]);
        if (onlyKey) exportSinglePdf(onlyKey);
        else exportCombinedPdf();
      } else if (format === "svg" && onlyKey) {
        if(status)status.textContent="SVG mit getrennten Datenreihen erstellen …";
        await ensureVectorExport();
        exportSingleSvg(onlyKey);
      } else if (format === "png") {
        if (onlyKey) exportSinglePng(onlyKey);
        else exportCombinedPng();
      } else {
        throw new Error("Unbekanntes Exportformat.");
      }
      if (status) status.textContent = (onlyKey ? "Einzel-" : "Gesamt-")+
        (format === "pdf" ? "Vektor-PDF" : format==="svg" ? "SVG" : "PNG")+"-Export vorbereitet.";
    } catch(err) {
      console.error("MOSMIX-Export:",err);
      if (status) status.textContent = "Download fehlgeschlagen: "+err.message;
    }
  }

  async function loadStationDetail(station) {
    if (!station || !station.key) throw new Error("Für diesen Punkt fehlen Detaildaten.");
    if (detailCache.has(station.key)) return detailCache.get(station.key);

    const response = await fetch(DETAIL_BASE + encodeURIComponent(station.key) + ".json?v=" + encodeURIComponent(data.issue_time || ""), {
      cache:"no-store"
    });
    if (!response.ok) throw new Error("Meteogramm-Daten HTTP " + response.status);
    const detail = await response.json();
    if(detail.issue_time!==data.issue_time)
      throw new Error("Stationsdatei und Kartenkatalog stammen aus verschiedenen MOSMIX-Läufen. Bitte „Neuen Lauf laden“ verwenden.");
    detailCache.set(station.key, detail);
    return detail;
  }

  async function selectStation(station) {
    if (!station) return;
    if(selectedStationKey!==station.key){
      secondaryDetail=null;
      secondaryStation=null;
      const clear=document.getElementById("mosmixClearComparison");
      if(clear)clear.disabled=true;
      const comparison=document.getElementById("mosmixSecondStationStatus");
      if(comparison)comparison.textContent="";
    }
    selectedStationKey = station.key;
    selectedStation = station;
    currentDetail = null;
    setMeteogramExportReady(false);
    const input = document.getElementById("mosmixStationSearch");
    if (input) input.value = stationDisplay(station);

    const status = document.getElementById("mosmixMeteogramStatus");
    if (status) status.textContent = "Meteogramm für " + station.name + " wird geladen …";

    try {
      const detail = await loadStationDetail(station);
      if (selectedStationKey !== station.key) return;
      if(status)status.textContent="Station geladen – Diagrammbibliothek wird vorbereitet …";
      await ensureCharts();
      if (selectedStationKey !== station.key) return;
      createMeteogram(detail);
      if (status) {
        status.innerHTML =
          "<strong>" + esc(station.name) + "</strong> · MOSMIX-ID " + esc(station.id) +
          (Number.isFinite(station.elev_m) ? " · " + Math.round(station.elev_m) + " m" : "") +
          " · Lauf " + esc(fmtTime(data.issue_time));
      }
    } catch (err) {
      console.error("MOSMIX Meteogramm:", err);
      if (status) status.textContent = "Meteogramm konnte nicht geladen werden: " + err.message;
    }
  }

  function selectStationFromSearch() {
    const input = document.getElementById("mosmixStationSearch");
    const station = findStation(input && input.value);
    const status = document.getElementById("mosmixMeteogramStatus");
    if (!station) {
      if (status) status.textContent = "Keine passende MOSMIX-Station gefunden.";
      return;
    }
    selectStation(station);
    if (map) {
      map.setView([station.lat,station.lon], Math.max(map.getZoom(),8));
    }
  }

  function extremaFrameLabel(mode,key) {
    const parts=String(key).split("-");
    const d=new Date(Date.UTC(Number(parts[0]),Number(parts[1])-1,Number(parts[2]),12));
    const date=new Intl.DateTimeFormat("de-DE",{timeZone:"Europe/Berlin",weekday:"short",day:"2-digit",month:"2-digit"}).format(d);
    return (mode==="tmax" ? "Tmax (TX, 12 h bis 18 UTC) " : "Tmin (TN, 12 h bis 06 UTC) ") + date;
  }

  function buildExtremaFrames(mode) {
    // DWD MOSMIX-L TX/TN are independent 12-hour forecasts; extrema must
    // never be reconstructed from the individual hourly TTT forecasts.
    // The DWD recommends TX valid at 18 UTC for European stations;
    // TN valid at 06 UTC describes the preceding night.
    const kind=mode==="tmax" ? "tx12" : "tn12";
    const hour=mode==="tmax" ? 18 : 6;
    return data.timesteps.map(function(iso,index) {
      const valid=new Date(iso);
      if (Number.isNaN(valid.getTime()) || valid.getUTCHours()!==hour) return null;
      const hasValues=data.stations.some(function(station) {
        return Number.isFinite(station[kind] && station[kind][index]);
      });
      if (!hasValues) return null;
      return {key:valid.toISOString().slice(0,10),
        index:index,indices:[index],kind:kind,
        label:extremaFrameLabel(mode,valid.toISOString().slice(0,10))};
    }).filter(Boolean);
  }

  function extremaHit(station,frame) {
    if (!station || !frame) return null;
    const value=frame.kind==="sunDay" ? frame.valuesByKey.get(station.key) :
      station[frame.kind] && station[frame.kind][frame.index];
    return Number.isFinite(value) ? {value:value,index:frame.index} : null;
  }

  // Classify the original station locations, not the current viewport or
  // interpolated field. Cache by coordinate and by loaded boundary object.
  function extremeRingContains(ring,x,y){
    let inside=false;
    for(let i=0,j=ring.length-1;i<ring.length;j=i++){
      const [ax,ay]=ring[j],[bx,by]=ring[i];
      if((ay>y)!==(by>y)&&x<(bx-ax)*(y-ay)/(by-ay)+ax)inside=!inside;
    }
    return inside;
  }
  function extremeGeometryContains(g,x,y){
    const polygons=g?.type==="Polygon"?[g.coordinates]:g?.type==="MultiPolygon"?g.coordinates:[];
    return polygons.some(p=>p.length&&extremeRingContains(p[0],x,y)&&!p.slice(1).some(r=>extremeRingContains(r,x,y)));
  }
  function stationExtremeState(station,geo){
    if(extremaGeoRef!==geo){extremaStateCache.clear();extremaGeoRef=geo;}
    const {lat,lon}=station,key=lat+":"+lon;
    if(!extremaStateCache.has(key)){
      const f=Number.isFinite(lat)&&Number.isFinite(lon)?geo?.features?.find(f=>extremeGeometryContains(f.geometry,lon,lat)):null;
      extremaStateCache.set(key,f?.properties?.name||null);
    }
    return extremaStateCache.get(key);
  }
  function computeStationExtremes(points,geo,national,regional,kind){
    const groups=new Map(),add=(area,p)=>{if(!groups.has(area))groups.set(area,[]);groups.get(area).push(p);};
    for(const p of points){
      if(!Number.isFinite(p.value))continue;
      const area=stationExtremeState(p.station,geo);
      if(!area)continue;
      if(national)add("Deutschland",p);
      if(regional)add(area,p);
    }
    const marks=new Map();let equal=0;
    for(const [area,rows] of groups){
      const min=Math.min(...rows.map(p=>p.value)),max=Math.max(...rows.map(p=>p.value));
      if(min===max){equal++;continue;}
      for(const type of ["max","min"]){
        if(kind!=="both"&&kind!==type)continue;
        const value=type==="max"?max:min;
        const tied=rows.filter(p=>p.value===value).sort((a,b)=>String(a.station.key??a.station.id??a.station.name??"").localeCompare(String(b.station.key??b.station.id??b.station.name??"")));
        const p=tied[0],key=p.station;
        if(!marks.has(key))marks.set(key,{...p,roles:[]});
        marks.get(key).roles.push({area,type,ties:tied.length});
      }
    }
    return {marks:[...marks.values()],equal};
  }
  function extremeSettings(){
    const national=!!document.getElementById("mosmixExtremeDE")?.checked,regional=!!document.getElementById("mosmixExtremeStates")?.checked;
    return {national,regional,kind:document.getElementById("mosmixExtremeKind")?.value||"both",enabled:(national||regional)&&mapMode!=="weather"};
  }
  function extremeResult(points){
    const settings=extremeSettings();
    if(!settings.enabled||!statesGeo)return {marks:[],equal:0};
    return computeStationExtremes(points,statesGeo,settings.national,settings.regional,settings.kind);
  }
  function renderStationExtremes(points,valid){
    const status=document.getElementById("mosmixExtremeStatus"),settings=extremeSettings();
    if(!status)return;
    for(const id of ["mosmixExtremeDE","mosmixExtremeStates","mosmixExtremeKind"]){const e=document.getElementById(id);if(e)e.disabled=mapMode==="weather";}
    if(mapMode==="weather"){status.textContent="Keine Extremwerte für kategorische Wettercodes.";return;}
    if(!settings.enabled){status.textContent="";return;}
    if(!statesGeo){status.textContent="Extremwerte benötigen die Bundesländergrenzen.";return;}
    const {marks,equal}=extremeResult(points);
    for(const m of marks){
      const national=m.roles.some(r=>r.area==="Deutschland"),isMax=m.roles.some(r=>r.type==="max"),isMin=m.roles.some(r=>r.type==="min");
      const d=national?22:17,color=colorForMap(m.value),label=isMax&&isMin?"±":isMax?"+":"−";
      const html='<div class="mosmix-extreme-dot '+(isMax?'max':'min')+(national?' national':'')+'" style="width:'+d+'px;height:'+d+'px;background:'+color+'"><b>'+label+' '+m.value.toFixed(1).replace(".",",")+'</b></div>';
      const description=m.roles.map(r=>esc(r.area)+" · "+(r.type==="max"?"Maximum":"Minimum")+(r.ties>1?" (gleichauf: "+r.ties+" Stationen)":"")).join("<br>");
      L.marker([m.station.lat,m.station.lon],{icon:L.divIcon({className:"mosmix-extreme-icon",html,iconSize:[d,d],iconAnchor:[d/2,d/2]}),zIndexOffset:2000+(national?1000:0)})
        .bindTooltip(description+"<br>"+esc(m.station.name)+" · "+m.value.toFixed(1).replace(".",",")+" "+esc(mapUnit()))
        .bindPopup(description+"<hr>"+popupHtml(m.station,m.value,valid,mapMode,m.extrema))
        .on("click",()=>void selectStation(m.station)).addTo(markerLayer);
    }
    status.textContent=marks.length+" markierte Stationen · + Maximum (durchgezogener schwarzer Rand), − Minimum (gestrichelt), Deutschland: Doppelrand"+(equal?" · "+equal+" Gebiete ohne unterschiedliche Werte":"")+" · Gleichstände: eine Station je Extremum.";
  }
  function renderExtrema() {
    if (!data || !map || !markerLayer || !extremaFrames.length) return;
    const frame=extremaFrames[sliderIndex];
    if (!frame) return;

    markerLayer.clearLayers();
    const zoom=map.getZoom();
    const useLabels=zoom>=8;
    const bounds=map.getBounds().pad(.08);
    const occupied=new Set();
    const labelCell=zoom>=10 ? 38 : (zoom>=9 ? 46 : 56);
    const vals=[];
    let shown=0;
    let labelled=0;
    let above20=0;

    data.stations.forEach(function(station) {
      const hit=extremaHit(station,frame);
      if (!hit) return;
      const value=hit.value;
      vals.push(value);
      shown++;
      if(mapMode==="tmax" && value>=20) above20++;
      const color=mapMode==="sun"?colorForSun(value):colorForTemp(value);
      const latlng=L.latLng(station.lat,station.lon);
      // Avoid creating thousands of invisible Leaflet objects off screen.
      if(!bounds.contains(latlng))return;

      if (useLabels && bounds.contains(latlng)) {
        const p=map.latLngToContainerPoint(latlng);
        const key=Math.floor(p.x/labelCell)+":"+Math.floor(p.y/labelCell);
        if (!occupied.has(key)) {
          occupied.add(key);
          labelled++;
          const icon=L.divIcon({
            className:"mosmix-point-label",
            html:'<div style="background:'+color+';color:'+textColor(color)+'">'+value.toFixed(1).replace(".",",")+'</div>',
            iconSize:[38,22],
            iconAnchor:[19,11]
          });
          L.marker(latlng,{icon:icon})
            .bindPopup(popupHtml(station,value,mapMode==="sun"?frame.label:data.timesteps[hit.index],mapMode))
            .on("click",function(){ selectStation(station); })
            .addTo(markerLayer);
          return;
        }
      }

      L.circleMarker(latlng,{
        radius:zoom>=8 ? 3.3 : 4.5,
        color:"#ffffff",
        weight:.8,
        fillColor:color,
        fillOpacity:.9
      }).bindPopup(popupHtml(station,value,mapMode==="sun"?frame.label:data.timesteps[hit.index],mapMode))
        .on("click",function(){ selectStation(station); })
        .addTo(markerLayer);
    });

    const min=vals.length ? Math.min.apply(null,vals) : NaN;
    const max=vals.length ? Math.max.apply(null,vals) : NaN;
    document.getElementById("mosmixSliderLabel").textContent=frame.label;

    let info='Auswahl: <strong>'+esc(frame.label)+'</strong> · '+shown+' Punkte';
    if (useLabels) info+=' · '+labelled+' Werte beschriftet';
    if (Number.isFinite(min)) info+=' · '+min.toFixed(1).replace(".",",")+' bis '+max.toFixed(1).replace(".",",")+(mapMode==="sun"?' h Sonnenschein':' °C');
    if(mapMode==="tmax") info+=" · <strong>"+above20+" Stationen ≥ 20,0 °C</strong> (Kartenausschnitt)";
    document.getElementById("mosmixValidInfo").innerHTML=info;
    renderStationExtremes(data.stations.map(station=>({station,value:extremaHit(station,frame)?.value})),mapMode==="sun"?frame.label:data.timesteps[frame.index]);
  }

  async function loadSplitFrame(frame){
    if(!frame)throw Error("Kein MOSMIX-Zeitpunkt vorhanden.");
    if(mapChunkCache.has(frame.path)){
      const cached=mapChunkCache.get(frame.path);
      mapChunkCache.delete(frame.path);
      mapChunkCache.set(frame.path,cached);
      return cached;
    }
    const controller=new AbortController();
    const timer=setTimeout(()=>controller.abort(),12000);
    let promise=fetch((data._mapsBase||MAP_BASE)+frame.path,{cache:"default",signal:controller.signal})
      .then(async function(response){
        if(!response.ok)throw Error("Kartendatei HTTP "+response.status);
        const chunk=await response.json();
        if(chunk.issue_time!==data.issue_time||!Array.isArray(chunk.values))
          throw Error("Kartendatei gehört nicht zum aktuellen MOSMIX-Lauf.");
        return chunk;
      }).finally(()=>clearTimeout(timer));
    mapChunkCache.set(frame.path,promise);
    try {
      const result=await promise;
      if(mapChunkCache.size>6)mapChunkCache.delete(mapChunkCache.keys().next().value);
      return result;
    } catch(error){
      mapChunkCache.delete(frame.path);
      throw error;
    }
  }

  function splitFrameValues(chunk,frame){
    const vals=chunk?.values?.[frame.slot];
    if(!Array.isArray(vals)||vals.length!==data.stations.length)
      throw Error("Unvollständiges MOSMIX-Datenpaket.");
    return vals;
  }

  async function renderSplitMap(){
    if(!data?._split||!map||!markerLayer)return;
    const request=++mapRequestSequence;
    const frame=extremaFrames[sliderIndex];
    if(!frame)return;
    const info=document.getElementById("mosmixValidInfo");
    if(info)info.textContent="Lade "+frame.label+" · "+mapKey()+" …";
    try {
      const chunk=await loadSplitFrame(frame);
      if(request!==mapRequestSequence)return;
      const values=splitFrameValues(chunk,frame);
      markerLayer.clearLayers();
      const zoom=map.getZoom(),useLabels=zoom>=8;
      const bounds=map.getBounds().pad(.08);
      const occupied=new Set(),labelCell=zoom>=10?38:(zoom>=9?46:56);
      const nums=[];
      let shown=0,labelled=0;
      const unit=mapUnit();
      data.stations.forEach(function(station,index){
        const value=values[index];
        if(!Number.isFinite(value))return;
        nums.push(value);
        shown++;
        const latlng=L.latLng(station.lat,station.lon);
        if(!bounds.contains(latlng))return;
        const color=colorForMap(value);
        let marker=null;
        if(useLabels){
          const p=map.latLngToContainerPoint(latlng);
          const key=Math.floor(p.x/labelCell)+":"+Math.floor(p.y/labelCell);
          if(!occupied.has(key)){
            occupied.add(key);labelled++;
            marker=L.marker(latlng,{icon:L.divIcon({
              className:"mosmix-point-label",
              html:'<div style="background:'+color+';color:'+textColor(color)+'">'+value.toFixed(1).replace(".",",")+'</div>',
              iconSize:[38,22],iconAnchor:[19,11]
            })});
          }
        }
        if(!marker)marker=L.circleMarker(latlng,{radius:zoom>=8?3.3:4.5,
          color:"#fff",weight:.8,fillColor:color,fillOpacity:.9});
        marker.bindPopup(popupHtml(station,value,frame.valid,mapMode,chunk.extrema?.[frame.slot]?.[index]))
          .on("click",function(){void selectStation(station);}).addTo(markerLayer);
      });
      document.getElementById("mosmixSliderLabel").textContent=frame.label;
      let message="Auswahl: "+frame.label+" · "+shown+(mapMode==="climateRange"?" Stationen · TX/TN, ggf. TTT-Randstunden; +10 min zum Klimatag":" Originalwerte");
      if(useLabels)message+=" · "+labelled+" beschriftet";
      if(nums.length)message+=" · "+Math.min(...nums).toFixed(1).replace(".",",")+" bis "+
        Math.max(...nums).toFixed(1).replace(".",",")+" "+unit;
      if(info)info.textContent=message;
      renderStationExtremes(data.stations.map((station,i)=>({station,value:values[i],extrema:chunk.extrema?.[frame.slot]?.[i]})),frame.valid);
    }catch(error){
      if(request!==mapRequestSequence)return;
      markerLayer.clearLayers();
      if(info)info.textContent="Karte nicht geladen: "+error.message+
        " · Anderen Termin wählen oder Seite neu laden.";
      console.warn("MOSMIX-Kartendatei:",error);
    }
  }

  function renderCurrentMap() {
    if(data?._split){void renderSplitMap();return;}
    if (mapMode==="hourly") render();
    else renderExtrema();
  }

  function chooseExtremaIndex() {
    if (!extremaFrames.length) return 0;
    const nowParts=berlinDateParts(new Date().toISOString());
    const today=nowParts ? dateKey(nowParts.year,nowParts.month,nowParts.day,0) : "";
    const found=extremaFrames.findIndex(function(frame){ return frame.key>=today; });
    return found>=0 ? found : extremaFrames.length-1;
  }

  function updateMapAvailability(){
    if(!data)return;
    document.querySelectorAll("[data-mosmix-mode]").forEach(function(button){
      const mode=button.dataset.mosmixMode;
      const group=MAP_VARIANTS[mode];
      const modes=group?group.map(entry=>entry[0]):[mode];
      const available=data._split?modes.some(key=>data.modes?.[key]?.length):
        ["hourly","tmax","tmin","sun"].includes(mode);
      button.disabled=!available;
      button.title=available?"":"Keine ausreichenden Originalwerte für diese Kartenart im aktuellen MOSMIX-Lauf";
    });
  }

  function setMapMode(mode) {
    mapMode=["hourly","tmax","tmin","climateRange","sun","rain","gust","cloud","fog","snow","thunder","weather"].includes(mode) ? mode : "hourly";
    if(!data?._split && (MAP_VARIANTS[mapMode]||mapMode==="climateRange"))mapMode="hourly";
    const variants=MAP_VARIANTS[mapMode];
    const variantWrap=document.getElementById("mosmixMapVariantWrap");
    const select=document.getElementById("mosmixMapVariant");
    if(variantWrap)variantWrap.hidden=!variants;
    if(variants&&select){
      const usable=variants.filter(row=>data?._split && data.modes?.[row[0]]?.length);
      if(!variants.some(row=>row[0]===mapVariant)||!data?.modes?.[mapVariant]?.length)
        mapVariant=(usable[0]||variants[0])[0];
      select.innerHTML=variants.map(row=>
        '<option value="'+row[0]+'"'+(data?._split&&!data.modes?.[row[0]]?.length?' disabled':'')+
        '>'+row[1]+'</option>').join("");
      select.value=mapVariant;
    }
    renderLegend();
    document.querySelectorAll("[data-mosmix-mode]").forEach(function(button) {
      button.classList.toggle("active",button.dataset.mosmixMode===mapMode);
    });

    const slider=document.getElementById("mosmixSlider");
    const title=document.getElementById("mosmixSliderTitle");
    const nowButton=document.getElementById("mosmixNow");

    if(data?._split){
      extremaFrames=data.modes?.[mapKey()]||[];
      slider.max=String(Math.max(0,extremaFrames.length-1));
      sliderIndex=mapMode==="hourly" ? Math.max(0,extremaFrames.findIndex(frame=>
        Date.parse(frame.valid)>=Date.now())) : chooseExtremaIndex();
      if(sliderIndex<0||sliderIndex>=extremaFrames.length)sliderIndex=0;
      title.textContent=mapMode==="climateRange"?"Tagesgang · Klimatag-Näherung":mapMode==="sun"?"Sonnenscheindauer · Kalendertag":
        mapMode==="rain"?(mapVariant==="rainDay"?"Niederschlag · voller Kalendertag":"Niederschlag · DWD-Originalintervall"):
        mapMode==="gust"?(mapVariant==="gustDay"?"Maximalböe · voller Kalendertag":"Windböen · DWD-Originalintervall"):
        mapMode==="cloud"?"Bewölkung · Prognosetermin":
        mapMode==="fog"?"Sicht / Nebel · Prognosetermin":
        mapMode==="snow"?"Schnee · Prognosetermin":
        mapMode==="thunder"?"Gewitter · Prognosetermin":
        mapMode==="weather"?"Signifikantes Wetter · Prognosetermin":"Vorhersagezeitpunkt";
      nowButton.textContent=mapMode==="hourly"?"Nächster Termin":"Aktueller Tag / Termin";
      slider.value=String(sliderIndex);
      if(!extremaFrames.length){
        markerLayer?.clearLayers();
        document.getElementById("mosmixSliderLabel").textContent="Keine Originalwerte vorhanden";
        document.getElementById("mosmixValidInfo").textContent=
          "Dieser MOSMIX-Lauf enthält für die gewählte Kartenart noch keine Originaldaten.";
        return;
      }
      renderCurrentMap();
      return;
    }

    if (mapMode==="hourly") {
      extremaFrames=[];
      slider.max=String(data.timesteps.length-1);
      sliderIndex=chooseInitialIndex();
      title.textContent="Vorhersagezeitpunkt";
      nowButton.textContent="Nächster Termin";
      slider.value=String(sliderIndex);
      render();
      return;
    }

    extremaFrames=mapMode==="sun" ? buildSunFrames() : buildExtremaFrames(mapMode);
    slider.max=String(Math.max(0,extremaFrames.length-1));
    if(!extremaFrames.length){
      markerLayer?.clearLayers();
      title.textContent=mapMode==="sun"?"Sonnenschein · Kalendertag":mapMode==="tmax"?"MOSMIX TX · 12 h":"MOSMIX TN · 12 h";
      document.getElementById("mosmixSliderLabel").textContent="Noch keine Originalwerte";
      document.getElementById("mosmixValidInfo").textContent=mapMode==="sun"?
        "Noch kein vollständig abgedeckter Kalendertag mit SunD1-Werten verfügbar. Unvollständige Tage werden nicht als Tagessumme ausgegeben.":
        "Dieser Datenlauf enthält noch keine echten MOSMIX-"+
        (mapMode==="tmax"?"TX-":"TN-")+"Werte am DWD-Standardtermin. "+
        "Der Datenimport wird aktualisiert – stündliche TTT-Werte sind kein Ersatz.";
      return;
    }
    sliderIndex=chooseExtremaIndex();
    title.textContent=mapMode==="sun"?"Sonnenschein · Kalendertag":"Vorhersagetag";
    nowButton.textContent="Aktueller Tag";
    slider.value=String(sliderIndex);
    renderExtrema();
  }

  function drawGeo(ctx,geometry,project) {
    if (!geometry) return;
    const polygons=geometry.type==="Polygon" ? [geometry.coordinates] :
      (geometry.type==="MultiPolygon" ? geometry.coordinates : []);
    polygons.forEach(function(polygon) {
      polygon.forEach(function(ring) {
        ring.forEach(function(coord,index) {
          const p=project(coord[0],coord[1]);
          if (index===0) ctx.moveTo(p.x,p.y);
          else ctx.lineTo(p.x,p.y);
        });
        ctx.closePath();
      });
    });
  }

  function buildBins(points,binSize) {
    const bins=new Map();
    points.forEach(function(p) {
      const key=Math.floor(p.lon/binSize)+":"+Math.floor(p.lat/binSize);
      if (!bins.has(key)) bins.set(key,[]);
      bins.get(key).push(p);
    });
    return bins;
  }

  function interpolatedValue(lon,lat,bins,binSize,nearestOnly) {
    const bx=Math.floor(lon/binSize);
    const by=Math.floor(lat/binSize);
    let candidates=[];
    for (let ring=0; ring<=3 && candidates.length<12; ring++) {
      for (let dx=-ring; dx<=ring; dx++) {
        for (let dy=-ring; dy<=ring; dy++) {
          if (ring>0 && Math.abs(dx)!==ring && Math.abs(dy)!==ring) continue;
          const list=bins.get((bx+dx)+":"+(by+dy));
          if (list) candidates=candidates.concat(list);
        }
      }
    }
    if (!candidates.length) return null;
    const nearest=candidates.map(function(p) {
      const dx=(p.lon-lon)*Math.cos(lat*Math.PI/180);
      const dy=p.lat-lat;
      return {p:p,d2:dx*dx+dy*dy};
    }).sort(function(a,b){ return a.d2-b.d2; }).slice(0,8);
    if (nearestOnly||nearest[0].d2<1e-10) return nearest[0].p.value;
    let num=0,den=0;
    nearest.forEach(function(item) {
      const w=1/Math.pow(item.d2,1.15);
      num+=w*item.p.value;
      den+=w;
    });
    return den ? num/den : null;
  }

  async function downloadAreaMap() {
    const button=document.getElementById("mosmixAreaDownload");
    const oldText=button.textContent;
    button.disabled=true;
    button.textContent="Flächenkarte wird berechnet …";
    try {
      if (!statesGeo) {
        const response=await fetch(STATES_URL,{cache:"force-cache"});
        if (!response.ok) throw new Error("Deutschlandgrenzen HTTP "+response.status);
        statesGeo=await response.json();
      }

      let label="";
      let points=[];
      if(data._split){
        const frame=extremaFrames[sliderIndex];
        if(!frame)throw Error("Keine Karte gewählt.");
        const chunk=await loadSplitFrame(frame);
        const values=splitFrameValues(chunk,frame);
        label=frame.label;
        data.stations.forEach(function(station,i){
          const value=values[i];
          if(Number.isFinite(value))points.push({station,lat:station.lat,lon:station.lon,value});
        });
      } else if (mapMode==="hourly") {
        const index=sliderIndex;
        label=fmtTime(data.timesteps[index]);
        data.stations.forEach(function(station) {
          const value=station.values&&station.values[index];
          if(Number.isFinite(value))points.push({station,lat:station.lat,lon:station.lon,value});
        });
      } else {
        const frame=extremaFrames[sliderIndex];
        label=frame ? frame.label : "";
        data.stations.forEach(function(station) {
          const hit=frame ? extremaHit(station,frame) : null;
          if(hit)points.push({station,lat:station.lat,lon:station.lon,value:hit.value});
        });
      }
      if (points.length<100) throw new Error("Zu wenige MOSMIX-Punkte.");

      const width=1100,height=1320;
      const margin={left:74,right:54,top:142,bottom:142};
      const lonMin=5.45,lonMax=15.55,latMin=47.15,latMax=55.15;
      const mapW=width-margin.left-margin.right;
      const mapH=height-margin.top-margin.bottom;
      const canvas=document.createElement("canvas");
      canvas.width=width;canvas.height=height;
      const ctx=canvas.getContext("2d");
      ctx.fillStyle="#fff";ctx.fillRect(0,0,width,height);

      const project=function(lon,lat) {
        return {x:margin.left+(lon-lonMin)/(lonMax-lonMin)*mapW,y:margin.top+(latMax-lat)/(latMax-latMin)*mapH};
      };
      const unproject=function(x,y) {
        return {lon:lonMin+(x-margin.left)/mapW*(lonMax-lonMin),lat:latMax-(y-margin.top)/mapH*(latMax-latMin)};
      };

      ctx.save();
      ctx.beginPath();
      statesGeo.features.forEach(function(feature){ drawGeo(ctx,feature.geometry,project); });
      ctx.clip();

      const cell=10,binSize=.45,bins=buildBins(points,binSize);
      for (let y=margin.top;y<margin.top+mapH;y+=cell) {
        for (let x=margin.left;x<margin.left+mapW;x+=cell) {
          const ll=unproject(x+cell/2,y+cell/2);
          // ww is categorical. Never interpolate its code numerically.
          const value=interpolatedValue(ll.lon,ll.lat,bins,binSize,mapMode==="weather");
          if (!Number.isFinite(value)) continue;
          ctx.fillStyle=colorForMap(value);
          ctx.fillRect(x,y,cell+1,cell+1);
        }
      }
      ctx.restore();

      ctx.beginPath();
      statesGeo.features.forEach(function(feature){ drawGeo(ctx,feature.geometry,project); });
      ctx.strokeStyle="rgba(30,41,59,.72)";
      ctx.lineWidth=1.15;
      ctx.stroke();

      // Mark the same original station extremes in the independent PNG export.
      const exportExtremes=extremeResult(points).marks;
      for(const m of exportExtremes){
        const p=project(m.station.lon,m.station.lat),national=m.roles.some(r=>r.area==="Deutschland"),isMax=m.roles.some(r=>r.type==="max"),isMin=m.roles.some(r=>r.type==="min"),r=national?11:8;
        ctx.save();ctx.beginPath();ctx.arc(p.x,p.y,r,0,Math.PI*2);ctx.fillStyle=colorForMap(m.value);ctx.fill();ctx.strokeStyle="#fff";ctx.lineWidth=5;ctx.stroke();
        ctx.setLineDash(isMax?[]:[4,3]);ctx.strokeStyle="#111";ctx.lineWidth=3;ctx.stroke();ctx.setLineDash([]);
        if(national){ctx.beginPath();ctx.arc(p.x,p.y,r+5,0,Math.PI*2);ctx.lineWidth=2;ctx.stroke();}
        const label=(isMax&&isMin?"±":isMax?"+":"−")+" "+m.value.toFixed(1).replace(".",",");ctx.font="bold 12px Arial";const w=ctx.measureText(label).width+8;ctx.fillStyle="#fff";ctx.fillRect(p.x+r+4,p.y-18,w,18);ctx.strokeStyle="#111";ctx.lineWidth=1;ctx.strokeRect(p.x+r+4,p.y-18,w,18);ctx.fillStyle="#111";ctx.fillText(label,p.x+r+8,p.y-5);ctx.restore();
      }

      const selectedVariant=(MAP_VARIANTS[mapMode]||[]).find(row=>row[0]===mapVariant);
      const intervalName=selectedVariant?selectedVariant[1]:"";
      const title=mapMode==="climateRange" ? "DWD MOSMIX-L · Tagesgang (Klimatag ≈)" : mapMode==="tmax" ? "DWD MOSMIX-L · Tagesmaximum" :
        mapMode==="tmin" ? "DWD MOSMIX-L · Nachtminimum" :
        mapMode==="sun" ? "DWD MOSMIX-L · Sonnenscheindauer pro Kalendertag" :
        mapMode==="rain" ? "DWD MOSMIX-L · Niederschlag · "+intervalName :
        mapMode==="gust" ? "DWD MOSMIX-L · Windböe · "+intervalName :
        mapMode==="cloud" ? "DWD MOSMIX-L · Wolken "+mapVariant.slice(5) :
        mapMode==="fog" ? "DWD MOSMIX-L · Sicht / Nebel · "+intervalName :
        mapMode==="snow" ? "DWD MOSMIX-L · Schnee · "+intervalName :
        mapMode==="thunder" ? "DWD MOSMIX-L · Gewitter · "+intervalName :
        mapMode==="weather" ? "DWD MOSMIX-L · signifikantes Wetter (ww)" :
        "DWD MOSMIX-L · 2-m-Temperatur";
      ctx.fillStyle="#0f172a";ctx.font="700 30px Arial";ctx.fillText(title,margin.left,48);
      ctx.font="600 18px Arial";ctx.fillText(label,margin.left,80);
      ctx.fillStyle="#64748b";ctx.font="14px Arial";
      ctx.fillText("Lauf: "+fmtTime(data.issue_time)+" · "+points.length+" MOSMIX-Punkte"+(mapMode==="climateRange"?" · TX/TN, ggf. TTT-Randstunden":"") ,margin.left,106);

      const legendValues=mapMode==="climateRange"?[0,3,6,9,12,15,18,21]:mapMode==="sun"?[0,1,2,4,6,8,10,12,16,24]:
        mapMode==="rain"?[0,.1,1,3,8,15,30,60]:
        mapMode==="gust"?[0,20,40,60,80,100,120,150]:
        mapMode==="cloud"?[0,10,25,50,75,90,100]:
        mapMode==="fog"&&mapVariant==="visibility"?[0,.2,.5,1,2,5,10,20]:
        mapMode==="fog"||mapMode==="thunder"||mapMode==="snow"&&mapVariant==="snowProb"?[0,1,5,10,20,40,60,80,100]:
        mapMode==="snow"?[0,.1,.5,1,2,5,10,20]:
        mapMode==="weather"?[0,40,50,60,70,80,90]:
        [-15,-10,-5,0,5,10,15,20,25,30,35];
      const legendY=height-94,boxW=74;
      legendValues.forEach(function(v,index) {
        const x=margin.left+index*boxW;
        ctx.fillStyle=colorForMap(v);ctx.fillRect(x,legendY,boxW,18);
        ctx.strokeStyle="rgba(0,0,0,.15)";ctx.strokeRect(x,legendY,boxW,18);
        ctx.fillStyle="#334155";ctx.font="12px Arial";ctx.fillText(v+" "+mapUnit(),x+2,legendY+35);
      });
      ctx.fillStyle="#64748b";ctx.font="12px Arial";
      if(exportExtremes.length)ctx.fillText("+ Maximum · − Minimum · Doppelrand: Deutschland · markierte Originalstationen",margin.left,height-10);
      ctx.fillText("Interpoliert aus DWD-MOSMIX-L-Punktprognosen · keine amtliche DWD-Rasterkarte",margin.left,height-28);

      const blob=await new Promise(function(resolve){ canvas.toBlob(resolve,"image/png",1); });
      if (!blob) throw new Error("PNG konnte nicht erzeugt werden.");
      const url=URL.createObjectURL(blob);
      const link=document.createElement("a");
      link.href=url;
      link.download=("mosmix_"+mapMode+"_"+label+".png").replace(/[^0-9A-Za-zÄÖÜäöüß._-]+/g,"_");
      document.body.appendChild(link);link.click();link.remove();
      setTimeout(function(){ URL.revokeObjectURL(url); },1500);
    } catch (err) {
      console.error("MOSMIX Flächenkarte:",err);
      alert("Flächenkarte konnte nicht erstellt werden: "+err.message);
    } finally {
      button.disabled=false;
      button.textContent=oldText;
    }
  }

  function render() {
    if (!data || !map || !markerLayer) return;
    const i = sliderIndex;
    const valid = data.timesteps[i];
    const isSun=false;
    markerLayer.clearLayers();

    const zoom = map.getZoom();
    const useLabels = zoom >= 8;
    const bounds = map.getBounds().pad(.08);
    const occupied = new Set();
    const labelCell = zoom >= 10 ? 38 : (zoom >= 9 ? 46 : 56);
    let shown = 0;
    let labelled = 0;
    const vals = [];

    data.stations.forEach(function(station) {
      const source=isSun?station.sun1:station.values;
      const value = source && source[i];
      if (!Number.isFinite(value)) return;
      vals.push(value);
      shown++;
      const color = isSun?colorForSun(value):colorForTemp(value);
      const latlng = L.latLng(station.lat,station.lon);
      if(!bounds.contains(latlng))return;

      if (useLabels && bounds.contains(latlng)) {
        const p = map.latLngToContainerPoint(latlng);
        const key = Math.floor(p.x/labelCell) + ":" + Math.floor(p.y/labelCell);
        if (!occupied.has(key)) {
          occupied.add(key);
          labelled++;
          const icon = L.divIcon({
            className:"mosmix-point-label",
            html:'<div style="background:' + color + ';color:' + textColor(color) + '">' + value.toFixed(1).replace(".", ",") + '</div>',
            iconSize:[38,22],
            iconAnchor:[19,11]
          });
          L.marker(latlng, {icon:icon})
            .bindPopup(popupHtml(station,value,valid,mapMode))
            .on("click", function(){ selectStation(station); })
            .addTo(markerLayer);
          return;
        }
      }

      L.circleMarker(latlng, {
        radius:zoom >= 8 ? 3.3 : 4.5,
        color:"#ffffff",
        weight:.8,
        fillColor:color,
        fillOpacity:.9
      }).bindPopup(popupHtml(station,value,valid,mapMode))
        .on("click", function(){ selectStation(station); })
        .addTo(markerLayer);
    });

    let min = NaN, max = NaN;
    if (vals.length) {
      min = Math.min.apply(null, vals);
      max = Math.max.apply(null, vals);
    }

    document.getElementById("mosmixSliderLabel").textContent = fmtTime(valid);
    let info = 'Gültig: <strong>' + esc(fmtTime(valid)) + '</strong> · ' + shown + ' Punkte';
    if (useLabels) info += ' · ' + labelled + ' Werte beschriftet';
    if (Number.isFinite(min)) {
      info += ' · ' + min.toFixed(1).replace(".", ",") + ' bis ' + max.toFixed(1).replace(".", ",") + (isSun?' min Sonnenschein':' °C');
    }
    document.getElementById("mosmixValidInfo").innerHTML = info;
    renderStationExtremes(data.stations.map(station=>({station,value:station.values?.[i]})),valid);
  }

  function setIndex(index) {
    const maxIndex=data?._split ? Math.max(0,extremaFrames.length-1) :
      mapMode==="hourly" ? data.timesteps.length-1 : Math.max(0,extremaFrames.length-1);
    sliderIndex=Math.max(0,Math.min(maxIndex,Number(index)||0));
    document.getElementById("mosmixSlider").value=String(sliderIndex);
    renderCurrentMap();
  }

  function togglePlay() {
    const button = document.getElementById("mosmixPlay");
    if (playTimer) {
      clearInterval(playTimer);
      playTimer = null;
      button.textContent = "▶ Animation";
      return;
    }
    button.textContent = "❚❚ Pause";
    playTimer = setInterval(function() {
      const total=data?._split?Math.max(1,extremaFrames.length):
        mapMode==="hourly" ? data.timesteps.length : Math.max(1,extremaFrames.length);
      setIndex((sliderIndex + 1) % total);
    }, 650);
  }

  async function checkPublishedQuality(){
    const status=document.getElementById("mosmixQualityStatus");
    if(!status||!data)return;
    const issue=data.issue_time;
    status.textContent="Prüfstatus wird geladen …";
    const candidates=[data._mapsBase||MAP_BASE,MAP_BACKUP_BASE];
    for(const base of [...new Set(candidates)]){
      const controller=new AbortController();
      const timer=setTimeout(()=>controller.abort(),5000);
      try{
        const response=await fetch(base+"quality_status.json",{cache:"no-store",signal:controller.signal});
        if(!response.ok)continue;
        const result=await response.json();
        if(data?.issue_time!==issue)return;
        if(result.issue_time===issue&&result.quality==="passed"){
          status.textContent="Datenqualität geprüft · "+result.stations+" Stationen";
          return;
        }
      }catch(_error){}finally{clearTimeout(timer);}
    }
    if(data?.issue_time===issue)status.textContent="Qualitätsnachweis noch nicht veröffentlicht";
  }

  function updateIssueDisplay(){
    document.getElementById("mosmixRunInfo").innerHTML =
      'DWD MOSMIX-L · Lauf <strong>' + esc(fmtTime(data.issue_time)) + '</strong> · ' +
      data.station_count + ' Punkte · ' + data.timesteps.length + ' Zeitschritte' +
      (data._mosmixSource?' · Quelle: '+esc(data._mosmixSource):'');
    const ageHours=(Date.now()-Date.parse(data.issue_time))/3600000;
    const ageText=Number.isFinite(ageHours)&&ageHours>12?
      " · Achtung: Prognoselauf "+Math.round(ageHours)+" Stunden alt":"";
    document.getElementById("mosmixSectionStatus").textContent =
      'MOSMIX-L: TTT stündlich · TX 12 h bis 18 UTC · TN 12 h bis 06 UTC · Lauf '+
      fmtTime(data.issue_time)+(data._mosmixFallback?
      ' · Ersatzquelle (Laufdatum beachten)':'')+ageText;
  }

  async function refreshForecast(){
    const button=document.getElementById("mosmixReload");
    const previousKey=selectedStationKey;
    if(button){button.disabled=true;button.textContent="Aktualisiere …";}
    try{
      const updated=await loadData(true);
      data=updated;
      mapChunkCache.clear();
      mapRequestSequence++;
      detailCache.clear();
      secondaryDetail=null;secondaryStation=null;
      const clear=document.getElementById("mosmixClearComparison");
      if(clear)clear.disabled=true;
      selectedStationKey=null;
      selectedStation=null;
      populateStationSearch();
      updateIssueDisplay();
      void checkPublishedQuality();
      updateMapAvailability();
      setMapMode(mapMode);
      currentDetail = null;
      comparePreviousRun=false;
      destroyMeteogramCharts();
      setMeteogramExportReady(false);
      const target=data.stations.find(s=>s.key===previousKey);
      if(target)selectStation(target);
      else document.getElementById("mosmixMeteogramStatus").textContent="Aktuellen Lauf geladen. Bitte Station auswählen.";
      setTimeout(function(){map?.invalidateSize();},75);
    }catch(error){
      document.getElementById("mosmixRunInfo").textContent =
        "MOSMIX-L: Aktualisierung fehlgeschlagen ("+error.message+"). Der bisherige Lauf bleibt erhalten.";
    }finally{
      if(button){button.disabled=false;button.textContent="Neuen Lauf laden ↻";}
    }
  }

  async function init() {
    if (loaded) {
      setTimeout(function(){ if (map) map.invalidateSize(); }, 50);
      return;
    }
    loaded = true;

    try {
      // Fetch data independently. Missing Leaflet must never silently stop
      // the module with a permanent "Daten werden geladen" placeholder.
      if (!data) data = await loadData(false);
      updateIssueDisplay();
      if (!window.L) await ensureLeaflet();
      makeMap();

      const slider = document.getElementById("mosmixSlider");
      slider.max = String(data.timesteps.length - 1);
      slider.addEventListener("input", function(){
        if(!data?._split){setIndex(slider.value);return;}
        clearTimeout(sliderDebounceTimer);
        sliderDebounceTimer=setTimeout(function(){setIndex(slider.value);},140);
      });
      slider.addEventListener("change",function(){
        clearTimeout(sliderDebounceTimer);
        setIndex(slider.value);
      });
      document.querySelectorAll("[data-mosmix-mode]").forEach(function(button){
        button.addEventListener("click",function(){ setMapMode(button.dataset.mosmixMode); });
      });
      document.getElementById("mosmixPlay").addEventListener("click", togglePlay);
      document.getElementById("mosmixNow").addEventListener("click", function(){
        setIndex(data?._split?chooseExtremaIndex():mapMode==="hourly"?chooseInitialIndex():chooseExtremaIndex());
      });
      document.getElementById("mosmixMapVariant").addEventListener("change",function(event){
        mapVariant=event.target.value;
        setMapMode(mapMode);
      });
      for(const id of ["mosmixExtremeDE","mosmixExtremeStates","mosmixExtremeKind"])document.getElementById(id).addEventListener("change",renderCurrentMap);
      document.getElementById("mosmixAreaDownload").addEventListener("click", downloadAreaMap);
      document.getElementById("mosmixReload").addEventListener("click", refreshForecast);
      document.getElementById("mosmixStationButton").addEventListener("click", selectStationFromSearch);
      document.querySelectorAll("[data-mosmix-period]").forEach(function(button) {
        button.addEventListener("click",function(){
          selectMeteogramPeriod(button.dataset.mosmixPeriod,button.dataset.hours);
        });
      });
      document.getElementById("mosmixDiagramRange").addEventListener("change",applyMeteogramRange);
      document.getElementById("mosmixCompareStationBtn").addEventListener("click",compareStation);
      document.getElementById("mosmixClearComparison").addEventListener("click",clearStationComparison);
      document.getElementById("mosmixCompareStationSearch").addEventListener("keydown",event=>{
        if(event.key==="Enter"){event.preventDefault();void compareStation();}
      });
      document.getElementById("mosmixComparePrevious").addEventListener("change",function(event){
        comparePreviousRun=event.target.checked;
        if(currentDetail)createMeteogram(currentDetail);
      });
      document.getElementById("mosmixDiagramPng").addEventListener("click",function(){downloadMeteogram("png");});
      document.getElementById("mosmixDiagramPdf").addEventListener("click",function(){downloadMeteogram("pdf");});
      document.querySelectorAll("[data-mosmix-export-chart]").forEach(function(button) {
        button.addEventListener("click",function() {
          void downloadMeteogram(button.dataset.mosmixExportFormat,button.dataset.mosmixExportChart);
        });
      });
      document.getElementById("mosmixStationSearch").addEventListener("keydown", function(event){
        if (event.key === "Enter") {
          event.preventDefault();
          selectStationFromSearch();
        }
      });
      populateStationSearch();
      updateMapAvailability();
      void checkPublishedQuality();
      map.on("zoomend moveend", renderCurrentMap);

      updateIssueDisplay();

      setMapMode(mapMode);

      // Load individual meteograms only after a station is selected.
      // Avoid extra network requests on the first map paint.

      setTimeout(function(){ map.invalidateSize(); }, 100);
    } catch (err) {
      loaded = false;
      console.error("MOSMIX:", err);
      const status = document.getElementById("mosmixSectionStatus");
      if (status) status.textContent = "MOSMIX konnte nicht gestartet werden: "+err.message+
        " · Über „Erneut versuchen“ neu laden. Keine endlose Warteschleife.";
      const run = document.getElementById("mosmixRunInfo");
      if (run) run.textContent = "Fehler: " + err.message;
      const retry=document.getElementById("mosmixReload");
      if(retry){
        retry.textContent="Erneut versuchen";
        retry.addEventListener("click",function(){
          retry.textContent="Neuen Lauf laden ↻";
          void init();
        },{once:true});
      }
    }
  }

  window.ensureMosmixDashboardInit = init;

  function boot() {
    addCss();
    addSection();
    addNavigation();
    if(document.body.hasAttribute("data-mosmix-standalone")){
      const node=document.getElementById(TAB_ID);
      if(node)node.classList.add("active");
    }
    if (document.getElementById(TAB_ID) && document.getElementById(TAB_ID).classList.contains("active")) init();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
