// Forecast page. All numbers come from forecast.js, made by src/evaluate.py.
const $ = (id) => document.getElementById(id);
const F = FORECAST;
const HOUR = 3600e3, DAY = 24 * HOUR;
const num = (v, d = 1) => v.toFixed(d).replace("-", "\u2212");
const show = (ms, opts) => new Date(ms).toLocaleString("en-GB", { timeZone: "UTC", ...opts });
const iso = (ms) => new Date(ms).toISOString().slice(0, 10);

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function row(...cells) {
  const tr = el("tr");
  tr.append(...cells);
  return tr;
}
function head(text) {
  const th = el("th", text);
  th.scope = "row";
  return th;
}

const NS = "http://www.w3.org/2000/svg";
function svg(parent, tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  parent.append(e);
  return e;
}

// A line chart with a pointer and keyboard readout. get() returns
// { x: [...], lines: [{ cls, name, y: [...] }], ticks: [[x, label]], yTicks, now, label(i) }.
function chart(box, get) {
  const H = 300, TOP = 10, BOTTOM = 26, LEFT = 32, RIGHT = 8;
  const tip = box.parentElement.querySelector(".tip");
  let at = null, data, x, y, W, cursor;

  function draw() {
    data = get();
    W = box.clientWidth;
    const xs = data.x, lo = data.yTicks[0], hi = data.yTicks.at(-1);
    x = (v) => LEFT + ((v - xs[0]) / (xs.at(-1) - xs[0])) * (W - LEFT - RIGHT);
    y = (v) => TOP + ((hi - v) / (hi - lo)) * (H - TOP - BOTTOM);
    box.replaceChildren();
    const s = svg(box, "svg", { viewBox: `0 0 ${W} ${H}`, height: H, "aria-hidden": "true" });
    for (const v of data.yTicks) {
      svg(s, "line", { class: "grid", x1: LEFT, x2: W - RIGHT, y1: y(v), y2: y(v) });
      svg(s, "text", { x: LEFT - 8, y: y(v) + 4, "text-anchor": "end" }, num(v, 0));
    }
    for (const [v, text] of data.ticks) svg(s, "text", { x: x(v), y: H - 4, "text-anchor": "middle" }, text);
    if (data.now !== undefined) {
      svg(s, "line", { class: "now", x1: x(data.now), x2: x(data.now), y1: TOP, y2: H - BOTTOM });
      svg(s, "text", { x: x(data.now) + 6, y: TOP + 12 }, "Forecast made");
    }
    for (const line of data.lines) {
      const points = line.y.map((v, i) => (v === null ? null : `${x(xs[i]).toFixed(1)} ${y(v).toFixed(1)}`)).filter(Boolean);
      svg(s, "path", { class: `series ${line.cls}`, d: "M" + points.join("L") });
    }
    cursor = svg(s, "g", {});
    mark();
  }

  function mark() {
    cursor.replaceChildren();
    tip.hidden = at === null;
    if (at === null) return;
    const px = x(data.x[at]);
    svg(cursor, "line", { class: "cross", x1: px, x2: px, y1: TOP, y2: H - BOTTOM });
    tip.replaceChildren(el("span", data.label(at), "muted"));
    for (const line of data.lines) {
      if (line.y[at] === null) continue;
      svg(cursor, "circle", { class: `pt ${line.cls}`, cx: px, cy: y(line.y[at]), r: 5 });
      const item = el("div", undefined, `k ${line.cls}`);
      item.append(el("b", `${num(line.y[at], data.digits)} °C`), el("span", line.name, "muted"));
      tip.append(item);
    }
    const left = px + 14 + tip.offsetWidth > W ? px - 14 - tip.offsetWidth : px + 14;
    tip.style.left = `${Math.max(0, left)}px`;
    tip.style.top = `${box.offsetTop + TOP}px`;
  }

  function point(ev) {
    const v = data.x[0] + ((ev.clientX - box.getBoundingClientRect().left - LEFT) / (W - LEFT - RIGHT)) * (data.x.at(-1) - data.x[0]);
    at = data.x.reduce((best, p, i) => (Math.abs(p - v) < Math.abs(data.x[best] - v) ? i : best), 0);
    mark();
  }
  const clear = () => { at = null; mark(); };
  box.addEventListener("pointermove", point);
  box.addEventListener("pointerdown", point);
  box.addEventListener("pointerleave", (ev) => { if (ev.pointerType === "mouse") clear(); });
  box.addEventListener("blur", clear);
  box.addEventListener("keydown", (ev) => {
    const n = data.x.length, step = { ArrowLeft: -1, ArrowRight: 1, Home: -n, End: n }[ev.key];
    if (ev.key === "Escape") return clear();
    if (!step) return;
    ev.preventDefault();
    at = Math.min(n - 1, Math.max(0, at === null ? 0 : at + step));
    mark();
  });
  new ResizeObserver(() => { if (box.clientWidth !== W) draw(); }).observe(box);
  draw();
  return () => { at = null; draw(); };
}

// ---- one forecast
const FIRST = Date.parse(F.firstDay + "T06:00Z"), GRID = Date.parse(F.gridStart + "Z");
const LAST = FIRST + (F.forecast.length - 1) * DAY;
const onGrid = (series, ms) => series[(ms - GRID) / (3 * HOUR)] / 10;
let made = Date.parse("2024-06-22T06:00Z");

