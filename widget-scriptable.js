// Widget Cotação Santiago — Scriptable (iPhone)
// Design do Figma: pequeno índigo, médio com gráfico, grande com ranking + milhas.
// Dados: histórico público do repositório Max-Augusto/cotacao-santiago.
//
// Regras (auditoria 17/12/2026, iguais às do painel):
// - Estimativa (confirmed=false) nunca é menor preço, ranking, gráfico
//   diário nem variação. Cartões Smiles/LATAM em milhas são estimativa
//   (total p/ 6 derivado) e mantêm o selo "estimativa" em todo tamanho
//   que os exibe (grande/gigante; pequeno/médio não mostram milhas).
// - Horário real por oferta: quoted_at quando existe, senão o time da
//   coleta. Nunca redatar: fonte que não cotou na rodada mais recente
//   aparece como "Último válido · <data hora>" com o horário dela.
// - Append por execução: várias coletas no mesmo date+slot entram todas
//   (sem dedupe por slot); último válido por fonte+modalidade é o de
//   maior quoted_at/time. Coleta parcial não apaga as outras fontes.
// - Validação: linha malformada, fonte/modalidade desconhecida e valor
//   inválido (ex.: cash confirmado = 0) são ignorados sem derrubar o resto.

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

const KNOWN_SOURCES = [
  "Google Voos", "Skyscanner", "KAYAK", "MaxMilhas",
  "Expedia", "Vai de Promo", "Smiles", "LATAM",
];
const KNOWN_MODES = ["cash", "miles", "mixed"];
// Oferta trazida de coleta antiga dentro da rodada nova (quoted_at muito
// anterior ao time da rodada) é "Último válido", não cotação da rodada.
// 2h cobre a duração de uma coleta (~15 min) com folga e separa os casos
// reais da auditoria (ex.: ofertas das 00:01 exibidas como 06:30).
const CURRENT_WINDOW_MS = 2 * 60 * 60 * 1000;

function parseTime(v) {
  if (typeof v !== "string" || !v) return null;
  const t = Date.parse(v);
  return Number.isFinite(t) ? t : null;
}
function isFiniteNumber(v) { return typeof v === "number" && Number.isFinite(v); }

// Rótulo de taxas comparável entre coletas: campo taxes quando existe,
// senão o texto do detail ("taxas incluídas" etc.). "" = não informado.
function taxLabel(o) {
  if (typeof o.taxes === "string" && o.taxes) return o.taxes;
  const d = typeof o.detail === "string" ? o.detail.toLowerCase() : "";
  if (d.includes("taxas inclu")) return "included";
  if (d.includes("taxas exclu") || d.includes("sem taxas")) return "excluded";
  if (d.includes("taxas não informadas") || d.includes("taxas nao informadas")) return "unknown";
  return "";
}

function dateKeyOf(ts, quotedAtRaw, runDate) {
  if (typeof quotedAtRaw === "string" && /^\d{4}-\d{2}-\d{2}/.test(quotedAtRaw)) {
    return quotedAtRaw.slice(0, 10);
  }
  if (typeof runDate === "string" && /^\d{4}-\d{2}-\d{2}$/.test(runDate)) return runDate;
  const d = new Date(ts);
  const p = n => String(n).padStart(2, "0");
  return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate());
}

// Normaliza/valida uma oferta; retorna null se deve ser ignorada.
function normalizeOffer(o, runTime, runDate, seq) {
  if (!o || typeof o !== "object") return null;
  if (!KNOWN_SOURCES.includes(o.source)) return null;
  if (!KNOWN_MODES.includes(o.mode)) return null;
  const cash = o.cash === undefined || o.cash === null ? 0 : o.cash;
  const miles = o.miles === undefined || o.miles === null ? 0 : o.miles;
  if (!isFiniteNumber(cash) || cash < 0) return null;
  if (!isFiniteNumber(miles) || miles < 0) return null;
  // cash=0 (mesmo confirmado) e milhas=0 não são cotação válida e não
  // podem virar menor preço nem apagar o último válido anterior.
  if (o.mode === "cash" && cash <= 0) return null;
  if ((o.mode === "miles" || o.mode === "mixed") && miles <= 0) return null;
  const quotedAt = parseTime(o.quoted_at);
  const time = quotedAt !== null ? quotedAt : runTime;
  if (time === null) return null;
  return {
    source: o.source,
    mode: o.mode,
    cash: cash,
    miles: miles,
    confirmed: o.confirmed === true,
    taxes: taxLabel(o),
    time: time,               // horário real da oferta (quoted_at ou coleta)
    runTime: runTime,         // horário da rodada (linha) a que pertence
    date: dateKeyOf(time, o.quoted_at, quotedAt !== null ? null : runDate),
    seq: seq,                 // ordem de leitura; desempata appends
  };
}

