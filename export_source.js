/* Quellenzeile für die Bilddownloads des Climate Dashboards. */
(() => {
  "use strict";
  if (window.DashboardImageSource) return;
  const url = "https://marcelherber.github.io/climate-dashboard/";
  const label = "Quelle: " + url.replace(/^https:\/\//, "");
  const processed = new WeakSet();
  const nativeClick = HTMLAnchorElement.prototype.click;
  const font = width => Math.max(9, Math.round(width / 78));
  const strip = width => Math.ceil(font(width) * 2.15);

  function draw(ctx, width, top) {
    const height = strip(width), pad = Math.max(4, Math.round(width * .012));
    ctx.save();
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, top, width, height);
    ctx.fillStyle = "#505b66";
    ctx.font = font(width) + "px Arial, sans-serif";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(label, pad, top + height / 2, Math.max(1, width - 2 * pad));
    ctx.restore();
  }

  async function raster(blob, mime) {
    const bitmap = await createImageBitmap(blob);
    const {width, height} = bitmap;
    const c = document.createElement("canvas");
    const foot = strip(width);
    // Keep broadcast presets at their exact resolution, fitting the entire image.
    const fixed = (width === 1920 || width === 3840) && height * 16 === width * 9;
    c.width = width;
    c.height = fixed ? height : height + foot;
    const ctx = c.getContext("2d");
    try {
      if (fixed) {
        const w = width * (height - foot) / height;
        if (mime === "image/jpeg") {
          ctx.fillStyle = "#fff";
          ctx.fillRect(0, 0, width, height);
        }
        ctx.imageSmoothingQuality = "high";
        ctx.drawImage(bitmap, (width - w) / 2, 0, w, height - foot);
      } else ctx.drawImage(bitmap, 0, 0);
    } finally { bitmap.close(); }
    draw(ctx, width, c.height - foot);
    return new Promise((ok, fail) => c.toBlob(b => b && b.type === mime ? ok(b) :
      fail(Error("Bildformat konnte nicht geschrieben werden")), mime, .98));
  }

  function svg(text) {
    const doc = new DOMParser().parseFromString(text, "image/svg+xml");
    const root = doc.documentElement, ns = "http://www.w3.org/2000/svg";
    if (root.localName !== "svg" || doc.querySelector("parsererror")) throw Error("Ungültiges SVG");
    const dims = ["width","height"].map(k => root.getAttribute(k) || "");
    const box = root.hasAttribute("viewBox") ? root.getAttribute("viewBox").trim().split(/[ ,\s]+/).map(Number)
      : [0, 0, ...dims.map(d => parseFloat(d))];
    const [x,y,w,h] = box;
    if (box.length !== 4 || !box.every(Number.isFinite) || !(w > 0 && h > 0)) throw Error("SVG ohne Maße");
    const extra = strip(w);
    const outer = doc.createElementNS(ns, "svg");
    outer.setAttribute("viewBox", [0,0,w,h+extra].join(" "));
    if (dims[0]) outer.setAttribute("width", dims[0]);
    if (dims[1] && !dims[1].endsWith("%")) outer.setAttribute("height",
      dims[1].replace(/^[\d.]+/, n => String(Number(n) * (h + extra) / h)));
    root.setAttribute("width", w);
    root.setAttribute("height", h);
    root.setAttribute("viewBox", [x,y,w,h].join(" "));
    outer.append(root);
    const a = doc.createElementNS(ns, "a");
    a.setAttribute("href", url);
    const t = doc.createElementNS(ns, "text");
    t.setAttribute("x", w*.012);
    t.setAttribute("y", h+extra*.68);
    t.setAttribute("style", "fill:#505b66;font:"+Math.min(font(w),w/32)+"px Arial,sans-serif");
    t.textContent = label;
    a.append(t);
    outer.append(a);
    return new Blob([new XMLSerializer().serializeToString(outer)], {type:"image/svg+xml"});
  }

  function save(blob, name) {
    const link = document.createElement("a");
    processed.add(link);
    link.download = name;
    link.href = URL.createObjectURL(blob);
    document.body.append(link);
    nativeClick.call(link);
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  }

  function intercept(link) {
    if (!link || processed.has(link) || !link.hasAttribute("download") || !link.href) return false;
    const href = link.href;
    const name = link.download || new URL(href).pathname.split("/").pop();
    const ext = /\.(png|jpe?g|webp|svg)$/i.exec(name)?.[1].toLowerCase();
    if (!ext || !(href.startsWith("blob:") || href.startsWith("data:image/") ||
        new URL(href).origin === location.origin)) return false;
    const mime = {png:"image/png",jpg:"image/jpeg",jpeg:"image/jpeg",webp:"image/webp",svg:"image/svg+xml"}[ext];
    // Begin reading synchronously: some exporters revoke their object URL on return.
    fetch(href).then(r => {
      if (!r.ok) throw Error("HTTP " + r.status);
      return r.blob();
    }).then(async blob => {
      const result = ext === "svg" ? svg(await blob.text()) : await raster(blob, mime);
      save(result, name);
    }).catch(err => {
      console.error("Bildexport mit Quellenzeile fehlgeschlagen", err);
      window.alert("Bild konnte nicht mit Quellenangabe gespeichert werden. Bitte erneut versuchen.");
    });
    return true;
  }

  // Detached anchors do not bubble through document. Connected downloads, including
  // keyboard activation, pass through the regular click handler after page logic.
  HTMLAnchorElement.prototype.click = function () {
    if (this.isConnected || !intercept(this)) return nativeClick.call(this);
  };
  window.addEventListener("click", event => {
    if (event.cancelable && !event.defaultPrevented && intercept(event.target.closest?.("a[download]")))
      event.preventDefault();
  });
  window.DashboardImageSource = Object.freeze({draw, strip});
})();
