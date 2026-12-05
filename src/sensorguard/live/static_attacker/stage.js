"use strict";

// The stage screen: the attacker on the left, what the defenders see on the right.
const NS = "http://www.w3.org/2000/svg";
const SHORT = {
  "link-change": "Network: change a packet",
  "link-resend": "Network: resend old packets",
  "link-block": "Network: block the sensor",
  "sensor-step": "Sensor: sudden +12 %",
  "sensor-drift": "Sensor: slow drift",
  "sensor-replay": "Sensor: replay a week",
  "server-rewrite": "Server: rewrite saved data",
};
const BANDS = { trusted: ["green", "Trusted"], "de-weighted": ["orange", "Suspicious"], quarantined: ["red", "Quarantined"] };
const LEVELS = ["Normal", "Dry: irrigate", "Severe drought: payout"];
const byId = (id) => document.getElementById(id);
const pickers = new Map();
const attackButtons = new Map();
const tiles = new Map();
const curves = new Map();
const farm = new Map();
let names = {};
let station = "clay";
let run = null;
let busy = false;
let polling = false;
let paused = false;
let powerOff = [];

function node(name, className, parent, text) {
  const element = document.createElement(name);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  parent.appendChild(element);
  return element;
}

function vector(name, attributes, parent, text) {
  const element = document.createElementNS(NS, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  parent.appendChild(element);
  return element;
}

async function post(path, body) {
  const reply = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  const data = await reply.json().catch(() => ({}));
  if (!reply.ok) throw new Error(data.error || `Request failed (${reply.status})`);
  return data;
}

async function act(work) {
  if (busy) return;
  busy = true;
  byId("message").textContent = "";
  setDisabled(true);
  try {
    await work();
  } catch (error) {
    byId("message").textContent = error.message;
  }
  busy = false;
  setDisabled(false);
  poll();
}

function setDisabled(value) {
  byId("stop").disabled = value;
  byId("pause").disabled = value;
  byId("power-toggle").disabled = value;
  byId("reset").disabled = value;
  for (const button of attackButtons.values()) button.disabled = value;
}

function choose(slug) {
  if (slug === station) return;
  station = slug;
  curves.clear();
  farm.clear();
  for (const [key, button] of pickers) button.setAttribute("aria-pressed", String(key === station));
  poll();
}

function build(status) {
  names = status.stations;
  for (const [slug, name] of Object.entries(names)) {
    const button = node("button", "", byId("picker"));
    button.type = "button";
    node("i", "dot", button);
    node("span", "", button, name);
    button.setAttribute("aria-pressed", String(slug === station));
    button.addEventListener("click", () => choose(slug));
    pickers.set(slug, button);

    const tile = node("div", "tile", byId("tiles"));
    node("b", "", tile, name);
    tiles.set(slug, { tile, state: node("span", "", tile, "–"), beats: node("small", "beats", tile, "") });
  }
  let group = null;
  for (const preset of status.presets) {
    const label = { P2: "Man in the middle", P1: "Hacked sensor", P3: "Server intruder" }[preset.position];
    if (label !== group) {
      group = label;
      node("h3", "", byId("attacks"), label);
    }
    const button = node("button", "", byId("attacks"), SHORT[preset.id] || preset.title);
    button.type = "button";
    button.addEventListener("click", () => act(() => post("/api/launch", { preset: preset.id, target: station })));
    attackButtons.set(preset.id, button);
  }
}

function lookOf(item) {
  if (!item || !item.online) {
    return { css: `gray${item && item.band === "quarantined" ? " was-red" : ""}`, word: item && item.band === "quarantined" ? "Offline, quarantined" : "Offline" };
  }
  const [css, word] = BANDS[item.band] || ["green", "Online"];
  return { css, word };
}

function drawChart(svg, days, series, fixed, limits) {
  const box = svg.parentElement.getBoundingClientRect();
  const width = Math.max(220, box.width);
  const height = Math.max(90, box.height);
  const m = { top: 6, right: 8, bottom: 18, left: 34 };
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.replaceChildren();
  if (!days.length) {
    vector("text", { class: "tick", x: width / 2, y: height / 2, "text-anchor": "middle" }, svg, "Waiting for data");
    return;
  }
  const time = (day) => Date.parse(`${day}T00:00:00Z`);
  const first = time(days[0]);
  const last = Math.max(time(days[days.length - 1]), first + 30 * 86400000);
  let [low, high] = fixed || [Infinity, -Infinity];
  if (!fixed) {
    for (const s of series) for (const v of s.values) if (v !== null && v !== undefined) { low = Math.min(low, v); high = Math.max(high, v); }
    const pad = Math.max((high - low) * 0.08, 0.5);
    low -= pad;
    high += pad;
  }
  const x = (t) => m.left + ((t - first) / (last - first)) * (width - m.left - m.right);
  const y = (v) => m.top + (1 - (v - low) / (high - low)) * (height - m.top - m.bottom);
  const raw = (high - low) / 3;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].find((s) => s * power >= raw) * power;
  for (let v = Math.ceil(low / step) * step; v <= high; v += step) {
    vector("line", { class: "grid-line", x1: m.left, x2: width - m.right, y1: y(v), y2: y(v) }, svg);
    vector("text", { class: "tick", x: m.left - 5, y: y(v) + 4, "text-anchor": "end" }, svg, Number(v.toFixed(2)));
  }
  const label = (t) => new Date(t).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
  vector("text", { class: "tick", x: m.left, y: height - 4 }, svg, label(first));
  vector("text", { class: "tick", x: width - m.right, y: height - 4, "text-anchor": "end" }, svg, label(last));
  for (const limit of limits || []) {
    vector("line", { class: limit.css, x1: m.left, x2: width - m.right, y1: y(limit.value), y2: y(limit.value) }, svg);
  }
  for (const s of [...series].reverse()) {
    let path = "";
    let open = false;
    s.values.forEach((v, i) => {
      if (v === null || v === undefined) { open = false; return; }
      path += `${open ? "L" : "M"}${x(time(days[i])).toFixed(1)} ${y(v).toFixed(1)}`;
      open = true;
    });
    vector("path", { class: `curve ${s.css}`, d: path }, svg);
  }
}