async function loadRuns() {
  // Sem dedupe por date+slot: cada execução entra (append); coleta
  // parcial (ex.: só Google) não apaga as outras fontes.
  const runs = [];
  let seq = 0;
  for (const url of URLS) {
    let text;
    try {
      const req = new Request(url + "?t=" + Date.now());
      req.headers = { "Cache-Control": "no-cache" };
      text = await req.loadString();
    } catch (e) { continue; }
    if (typeof text !== "string") continue;
    for (const line of text.split("\n")) {
      if (!line.trim()) continue;
      let raw;
      try { raw = JSON.parse(line); } catch (e) { continue; } // linha malformada não derruba o arquivo
      if (!raw || typeof raw !== "object" || !Array.isArray(raw.offers)) continue;
      let runTime = parseTime(raw.time);
      if (runTime === null) {
        // Sem time da rodada, usa o maior quoted_at das ofertas.
        for (const o of raw.offers) {
          const q = o && parseTime(o.quoted_at);
          if (q !== null && (runTime === null || q > runTime)) runTime = q;
        }
      }
      if (runTime === null) continue;
      const offers = [];
      for (const o of raw.offers) {
        const n = normalizeOffer(o, runTime, raw.date, seq++);
        if (n) offers.push(n);
      }
      if (offers.length) runs.push({ time: runTime, offers: offers });
    }
  }
  return runs.sort((a, b) => a.time - b.time);
}

function brl(v) {
  return "R$ " + v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function num(v) { return Math.round(v).toLocaleString("pt-BR"); }
function fmtTime(ts) {
  const d = new Date(ts);
  return d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }) +
    " " + d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}
function fmtClock(ts) {
  return new Date(ts).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}
function txt(parent, s, size, color, bold) {
  const t = parent.addText(s);
  t.font = bold ? Font.boldSystemFont(size) : Font.systemFont(size);
  t.textColor = color;
  t.minimumScaleFactor = 0.7;
  t.lineLimit = 1;
  return t;
}

const fetchedAt = Date.now();
const runs = await loadRuns();
const last = runs[runs.length - 1];
const latestRoundTime = last ? last.time : null;

// Cotou na rodada mais recente? Pertence à última rodada E o horário
// real dela não é de uma coleta antiga trazida para dentro da rodada.
function isCurrent(o) {
  return latestRoundTime !== null &&
    o.runTime === latestRoundTime &&
    o.time >= latestRoundTime - CURRENT_WINDOW_MS;
}
function selo(o) {
  return (isCurrent(o) ? "Cotação · " : "Último válido · ") + fmtTime(o.time);
}

// Último válido por fonte+modalidade, pelo maior horário real da oferta.
// Dinheiro: só confirmado entra (estimativa nova não apaga o confirmado
// anterior nem entra no ranking). Milhas: última oferta de milhas, sempre
// exibida como estimativa.
function isNewer(a, b) { // a substitui b?
  if (!b) return true;
  if (a.time !== b.time) return a.time > b.time;
  if (a.runTime !== b.runTime) return a.runTime > b.runTime;
  return a.seq > b.seq;
}
const latestCash = {};
const latestMiles = {};
for (const run of runs) {
  for (const o of run.offers) {
    if (o.mode === "cash" && o.confirmed && isNewer(o, latestCash[o.source])) {
      latestCash[o.source] = o;
    }
    if (o.mode === "miles" && isNewer(o, latestMiles[o.source])) {
      latestMiles[o.source] = o;
    }
  }
}
const cashOffers = Object.values(latestCash).sort((a, b) => a.cash - b.cash);
const best = cashOffers[0];
const smiles = latestMiles["Smiles"];
const latam = latestMiles["LATAM"];

// Menor preço diário por pessoa (gráfico): só dinheiro confirmado, de
// todas as execuções do dia (append). Guarda o rótulo de taxas do menor
// preço para a ressalva da variação.
const daily = {};
for (const run of runs) {
  for (const o of run.offers) {
    if (o.mode === "cash" && o.confirmed) {
      const pp = o.cash / 600;
      if (!daily[o.date] || pp < daily[o.date].pp) {
        daily[o.date] = { pp: pp, taxes: o.taxes, source: o.source };
      }
    }
  }
}
const days = Object.keys(daily).sort().slice(-14);

