// Widget Cotação Santiago — Scriptable (iPhone)
// Design do Figma: pequeno índigo, médio com gráfico, grande com ranking + milhas.
// Dados: histórico público do repositório Max-Augusto/cotacao-santiago.

const URLS = [
  "https://raw.githubusercontent.com/Max-Augusto/cotacao-santiago/main/muse-historico.jsonl",
  "https://raw.githubusercontent.com/Max-Augusto/cotacao-santiago/main/painel-historico.jsonl",
];
const PANEL = "https://max-augusto.github.io/cotacao-santiago/";
const INDIGO = new Color("#21164A");
const PURPLE = new Color("#5C36CC");
const DARK = new Color("#261D43");
const GRAY = new Color("#615970");
const LILAC = new Color("#DDD0FB");
const GREEN = new Color("#176047");
const ORANGE = new Color("#B45309");

async function loadRuns() {
  // Sem dedupe por turno: coleta parcial (ex.: só Google) não apaga as
  // outras fontes do mesmo turno; último válido é por fonte+modalidade.
  const runs = [];
  for (const url of URLS) {
    try {
      const req = new Request(url + "?t=" + Date.now());
      req.headers = { "Cache-Control": "no-cache" };
      const text = await req.loadString();
      for (const line of text.split("\n")) {
        if (!line.trim()) continue;
        runs.push(JSON.parse(line));
      }
    } catch (e) {}
  }
  return runs.sort((a, b) => (a.time < b.time ? -1 : 1));
}

function brl(v) {
  return "R$ " + v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function num(v) { return Math.round(v).toLocaleString("pt-BR"); }
function fmtTime(iso) {
  const d = new Date(iso);
  return d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }) +
    " " + d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}
function txt(parent, s, size, color, bold) {
  const t = parent.addText(s);
  t.font = bold ? Font.boldSystemFont(size) : Font.systemFont(size);
  t.textColor = color;
  t.minimumScaleFactor = 0.7;
  t.lineLimit = 1;
  return t;
}

const runs = await loadRuns();
const last = runs[runs.length - 1];

// Último válido por fonte+modalidade
const latest = {};
for (const run of runs) {
  for (const o of run.offers || []) {
    const k = o.source + "|" + o.mode;
    if (!latest[k] || run.time > latest[k].time) latest[k] = { ...o, time: run.time };
  }
}
const cashOffers = Object.values(latest)
  .filter(o => o.mode === "cash" && o.cash > 0 && o.confirmed)
  .sort((a, b) => a.cash - b.cash);
const best = cashOffers[0];
const smiles = latest["Smiles|miles"];
const latam = latest["LATAM|miles"];

// Menor preço diário por pessoa (gráfico do médio)
const daily = {};
for (const run of runs) {
  for (const o of run.offers || []) {
    if (o.mode === "cash" && o.cash > 0 && o.confirmed) {
      const pp = o.cash / 600;
      if (!daily[run.date] || pp < daily[run.date]) daily[run.date] = pp;
    }
  }
}
const days = Object.keys(daily).sort().slice(-14);

function chartImage(width, height) {
  const ctx = new DrawContext();
  ctx.size = new Size(width, height);
  ctx.opaque = false;
  ctx.respectScreenScale = true;
  if (days.length < 2) return ctx.getImage();
  const vals = days.map(d => daily[d]);
  const min = Math.min(...vals), max = Math.max(...vals);
  const range = (max - min) || 1;
  const pad = 6;
  const pts = vals.map((v, i) => new Point(
    pad + (i * (width - 2 * pad)) / (vals.length - 1),
    pad + (1 - (v - min) / range) * (height - 2 * pad)
  ));
  // área
  const area = new Path();
  area.move(pts[0]);
  pts.slice(1).forEach(p => area.addLine(p));
  area.addLine(new Point(pts[pts.length - 1].x, height));
  area.addLine(new Point(pts[0].x, height));
  area.closeSubpath();
  ctx.setFillColor(new Color("#5C36CC", 0.15));
  ctx.addPath(area);
  ctx.fillPath();
  // linha
  const line = new Path();
  line.move(pts[0]);
  pts.slice(1).forEach(p => line.addLine(p));
  ctx.setStrokeColor(PURPLE);
  ctx.setLineWidth(2.5);
  ctx.addPath(line);
  ctx.strokePath();
  // pontos
  for (const p of [pts[0], pts[pts.length - 1]]) {
    ctx.setFillColor(PURPLE);
    ctx.fillEllipse(new Rect(p.x - 3.5, p.y - 3.5, 7, 7));
  }
  return ctx.getImage();
}

