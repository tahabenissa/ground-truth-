"use strict";

const SVG_NS = "http://www.w3.org/2000/svg";
const MAP = { width: 560, height: 500, left: 86, top: 40, pixelsPerDegree: 730 };
// Close stations get their labels on opposite sides so they stay readable.
const LABELS = {
  manhattan: { dx: -16, dy: 8, anchor: "end" },
  "rocky-ford": { dx: 16, dy: -4, anchor: "start" },
  ashland: { dx: 16, dy: 6, anchor: "start" },
  "rock-springs": { dx: 16, dy: 6, anchor: "start" },
  clay: { dx: 16, dy: 6, anchor: "start" },
};

const stations = new Map();
const latest = new Map();
const neighbourChecks = new Map();
const links = new Map();
const views = new Map();
let clockOffset = 0;

const byId = (id) => document.getElementById(id);

function svg(name, attributes, parent) {
  const element = document.createElementNS(SVG_NS, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  parent.appendChild(element);
  return element;
}

function html(name, className, parent, text) {
  const element = document.createElement(name);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  parent.appendChild(element);
  return element;
}

function buildViews(list) {
  const map = byId("map");
  const rows = byId("stations");
  map.replaceChildren();
  rows.replaceChildren();
  views.clear();

  const north = Math.max(...list.map((s) => s.latitude));
  const west = Math.min(...list.map((s) => s.longitude));
  const shrink = Math.cos((39.2 * Math.PI) / 180);
  for (let x = 60; x < MAP.width; x += 110) svg("line", { class: "grid", x1: x, x2: x, y1: 10, y2: MAP.height - 10 }, map);
  for (let y = 40; y < MAP.height; y += 110) svg("line", { class: "grid", x1: 10, x2: MAP.width - 10, y1: y, y2: y }, map);

  for (const station of list) {
    const x = MAP.left + (station.longitude - west) * shrink * MAP.pixelsPerDegree;
    const y = MAP.top + (north - station.latitude) * MAP.pixelsPerDegree;
    const label = LABELS[station.station] || LABELS.clay;
    const group = svg("g", {}, map);
    svg("circle", { class: "halo", cx: x, cy: y, r: 11 }, group);
    svg("circle", { class: "dot", cx: x, cy: y, r: 7 }, group);
    const name = svg("text", { x: x + label.dx, y: y + label.dy, "text-anchor": label.anchor }, group);
    name.textContent = station.name;
    const stateText = svg("text", { class: "state", x: x + label.dx, y: y + label.dy + 16, "text-anchor": label.anchor }, group);

    const row = html("li", "", rows);
    html("span", "light", row).setAttribute("aria-hidden", "true");
    const who = html("div", "who", row);
    html("b", "", who, station.name);
    const detail = html("small", "", who);
    const reading = html("small", "reading", who);
    const neighbours = html("small", "neighbours", who);
    const link = html("small", "link-alert", who);
    const badge = html("span", "badge", row);
    views.set(station.station, { group, stateText, row, detail, reading, neighbours, link, badge });
    SG.names.set(station.station, station.name);
    group.addEventListener("click", () => chooseStation(station.station));
    row.tabIndex = 0;
    row.setAttribute("role", "button");
    row.setAttribute("aria-label", `Show details of ${station.name}`);
    row.addEventListener("click", () => chooseStation(station.station));
    row.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        chooseStation(station.station);
      }
    });
  }
}

// Choosing a station by hand stops the automatic jump to the next alert.
function chooseStation(slug) {
  SG.follow = false;
  byId("follow").checked = false;
  SG.select(slug);
}

function elapsed(since) {
  const seconds = Math.max(0, Math.floor(Date.now() / 1000 + clockOffset - since));
  if (seconds < 60) return `${seconds} s`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ${seconds % 60} s`;
  return `${Math.floor(seconds / 3600)} h ${Math.floor((seconds % 3600) / 60)} min`;
}

function describe(station) {
  if (station.online) return station.since ? `Online for ${elapsed(station.since)}` : "Online";
  if (station.reason === "never_seen") return "Not started";
  if (station.reason === "goodbye") return `Stopped ${elapsed(station.since)} ago`;
  return `Silent for ${elapsed(station.since)}`;
}

function value(number, digits, unit) {
  return number === null || number === undefined ? `– ${unit}` : `${number.toFixed(digits)} ${unit}`;
}

function describeReading(reading) {
  if (!reading) return "No reading yet";
  const v = reading.values;
  return `${reading.day}: ${value(v.temp_c, 1, "°C")} · ${value(v.rh_pct, 0, "%")} · ${value(v.precip_mm, 1, "mm")}`;
}

function showClock(clock) {
  byId("sim-day").textContent = clock.day;
  byId("clock-state").textContent = clock.finished ? "run finished" : clock.running
    ? `running, ${clock.days_per_second} day/s` : "paused, no sensor online";
}

function showLedger(ledger) {
  const element = byId("ledger");
  if (ledger.ok) {
    element.textContent = `Ledger intact · ${ledger.entries.toLocaleString("en-US")} signed readings`;
    element.className = "ledger intact";
  } else {
    const where = ledger.station ? ` (${ledger.station}, ${ledger.day})` : "";
    element.textContent = `LEDGER BROKEN at entry #${ledger.first_broken}${where}: stored data was changed`;
    element.className = "ledger broken";
  }
}

