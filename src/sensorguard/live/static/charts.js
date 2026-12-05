"use strict";

// Curves of the selected station: what it reports, what its two witnesses expect, and its trust.
SG.Charts = (() => {
  const { svg, html } = SG;
  const VARIABLES = {
    temp_c: { label: "Temperature", unit: "°C", digits: 1 },
    rh_pct: { label: "Humidity", unit: "%", digits: 0 },
    wind_ms: { label: "Wind", unit: "m/s", digits: 1 },
    solar_mj_m2: { label: "Solar radiation", unit: "MJ/m²", digits: 1 },
  };
  const SERIES = [
    { key: "reported", label: "Sensor", css: "series-1" },
    { key: "neighbours", label: "Neighbours", css: "series-2" },
    { key: "nasa", label: "NASA POWER", css: "series-3" },
  ];
  const DAY_MS = 86400000;
  const HEIGHT = 250;
  const rows = new Map();
  let days = [];
  let bands = null;
  let run = null;
  let variable = "temp_c";
  let loading = false;

  const time = (day) => Date.parse(`${day}T00:00:00Z`);

  function niceTicks(low, high, count) {
    const raw = (high - low) / Math.max(count - 1, 1) || 1;
    const power = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].find((s) => s * power >= raw) * power;
    const out = [];
    for (let v = Math.ceil(low / step) * step; v <= high + step * 1e-6; v += step) out.push(Number(v.toFixed(6)));
    return out;
  }

  function dateTicks(first, last, width) {
    const label = (t, options) => new Date(t).toLocaleDateString("en-US", { ...options, timeZone: "UTC" });
    if (last - first <= 75 * DAY_MS) {      // a short run: a label every two weeks
      const out = [];
      for (let t = first; t <= last; t += 14 * DAY_MS) out.push({ t, text: label(t, { month: "short", day: "numeric" }) });
      return out.filter((_, i) => i % Math.max(1, Math.ceil(out.length / Math.max(Math.floor(width / 70), 1))) === 0);
    }
    return monthTicks(first, last, width).map((t) => ({ t, text: label(t, { month: "short" }) }));
  }

  function monthTicks(first, last, width) {
    const out = [];
    const d = new Date(first);
    d.setUTCDate(1);
    d.setUTCMonth(d.getUTCMonth() + 1);
    while (d.getTime() <= last) {
      out.push(d.getTime());
      d.setUTCMonth(d.getUTCMonth() + 1);
    }
    const keep = Math.max(1, Math.ceil(out.length / Math.max(Math.floor(width / 70), 1)));
    return out.filter((_, i) => i % keep === 0);
  }

  class LineChart {
    constructor(id) {
      this.element = document.getElementById(id);
      this.wrap = this.element.parentElement;
      this.tip = html("div", "tip", this.wrap);
      this.tip.hidden = true;
      this.index = null;
      this.model = null;
      this.element.addEventListener("pointermove", (event) => this.pointer(event));
      this.element.addEventListener("pointerleave", () => this.setIndex(null));
      this.element.addEventListener("blur", () => this.setIndex(null));
      this.element.addEventListener("keydown", (event) => this.keyboard(event));
    }

    keyboard(event) {
      if (!this.model?.days.length || (event.key !== "ArrowLeft" && event.key !== "ArrowRight")) return;
      event.preventDefault();
      const last = this.model.days.length - 1;
      const from = this.index === null ? last : this.index;
      this.setIndex(Math.max(0, Math.min(last, from + (event.key === "ArrowLeft" ? -1 : 1))));
    }

    pointer(event) {
      if (!this.model?.days.length || !this.scale) return;
      const box = this.element.getBoundingClientRect();
      const x = (event.clientX - box.left) * (this.scale.width / box.width);
      const when = this.scale.invert(x);
      let best = 0;
      this.model.days.forEach((day, i) => {
        if (Math.abs(time(day) - when) < Math.abs(time(this.model.days[best]) - when)) best = i;
      });
      this.setIndex(best);
    }

    setIndex(index) {
      this.index = index;
      this.drawHover();
    }

    draw(model) {
      this.model = model;
      const el = this.element;
      const width = Math.max(280, this.wrap.clientWidth);
      const compact = width < 520;
      const m = { top: 12, right: compact || !model.endLabels ? 10 : 112, bottom: 24, left: 42 };
      el.setAttribute("viewBox", `0 0 ${width} ${HEIGHT}`);
      el.setAttribute("height", HEIGHT);
      el.replaceChildren();
      if (!model.days.length) {
        svg("text", { class: "tick", x: width / 2, y: HEIGHT / 2, "text-anchor": "middle" }, el, "Waiting for the first reading");
        this.scale = null;
        this.tip.hidden = true;
        return;
      }
      const first = time(model.days[0]);
      const last = Math.max(time(model.days[model.days.length - 1]), first + 30 * DAY_MS);
      const plotW = width - m.left - m.right;
      const plotH = HEIGHT - m.top - m.bottom;
      const x = (t) => m.left + ((t - first) / (last - first)) * plotW;
      let [low, high] = model.domain || [Infinity, -Infinity];
      if (!model.domain) {
        for (const s of model.series) for (const v of s.values) if (v !== null) { low = Math.min(low, v); high = Math.max(high, v); }
        const pad = Math.max((high - low) * 0.08, 0.5);
        low -= pad;
        high += pad;
      }
      const y = (v) => m.top + plotH * (1 - (v - low) / (high - low));
      this.scale = { x, y, width, m, plotH, invert: (px) => first + ((px - m.left) / plotW) * (last - first) };

      for (const v of niceTicks(low, high, 5)) {
        svg("line", { class: "grid-line", x1: m.left, x2: width - m.right, y1: y(v), y2: y(v) }, el);
        svg("text", { class: "tick", x: m.left - 6, y: y(v) + 4, "text-anchor": "end" }, el, v);
      }
      svg("line", { class: "axis", x1: m.left, x2: width - m.right, y1: m.top + plotH, y2: m.top + plotH }, el);
      for (const tick of dateTicks(first, last, plotW)) {
        const anchor = x(tick.t) < m.left + 20 ? "start" : "middle";
        svg("text", { class: "tick", x: x(tick.t), y: HEIGHT - 6, "text-anchor": anchor }, el, tick.text);
      }
      for (const limit of model.thresholds || []) {
        svg("line", { class: `limit ${limit.css}`, x1: m.left, x2: width - m.right, y1: y(limit.value), y2: y(limit.value) }, el);
      }
      for (const s of model.series) {
        let path = "";
        let open = false;
        s.values.forEach((v, i) => {
          if (v === null) { open = false; return; }
          path += `${open ? "L" : "M"}${x(time(model.days[i])).toFixed(1)} ${y(v).toFixed(1)}`;
          open = true;
        });
        svg("path", { class: `curve ${s.css}`, d: path }, el);
      }
      for (const limit of model.thresholds || []) {     // named on the line, above the curves so it stays readable
        svg("text", { class: "limit-label", x: width - m.right - 4, y: y(limit.value) - 4, "text-anchor": "end" }, el, limit.label);
      }
      for (const i of model.marks || []) {
        const px = x(time(model.days[i]));
        const py = m.top + plotH - 2;
        svg("path", { class: "alarm-mark", d: `M${px} ${py - 9}L${px + 5} ${py}L${px - 5} ${py}Z` }, el);
      }
      if (!compact && model.endLabels) {
        const ends = model.series.map((s) => {
          let i = s.values.length - 1;
          while (i >= 0 && s.values[i] === null) i -= 1;
          return i < 0 ? null : { label: s.label, css: s.css, y: y(s.values[i]) + 4, at: i };
        }).filter(Boolean).sort((a, b) => a.y - b.y);
        ends.forEach((end, i) => { if (i && end.y - ends[i - 1].y < 15) end.y = ends[i - 1].y + 15; });
        const lastX = x(time(model.days[model.days.length - 1]));
        for (const end of ends) {       // a color mark beside each name: the labels can be pushed apart
          svg("line", { class: `curve ${end.css}`, x1: lastX + 5, x2: lastX + 16, y1: end.y - 4, y2: end.y - 4 }, el);
          svg("text", { class: "end-label", x: lastX + 20, y: end.y }, el, end.label);
        }
      }
      this.hoverLayer = svg("g", {}, el);
      this.drawHover();
    }

    drawHover() {
      if (!this.hoverLayer || !this.model || !this.scale) return;
      this.hoverLayer.replaceChildren();
      const { days: list, series } = this.model;
      if (this.index === null || this.index >= list.length) {
        this.tip.hidden = true;
        return;
      }
      const { x, y, m, plotH, width } = this.scale;
      const px = x(time(list[this.index]));
      svg("line", { class: "crosshair", x1: px, x2: px, y1: m.top, y2: m.top + plotH }, this.hoverLayer);
      this.tip.replaceChildren();
      html("b", "", this.tip, list[this.index]);
      for (const s of series) {
        const v = s.values[this.index];
        if (v !== null) svg("circle", { class: `hover-dot ${s.css}`, cx: px, cy: y(v), r: 4 }, this.hoverLayer);
        const row = html("span", "", this.tip);
        html("i", `key line ${s.css}`, row);
        row.append(`${s.label}: ${v === null ? "–" : `${v.toFixed(this.model.digits)}${this.model.unit ? ` ${this.model.unit}` : ""}`}`);
      }
      if (this.model.note) {
        const note = this.model.note(this.index);
        if (note) html("span", "", this.tip, note);
      }
      this.tip.hidden = false;
      const share = this.wrap.clientWidth / width;
      const left = px * share;
      this.tip.style.left = `${left > this.wrap.clientWidth - 200 ? left - 186 : left + 12}px`;
      this.tip.style.top = "8px";
    }
  }

  const main = new LineChart("main-chart");
  const trustChart = new LineChart("trust-chart");

  function draw() {
    const v = VARIABLES[variable];
    const list = days.map((d) => rows.get(d));
    document.getElementById("main-title").textContent = `${v.label} (${v.unit})`;
    document.getElementById("curve-name").textContent = SG.nameOf(SG.selected);
    main.draw({
      days,
      digits: v.digits,
      unit: v.unit,
      endLabels: true,
      series: SERIES.map((s) => ({ ...s, values: list.map((r) => r[s.key]?.[variable] ?? null) })),
    });
    const marks = [];
    list.forEach((r, i) => { if (r.alarm) marks.push(i); });
    trustChart.draw({
      days,
      digits: 2,
      unit: "",
      domain: [0, 1],
      series: [{ label: "Trust", css: "series-1", values: list.map((r) => r.trust ?? null) }],
      thresholds: bands ? [
        { value: bands.suspicious, label: "Suspicious", css: "limit-warn" },
        { value: bands.quarantine, label: "Quarantine", css: "limit-bad" },
      ] : [],
      marks,
      note: (i) => (list[i].alarm ? "Detector alarm" : list[i].band ? `Band: ${list[i].band}` : ""),
    });
    drawTable(list);
  }

  function drawTable(list) {
    const table = document.getElementById("curve-table");
    const v = VARIABLES[variable];
    table.replaceChildren();
    const head = html("tr", "", html("thead", "", table));
    for (const title of ["Day", `Sensor (${v.unit})`, "Neighbours", "NASA POWER", "Trust", "Band", "Alarm"]) {
      html("th", "", head, title).setAttribute("scope", "col");
    }
    const body = html("tbody", "", table);
    const number = (x, d) => (x === null || x === undefined ? "–" : x.toFixed(d));
    for (const r of list.slice(-10).reverse()) {
      const row = html("tr", "", body);
      html("td", "", row, r.day);
      for (const key of ["reported", "neighbours", "nasa"]) html("td", "num", row, number(r[key]?.[variable], v.digits));
      html("td", "num", row, number(r.trust, 2));
      html("td", "", row, r.band || "–");
      html("td", "", row, r.alarm ? "Yes" : "No");
    }
  }

  async function load() {
    const station = SG.selected;
    if (!station || loading || document.hidden) return;
    loading = true;
    try {
      // The last days are fetched again: a neighbour's reading can arrive just after the day was first drawn.
      const after = days.length ? days[Math.max(0, days.length - 4)] : "";
      const reply = await fetch(`/api/curves/${encodeURIComponent(station)}?after=${after}`);
      if (!reply.ok) return;
      const data = await reply.json();
      if (station !== SG.selected) return;
      if (run !== null && data.run !== run) {
        rows.clear();
        days = [];
        run = data.run;
        return;
      }
      run = data.run;
      bands = data.bands || bands;
      if (bands && !SG.bands) {
        SG.bands = bands;      // the trust gauge marks the same limits
        SG.Detector.render();
      }
      for (const row of data.days) rows.set(row.day, row);
      days = [...rows.keys()].sort();
      if (data.days.length || !days.length) draw();
    } catch {
      // The connection badge already shows this. The next try repairs the chart.
    } finally {
      loading = false;
    }
  }

  function reset() {
    rows.clear();
    days = [];
    draw();
    load();
  }

  const picker = document.getElementById("variable-picker");
  for (const [key, v] of Object.entries(VARIABLES)) {
    const button = html("button", "", picker, v.label);
    button.type = "button";
    button.setAttribute("aria-pressed", String(key === variable));
    button.addEventListener("click", () => {
      variable = key;
      for (const other of picker.children) other.setAttribute("aria-pressed", String(other === button));
      draw();
    });
  }

  SG.onSelect.push(reset);
  setInterval(load, 1000);
  new ResizeObserver(() => { if (SG.selected) draw(); }).observe(main.wrap);
  return { reset, LineChart };
})();