function oneDay() {
  const x = [], actual = [], usual = [], forecast = [];
  for (let h = -24; h <= F.hours.at(-1); h += 3) {
    const t = made + h * HOUR;
    x.push(t);
    actual.push(onGrid(F.actual, t));
    usual.push(onGrid(F.usual, t));
    forecast.push(h < 0 ? null : h === 0 ? onGrid(F.actual, t) : F.forecast[(made - FIRST) / DAY][h / 3 - 1] / 10);
  }
  const all = [...actual, ...usual, ...forecast.filter((v) => v !== null)];
  const lo = Math.floor(Math.min(...all) / 5) * 5, hi = Math.ceil(Math.max(...all) / 5) * 5, yTicks = [];
  for (let v = lo; v <= hi; v += 5) yTicks.push(v);
  const ticks = [];
  for (let t = made + 6 * HOUR; t < x.at(-1); t += DAY) ticks.push([t, show(t, { weekday: "short", day: "numeric" })]);
  return {
    x, yTicks, ticks, now: made, digits: 1,
    lines: [{ cls: "usual", name: "usual", y: usual }, { cls: "actual", name: "actual", y: actual }, { cls: "estimate", name: "forecast", y: forecast }],
    label: (i) => show(x[i], { weekday: "short", day: "numeric", month: "short", hour: "numeric", hour12: true }),
  };
}
const redraw = chart($("day"), oneDay);

function choose(ms) {
  made = Math.min(LAST, Math.max(FIRST, ms));
  $("date").value = iso(made);
  const f = F.forecast[(made - FIRST) / DAY];
  const off = (from, to) => {
    const e = F.hours.map((h, i) => [h, Math.abs(f[i] / 10 - onGrid(F.actual, made + h * HOUR))]).filter(([h]) => h > from && h <= to);
    return num(e.reduce((sum, [, v]) => sum + v, 0) / e.length);
  };
  $("verdict").textContent = `Over the first day this forecast was off by ${off(0, 24)} °C on average, and over the fifth day by ${off(96, 120)} °C.`;
  redraw();
}
$("date").min = iso(FIRST);
$("date").max = iso(LAST);
$("date").addEventListener("change", (ev) => {
  const ms = Date.parse(ev.target.value + "T06:00Z");
  choose(Number.isNaN(ms) ? made : ms);
});
$("random").addEventListener("click", () => choose(FIRST + Math.floor(Math.random() * F.forecast.length) * DAY));
let bad = 0;
$("hard").addEventListener("click", () => {
  choose(Date.parse(F.worst[bad][0] + "T06:00Z") - DAY);
  bad = (bad + 1) % F.worst.length;
});
choose(made);

// ---- error by hours ahead
const NAMES = [["model", "estimate", "my model"], ["fading difference", "fading", "fading difference"],
  ["same as yesterday", "actual", "same as yesterday"], ["usual for the date", "usual", "usual for the date"]];
chart($("far"), () => ({
  x: F.hours, yTicks: [0, 1, 2, 3, 4], digits: 2,
  ticks: [24, 48, 72, 96].map((h) => [h, `${h / 24} day${h > 24 ? "s" : ""}`]),
  lines: [...NAMES].reverse().map(([key, cls, name]) => ({ cls, name, y: F.errors[key] })),
  label: (i) => `${F.hours[i]} hours ahead`,
}));
F.hours.forEach((h, i) => {
  const [, low, high] = F.gain[i];
  $("far-table").tBodies[0].append(row(head(h), ...NAMES.map(([key]) => el("td", num(F.errors[key][i], 2), "num")), el("td", `${num(low, 2)} to ${num(high, 2)}`, "num")));
});
$("tomorrow").textContent = num(F.errors.model[F.hours.indexOf(24)]);

// ---- inputs
const { hours_ahead: ahead, "all inputs": full, ...without } = F.ablation;
const GROUPS = { recent: "Recent temperatures", pressure: "Air pressure", wind: "Wind", sky: "Humidity and cloud", season: "Time of year and day" };
$("inputs").tHead.append(row(el("th", "Left out"), ...ahead.map((h) => el("th", `${h} h`, "num"))));
for (const [key, name] of Object.entries(GROUPS)) {
  $("inputs").tBodies[0].append(row(head(name), ...without[`without ${key}`].map((v, i) => {
    const extra = +(v - full[i]).toFixed(2);
    return el("td", extra > 0 ? `+${num(extra, 2)}` : num(extra, 2), extra >= 0.1 ? "num strong" : "num");
  })));
}

// ---- months and worst days
F.months.forEach((v, i) => {
  const bar = el("div", undefined, "bar"), fill = el("i"), cell = el("td");
  fill.style.width = `${(v / Math.max(...F.months)) * 75}%`;
  bar.append(fill, el("span", num(v, 2)));
  cell.append(bar);
  $("months").tBodies[0].append(row(head(show(Date.UTC(2024, i), { month: "long" })), cell));
});
for (const [day, actual, model] of F.worst) {
  $("worst").tBodies[0].append(row(head(show(Date.parse(day), { day: "numeric", month: "long", year: "numeric" })), el("td", num(model), "num"), el("td", num(actual), "num")));
}