// Alive or not comes from the heartbeat. Trusted or not comes from the detectors.
const BANDS = {
  trusted: { css: "online", badge: "TRUSTED", word: "trusted" },
  "de-weighted": { css: "suspicious", badge: "SUSPICIOUS", word: "suspicious" },
  quarantined: { css: "quarantined", badge: "QUARANTINED", word: "quarantined" },
};

function look(station) {
  if (!station.online) {
    const red = station.band === "quarantined" ? " was-quarantined" : "";
    return { css: `offline${red}`, badge: "OFFLINE", word: red ? "offline, quarantined" : "offline" };
  }
  return BANDS[station.band] || { css: "online", badge: "ONLINE", word: "online" };
}

function describeTrust(station) {
  if (station.trust === null || station.trust === undefined) return describe(station);
  return `${describe(station)} · trust ${station.trust.toFixed(2)}`;
}

// A separate alert: it explains what the neighbours see, and never changes the color above.
function describeNeighbours(station) {
  const check = neighbourChecks.get(station.station);
  if (!station.online || !check) return { text: "", css: "neighbours" };
  const voting = `${check.voters} voting`;
  let text = `Neighbours agree (${voting})`;
  let css = "neighbours agree";
  if (check.status === "unavailable") {
    text = "Too few neighbours to compare";
    css = "neighbours";
  } else if (check.status === "doubt") {
    text = `Neighbours doubt its ${check.variable} (${voting})`;
    css = "neighbours doubt";
  } else if (check.status === "disagree") {
    text = `Neighbours disagree on ${check.variable} (${voting})`;
    css = "neighbours disagree";
  }
  if (check.rain_alarm) {
    text += " · Rain gauge dry while neighbours got rain";
    css = "neighbours disagree";
  }
  return { text, css };
}

const LINK_TEXT = {
  forged: "Link under attack: changed packet rejected, signature failed",
  replay: "Link under attack: old packet rejected, sequence too low",
  gap: "Link attacked: records went missing on the way",
};

function render() {
  let online = 0;
  for (const station of stations.values()) {
    const view = views.get(station.station);
    if (!view) continue;
    const shown = look(station);
    if (station.online) online += 1;
    const chosen = station.station === SG.selected ? " selected" : "";
    view.group.setAttribute("class", `${shown.css}${chosen}`);
    view.row.className = `${shown.css}${chosen}`;
    view.badge.textContent = shown.badge;
    view.stateText.textContent = shown.word;
    view.detail.textContent = describeTrust(station);
    view.reading.textContent = describeReading(latest.get(station.station));
    const neighbours = describeNeighbours(station);
    view.neighbours.textContent = neighbours.text;
    view.neighbours.className = neighbours.css;
    view.link.textContent = LINK_TEXT[links.get(station.station)] || "";
  }
  byId("online-count").textContent = online;
  SG.Traffic.showStations([...stations.values()]);
  SG.Traffic.showLinks(links);
}

function showRecords(records) {
  byId("accepted-count").textContent = records.accepted.toLocaleString("en-US");
  byId("rejected-count").textContent = records.rejected.toLocaleString("en-US");
}

function setConnection(text, className) {
  const element = byId("connection");
  element.textContent = text;
  element.className = `connection ${className}`;
}

function connect() {
  const source = new EventSource("/events");
  source.onopen = () => setConnection("Live", "live");
  source.onerror = () => setConnection("Reconnecting…", "lost");
  source.onmessage = (message) => {
    const event = JSON.parse(message.data);
    if (event.type === "packet") {      // many per second: only the views that show packets are updated
      SG.Traffic.packet(event);
      SG.Detector.packet(event);
      return;
    }
    if (event.type === "incident") {
      SG.Feed.add(event);
      return;
    }
    if (event.type === "state") {
      clockOffset = event.server_time - Date.now() / 1000;
      stations.clear();
      for (const station of event.stations) stations.set(station.station, station);
      latest.clear();
      for (const [slug, reading] of Object.entries(event.latest)) latest.set(slug, reading);
      neighbourChecks.clear();
      for (const [slug, check] of Object.entries(event.neighbours || {})) neighbourChecks.set(slug, check);
      links.clear();
      for (const [slug, link] of Object.entries(event.links || {})) links.set(slug, link.reason);
      buildViews(event.stations);
      showRecords(event.records);
      showClock(event.clock);
      showLedger(event.ledger);
      SG.Traffic.build(event.stations);
      const newRun = SG.run !== undefined && SG.run !== event.run;
      SG.run = event.run;
      if (newRun) SG.Traffic.reset();
      SG.Feed.load(event.events);
      SG.select(SG.selected || "clay");
      SG.Detector.setState(event);
      if (newRun) SG.Charts.reset();
    } else if (event.type === "station") {
      stations.set(event.station, event);
    } else if (event.type === "record") {
      showRecords(event);
    } else if (event.type === "reading") {
      latest.set(event.station, event);
    } else if (event.type === "trust") {
      const station = stations.get(event.station);
      if (station) stations.set(event.station, { ...station, trust: event.trust, band: event.band });
      SG.Detector.trust(event);
    } else if (event.type === "link") {
      if (event.state === "attacked") links.set(event.station, event.reason);
      else links.delete(event.station);
      SG.Detector.link(event);
    } else if (event.type === "neighbours") {
      neighbourChecks.set(event.station, event);
      SG.Detector.neighbours(event);
    } else if (event.type === "clock") {
      showClock(event);
    } else if (event.type === "ledger") {
      showLedger(event);
    }
    render();
  };
}

SG.onSelect.push(render);
byId("follow").addEventListener("change", (event) => { SG.follow = event.target.checked; });
connect();
setInterval(render, 1000);
