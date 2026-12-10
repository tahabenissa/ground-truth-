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
const sceneButtons = new Map();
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
  for (const button of sceneButtons.values()) button.disabled = value;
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

  showCaught(status);
  showScene(status);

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

// Which layer an incident belongs to, in the words the dashboard's "Who caught it?" card uses.
const CAUGHT_BY = {
  "rejected:forged": "the signature check (layer 1)",
  "rejected:replay": "the sequence check (layer 1)",
  rejected: "the packet checks (layer 1)",
  gap: "the hash chain (layer 1)",
  ledger_broken: "the ledger audit (layer 1)",
  "de-weighted": "the NASA POWER witness and the trust score (layers 2 and 3): weight reduced",
  quarantined: "the NASA POWER witness and the trust score (layers 2 and 3): quarantined",
};

// Only this page knows when the attack started, so the time to detect is measured here, not on the jury dashboard.
function showCaught(status) {
  const box = byId("caught");
  const result = status.caught;
  if (!result) {
    box.hidden = true;
    return;
  }
  const attack = result.attack;
  const name = status.stations[attack.target];
  const event = result.event;
  const live = status.live ? status.live[attack.target] : null;
  box.hidden = false;
  if (event) {
    const by = CAUGHT_BY[`${event.kind}:${event.detail}`] || CAUGHT_BY[event.kind] || event.kind;
    byId("caught-title").textContent = `Caught: ${attack.title} on ${name}`;
    byId("caught-text").textContent = result.day_of_attack === null
      ? `Flagged by ${by}, ${result.seconds} s after you launched it. The changed reading is dated ${event.day}.`
      : `Flagged by ${by}, on simulated day ${event.day}, day ${result.day_of_attack} of the attack (${result.seconds} s after you launched it). The attack started ${attack.onset}.`;
    box.className = "caught yes";
  } else if (attack.action === "block" && live && !live.online) {
    byId("caught-title").textContent = `Seen as silent: ${name}`;
    byId("caught-text").textContent = "No heartbeat reaches the base, so the station is gray and treated as unknown. The hash chain will show the hole once you stop the attack.";
    box.className = "caught wait";
  } else {
    const day = status.clock ? status.clock.day : null;
    const so = day && day >= attack.onset
      ? `, now day ${Math.round((Date.parse(day) - Date.parse(attack.onset)) / 86400000) + 1} of the attack` : "";
    byId("caught-title").textContent = `Not caught yet: ${attack.title} on ${name}`;
    byId("caught-text").textContent = `The attack started ${attack.onset}${so}. No layer has flagged ${name} since you launched it.`;
    box.className = "caught wait";
  }
}

// The one-click scenes: built once, then their state follows the controller.
const SCENE_HINT = {
  network: "Rocky Ford · change a packet · pauses at the first rejection",
  sensor: "Clay · signed +12 % step · pauses when Clay turns magenta",
  server: "Ashland Bottoms · rewrite saved data · pauses at LEDGER BROKEN",
};

function buildScenes(scenes) {
  const box = byId("scene-buttons");
  for (const scene of scenes || []) {
    const button = element("button", "scene", box);
    button.type = "button";
    element("b", "", button, scene.title);
    element("small", "", button, SCENE_HINT[scene.id] || "");
    button.addEventListener("click", () => runScene(scene.id));
    sceneButtons.set(scene.id, button);
  }
}

function runScene(id) {
  if (!sceneButtons.has(id)) return;
  act(async () => {
    const reply = await post("/api/scene", { scene: id });
    if (reply.scene && sceneButtons.get(id)) target = latest?.scenes?.find((s) => s.id === id)?.target || target;
  });
}

function showScene(status) {
  const scene = status.scene;
  const line = byId("scene-status");
  const running = scene && scene.state === "running";
  for (const [id, button] of sceneButtons) {
    const mine = scene && scene.id === id;
    button.className = `scene${mine ? ` ${scene.state}` : ""}`;
    if (!busy) button.disabled = Boolean(running);
  }
  if (!scene) {
    line.textContent = "Keys: 1, 2, 3 run a scene · P pause or resume · S stop the attack";
    line.className = "scene-status";
    return;
  }
  const took = scene.seconds !== null && scene.seconds !== undefined ? ` (${scene.seconds} s)` : "";
  const label = { running: "Running", caught: "Caught", timeout: "Not caught", cancelled: "Cancelled", error: "Error" }[scene.state] || scene.state;
  line.textContent = `${label}: ${scene.title} · ${scene.step}${took}`;
  line.className = `scene-status ${scene.state}`;
}

// Keys for the stage, so the presenter can keep their eyes on the jury.
document.addEventListener("keydown", (event) => {
  if (event.ctrlKey || event.altKey || event.metaKey || event.target.closest("input, textarea, select")) return;
  const scenes = { 1: "network", 2: "sensor", 3: "server" };
  if (scenes[event.key]) { event.preventDefault(); runScene(scenes[event.key]); }
  else if (event.key === "p" || event.key === "P") { event.preventDefault(); act(() => post("/api/pause", { paused: !paused })); }
  else if (event.key === "s" || event.key === "S") { event.preventDefault(); act(() => post("/api/stop")); }
});

async function refresh() {
  try {
    const reply = await fetch("/api/status");
    if (!reply.ok) throw new Error();
    const status = await reply.json();
    if (!built) { build(status); buildScenes(status.scenes); }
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
