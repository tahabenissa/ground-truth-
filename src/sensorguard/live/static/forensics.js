"use strict";

// "Who caught it?": when the presenter pauses the days, one card sums up the case on the map.
// It is built only from what the base station saw (incidents, trust, presence, ledger). The defence is never told
// what the attacker did, so the card says when the defence first noticed, not when the attack started.
SG.Forensics = (() => {
  const card = document.getElementById("case");
  const CAUGHT = new Set(["rejected", "gap", "ledger_broken", "de-weighted", "quarantined"]);
  const SIDE = new Set(["neighbours", "rain"]);
  const DETECTORS = ["cusum", "trend", "replay", "mahalanobis"];
  const LABELS = { cusum: "Sudden shift (CUSUM)", trend: "Slow drift", replay: "Copied days", mahalanobis: "Odd combination" };
  const MAX_INCIDENTS = 4000;
  // Rain gauges are compared only between close stations (detect/rain_check.py); Clay and Rock Springs are too far.
  const RAIN_PAIRS = { manhattan: ["rocky-ford", "ashland"], "rocky-ford": ["manhattan", "ashland"], ashland: ["manhattan", "rocky-ford"] };
  const STATUS_WORD = { agree: "Agree", doubt: "Doubt", disagree: "Disagree", unavailable: "Too few to compare" };

  let incidents = [];            // this run, oldest first
  const ids = new Set();
  const assessments = new Map();
  const presence = new Map();
  const neighbourChecks = new Map();
  let ledger = null;
  let clock = null;
  let paused = false;
  let since = 0;                 // server time of the last resume: a pause looks first at what was caught after it
  let offset = 0;                // server time minus local time
  let open = false;
  let closedByHand = false;

  const serverNow = () => Date.now() / 1000 + offset;
  const days = (from, to) => Math.round((Date.parse(to) - Date.parse(from)) / 86400000);
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const nice = (text) => (text || "").replaceAll("_", " ");

  function remember(event) {
    if (event.id === undefined || ids.has(event.id)) return;
    ids.add(event.id);
    incidents.push(event);
    if (incidents.length > MAX_INCIDENTS) ids.delete(incidents.shift().id);
  }

  // ------------------------------------------------------------------ the case

  // Which station to talk about: the latest one flagged since the last resume, else the one still in the worst state.
  function pickStation() {
    for (let i = incidents.length - 1; i >= 0; i -= 1) {
      const event = incidents[i];
      if (event.at < since) break;
      if (CAUGHT.has(event.kind) && event.station) return { slug: event.station, fresh: true };
    }
    const rank = (slug) => {
      const a = assessments.get(slug);
      const p = presence.get(slug);
      if (a?.band === "quarantined") return 3;
      if (a?.band === "de-weighted") return 2;
      if (p && !p.online && p.reason !== "goodbye" && p.reason !== "never_seen") return 1;
      return 0;
    };
    const worst = [...presence.keys()].sort((x, y) => rank(y) - rank(x))[0];
    if (worst && rank(worst) > 0) return { slug: worst, fresh: false };
    if (ledger && !ledger.ok && ledger.station) return { slug: ledger.station, fresh: false };
    return null;
  }

  // The station's latest case: from its last recovery before the latest flag, plus a recovery after it, if any.
  function episode(slug) {
    const mine = incidents.filter((e) => e.station === slug);
    let anchor = -1;
    mine.forEach((e, i) => { if (CAUGHT.has(e.kind)) anchor = i; });
    let start = 0;
    mine.forEach((e, i) => { if (e.kind === "recovered" && i < anchor) start = i + 1; });
    const list = mine.slice(start).filter((e) => CAUGHT.has(e.kind) || SIDE.has(e.kind));
    const recovered = anchor >= 0 ? mine.slice(anchor + 1).find((e) => e.kind === "recovered") || null : null;
    return { list, recovered };
  }

  const first = (list, test) => list.find(test) || null;
  const count = (list, test) => list.filter(test).length;

  function provenanceLayer(list, station) {
    const forged = count(list, (e) => e.kind === "rejected" && e.detail === "forged");
    const replay = count(list, (e) => e.kind === "rejected" && e.detail === "replay");
    const other = count(list, (e) => e.kind === "rejected" && e.detail !== "forged" && e.detail !== "replay");
    const gap = first(list, (e) => e.kind === "gap");
    const broken = first(list, (e) => e.kind === "ledger_broken");
    const lines = [];
    if (forged) lines.push(`Signature check: ${plural(forged, "changed packet")} rejected. Changing even one bit breaks the Ed25519 signature.`);
    if (replay) lines.push(`Sequence check: ${plural(replay, "old packet")} sent again and rejected. Its sequence number was too low.`);
    if (other) lines.push(`${plural(other, "packet")} rejected by the packet checks.`);
    if (gap) lines.push("Hash chain: records went missing on the way. The chain shows the hole.");
    if (broken) lines.push(`Ledger audit: a stored reading was changed after it was saved (${nice(broken.detail)}).`);
    const silent = station && !station.online && station.reason !== "goodbye" && station.reason !== "never_seen";
    if (silent) lines.push("Signed heartbeat: nothing has reached the base for several seconds. The station is gray, treated as unknown.");
    if (lines.length) return { state: silent && lines.length === 1 ? "warn" : "fired", word: silent && lines.length === 1 ? "Silent" : "Fired", lines };
    return { state: "pass", word: "Passed", lines: ["Every packet is signed by this sensor's own key, in order, nothing missing. If the data is false, it was false before it was signed."] };
  }

  function witnessLayer(list, assessed, provenance) {
    const flagged = first(list, (e) => e.kind === "de-weighted" || e.kind === "quarantined");
    const firing = assessed ? DETECTORS.filter((d) => assessed.alarms?.[d]) : [];
    const lines = [];
    if (flagged) lines.push(`Main evidence: ${flagged.detail}.`);
    for (const d of firing) {
      const value = assessed.meters?.[d];
      lines.push(`${LABELS[d]} is firing${value === undefined ? "" : ` at ${value.toFixed(2)}× its limit`} against NASA POWER.`);
    }
    if (flagged) return { state: "fired", word: "Fired", lines };
    // One detector over its limit is not a decision: the trust score has to fall first.
    if (lines.length) return { state: "warn", word: "Watching", lines: [...lines, "Trust is still above the limit, so no action yet."] };
    if (list.some((e) => e.kind === "ledger_broken")) {
      return { state: "idle", word: "Not needed", lines: ["The change was made inside the server, after every check. The ledger caught it."] };
    }
    if (provenance.state === "fired") {
      return { state: "idle", word: "Not needed", lines: ["The false packets never got in, so there was nothing false to compare with NASA POWER."] };
    }
    return { state: "pass", word: "Quiet", lines: ["No detector has fired: the reported weather still matches NASA POWER."] };
  }

  function trustLayer(assessed) {
    if (!assessed) return { state: "idle", word: "–", lines: ["No scored day yet."] };
    const bands = SG.bands;
    const t = assessed.trust.toFixed(2);
    if (assessed.band === "quarantined") {
      return { state: "fired", word: "Quarantined", lines: [`Trust ${t}${bands ? `, below the quarantine limit ${bands.quarantine.toFixed(2)}` : ""}.`, "It falls fast and recovers slowly."] };
    }
    if (assessed.band === "de-weighted") {
      return { state: "warn", word: "Suspicious", lines: [`Trust ${t}${bands ? `, below the suspicious limit ${bands.suspicious.toFixed(2)}` : ""}.`, "It falls fast and recovers slowly."] };
    }
    return { state: "pass", word: "Trusted", lines: [`Trust ${t}${bands ? `, above the suspicious limit ${bands.suspicious.toFixed(2)}` : ""}.`] };
  }

  // The graded response actually taken, worst last.
  function responses(list, assessed, station) {
    const out = [];
    if (list.some((e) => e.kind === "rejected")) out.push(["Drop", "The rejected packets were never stored, and an alert was raised."]);
    if (list.some((e) => e.kind === "gap")) out.push(["Record", "The hole is kept in the incident log."]);
    if (station && !station.online && station.reason !== "goodbye" && station.reason !== "never_seen") {
      out.push(["Exclude", "A silent station is left out of decisions and treated as unknown."]);
    }
    if (assessed?.band === "de-weighted") out.push(["De-weight", "Its weight in decisions is cut in proportion to the lost trust."]);
    if (assessed?.band === "quarantined") {
      out.push(["Quarantine", "Its data is blocked from decisions. NASA POWER, calibrated to this station, stands in."]);
      out.push(["Alert", "The operator is told the station and the reason."]);
    }
    if (list.some((e) => e.kind === "ledger_broken")) out.push(["Alert", "The broken ledger stays flagged until the demo is reset."]);
    return out;
  }

  function proof(list) {
    if (ledger && !ledger.ok) {
      const where = ledger.station ? ` (${SG.nameOf(ledger.station)}, ${ledger.day})` : "";
      return ["bad", `Ledger broken at entry #${ledger.first_broken}${where}. Every saved reading is hash-chained, so a change after saving cannot hide.`];
    }
    const entries = ledger ? `${ledger.entries.toLocaleString("en-US")} signed readings, ` : "";
    if (list.some((e) => e.kind === "rejected")) return ["good", `Ledger intact: ${entries}none of the rejected packets among them.`];
    return ["good", `Ledger intact: ${entries}the suspect days stay stored, signed, as evidence.`];
  }

  function timeline(list, recovered) {
    const out = [];
    const firstSign = list.find((e) => CAUGHT.has(e.kind));
    const weight = first(list, (e) => e.kind === "de-weighted");
    const quarantine = first(list, (e) => e.kind === "quarantined");
    const changed = firstSign?.kind === "ledger_broken";
    // The ledger names the day of the reading that was changed, not the day the change was made.
    if (firstSign) out.push([changed ? "Changed reading dated" : "First flag", firstSign.day]);
    if (weight && weight !== firstSign) out.push(["Weight cut", weight.day]);
    if (quarantine && quarantine !== firstSign) out.push(["Quarantine", quarantine.day]);
    const nbAlert = first(list, (e) => e.kind === "neighbours" || e.kind === "rain");
    if (nbAlert) out.push([nbAlert.kind === "rain" ? "Rain alert" : "Neighbours alert", nbAlert.day]);
    if (recovered) out.push(["Recovered", recovered.day]);
    if (clock?.day) out.push(["Paused on", clock.day]);
    let note = "";
    if (changed) {
      note = "The ledger is re-checked every 3 seconds, so the change was caught within seconds.";
    } else if (firstSign && quarantine && quarantine !== firstSign) {
      note = `${plural(days(firstSign.day, quarantine.day), "day")} from the first flag to quarantine.`;
    } else if (firstSign && clock?.day) {
      const n = days(firstSign.day, clock.day);
      note = n <= 0 ? "Flagged on the day it happened." : `First flagged ${plural(n, "day")} before this pause.`;
    }
    return { steps: out, note };
  }

  // Kilometres between two stations, to say how close each neighbour is.
  function km(a, b) {
    if (!a || !b || a.latitude === undefined || b.latitude === undefined) return null;
    const rad = Math.PI / 180;
    const h = Math.sin(((b.latitude - a.latitude) * rad) / 2) ** 2
      + Math.cos(a.latitude * rad) * Math.cos(b.latitude * rad) * Math.sin(((b.longitude - a.longitude) * rad) / 2) ** 2;
    return Math.round(2 * 6371 * Math.asin(Math.sqrt(h)));
  }

  // The second opinion: what the other stations say about this one. Advisory only, it never changes trust.
  function neighboursPanel(parent, slug, list) {
    const check = neighbourChecks.get(slug);
    const me = presence.get(slug);
    const box = el("section", `case-neighbours ${check?.status || "unavailable"}${check?.rain_alarm ? " rain" : ""}`, parent);
    const top = el("div", "nb-head", box);
    el("h3", "", top, "Neighbours · a second opinion");
    el("span", "nb-tag", top, "Advisory only");

    const status = check?.status || "unavailable";
    const variable = check?.variable || "its readings";
    const sentence = {
      agree: `The other stations see the same weather as ${SG.nameOf(slug)}.`,
      doubt: `The other stations doubt its ${variable}: what it reports drifts away from what they measure.`,
      disagree: `The other stations disagree on its ${variable}: what it reports no longer matches what they measure.`,
      unavailable: check && check.has_reading === false
        ? "No reading from this station that day, so there is nothing to compare."
        : `Fewer than 2 neighbours could vote, so there is no second opinion.`,
    }[status];
    const lead = el("p", "nb-lead", box);
    el("b", `nb-status ${status}`, lead, STATUS_WORD[status]);
    el("span", "", lead, ` ${sentence}${check?.day ? ` (checked ${check.day})` : ""}`);

    // Who voted, and why the others did not.
    const voted = new Set(check?.voted || []);
    const chips = el("ul", "nb-chips", box);
    for (const [other, station] of presence) {
      if (other === slug) continue;
      const distance = km(me, station);
      const chip = el("li", voted.has(other) ? "voted" : "left-out", chips);
      el("b", "", chip, SG.nameOf(other));
      const why = voted.has(other) ? "voted"
        : assessments.get(other)?.band === "quarantined" ? "left out: quarantined"
          : !station.online ? "left out: offline" : check?.voted ? "left out: no reading" : "–";
      el("small", "", chip, `${distance === null ? "" : `${distance} km · `}${why}`);
    }

    const rain = el("p", "nb-rain", box);
    if (!RAIN_PAIRS[slug]) {
      rain.textContent = "Rain gauge check: not covered. This station is too far from the others for rain to be comparable.";
    } else if (check?.rain_alarm) {
      rain.textContent = `Rain gauge check: ALARM. It stayed dry (under 0.5 mm) while ${RAIN_PAIRS[slug].map(SG.nameOf).join(" and ")} both got at least 5 mm, twice in 30 days. A covered or blocked gauge looks like this.`;
      rain.className = "nb-rain alarm";
    } else {
      rain.textContent = `Rain gauge check: OK, compared with ${RAIN_PAIRS[slug].map(SG.nameOf).join(" and ")}.`;
    }

    const flagged = list.find((e) => e.kind === "neighbours" || e.kind === "rain");
    if (flagged) el("p", "nb-rain", box, `First neighbour alert in this case: ${flagged.day}.`);

    el("p", "nb-rule", box, "Why it never changes trust: neighbours can raise a question, never pass a sentence. "
      + "NASA POWER decides because nobody in the field can change it, while an attacker who controls some stations could "
      + "make them outvote an honest one. A quarantined station loses its vote. When we tested letting neighbours change "
      + "trust on 2024, honest stations spent more days under suspicion (28.8 → 35.6 days not green per station), so they stay advisory.");
  }

  // ------------------------------------------------------------------ drawing

  const el = (name, className, parent, text) => SG.html(name, className, parent, text);

  function drawNothing() {
    card.replaceChildren();
    card.className = "case float clear";
    head("Nothing caught", "Every check passes", "TRUSTED", "pass");
    const body = el("div", "case-body", card);
    el("p", "case-lead", body, since
      ? "All stations are trusted, and no layer has flagged anything since the days last resumed."
      : "All stations are trusted, and no layer has flagged anything in this run.");
    const doubts = [...neighbourChecks.values()].filter((c) => c.status === "doubt" || c.status === "disagree" || c.rain_alarm);
    for (const c of doubts) {
      el("p", "case-nb-line", body, c.rain_alarm
        ? `Neighbours: ${SG.nameOf(c.station)}'s rain gauge stayed dry while its close neighbours got rain. Advisory only, trust unchanged.`
        : `Neighbours: they ${c.status === "doubt" ? "doubt" : "disagree on"} ${SG.nameOf(c.station)}'s ${c.variable}. Advisory only, trust unchanged.`);
    }
    if (!doubts.length && neighbourChecks.size) el("p", "case-nb-line", body, "Neighbours: every station agrees with the others.");
    el("p", "case-note", body, "A slow attack can take days to show. The card is built only from what the base station saw.");
    foot();
  }

  function head(eyebrow, title, badge, tone, slug) {
    const top = el("div", "case-head", card);
    const words = el("div", "", top);
    el("p", "case-eyebrow", words, eyebrow);
    const h = el("h2", "", words, title);
    h.id = "case-title";
    if (slug) {
      h.tabIndex = 0;
      h.title = "Show this station in the inspector";
      h.addEventListener("click", () => SG.select(slug));
    }
    el("span", `case-badge ${tone}`, top, badge);
    const close = el("button", "case-close", top, "×");
    close.type = "button";
    close.setAttribute("aria-label", "Close the card");
    close.addEventListener("click", () => { closedByHand = true; hide(); });
  }

  function foot() {
    el("p", "case-foot", card, "Built only from what the base station saw: the defence is never told about the attack. Closes when the days resume.");
  }

  // Redraw only when something on the card would change: no flicker, no replayed animation.
  function draw() {
    const picked = pickStation();
    const slug = picked?.slug;
    const { list, recovered } = slug ? episode(slug) : { list: [], recovered: null };
    const assessed = slug ? assessments.get(slug) : null;
    const station = slug ? presence.get(slug) : null;
    const key = JSON.stringify([picked, list.map((e) => e.id), recovered?.id, assessed?.band, assessed?.trust?.toFixed(2),
      assessed?.alarms, station?.online, ledger?.ok, ledger?.entries, clock?.day,
      [...neighbourChecks.values()].map((c) => [c.station, c.status, c.variable, c.rain_alarm, (c.voted || []).join()])]);
    if (card.dataset.key === key) return;
    card.dataset.key = key;
    if (!picked) {
      drawNothing();
      return;
    }
    const name = SG.nameOf(slug);
    const provenance = provenanceLayer(list, station);
    const witness = witnessLayer(list, assessed, provenance);
    const trust = trustLayer(assessed);
    const worst = [provenance, witness, trust].some((l) => l.state === "fired") ? "fired" : "warn";

    card.replaceChildren();
    card.className = `case float ${worst}`;
    const caughtBy = list.some((e) => e.kind === "ledger_broken") ? "Caught by the ledger: layer 1"
      : provenance.state === "fired" ? "Caught at the door: layer 1"
      : witness.state === "fired" ? "Caught by the witness: layers 2 and 3" : "Under watch";
    const badge = assessed?.band === "quarantined" ? "QUARANTINED" : ledger && !ledger.ok && ledger.station === slug ? "LEDGER BROKEN"
      : provenance.state === "fired" ? "PACKETS BLOCKED" : assessed?.band === "de-weighted" ? "SUSPICIOUS"
        : station && !station.online ? "SILENT" : "WATCHING";
    head(picked.fresh ? `Who caught it? · ${caughtBy}` : `Still open · ${caughtBy}`, name, badge, worst === "fired" ? "fired" : "warn", slug);

    const layers = el("ol", "case-layers", card);
    [["1", "Provenance", "signature · sequence · hash chain · ledger", provenance],
      ["2", "NASA POWER witness", "shift · drift · copied days · odd combination", witness],
      ["3", "Trust score", "falls fast, recovers slowly", trust]].forEach(([n, title, sub, layer], i) => {
      const item = el("li", `case-layer ${layer.state}`, layers);
      item.style.animationDelay = `${0.08 * i}s`;
      const top = el("div", "layer-top", item);
      el("span", "layer-n", top, n);
      const words = el("div", "", top);
      el("b", "", words, title);
      el("small", "", words, sub);
      el("span", "layer-word", top, layer.word);
      for (const line of layer.lines) el("p", "", item, line);
    });

    const { steps, note } = timeline(list, recovered);
    if (steps.length) {
      const row = el("div", "case-time", card);
      for (const [label, day] of steps) {
        const step = el("div", "time-step", row);
        el("small", "", step, label);
        el("b", "", step, day);
      }
      if (note) el("p", "time-note", card, note);
    }

    const bottom = el("div", "case-bottom", card);
    const taken = responses(list, assessed, station);
    const left = el("div", "case-response", bottom);
    el("h3", "", left, "Response taken");
    if (!taken.length) el("p", "muted", left, "None yet: trust is still above the limit.");
    const ul = el("ul", "", left);
    for (const [tag, text] of taken) {
      const li = el("li", "", ul);
      el("b", "", li, tag);
      el("span", "", li, text);
    }
    const right = el("div", "case-proof", bottom);
    el("h3", "", right, "Proof");
    const [tone, text] = proof(list);
    el("p", `proof ${tone}`, right, text);
    neighboursPanel(card, slug, list);
    foot();
    if (SG.follow) SG.select(slug);
  }

  function show() {
    card.dataset.key = "";
    draw();
    card.hidden = false;
    open = true;
    SG.flash(card, "case-in");
  }

  function hide() {
    card.hidden = true;
    open = false;
  }

  // ------------------------------------------------------------------ inputs

  function setClock(next) {
    const was = paused;
    clock = next;
    paused = Boolean(next.paused && !next.finished);
    if (paused && !was) {
      closedByHand = false;
      show();
    } else if (!paused && was) {
      hide();
      since = serverNow();
    }
  }

  function setState(state) {
    offset = state.server_time - Date.now() / 1000;
    incidents = [];
    ids.clear();
    for (const event of state.events || []) remember(event);
    assessments.clear();
    for (const [slug, a] of Object.entries(state.assessments || {})) assessments.set(slug, a);
    presence.clear();
    for (const s of state.stations || []) presence.set(s.station, s);
    neighbourChecks.clear();
    for (const [slug, c] of Object.entries(state.neighbours || {})) neighbourChecks.set(slug, { station: slug, ...c });
    ledger = state.ledger;
    paused = false;
    since = 0;
    hide();
    setClock(state.clock);
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && open) { closedByHand = true; hide(); }
  });

  // While the card is open, late news (a packet still on its way, a ledger audit) keeps it current.
  const refresh = () => { if (open && !closedByHand) draw(); };

  return {
    setState,
    clock: setClock,
    incident(event) { remember(event); refresh(); },
    trust(event) { assessments.set(event.station, event); refresh(); },
    station(event) { presence.set(event.station, { ...presence.get(event.station), ...event }); },
    neighbours(event) { neighbourChecks.set(event.station, event); refresh(); },
    ledger(next) { ledger = next; refresh(); },
    show() { closedByHand = false; show(); },
  };
})();