function storyOf(state) {
  const name = names[station];
  const link = state.links?.[station]?.reason;
  if (!state.ledger.ok) {
    const where = state.ledger.station ? `${names[state.ledger.station] || state.ledger.station}, ${state.ledger.day}` : "a stored record";
    return ["bad", `Someone changed stored data (${where}). The ledger caught it.`];
  }
  if (link === "forged") return ["bad", `${name}: a packet was changed on the network. Signature failed, packet rejected.`];
  if (link === "replay") return ["bad", `${name}: an old packet was sent again. Sequence too low, packet rejected.`];
  if (link === "gap") return ["warn", `${name}: records went missing on the way. The hash chain shows the hole.`];
  const item = state.stations.find((s) => s.station === station);
  if (item && !item.online && item.reason === "goodbye") return ["warn", `${name} is switched off: it sent a signed goodbye, so it is gray, not under attack.`];
  if (!item || !item.online) return ["warn", `${name} is silent: no valid heartbeat for 3 seconds.`];
  const scored = state.assessments?.[station];
  const near = state.neighbours?.[station];
  const also = near?.status === "disagree" ? ` Neighbours disagree on ${near.variable}.` : "";
  if (scored?.band === "quarantined") return ["bad", `${name}: valid signature, but the values look wrong. Quarantined: ${scored.evidence}.${also}`];
  if (scored?.band === "de-weighted") return ["warn", `${name}: valid signature, suspicious values. Weight reduced: ${scored.evidence}.${also}`];
  if (also) return ["warn", `${name}: trusted, but a separate alert fired.${also}`];
  return ["", `${name}: every check passed.`];
}

function feedWords(event) {
  const who = names[event.station] || "Network";
  switch (event.kind) {
    case "rejected": return ["bad", `${who}: ${event.detail === "forged" ? "changed packet rejected" : event.detail === "replay" ? "old packet rejected" : "packet rejected"}`];
    case "gap": return ["warn", `${who}: records missing`];
    case "de-weighted": return ["warn", `${who}: suspicious`];
    case "quarantined": return ["bad", `${who}: quarantined`];
    case "recovered": return ["good", `${who}: trusted again`];
    case "neighbours": return ["warn", `${who}: neighbours disagree on ${event.detail}`];
    case "rain": return ["warn", `${who}: rain gauge stayed dry`];
    case "ledger_broken": return ["bad", `${who}: stored data was changed`];
    default: return ["warn", `${who}: ${event.kind}`];
  }
}

function showFeed(events) {
  const feed = byId("feed");
  feed.replaceChildren();
  const seen = new Set();
  const unique = [];
  for (const event of [...(events || [])].reverse()) {
    const key = `${event.kind}|${event.station}|${event.detail}`;
    if (seen.has(key)) continue;
    seen.add(key);
    unique.push(event);
    if (unique.length === 4) break;
  }
  if (!unique.length) node("li", "good", feed, "No incident so far");
  for (const event of unique) {
    const [tone, text] = feedWords(event);
    node("li", tone, feed, text);
  }
}

function setVerdict(id, level) {
  const box = byId(id);
  box.className = `verdict${level === null || level === undefined ? "" : ` level-${level}`}`;
  box.querySelector("strong").textContent = level === null || level === undefined ? "No decision" : LEVELS[level];
}