const ICONS = {
  "Google Voos": "https://www.google.com/s2/favicons?domain=google.com&sz=64",
  "Skyscanner": "https://www.google.com/s2/favicons?domain=skyscanner.com.br&sz=64",
  "KAYAK": "https://www.google.com/s2/favicons?domain=kayak.com.br&sz=64",
  "MaxMilhas": "https://www.google.com/s2/favicons?domain=maxmilhas.com.br&sz=64",
  "Expedia": "https://www.google.com/s2/favicons?domain=expedia.com.br&sz=64",
  "Vai de Promo": "https://www.google.com/s2/favicons?domain=vaidepromo.com.br&sz=64",
  "Smiles": "https://play-lh.googleusercontent.com/TG0FbiXpGUgBJHCOFac__J0OJdFjeIPRtoGTItY_znE4DQcBB8D0bM17_bTEzQGOwQ",
  "LATAM": "https://www.google.com/s2/favicons?domain=latamairlines.com&sz=64",
};
async function addIcon(parent, source, size) {
  try {
    const img = await new Request(ICONS[source]).loadImage();
    const el = parent.addImage(img);
    el.imageSize = new Size(size, size);
    el.cornerRadius = 4;
    parent.addSpacer(6);
  } catch (e) {}
}
const rawFamily = config.widgetFamily || "medium";
let family = rawFamily;
if (family !== "small" && family !== "medium") family = "large";
const w = new ListWidget();
w.url = PANEL;
w.refreshAfterDate = new Date(Date.now() + 30 * 60 * 1000);