// Variação do menor preço diário: delta real sempre visível (inclusive
// zero), só com confirmados; se o rótulo de taxas mudou entre os dois
// dias, a ressalva acompanha em vez de esconder o movimento.
function variation() {
  if (days.length < 2) return null;
  const lastDay = days[days.length - 1];
  const prevDay = days[days.length - 2];
  const diff = daily[lastDay].pp - daily[prevDay].pp;
  const prevDate = new Date(prevDay + "T12:00:00");
  const lastDate = new Date(lastDay + "T12:00:00");
  const gapDays = Math.round((lastDate - prevDate) / 86400000);
  const vs = gapDays === 1 ? "vs. ontem"
    : "vs. " + prevDay.slice(8) + "/" + prevDay.slice(5, 7);
  const taxesDiffer = daily[lastDay].taxes !== daily[prevDay].taxes;
  return { diff: diff, vs: vs, taxesDiffer: taxesDiffer };
}
function variationText(v, withTaxNote) {
  const base = v.diff === 0
    ? "Sem variação por pessoa " + v.vs + " (Δ " + brl(0) + ")"
    : (v.diff < 0 ? "↓ " : "↑ ") + brl(Math.abs(v.diff)) + " por pessoa " + v.vs;
  return withTaxNote && v.taxesDiffer ? base + " · taxas diferem" : base;
}
const vari = variation();

function chartImage(width, height) {
  const ctx = new DrawContext();
  ctx.size = new Size(width, height);
  ctx.opaque = false;
  ctx.respectScreenScale = true;
  if (days.length < 2) return ctx.getImage();
  const vals = days.map(d => daily[d].pp);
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
  if (!ICONS[source]) return;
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
const isGigante = rawFamily === "extraLargePortrait" || rawFamily === "extraLarge" ||
  String(args.widgetParameter || "").toLowerCase().includes("gigante");
const w = new ListWidget();
w.url = PANEL;
w.refreshAfterDate = new Date(Date.now() + 30 * 60 * 1000);

if (!best) {
  w.backgroundColor = INDIGO;
  txt(w, "CNF → SCL", 14, Color.white(), true);
  txt(w, "Sem cotação disponível", 13, LILAC, false);
  txt(w, "lido " + fmtClock(fetchedAt), 9, LILAC, false);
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
  txt(w, selo(best), 11, isCurrent(best) ? LILAC : new Color("#FDBA74"), true);
  txt(w, "lido " + fmtClock(fetchedAt), 9, LILAC, false);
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
  txt(hrow, selo(best), 10, new Color("#FDBA74"), true);
  const hp = txt(hero, brl(best.cash / 600), 36, Color.white(), true);
  hp.minimumScaleFactor = 0.6;
  const hrow2 = hero.addStack();
  hrow2.centerAlignContent();
  await addIcon(hrow2, best.source, 20);
  txt(hrow2, best.source, 14, Color.white(), true);
  hrow2.addSpacer();
  txt(hrow2, brl(best.cash / 100) + " p/ 6", 13, LILAC, false);
  if (vari) {
    hero.addSpacer(6);
    const chip = hero.addStack();
    chip.backgroundColor = new Color("#FFFFFF", 0.14);
    chip.cornerRadius = 10;
    chip.setPadding(4, 10, 4, 10);
    txt(chip, variationText(vari, true), 11, Color.white(), true);
  }
  w.addSpacer(10);
  txt(w, "Menores preços por pessoa", 14, DARK, true);
  w.addSpacer(4);
  for (const o of cashOffers.slice(1, 4)) {
    const row = w.addStack();
    row.centerAlignContent();
    await addIcon(row, o.source, 18);
    txt(row, o.source + " · " + selo(o), 12, DARK, true);
    row.addSpacer();
    txt(row, brl(o.cash / 600), 13, DARK, true);
    w.addSpacer(5);
  }
  w.addSpacer(4);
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
      txt(card, num(o.miles) + " p/6" + (o.cash ? " + " + brl(o.cash / 600) + "/pess." : " + taxas n/i"), 11, GRAY, false);
      txt(card, selo(o), 10, isCurrent(o) ? GRAY : ORANGE, true);
    } else {
      txt(card, "—", 14, GRAY, false);
    }
  }
  if (isGigante) { // só gigante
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
      txt(row, o.source + " · " + selo(o), 12, DARK, true);
      row.addSpacer();
      txt(row, brl(o.cash / 600), 13, DARK, true);
      w.addSpacer(5);
    }
  }
  w.addSpacer();
  const foot = w.addStack();
  txt(foot, "Última coleta · " + fmtTime(last.time) + " · lido " + fmtClock(fetchedAt), 11, GRAY, false);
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
  txt(left, selo(best), 11, ORANGE, true);
  txt(left, "lido " + fmtClock(fetchedAt), 9, GRAY, false);
  cols.addSpacer(14);
  const right = cols.addStack();
  right.layoutVertically();
  txt(right, "Menor preço diário", 13, DARK, true);
  if (vari) {
    txt(right, variationText(vari, false), 11, vari.diff < 0 ? GREEN : GRAY, true);
    if (vari.taxesDiffer) txt(right, "taxas diferem entre os dias", 10, ORANGE, true);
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