function show(data) {
  const { state, active } = data;
  paused = Boolean(state.clock.paused);
  byId("day").textContent = `${state.clock.day}${paused ? " · paused" : state.clock.running ? "" : " · waiting"}`;
  byId("pause").textContent = paused ? "Resume" : "Pause";
  byId("pause").className = paused ? "paused" : "";
  const readings = state.records.readings ? state.records.readings.accepted : state.records.accepted;
  byId("counts").textContent = `${readings.toLocaleString("en-US")} readings · ${state.records.rejected.toLocaleString("en-US")} rejected`;
  const ledger = byId("ledger");
  ledger.textContent = state.ledger.ok ? "Ledger intact" : "LEDGER BROKEN";
  ledger.className = `fact-ledger ${state.ledger.ok ? "ok" : "broken"}`;

  for (const item of state.stations) {
    const look = lookOf(item);
    const view = tiles.get(item.station);
    if (view) {
      view.tile.className = `tile ${look.css}${item.station === station ? " chosen" : ""}`;
      view.state.textContent = look.word;
      view.beats.textContent = `${(state.heartbeats?.[item.station] || 0).toLocaleString("en-US")} heartbeats`;
    }
    const button = pickers.get(item.station);
    if (button) button.className = look.css.split(" ")[0];
  }

  powerOff = data.power_off || [];
  const off = powerOff.includes(station);
  byId("power-toggle").textContent = off ? `${names[station]} is off: switch on` : `Switch ${names[station]} off`;
  byId("power-toggle").className = `power-toggle${off ? " off" : ""}`;
  const running = byId("running");
  running.textContent = active ? `${SHORT[active.preset] || active.title} on ${names[active.target]}` : "No attack running";
  running.className = active ? "running on" : "running";
  for (const [id, button] of attackButtons) button.className = active && active.preset === id ? "active" : "";

  const [tone, text] = storyOf(state);
  byId("story").textContent = text;
  byId("story").className = `story ${tone}`;
  byId("temp-name").textContent = names[station];
  showFeed(state.events);

  const days = [...curves.keys()].sort();
  const list = days.map((d) => curves.get(d));
  drawChart(byId("temp-chart"), days, [
    { css: "s1", values: list.map((r) => r.reported?.temp_c ?? null) },
    { css: "s2", values: list.map((r) => r.neighbours?.temp_c ?? null) },
    { css: "s3", values: list.map((r) => r.nasa?.temp_c ?? null) },
  ]);
  const bands = data.curves.bands;
  drawChart(byId("trust-chart"), days, [{ css: "s1", values: list.map((r) => r.trust ?? null) }], [0, 1],
    bands ? [{ value: bands.suspicious, css: "limit-warn" }, { value: bands.quarantine, css: "limit-bad" }] : []);

  const farmDays = [...farm.keys()].sort();
  const today = farm.get(farmDays[farmDays.length - 1]);
  setVerdict("without", today?.level_without);
  setVerdict("with", today?.level_with);
}

async function poll() {
  if (polling || !Object.keys(names).length) return;
  polling = true;
  const asked = station;
  try {
    const curveDays = [...curves.keys()].sort();
    const farmDays = [...farm.keys()].sort();
    const afterCurves = curveDays.length ? curveDays[Math.max(0, curveDays.length - 4)] : "";
    const afterFarm = farmDays.length ? farmDays[farmDays.length - 1] : "";
    const reply = await fetch(`/api/stage?station=${encodeURIComponent(asked)}&curves=${afterCurves}&farm=${afterFarm}`);
    if (!reply.ok) throw new Error();
    const data = await reply.json();
    if (asked === station) {
      if (run !== null && data.state.run !== run) {
        curves.clear();
        farm.clear();
      } else {
        for (const row of data.curves.days) curves.set(row.day, row);
        for (const row of data.farm.days) farm.set(row.day, row);
      }
      run = data.state.run;
      show(data);
    }
  } catch {
    byId("story").textContent = "Connection to the base station lost.";
    byId("story").className = "story warn";
  } finally {
    polling = false;
  }
}

byId("power-toggle").addEventListener("click", () => act(() => post("/api/power", { station, on: powerOff.includes(station) })));
byId("pause").addEventListener("click", () => act(() => post("/api/pause", { paused: !paused })));
byId("stop").addEventListener("click", () => act(() => post("/api/stop")));
byId("reset").addEventListener("click", () => act(() => post("/api/reset")));

(async function start() {
  const reply = await fetch("/api/status");
  const status = await reply.json();
  if (status.active) station = status.active.target;
  build(status);
  poll();
  setInterval(poll, 700);
})();
