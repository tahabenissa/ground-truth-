"use strict";

// Live traffic: packets moving through the network, packets per second, and the latest verdicts.
SG.Traffic = (() => {
  const { svg, html } = SG;
  const LINK = { x: 350, y: 170 };
  const VERIFIER = { x: 530, y: 170 };
  const BASE = { x: 680, y: 170 };
  const SENSOR_X = 182;
  const PROBLEM_MS = 15000;     // a rejected packet stays at the top of the table this long
  const TRAVEL_MS = 900;
  const MAX_DOTS = 70;
  const SECONDS = 60;
  const ROWS = 7;

  const flow = document.getElementById("flow");
  const chart = document.getElementById("packets-chart");
  const chartWrap = chart.parentElement;
  const tip = html("div", "tip", chartWrap);
  tip.hidden = true;
  const nodes = new Map();
  const dots = [];
  const latest = [];
  let bins = [];
  let problems = [];
  let dotLayer = null;
  let topLayer = null;
  let verifierBox = null;
  let linkBox = null;
  let linkText = null;
  let frame = null;
  let rowsDue = false;
  let hover = null;

  const VERDICT = {
    ok: "Accepted",
    forged: "Rejected: signature failed",
    replay: "Rejected: old sequence",
    gap: "Accepted, records missing",
    duplicate_day: "Rejected: day already stored",
    malformed: "Rejected: broken packet",
  };

  function verdictText(packet) {
    if (packet.gap) return VERDICT.gap;
    if (packet.decision === "reject") return VERDICT[packet.reason] || `Rejected: ${packet.reason}`;
    return VERDICT[packet.reason] || "Accepted";
  }

  function build(stations) {
    flow.replaceChildren();
    nodes.clear();
    dots.length = 0;
    const gap = 252 / Math.max(stations.length - 1, 1);
    svg("line", { class: "wire trunk", x1: LINK.x, y1: LINK.y, x2: BASE.x, y2: BASE.y }, flow);
    stations.forEach((station, index) => {
      const y = 44 + index * gap;
      const wire = svg("line", { class: "wire", x1: SENSOR_X, y1: y, x2: LINK.x, y2: LINK.y }, flow);
      const group = svg("g", { class: "sensor-node", tabindex: "0", role: "button", "aria-label": `Show ${station.name}` }, flow);
      svg("rect", { class: "hit", x: 0, y: y - 20, width: SENSOR_X + 18, height: 40 }, group);
      svg("text", { class: "node-label", x: SENSOR_X - 16, y: y + 5, "text-anchor": "end" }, group, station.name);
      const dot = svg("circle", { class: "sensor-dot", cx: SENSOR_X, cy: y, r: 9 }, group);
      group.addEventListener("click", () => SG.select(station.station));
      group.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") { event.preventDefault(); SG.select(station.station); }
      });
      nodes.set(station.station, { y, wire, dot, group });
    });
    dotLayer = svg("g", {}, flow);      // under the boxes, so packets never cover their names
    linkBox = svg("rect", { class: "box", x: LINK.x - 54, y: LINK.y - 30, width: 108, height: 60, rx: 8 }, flow);
    svg("text", { class: "box-label", x: LINK.x, y: LINK.y - 3, "text-anchor": "middle" }, flow, "Network");
    linkText = svg("text", { class: "box-note", x: LINK.x, y: LINK.y + 15, "text-anchor": "middle" }, flow, "link");
    verifierBox = svg("rect", { class: "box", x: VERIFIER.x - 52, y: VERIFIER.y - 30, width: 104, height: 60, rx: 8 }, flow);
    svg("text", { class: "box-label", x: VERIFIER.x, y: VERIFIER.y - 3, "text-anchor": "middle" }, flow, "Verifier");
    svg("text", { class: "box-note", x: VERIFIER.x, y: VERIFIER.y + 15, "text-anchor": "middle" }, flow, "checks packets");
    svg("rect", { class: "box base", x: BASE.x - 54, y: BASE.y - 34, width: 108, height: 68, rx: 8 }, flow);
    svg("text", { class: "box-label light", x: BASE.x, y: BASE.y - 3, "text-anchor": "middle" }, flow, "Base");
    svg("text", { class: "box-note light", x: BASE.x, y: BASE.y + 15, "text-anchor": "middle" }, flow, "station");
    topLayer = svg("g", {}, flow);
  }

  function showStations(stations) {
    for (const station of stations) {
      const node = nodes.get(station.station);
      if (!node) continue;
      const state = !station.online ? "offline" : station.band === "quarantined" ? "quarantined"
        : station.band === "de-weighted" ? "suspicious" : "online";
      node.dot.setAttribute("class", `sensor-dot ${state}`);
      node.group.setAttribute("class", `sensor-node${station.station === SG.selected ? " selected" : ""}`);
    }
  }

  function showLinks(links) {
    let attacked = false;
    for (const [slug, node] of nodes) {
      const on = links.has(slug);
      attacked = attacked || on;
      node.wire.setAttribute("class", on ? "wire attacked" : "wire");
    }
    if (linkBox) {
      linkBox.setAttribute("class", attacked ? "box attacked" : "box");
      linkText.textContent = attacked ? "under attack" : "link";
      linkText.setAttribute("class", attacked ? "box-note alert" : "box-note");
    }
  }

  function position(path, t) {
    const lengths = path.slice(1).map((p, i) => Math.hypot(p.x - path[i].x, p.y - path[i].y));
    let left = t * lengths.reduce((a, b) => a + b, 0);
    for (let i = 0; i < lengths.length; i += 1) {
      if (left <= lengths[i]) {
        const f = lengths[i] ? left / lengths[i] : 0;
        return { x: path[i].x + (path[i + 1].x - path[i].x) * f, y: path[i].y + (path[i + 1].y - path[i].y) * f };
      }
      left -= lengths[i];
    }
    return path[path.length - 1];
  }

  function spawn(packet) {
    const node = nodes.get(packet.station);
    if (!node || !dotLayer || SG.reduced || document.hidden || dots.length >= MAX_DOTS) return;
    const rejected = packet.decision === "reject";
    const start = { x: SENSOR_X, y: node.y };
    const path = rejected ? [start, LINK, { x: VERIFIER.x - 52, y: VERIFIER.y }] : [start, LINK, VERIFIER, BASE];
    const element = rejected
      ? svg("rect", { class: "packet rejected", width: 11, height: 11, rx: 2 }, dotLayer)
      : svg("circle", { class: `packet ${packet.kind}`, r: packet.kind === "reading" ? 5 : 3 }, dotLayer);
    dots.push({ element, path, rejected, began: performance.now(), reason: packet.reason });
    if (frame === null) frame = requestAnimationFrame(animate);
  }

  function burst(reason) {
    const text = svg("text", { class: "burst", x: VERIFIER.x, y: VERIFIER.y - 42, "text-anchor": "middle" }, topLayer,
      reason === "forged" ? "signature failed" : reason === "replay" ? "old sequence" : "rejected");
    text.animate([{ opacity: 1 }, { opacity: 1, offset: 0.6 }, { opacity: 0 }], { duration: 1500 }).onfinish = () => text.remove();
    verifierBox.animate([{ fill: "#fbd9d5" }, { fill: "#ffffff" }], { duration: 900 });
  }

  function animate(now) {
    for (let i = dots.length - 1; i >= 0; i -= 1) {
      const dot = dots[i];
      const t = Math.min((now - dot.began) / TRAVEL_MS, 1);
      const at = position(dot.path, t);
      if (dot.rejected) {
        dot.element.setAttribute("x", at.x - 5.5);
        dot.element.setAttribute("y", at.y - 5.5);
        dot.element.setAttribute("transform", `rotate(45 ${at.x} ${at.y})`);
      } else {
        dot.element.setAttribute("cx", at.x);
        dot.element.setAttribute("cy", at.y);
      }
      if (t >= 1) {
        dot.element.remove();
        dots.splice(i, 1);
        if (dot.rejected) burst(dot.reason);
      }
    }
    frame = dots.length ? requestAnimationFrame(animate) : null;
  }

  // ------------------------------------------------------------ packets per second

  function bin(second) {
    let last = bins[bins.length - 1];
    if (!last || last.second !== second) {
      last = { second, heartbeat: 0, reading: 0, rejected: 0, bytes: 0 };
      bins.push(last);
      bins = bins.filter((b) => b.second > second - SECONDS);
    }
    return last;
  }

  function niceMax(value) {
    if (value <= 5) return 5;
    const power = 10 ** Math.floor(Math.log10(value));
    const step = [1, 2, 3, 4, 6, 8, 10].find((s) => s * power >= value);     // half of it is still a whole number
    return step * power;
  }

  function drawChart() {
    const now = Math.floor(Date.now() / 1000);
    const series = [];
    const known = new Map(bins.map((b) => [b.second, b]));
    const empty = (s) => ({ second: s, heartbeat: 0, reading: 0, rejected: 0, bytes: 0 });
    for (let s = now - SECONDS + 1; s <= now; s += 1) series.push(known.get(s) || empty(s));
    const total = (b) => b.heartbeat + b.reading + b.rejected;

    const finished = known.get(now - 1) || empty(now - 1);
    document.getElementById("rate-packets").textContent = total(finished);
    document.getElementById("rate-bytes").textContent = finished.bytes >= 1000 ? `${(finished.bytes / 1000).toFixed(1)} kB` : `${finished.bytes} B`;

    const width = Math.max(260, chartWrap.clientWidth);
    const height = 130;
    const m = { top: 8, right: 4, bottom: 20, left: 30 };
    const plotW = width - m.left - m.right;
    const plotH = height - m.top - m.bottom;
    const top = niceMax(Math.max(...series.map(total)));
    const y = (v) => m.top + plotH * (1 - v / top);
    const barW = plotW / SECONDS;
    chart.setAttribute("viewBox", `0 0 ${width} ${height}`);
    chart.setAttribute("height", height);
    chart.replaceChildren();
    for (const v of [0, top / 2, top]) {
      svg("line", { class: v === 0 ? "axis" : "grid-line", x1: m.left, x2: width - m.right, y1: y(v), y2: y(v) }, chart);
      svg("text", { class: "tick", x: m.left - 6, y: y(v) + 4, "text-anchor": "end" }, chart, Number.isInteger(v) ? v : v.toFixed(1));
    }
    svg("text", { class: "tick", x: m.left, y: height - 5 }, chart, "60 s ago");
    svg("text", { class: "tick", x: width - m.right, y: height - 5, "text-anchor": "end" }, chart, "now");
    series.forEach((b, i) => {
      const x = m.left + i * barW + 0.5;
      const w = Math.max(barW - 1.5, 1.5);
      // Stacked from the bottom: heartbeats, then readings, then rejected packets, with a 1.5 px gap between them.
      let below = 0;
      for (const [count, css] of [[b.heartbeat, "heartbeat"], [b.reading, "accepted"], [b.rejected, "rejected"]]) {
        if (!count) continue;
        const gap = below ? 1.5 : 0;
        const height = Math.max(y(0) - y(count) - gap, 1);
        svg("rect", { class: `bar ${css}`, x, y: y(below) - gap - height, width: w, height, rx: 1 }, chart);
        below += count;
      }
    });
    if (hover !== null && series[hover]) {
      const b = series[hover];
      const x = m.left + (hover + 0.5) * barW;
      svg("line", { class: "crosshair", x1: x, x2: x, y1: m.top, y2: y(0) }, chart);
      tip.textContent = `${SECONDS - 1 - hover} s ago: ${b.reading} readings, ${b.heartbeat} heartbeats, ${b.rejected} rejected`;
      tip.hidden = false;
      tip.style.left = `${Math.min(x, width - 190)}px`;
      tip.style.top = "2px";
    } else {
      tip.hidden = true;
    }
  }

  function pointAt(event) {
    const box = chart.getBoundingClientRect();
    const left = 30 * (box.width / Math.max(chart.viewBox.baseVal.width, 1));
    const share = (event.clientX - box.left - left) / Math.max(box.width - left - 4, 1);
    hover = Math.max(0, Math.min(SECONDS - 1, Math.floor(share * SECONDS)));
    drawChart();
  }

  chart.addEventListener("pointermove", pointAt);
  chart.addEventListener("pointerleave", () => { hover = null; drawChart(); });
  chart.addEventListener("blur", () => { hover = null; drawChart(); });
  chart.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    hover = Math.max(0, Math.min(SECONDS - 1, (hover === null ? SECONDS - 1 : hover) + (event.key === "ArrowLeft" ? -1 : 1)));
    drawChart();
  });

  // ------------------------------------------------------------ latest packets

  function drawRows() {
    rowsDue = false;
    const body = document.getElementById("packet-rows");
    body.replaceChildren();
    const now = performance.now();
    problems = problems.filter((p) => now - p.seen < PROBLEM_MS);
    const pinned = problems.map((p) => p.packet).slice(0, 3);
    for (const packet of [...pinned, ...latest.filter((p) => !pinned.includes(p))].slice(0, ROWS)) {
      const row = html("tr", packet.decision === "reject" ? "bad" : packet.gap ? "warn" : "", body);
      html("td", "", row, SG.nameOf(packet.station));
      html("td", "", row, packet.kind);
      html("td", "num", row, packet.seq ?? "–");
      html("td", "", row, verdictText(packet));
    }
  }

  function packet(event) {
    const record = bin(Math.floor(Date.now() / 1000));
    if (event.decision === "reject") record.rejected += 1;
    else if (event.kind === "heartbeat") record.heartbeat += 1;
    else record.reading += 1;
    record.bytes += event.bytes || 0;
    // Heartbeats are constant: readings and problems are what is worth reading in the table.
    if (event.kind !== "heartbeat" || event.decision !== "accept" || event.gap) {
      latest.unshift(event);
      latest.length = Math.min(latest.length, ROWS);
      if (event.decision === "reject" || event.gap) problems.unshift({ packet: event, seen: performance.now() });
      if (!rowsDue) {
        rowsDue = true;
        setTimeout(drawRows, 250);
      }
    }
    spawn(event);
  }

  function reset() {
    bins = [];
    latest.length = 0;
    problems = [];
    drawRows();
  }

  setInterval(drawChart, 1000);
  drawChart();
  return { build, showStations, showLinks, packet, reset };
})();
