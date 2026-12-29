// Bubble Motion in the pages: what is pressed gives way like a bubble and springs back, whatever the site
// has made it of. It only changes the property "scale" for a moment, which the sites do not use, and touches
// nothing that a page says or does.
"use strict";
{
  const BACK = "linear(0, 0.084, 0.28, 0.519, 0.747, 0.933, 1.063, 1.136, 1.162, 1.154, 1.124, 1.086, 1.048, 1.016, 0.993, 0.979, 0.974, 0.974, 0.979, 0.985, 0.991, 0.996, 1.001, 1.003, 1.004, 1.004, 1.004, 1.003, 1)", DOWN = "linear(0, 0.026, 0.09, 0.176, 0.271, 0.367, 0.46, 0.546, 0.623, 0.691, 0.75, 0.8, 0.841, 0.876, 0.904, 0.927, 0.945, 0.959, 0.971, 0.979, 0.986, 0.991, 0.994, 0.997, 0.999, 1)";
  const THINGS = "button, a[href], summary, label, [role=button], [role=tab], [role=menuitem], [role=menuitemradio], [role=option], [role=switch], [role=link], input[type=submit], input[type=button]";
  let held = null;
  const calm = w => w.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const free = () => { if (!held) return; const h = held; held = null; try { const now = h.el.ownerGlobal.getComputedStyle(h.el).scale; h.a.cancel(); h.el.animate({ scale: [now == "none" ? "1" : now, "1"] }, { duration: 760, easing: BACK }); } catch (e) {} };
  addEventListener("pointerdown", e => {
    try {
      if (e.button != 0 || !e.isTrusted) return; const from = e.composedTarget ?? e.originalTarget ?? e.target; let el = from?.closest?.(THINGS); const w = el?.ownerGlobal; if (!w || calm(w)) return;
      // (words in a text are not things, and neither is what is as large as a page)
      const r = el.getBoundingClientRect(); if (r.width < 8 || r.height < 8 || r.width * r.height > w.innerWidth * w.innerHeight * .3 || w.getComputedStyle(el).display == "inline") return;
      free(); const to = 1 - Math.min(.1, Math.max(.015, 6 / Math.max(r.width, r.height))); held = { el, a: el.animate({ scale: ["1", String(to)] }, { duration: 175, easing: DOWN, fill: "forwards" }) };
    } catch (e) {}
  }, { capture: true, passive: true });
  for (const k of ["pointerup", "pointercancel", "dragstart", "pagehide"]) addEventListener(k, free, { capture: true, passive: true });
}
