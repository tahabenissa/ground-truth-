"use strict";

// The farm decision of the selected station, with and without SensorGuard.
SG.Farm = (() => {
  const LEVELS = ["Normal", "Dry: irrigate", "Severe drought: insurance payout"];
  const NONE = "No decision";
  const chart = new SG.Charts.LineChart("farm-chart");
  const story = document.getElementById("farm-story");
  const rows = new Map();
  let days = [];
  let run = null;
  let loading = false;

  const word = (level) => (level === null || level === undefined ? NONE : LEVELS[level]);
  const millimetres = (value) => (value === null || value === undefined ? "Balance unknown" : `Balance ${value.toFixed(0)} mm`);

  function setVerdict(id, level, detail) {
    const box = document.getElementById(id);
    box.className = `verdict${level === null || level === undefined ? "" : ` level-${level}`}`;
    box.querySelector("strong").textContent = word(level);
    box.querySelector("small").textContent = detail;
  }

  function describe(row) {
    if (!row) return ["", "Waiting for the first decision."];
    if (row.level_without === null || row.level_with === null) {
      return ["warn", "No decision today: some readings are missing from the last 30 days."];
    }
    if (row.level_without !== row.level_with) {
      return ["bad", `Without SensorGuard the farmer is told "${word(row.level_without)}". With it: "${word(row.level_with)}", because data it does not trust is replaced by its witness.`];
    }
    if (row.confidence === "DEGRADED") {
      return ["warn", `Both give "${word(row.level_with)}", but this station was not fully trusted in the last 30 days. Verify before acting.`];
    }
    return ["", `Both give "${word(row.level_with)}", from data trusted for the last 30 days.`];
  }

  function draw() {
    const list = days.map((d) => rows.get(d));
    const last = list[list.length - 1];
    document.getElementById("farm-name").textContent = SG.nameOf(SG.selected);
    setVerdict("farm-without", last?.level_without, last ? millimetres(last.balance_without) : "–");
    setVerdict("farm-with", last?.level_with, last
      ? `${millimetres(last.balance_with)} · ${last.confidence === "TRUSTED" ? "Trusted" : "Verify first"}` : "–");
    const [tone, text] = describe(last);
    story.textContent = text;
    story.className = `story ${tone}`;
    chart.draw({
      days,
      digits: 0,
      unit: "mm",
      endLabels: true,
      series: [
        { label: "Without", css: "series-2", values: list.map((r) => r.balance_without) },
        { label: "With", css: "series-1", values: list.map((r) => r.balance_with) },
        { label: "Dry limit", css: "series-dry", values: list.map((r) => r.dry) },
        { label: "Severe limit", css: "series-severe", values: list.map((r) => r.severe) },
      ],
    });
  }

  async function load() {
    const station = SG.selected;
    if (!station || loading || document.hidden) return;
    loading = true;
    try {
      const after = days.length ? days[days.length - 1] : "";
      const reply = await fetch(`/api/farm/${encodeURIComponent(station)}?after=${after}`);
      if (!reply.ok) return;
      const data = await reply.json();
      if (station !== SG.selected) return;
      if (run !== null && data.run !== run) {
        rows.clear();
        days = [];
        run = data.run;
        draw();
        return;
      }
      run = data.run;
      if (!data.days.length) return;
      for (const row of data.days) rows.set(row.day, row);
      days = [...rows.keys()].sort();
      draw();
    } catch {
      // The connection badge already shows this. The next try repairs the panel.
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

  SG.onSelect.push(reset);
  setInterval(load, 1000);
  new ResizeObserver(() => { if (SG.selected) draw(); }).observe(chart.wrap);
  return { reset };
})();