if (!best) {
  w.backgroundColor = INDIGO;
  txt(w, "CNF → SCL", 14, Color.white(), true);
  txt(w, "Sem cotação disponível", 13, LILAC, false);
} else if (family === "small") {
  w.backgroundColor = INDIGO;
  w.setPadding(14, 14, 14, 14);
  txt(w, "CNF → SCL", 15, Color.white(), true);
  w.addSpacer(4);
  txt(w, "Menor preço por pessoa", 11, LILAC, false);
  const p = txt(w, brl(best.cash / 600), 30, Color.white(), true);
  p.minimumScaleFactor = 0.55;
  txt(w, best.source, 14, Color.white(), true);
  w.addSpacer();
  txt(w, fmtTime(best.time), 11, LILAC, true);
} else if (family === "large") {
  w.backgroundColor = Color.white();
  w.setPadding(16, 16, 16, 16);
  const head = w.addStack();
  txt(head, "Confins → Santiago", 18, DARK, true);
  head.addSpacer();
  txt(head, "16–26 jul 2027", 12, GRAY, false);
  w.addSpacer(10);
  const hero = w.addStack();
  hero.layoutVertically();
  hero.backgroundColor = INDIGO;
  hero.cornerRadius = 16;
  hero.setPadding(12, 14, 12, 14);
  const hrow = hero.addStack();
  txt(hrow, "Menor preço por pessoa", 12, LILAC, false);
  hrow.addSpacer();
  txt(hrow, fmtTime(best.time), 11, new Color("#FDBA74"), true);
  const hp = txt(hero, brl(best.cash / 600), 36, Color.white(), true);
  hp.minimumScaleFactor = 0.6;
  const hrow2 = hero.addStack();
  hrow2.centerAlignContent();
  await addIcon(hrow2, best.source, 20);
  txt(hrow2, best.source, 14, Color.white(), true);
  hrow2.addSpacer();
  txt(hrow2, brl(best.cash / 100) + " p/ 6", 13, LILAC, false);
  if (days.length >= 2) {
    hero.addSpacer(6);
    const diff = daily[days[days.length - 1]] - daily[days[days.length - 2]];
    const chip = hero.addStack();
    chip.backgroundColor = new Color("#FFFFFF", 0.14);
    chip.cornerRadius = 10;
    chip.setPadding(4, 10, 4, 10);
    txt(chip, diff === 0 ? "Sem variação por pessoa vs. ontem"
      : (diff < 0 ? "↓ " : "↑ ") + brl(Math.abs(diff)) + " por pessoa vs. ontem", 11, Color.white(), true);
  }
  w.addSpacer(12);
  txt(w, "Menores preços por pessoa", 14, DARK, true);
  w.addSpacer(4);
  for (const o of cashOffers.slice(1, 4)) {
    const row = w.addStack();
    row.centerAlignContent();
    await addIcon(row, o.source, 18);
    txt(row, o.source + " · cotação · " + fmtTime(o.time), 13, DARK, true);
    row.addSpacer();
    txt(row, brl(o.cash / 600), 13, DARK, true);
    w.addSpacer(5);
  }
  w.addSpacer(6);
  const milesRow = w.addStack();
  milesRow.spacing = 8;
  for (const [name, o] of [["Smiles", smiles], ["LATAM", latam]]) {
    const card = milesRow.addStack();
    card.layoutVertically();
    card.backgroundColor = new Color("#F5F1FD");
    card.cornerRadius = 12;
    card.setPadding(8, 10, 8, 10);
    const crow = card.addStack();
    crow.centerAlignContent();
    await addIcon(crow, name, 18);
    txt(crow, name + " · estimativa", 12, DARK, true);
    if (o) {
      txt(card, num(o.miles / 6) + " milhas/pessoa", 13, DARK, true);
      txt(card, num(o.miles) + " p/6" + (o.cash ? " + " + brl(o.cash / 600) + "/pess." : ""), 11, GRAY, false);
    } else {
      txt(card, "—", 14, GRAY, false);
    }
  }
  if (rawFamily === "extraLargePortrait" || rawFamily === "extraLarge" || String(args.widgetParameter || "").toLowerCase().includes("gigante")) { // só gigante
    w.addSpacer(8);
    txt(w, "Menor preço diário por pessoa", 14, DARK, true);
    w.addSpacer(6);
    const img = w.addImage(chartImage(320, 40));
    img.imageSize = new Size(320, 40);
    if (days.length >= 2) {
      const drow = w.addStack();
      txt(drow, days[0].slice(8) + "/" + days[0].slice(5, 7), 11, GRAY, false);
      drow.addSpacer();
      const ld = days[days.length - 1];
      txt(drow, ld.slice(8) + "/" + ld.slice(5, 7), 11, GRAY, false);
    }
    w.addSpacer(8);
    txt(w, "Todas as fontes · por pessoa", 14, DARK, true);
    w.addSpacer(4);
    for (const o of cashOffers.slice(4)) {
      const row = w.addStack();
      row.centerAlignContent();
      await addIcon(row, o.source, 18);
      txt(row, o.source + " · cotação · " + fmtTime(o.time), 13, DARK, true);
      row.addSpacer();
      txt(row, brl(o.cash / 600), 13, DARK, true);
      w.addSpacer(5);
    }
  }
  w.addSpacer();
  const foot = w.addStack();
  txt(foot, "Atualizado · " + fmtTime(last.time), 11, GRAY, false);
  foot.addSpacer();
  txt(foot, "Ver painel ↗", 12, PURPLE, true);
} else {
  // médio
  w.backgroundColor = Color.white();
  w.setPadding(14, 16, 14, 16);
  const cols = w.addStack();
  const left = cols.addStack();
  left.layoutVertically();
  txt(left, "CNF → SCL", 15, PURPLE, true);
  txt(left, "Menor preço por pessoa", 11, GRAY, false);
  const p = txt(left, brl(best.cash / 600), 30, DARK, true);
  p.minimumScaleFactor = 0.55;
  txt(left, best.source, 14, DARK, true);
  left.addSpacer();
  txt(left, "Tarifa de " + fmtTime(best.time), 11, ORANGE, true);
  cols.addSpacer(14);
  const right = cols.addStack();
  right.layoutVertically();
  txt(right, "Menor preço diário", 13, DARK, true);
  if (days.length >= 2) {
    const diff = daily[days[days.length - 1]] - daily[days[days.length - 2]];
    const label = diff === 0 ? "Sem variação por pessoa"
      : (diff < 0 ? "↓ " : "↑ ") + brl(Math.abs(diff)) + " por pessoa vs. ontem";
    txt(right, label, 11, diff < 0 ? GREEN : GRAY, true);
  }
  right.addSpacer(4);
  const img = right.addImage(chartImage(150, 64));
  img.imageSize = new Size(150, 64);
  if (days.length >= 2) {
    const drow = right.addStack();
    txt(drow, days[0].slice(8) + "/" + days[0].slice(5, 7), 10, GRAY, false);
    drow.addSpacer();
    const ld = days[days.length - 1];
    txt(drow, ld.slice(8) + "/" + ld.slice(5, 7), 10, GRAY, false);
  }
}

if (config.runsInWidget) {
  Script.setWidget(w);
} else if (family === "small") {
  await w.presentSmall();
} else if (family === "large") {
  await w.presentLarge();
} else {
  await w.presentMedium();
}
Script.complete();
