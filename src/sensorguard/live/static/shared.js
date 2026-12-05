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

  // Counts a number up (or down) to its new value, like a real console. Reduced motion: jump straight there.
  countTo(element, target, format = (v) => Math.round(v).toLocaleString("en-US")) {
    const from = Number(element.dataset.value ?? target);
    element.dataset.value = target;
    if (element._tween) cancelAnimationFrame(element._tween);
    if (SG.reduced || document.hidden || from === target) {
      element.textContent = format(target);
      return;
    }
    const began = performance.now();
    const step = (now) => {
      const t = Math.min((now - began) / 600, 1);
      const eased = 1 - (1 - t) ** 3;
      element.textContent = format(from + (target - from) * eased);
      element._tween = t < 1 ? requestAnimationFrame(step) : null;
    };
    element._tween = requestAnimationFrame(step);
  },

  // Replays a one-shot CSS animation class on an element.
  flash(element, className) {
    if (!element || SG.reduced) return;
    element.classList.remove(className);
    void element.offsetWidth;
    element.classList.add(className);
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
