"use strict";

// "Inside the detector": the three questions SensorGuard asks about the selected station.
SG.Detector = (() => {
  const nodes = new Map([...document.querySelectorAll("[data-node]")].map((n) => [n.dataset.node, n]));
  const story = document.getElementById("det-story");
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

  function pulse() {
    if (SG.reduced || document.hidden) return;
    FLOW.forEach((name, index) => {
      nodes.get(name)?.animate(
        [{ transform: "scale(1)" }, { transform: "scale(1.025)", boxShadow: "0 0 0 2px rgba(42,120,214,.35)" }, { transform: "scale(1)" }],
        { duration: 260, delay: index * 38 },
      );
    });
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
    story.textContent = describe();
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
  return { setState, packet, trust, neighbours, link, render };
})();
