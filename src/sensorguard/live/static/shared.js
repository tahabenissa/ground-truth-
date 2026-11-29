"use strict";

// What the dashboard views share: small helpers and the selected station.
window.SG = {
  names: new Map(),
  selected: null,
  follow: true,
  run: undefined,
  reduced: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  onSelect: [],

  svg(name, attributes, parent, text) {
    const element = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [key, value] of Object.entries(attributes || {})) element.setAttribute(key, value);
    if (text !== undefined) element.textContent = text;
    if (parent) parent.appendChild(element);
    return element;
  },

  html(name, className, parent, text) {
    const element = document.createElement(name);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    if (parent) parent.appendChild(element);
    return element;
  },

  nameOf(slug) {
    return SG.names.get(slug) || slug || "Unknown sensor";
  },

  select(slug) {
    if (!slug || slug === SG.selected) return;
    SG.selected = slug;
    for (const listener of SG.onSelect) listener(slug);
  },
};
