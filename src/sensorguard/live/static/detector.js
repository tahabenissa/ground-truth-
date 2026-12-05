"use strict";

// "Inside the detector": the three questions SensorGuard asks about the selected station.
SG.Detector = (() => {
  const nodes = new Map([...document.querySelectorAll("[data-node]")].map((n) => [n.dataset.node, n]));
  const story = document.getElementById("det-story");
  const chain = document.querySelector(".chain");
  const liveChip = document.getElementById("det-live");
  const gaugeFill = document.getElementById("gauge-fill");
  const gaugeValue = document.getElementById("gauge-value");
  const whyList = document.getElementById("why-list");
  const whyVerdict = document.getElementById("why-verdict");
  const LABELS = { cusum: "Sudden shift", trend: "Slow drift", replay: "Copied days", mahalanobis: "Odd combination" };
  const DETECTORS = ["cusum", "trend", "replay", "mahalanobis"];
  const WORDS = { cusum: "a sudden shift", trend: "a slow drift", replay: "copied days", mahalanobis: "an unusual combination" };
  const FLOW = ["signature", "sequence", "chain", "cusum", "trend", "replay", "mahalanobis", "fusion", "trust", "decision"];
  const DECISION = {
    trusted: ["ok", "Use the data"],
    "de-weighted": ["warn", "Reduce its weight"],
    quarantined: ["alarm", "Block the data"],
  };
  const HOLD_MS = 4000;
  const assessments = new Map();
  const checks = new Map();
  const links = new Map();
  let failure = null;       // { slug, node, text, until }
  let clockState = null;

  function setNode(name, state, text) {
    const node = nodes.get(name);
    if (!node) return;
    node.className = `node${node.classList.contains("side") ? " side" : ""}${state ? ` ${state}` : ""}`;
    node.querySelector("em").textContent = text;
  }

  function setMeter(name, share) {
    const bar = nodes.get(name)?.querySelector(".meter i");
    if (bar) bar.style.width = `${Math.max(0, Math.min(share, 1)) * 100}%`;
  }

  // A new day was scored: the checks light up one after the other, from the packet to the decision.
  function pulse() {
    if (SG.reduced || document.hidden) return;
    SG.flash(chain, "flowing");
    FLOW.forEach((name, index) => {
      nodes.get(name)?.animate(
        [
          { transform: "translateY(0)", boxShadow: "0 0 0 0 rgba(37,99,235,0)" },
          { transform: "translateY(-2px)", boxShadow: "0 0 0 3px rgba(37,99,235,.28)", offset: 0.4 },
          { transform: "translateY(0)", boxShadow: "0 0 0 0 rgba(37,99,235,0)" },
        ],
        { duration: 420, delay: index * 55, easing: "ease-out" },
      );
    });
    SG.flash(document.getElementById("why"), "refresh");
  }

  // ------------------------------------------------------------ live chip and "why this decision"

  function clock(state) {
    clockState = state;
    showChip();
  }

  function showChip(scored) {
    if (!clockState) return;
    let text = "Waiting for sensors";
    let css = "idle";
    if (clockState.finished) { text = "Run finished · frozen"; css = "done"; }
    else if (clockState.paused) { text = "Paused"; css = "paused"; }
    else if (clockState.running) { text = scored ? `Scored ${scored}` : `Live · ${clockState.day}`; css = "live"; }
    liveChip.textContent = text;
    liveChip.className = `scan-chip ${css}`;
    if (scored) SG.flash(liveChip, "tick");
  }

  function arcPoint(value, radius) {
    const angle = Math.PI * (1 - Math.max(0, Math.min(value, 1)));
    return [60 + radius * Math.cos(angle), 64 - radius * Math.sin(angle)];
  }

  function showGauge(assessed) {
    const bands = SG.bands;
    for (const [id, key] of [["gauge-warn", "suspicious"], ["gauge-bad", "quarantine"]]) {
      const mark = document.getElementById(id);
      if (!bands) { mark.setAttribute("visibility", "hidden"); continue; }
      const [x1, y1] = arcPoint(bands[key], 41);
      const [x2, y2] = arcPoint(bands[key], 59);
      Object.entries({ x1, y1, x2, y2 }).forEach(([k, v]) => mark.setAttribute(k, v.toFixed(1)));
      mark.setAttribute("visibility", "visible");
    }
    if (!assessed) {
      gaugeFill.style.strokeDashoffset = "100";
      gaugeFill.setAttribute("class", "gauge-fill");
      gaugeValue.textContent = "–";
      delete gaugeValue.dataset.value;
      return;
    }
    gaugeFill.style.strokeDashoffset = String(100 - Math.max(0, Math.min(assessed.trust, 1)) * 100);
    gaugeFill.setAttribute("class", `gauge-fill ${(DECISION[assessed.band] || ["ok"])[0]}`);
    SG.countTo(gaugeValue, assessed.trust, (v) => v.toFixed(2));
  }

  function reasons(assessed, held) {
    const out = [];
    const slug = SG.selected;
    if (held?.node === "signature") out.push(["bad", "Integrity", "A packet was changed on the way: its signature failed, so it was rejected."]);
    else if (held?.node === "sequence") out.push(["bad", "Integrity", "An old packet was sent again: its sequence number is too low, so it was rejected."]);
    else if (held?.node === "chain") out.push(["warn", "Integrity", "Records went missing on the way: the hash chain shows the hole."]);
    else if (assessed) out.push(["ok", "Integrity", "Signed by this sensor's own key, in order, nothing missing."]);
    if (!assessed) return out;

    const meters = DETECTORS.filter((d) => assessed.meters?.[d] !== undefined)
      .map((d) => ({ d, value: assessed.meters[d], alarm: Boolean(assessed.alarms?.[d]) }))
      .sort((a, b) => b.value - a.value);
    const firing = meters.filter((m) => m.alarm);
    if (firing.length) {
      for (const m of firing) out.push(["bad", LABELS[m.d], `Fired at ${m.value.toFixed(2)}× its limit against NASA POWER.`]);
    } else if (meters.length) {
      out.push(["ok", "Detectors", `None fired. Closest: ${LABELS[meters[0].d].toLowerCase()} at ${meters[0].value.toFixed(2)}× its limit.`]);
    }
    const p = assessed.probability * 100;
    out.push([p >= 50 ? "bad" : p >= 20 ? "warn" : "ok", "Attack probability", `${p.toFixed(1)} % today (alarm from 50 %).`]);

    const bands = SG.bands;
    let trustText = `${assessed.trust.toFixed(2)}.`;
    if (bands) {
      if (assessed.band === "quarantined") trustText = `${assessed.trust.toFixed(2)}, below the quarantine limit ${bands.quarantine.toFixed(2)}.`;
      else if (assessed.band === "de-weighted") trustText = `${assessed.trust.toFixed(2)}, below the suspicious limit ${bands.suspicious.toFixed(2)}.`;
      else trustText = `${assessed.trust.toFixed(2)}, above the suspicious limit ${bands.suspicious.toFixed(2)}.`;
    }
    const [state] = DECISION[assessed.band] || ["ok"];
    out.push([state === "alarm" ? "bad" : state, "Trust", `${trustText} It falls fast and recovers slowly.`]);

    const check = checks.get(slug);
    if (check?.status === "disagree" || check?.status === "doubt") {
      out.push(["warn", "Neighbours", `${check.status === "disagree" ? "Disagree" : "Doubt"} on ${check.variable}. A separate alert: it never changes trust.`]);
    }
    if (assessed.evidence && assessed.band !== "trusted") out.push(["warn", "Main evidence", `${assessed.evidence[0].toUpperCase()}${assessed.evidence.slice(1)}.`]);
    return out;
  }

  function showWhy(assessed, held) {
    const list = reasons(assessed, held);
    showGauge(assessed);
    const key = JSON.stringify([list, held?.node, assessed?.band]);
    if (whyList.dataset.key === key) return;      // unchanged: no redraw, no flicker
    whyList.dataset.key = key;
    whyList.replaceChildren();
    if (!list.length) {
      SG.html("li", "muted", whyList, "Waiting for the first scored day.");
    }
    for (const [tone, title, text] of list) {
      const item = SG.html("li", tone, whyList);
      SG.html("b", "", item, title);
      SG.html("span", "", item, text);
    }
    const [state, word] = held?.node === "signature" || held?.node === "sequence" ? ["alarm", "Packet rejected"]
      : assessed ? DECISION[assessed.band] || ["", "–"] : ["", "–"];
    whyVerdict.textContent = word;
    whyVerdict.className = `why-verdict ${state}`;
  }

  function showPacketChecks() {
    const now = performance.now();
    const held = failure && failure.slug === SG.selected && now < failure.until ? failure : null;
    const assessed = assessments.get(SG.selected);
    const base = assessed || links.has(SG.selected) ? ["ok", "Valid"] : ["", "–"];
    setNode("signature", ...(held?.node === "signature" ? ["alarm", held.text] : base));
    if (held?.node === "signature") {
      setNode("sequence", "", "Not reached");
      setNode("chain", "", "Not reached");
      return;
    }
    setNode("sequence", ...(held?.node === "sequence" ? ["alarm", held.text] : base));
    setNode("chain", ...(held?.node === "chain" ? ["warn", held.text] : assessed ? ["ok", "Unbroken"] : ["", "–"]));
  }

  function describe() {
    const slug = SG.selected;
    const name = SG.nameOf(slug);
    const assessed = assessments.get(slug);
    const held = failure && failure.slug === slug && performance.now() < failure.until ? failure : null;
    if (held?.node === "signature") return `${name}: someone changed a packet on the network. The signature failed, so it was rejected and nothing was stored.`;
    if (held?.node === "sequence") return `${name}: someone sent an old packet again. Its sequence number is too low, so it was rejected.`;
    if (held?.node === "chain") return `${name}: records went missing on the way. The hash chain shows the hole.`;
    if (!assessed) return `${name}: waiting for the first scored day.`;
    const firing = DETECTORS.filter((d) => assessed.alarms?.[d]).map((d) => WORDS[d]);
    const check = checks.get(slug);
    const near = check?.status === "disagree" ? ` Its neighbours disagree on ${check.variable}.` : "";
    if (assessed.band === "quarantined") return `${name}: the signature is valid, but the values look wrong. Status on ${assessed.day}: quarantined. Reason: ${assessed.evidence}.${near}`;
    if (assessed.band === "de-weighted") return `${name}: the signature is valid, but the values look wrong. Status on ${assessed.day}: weight reduced. Reason: ${assessed.evidence}.${near}`;
    if (firing.length) return `${name}: the detectors see ${firing.join(" and ")} on ${assessed.day}. Trust is still high.${near}`;
    if (near) return `${name}: trusted, but a separate alert fired.${near}`;
    return `${name}: every check passed on ${assessed.day}.`;
  }

  function render() {
    const slug = SG.selected;
    document.getElementById("det-name").textContent = SG.nameOf(slug);
    showPacketChecks();
    const assessed = assessments.get(slug);
    for (const name of DETECTORS) {
      const meter = assessed?.meters?.[name];
      if (meter === undefined) {
        setNode(name, "", "–");
        setMeter(name, 0);
      } else {
        const alarm = Boolean(assessed.alarms?.[name]);
        setNode(name, alarm ? "alarm" : "ok", alarm ? `Alarm · ${meter.toFixed(2)}× limit` : `${meter.toFixed(2)}× limit`);
        setMeter(name, meter / 2);     // the mark in the middle of the bar is the limit
      }
    }
    const check = checks.get(slug);
    if (!check || check.status === "unavailable") setNode("neighbours", "", check ? "Too few to compare" : "–");
    else if (check.status === "disagree") setNode("neighbours", "alarm", `Disagree on ${check.variable}`);
    else if (check.status === "doubt") setNode("neighbours", "warn", `Doubt ${check.variable}`);
    else setNode("neighbours", "ok", `Agree · ${check.voters} voting`);

    if (assessed) {
      const [state, word] = DECISION[assessed.band] || ["", "–"];
      setNode("fusion", assessed.probability >= 0.5 ? "alarm" : "ok", `${(assessed.probability * 100).toFixed(1)} %`);
      setMeter("fusion", assessed.probability);
      setNode("trust", state, assessed.trust.toFixed(2));
      setMeter("trust", assessed.trust);
      setNode("decision", state, word);
    } else {
      for (const name of ["fusion", "trust", "decision"]) setNode(name, "", "–");
      setMeter("fusion", 0);
      setMeter("trust", 0);
    }
    const text = describe();
    if (story.textContent !== text && !SG.reduced) story.animate([{ opacity: 0.25, transform: "translateY(3px)" }, { opacity: 1, transform: "none" }], { duration: 350, easing: "ease-out" });
    story.textContent = text;
    showWhy(assessed, failure && failure.slug === slug && performance.now() < failure.until ? failure : null);
    story.className = `story ${assessed?.band === "quarantined" || failure?.slug === slug ? "bad" : assessed?.band === "de-weighted" ? "warn" : ""}`;
  }

  function setState(event) {
    assessments.clear();
    for (const [slug, value] of Object.entries(event.assessments || {})) assessments.set(slug, value);
    checks.clear();
    for (const [slug, value] of Object.entries(event.neighbours || {})) checks.set(slug, value);
    links.clear();
    for (const [slug, value] of Object.entries(event.links || {})) links.set(slug, value.reason);
    failure = null;
    render();
  }

  function packet(event) {
    if (event.station !== SG.selected) {
      if (event.decision === "reject" || event.gap) noteFailure(event);
      return;
    }
    if (event.decision === "reject" || event.gap) {
      noteFailure(event);
      render();
    }
  }

  function noteFailure(event) {
    const node = event.reason === "forged" ? "signature" : event.reason === "replay" ? "sequence" : event.gap ? "chain" : null;
    if (!node) return;
    // The record after a rejected one also shows a hole: keep the real cause on screen.
    if (node === "chain" && failure?.slug === event.station && performance.now() < failure.until && failure.node !== "chain") {
      failure.until = performance.now() + HOLD_MS;
      return;
    }
    const text = { signature: "Failed", sequence: "Too old", chain: "Records missing" }[node];
    failure = { slug: event.station, node, text, until: performance.now() + HOLD_MS };
  }

  function trust(event) {
    assessments.set(event.station, event);
    if (event.station === SG.selected) {
      render();
      pulse();
      showChip(event.day);
    }
  }

  function neighbours(event) {
    checks.set(event.station, event);
    if (event.station === SG.selected) render();
  }

  function link(event) {
    if (event.state === "attacked") links.set(event.station, event.reason);
    else links.delete(event.station);
    if (event.station === SG.selected) render();
  }

  SG.onSelect.push(render);
  setInterval(() => {
    if (failure && performance.now() >= failure.until) {
      failure = null;
      render();
    }
  }, 500);
  return { setState, packet, trust, neighbours, link, render, clock };
})();
