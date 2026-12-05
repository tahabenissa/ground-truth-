"use strict";

const GROUPS = [
  ["P2", "I am in the middle (network)"],
  ["P1", "I hacked the sensor"],
  ["P3", "I broke into the server"],
];
const BANDS = { trusted: "Trusted", "de-weighted": "Suspicious", quarantined: "Quarantined" };
const byId = (id) => document.getElementById(id);
const launchButtons = new Map();
const cards = new Map();
const sensorButtons = new Map();
const powerButtons = new Map();
let powerOff = [];
let built = false;
let busy = false;
let target = null;
let latest = null;
let paused = false;

function element(name, className, parent, text) {
  const node = document.createElement(name);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  parent.appendChild(node);
  return node;
}

async function post(path, body) {
  const reply = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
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
  refresh();
}

function setDisabled(value) {
  byId("stop").disabled = value;
  byId("pause").disabled = value;
  byId("reset").disabled = value;
  for (const button of launchButtons.values()) button.disabled = value;
  for (const button of powerButtons.values()) button.disabled = value;
}

function choose(slug) {
  target = slug;
  if (latest) show(latest);
}

function build(status) {
  const picker = byId("sensors");
  for (const [slug, name] of Object.entries(status.stations)) {
    const button = element("button", "sensor", picker);
    button.type = "button";
    element("i", "light", button);
    const words = element("span", "", button);
    element("b", "", words, name);
    const state = element("small", "", words);
    button.addEventListener("click", () => choose(slug));
    sensorButtons.set(slug, { button, state });

    const power = element("button", "switch", byId("power"));
    power.type = "button";
    power.addEventListener("click", () => act(() => post("/api/power", { station: slug, on: powerOff.includes(slug) })));
    powerButtons.set(slug, { button: power, name });
  }
  target = status.active ? status.active.target : "clay";

  const main = byId("groups");
  for (const [position, title] of GROUPS) {
    element("h3", "", main, title);
    const grid = element("div", "cards", main);
    for (const preset of status.presets.filter((p) => p.position === position)) {
      const card = element("article", "card", grid);
      element("b", "", card, preset.title);
      const tag = element("span", "tag", card);
      element("p", "", card, preset.detail);
      element("p", "expect", card, preset.expect);
      const button = element("button", "launch", card, "LAUNCH");
      button.type = "button";
      button.addEventListener("click", () => act(() => post("/api/launch", { preset: preset.id, target })));
      launchButtons.set(preset.id, button);
      cards.set(preset.id, { card, tag, preset });
    }
  }
  built = true;
}

function describeSensor(live) {
  if (!live) return "No data";
  if (!live.online) return "Offline";
  const band = BANDS[live.band] || "Online";
  return live.trust === null || live.trust === undefined ? band : `${band} · trust ${live.trust.toFixed(2)}`;
}

function sensorClass(live) {
  if (!live || !live.online) return "offline";
  return live.band === "quarantined" ? "red" : live.band === "de-weighted" ? "orange" : "green";
}

function show(status) {
  latest = status;
  byId("day").textContent = status.clock
    ? `${status.clock.day} · ${status.clock.paused ? "paused by you" : status.clock.running ? "running" : "paused"}`
    : "Base station not reachable";
  paused = Boolean(status.clock && status.clock.paused);
  byId("pause").textContent = paused ? "Resume days" : "Pause days";
  byId("pause").className = paused ? "paused" : "";
  const running = byId("running");
  if (status.active) {
    const name = status.stations[status.active.target];
    const note = status.active.rehearsed ? "" : " (not the recommended sensor)";
    running.textContent = `Running: ${status.active.title} on ${name}, from ${status.active.onset}${note}`;
    running.className = "running on";
  } else {
    running.textContent = "No attack running";
    running.className = "running";
  }

  powerOff = status.power_off || [];
  for (const [slug, { button, name }] of powerButtons) {
    const off = powerOff.includes(slug);
    const live = status.live ? status.live[slug] : null;
    // Switched on but silent: its container is not running, so the switch cannot bring it back.
    const silent = !off && live && !live.online;
    button.textContent = off ? `${name}: OFF, switch on` : silent ? `${name}: ON, but no signal` : `${name}: ON, switch off`;
    button.className = `switch ${off ? "off" : silent ? "silent" : "on"}`;
    button.setAttribute("aria-pressed", String(!off));
    button.title = silent ? "Start its container: docker compose up -d sensor-" + slug : "";
  }

  const targetName = status.stations[target];
  byId("target-name").textContent = targetName;
  for (const [slug, { button, state }] of sensorButtons) {
    const live = status.live ? status.live[slug] : null;
    state.textContent = describeSensor(live);
    button.className = `sensor ${sensorClass(live)}${slug === target ? " chosen" : ""}`;
    button.setAttribute("aria-pressed", String(slug === target));
  }
  for (const [id, { card, tag, preset }] of cards) {
    const active = status.active && status.active.preset === id && status.active.target === target;
    card.className = active ? "card active" : "card";
    const recommended = preset.target === target;
    tag.textContent = recommended ? "Recommended sensor" : `Recommended: ${status.stations[preset.target]}`;
    tag.className = recommended ? "tag good" : "tag";
    const button = launchButtons.get(id);
    button.textContent = `LAUNCH ON ${targetName.toUpperCase()}`;
    button.setAttribute("aria-label", `Launch ${preset.title} on ${targetName}`);
  }
}

async function refresh() {
  try {
    const reply = await fetch("/api/status");
    if (!reply.ok) throw new Error();
    const status = await reply.json();
    if (!built) build(status);
    show(status);
  } catch {
    byId("day").textContent = "Connection lost";
  }
}

byId("pause").addEventListener("click", () => act(() => post("/api/pause", { paused: !paused })));
byId("stop").addEventListener("click", () => act(() => post("/api/stop")));
byId("reset").addEventListener("click", () => act(() => post("/api/reset")));
refresh();
setInterval(refresh, 1000);
