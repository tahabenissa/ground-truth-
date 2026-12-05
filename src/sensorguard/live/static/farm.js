"use strict";

// The irrigation advisory of the selected station, computed from the data SensorGuard trusts.
SG.Farm = (() => {
  const LEVELS = ["Normal", "Dry: irrigate", "Severe drought: insurance payout"];
  const NONE = "No advisory";
  const chart = new SG.Charts.LineChart("farm-chart");
  const story = document.getElementById("farm-story");
  const rows = new Map();
  let days = [];
  let run = null;
  let loading = false;

  const word = (level) => (level === null || level === undefined ? NONE : LEVELS[level]);
  const millimetres = (value) => (value === null || value === undefined ? "Balance unknown" : `Balance ${value.toFixed(0)} mm`);

  function setVerdict(level, detail) {
    const box = document.getElementById("farm-advice");
    const changed = box.dataset.level !== undefined && box.dataset.level !== String(level);
    box.dataset.level = String(level);
    box.className = `verdict${level === null || level === undefined ? "" : ` level-${level}`}`;
    box.querySelector("strong").textContent = word(level);
    box.querySelector("small").textContent = detail;
    if (changed) SG.flash(box, "pop");
  }

  function describe(row) {
    if (!row) return ["", "Waiting for the first decision."];
    if (row.level_with === null || row.level_with === undefined) {
      return ["warn", "No advisory today: readings are missing from the last 30 days."];
    }
    if (row.confidence === "DEGRADED") {
      return ["warn", "This station was not fully trusted in the last 30 days. Untrusted days were replaced by the witness estimate. Verify in the field before acting."];
    }
    return ["", "Based on 30 days of trusted readings."];
  }

  function draw() {
    const list = days.map((d) => rows.get(d));
    const last = list[list.length - 1];
    document.getElementById("farm-name").textContent = SG.nameOf(SG.selected);
    setVerdict(last?.level_with, last
      ? `${millimetres(last.balance_with)} · ${last.confidence === "TRUSTED" ? "Data trusted" : "Verify first"}` : "–");
    const [tone, text] = describe(last);
    story.textContent = text;
    story.className = `story ${tone}`;
    chart.draw({
      days,
      digits: 0,
      unit: "mm",
      endLabels: true,
      series: [
        { label: "Balance", css: "series-1", values: list.map((r) => r.balance_with) },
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
