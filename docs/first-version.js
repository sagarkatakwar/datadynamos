// First version of the page. All numbers come from results.js, made by src/export_page_data.py.
const $ = (id) => document.getElementById(id);
const { models, tests, daily, knn } = RESULTS;
const num = (v, d = 1) => v.toFixed(d).replace("-", "\u2212");
const showDay = (s, opts) => new Date(s + "T00:00:00Z").toLocaleDateString("en-GB", { timeZone: "UTC", ...opts });

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function row(cells) {
  const tr = el("tr");
  cells.forEach((c) => tr.append(c));
  return tr;
}

// ---- model comparison
const worst = Math.max(...models.map((m) => m.mae));
for (const m of models) {
  const name = el("th", m.name);
  name.scope = "row";
  const bar = el("div", undefined, "bar"), fill = el("i"), cell = el("td");
  fill.style.width = `${(m.mae / worst) * 75}%`;
  bar.append(fill, el("span", num(m.mae, 2)));
  cell.append(bar);
  const tr = row([name, cell, el("td", num(m.r2, 2), "num")]);
  if (m.mae === Math.min(...models.map((x) => x.mae))) tr.className = "best";
  $("models").tBodies[0].append(tr);
}

// ---- the year chart
const NS = "http://www.w3.org/2000/svg";
const DAYS = daily.day.length, LOW = -5, HIGH = 30, H = 300, TOP = 10, BOTTOM = 26, LEFT = 32;
let test = "blocks", at = null, scale;

function svg(parent, tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  parent.append(e);
  return e;
}

function drawYear() {
  const box = $("year"), W = box.clientWidth;
  const x = (i) => LEFT + (i / (DAYS - 1)) * (W - LEFT - 6);
  const y = (v) => TOP + ((HIGH - v) / (HIGH - LOW)) * (H - TOP - BOTTOM);
  scale = { x, y, W };
  box.replaceChildren();
  const s = svg(box, "svg", { viewBox: `0 0 ${W} ${H}`, height: H, "aria-hidden": "true" });
  for (const v of [0, 10, 20, 30]) {
    svg(s, "line", { class: "grid", x1: LEFT, x2: W - 6, y1: y(v), y2: y(v) });
    svg(s, "text", { x: LEFT - 8, y: y(v) + 4, "text-anchor": "end" }, v);
  }
  daily.day.forEach((d, i) => {
    const month = +d.slice(5, 7);
    if (d.endsWith("-01") && (W > 560 || month % 3 === 1)) svg(s, "text", { x: x(i), y: H - 4 }, showDay(d, { month: "short" }));
  });
  for (const [cls, values] of [["actual", daily.actual], ["estimate", daily[test]]]) {
    svg(s, "path", { class: `series ${cls}`, d: "M" + values.map((v, i) => `${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("L") });
  }
  svg(s, "g", { id: "cursor" });
  mark();
}

function mark() {
  const g = document.getElementById("cursor"), tip = $("tip");
  g.replaceChildren();
  tip.hidden = at === null;
  if (at === null) return;
  const { x, y, W } = scale, a = daily.actual[at], e = daily[test][at];
  svg(g, "line", { class: "cross", x1: x(at), x2: x(at), y1: TOP, y2: H - BOTTOM });
  svg(g, "circle", { class: "pt actual", cx: x(at), cy: y(a), r: 5 });
  svg(g, "circle", { class: "pt estimate", cx: x(at), cy: y(e), r: 5 });
  tip.replaceChildren(el("span", showDay(daily.day[at], { day: "numeric", month: "long" }), "muted"));
  for (const [cls, v, name] of [["actual", a, "actual"], ["estimate", e, "estimate"]]) {
    const line = el("div", undefined, `k ${cls}`);
    line.append(el("b", `${num(v)} °C`), el("span", name, "muted"));
    tip.append(line);
  }
  const left = x(at) + 14 + tip.offsetWidth > W ? x(at) - 14 - tip.offsetWidth : x(at) + 14;
  tip.style.left = `${Math.max(0, left)}px`;
  tip.style.top = `${$("year").offsetTop + TOP}px`;
}

function point(ev) {
  const px = ev.clientX - $("year").getBoundingClientRect().left;
  at = Math.min(DAYS - 1, Math.max(0, Math.round(((px - LEFT) / (scale.W - LEFT - 6)) * (DAYS - 1))));
  mark();
}
const clear = () => { at = null; mark(); };
$("year").addEventListener("pointermove", point);
$("year").addEventListener("pointerdown", point);
$("year").addEventListener("pointerleave", (ev) => { if (ev.pointerType === "mouse") clear(); });
$("year").addEventListener("blur", clear);
$("year").addEventListener("keydown", (ev) => {
  const step = { ArrowLeft: -1, ArrowRight: 1, PageUp: -30, PageDown: 30, Home: -DAYS, End: DAYS }[ev.key];
  if (ev.key === "Escape") return clear();
  if (!step) return;
  ev.preventDefault();
  at = Math.min(DAYS - 1, Math.max(0, at === null ? 0 : at + step));
  mark();
});

function showTest() {
  test = document.querySelector("input[name=test]:checked").value;
  $("s-model").textContent = `Off by ${num(tests[test].model.mae)} °C`;
  $("s-average").textContent = `Off by ${num(tests[test].average.mae)} °C`;
  drawYear();
}
$("test").addEventListener("change", showTest);
new ResizeObserver(() => { if (scale && $("year").clientWidth !== scale.W) drawYear(); }).observe($("year"));

daily.day.forEach((d, i) => {
  const name = el("th", showDay(d, { day: "numeric", month: "short" }));
  name.scope = "row";
  $("daily").tBodies[0].append(row([name, ...[daily.actual, daily.random, daily.blocks].map((s) => el("td", num(s[i]), "num"))]));
});

// ---- the KNN model: scale the four inputs, find the 5 nearest readings, average them
function nearest(input) {
  const z = input.map((v, i) => (v - knn.mean[i]) / knn.scale[i]);
  return knn.rows
    .map((r) => ({ r, d: z.reduce((sum, v, i) => sum + (v - (r[i + 1] - knn.mean[i]) / knn.scale[i]) ** 2, 0) }))
    .sort((a, b) => a.d - b.d).slice(0, 5).map((n) => n.r);
}
const average = (rows) => rows.reduce((sum, r) => sum + r[5], 0) / rows.length;

function estimate() {
  const [wind, baro, hum, hour] = ["wind", "baro", "hum", "hour"].map((id) => +$(id).value);
  $("o-wind").textContent = `${wind} mph`;
  $("o-baro").textContent = `${baro.toFixed(2)} inHg`;
  $("o-hum").textContent = `${hum}%`;
  const near = nearest([wind, baro, hum, hour]);
  $("estimate").textContent = `${num(average(near))} °C`;
  $("near").tBodies[0].replaceChildren(...near.map((r) => row([
    el("td", showDay(r[0], { day: "numeric", month: "long" })),
    el("td", { 0: "Night", 6: "Morning", 12: "Afternoon", 18: "Evening" }[r[4]]),
    el("td", num(r[5], 0), "num"),
  ])));
}
$("form").addEventListener("input", estimate);
$("form").addEventListener("submit", (ev) => ev.preventDefault());

showTest();
estimate();
