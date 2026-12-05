"use strict";

// "What happened": every incident in plain words, as the defenders saw it.
SG.Feed = (() => {
  const { html } = SG;
  const list = document.getElementById("feed");
  const empty = document.getElementById("feed-empty");
  const MAX_ITEMS = 30;
  const GROUP_MS = 8000;
  let items = [];

  function words(event) {
    switch (event.kind) {
      case "rejected":
        if (event.detail === "forged") return ["bad", "Blocked", "A changed packet was rejected: the signature failed."];
        if (event.detail === "replay") return ["bad", "Blocked", "An old packet was sent again and rejected: sequence too low."];
        return ["bad", "Blocked", `A packet was rejected (${event.detail.replaceAll("_", " ")}).`];
      case "gap": return ["warn", "Missing", "Records went missing on the way. The hash chain shows the hole."];
      case "de-weighted": return ["warn", "Suspicious", `Trust fell, so its weight is reduced. Reason: ${event.detail}.`];
      case "quarantined": return ["bad", "Quarantined", `Its data is blocked from decisions. Reason: ${event.detail}.`];
      case "recovered": return ["good", "Recovered", "Trust came back and the station is green again."];
      case "neighbours": return ["warn", "Neighbours", `Its neighbours disagree on ${event.detail}.`];
      case "rain": return ["warn", "Rain check", "Its rain gauge stayed dry while both close neighbours got rain."];
      case "ledger_broken": return ["bad", "Tampering", `Stored data was changed after it was saved (${event.detail.replaceAll("_", " ")}).`];
      default: return ["warn", "Event", event.detail];
    }
  }

  function draw() {
    list.replaceChildren();
    empty.hidden = items.length > 0;
    for (const item of [...items].reverse()) {
      const [tone, label, text] = words(item);
      const row = html("li", tone, list);
      row.addEventListener("click", () => { if (item.station) SG.select(item.station); });
      const top = html("div", "feed-top", row);
      html("span", "feed-label", top, label);
      html("b", "", top, item.station ? SG.nameOf(item.station) : "Network");
      html("time", "", top, item.day || "");
      html("p", "", row, item.count > 1 ? `${text} (${item.count} times)` : text);
    }
  }

  function load(events) {
    items = [];
    for (const event of events || []) merge(event);
    draw();
  }

  function merge(event) {
    const last = items[items.length - 1];
    if (last && last.kind === event.kind && last.station === event.station && last.detail === event.detail
      && (event.at - last.at) * 1000 < GROUP_MS) {
      last.count += 1;
      last.at = event.at;
      last.day = event.day;
      return;
    }
    items.push({ ...event, count: 1 });
    if (items.length > MAX_ITEMS) items.shift();
  }

  function add(event) {
    merge(event);
    draw();
    SG.flash(list.firstElementChild, "enter");
    if (SG.follow && event.station) SG.select(event.station);
  }

  return { load, add };
})();
