// Tooltips for any element with a data-tip attribute. They show on hover and on keyboard focus.
// On a touch screen a long press shows the tip of anything without acting on it, and a tap shows (or hides)
// the tip of something that does nothing else when tapped: a stat tile, a label, an ⓘ button.
const LONG_PRESS = 450; // ms
const SLOP = 10; // px a finger may move before the press counts as a scroll or a drag
// A tap on one of these acts, so only a long press shows its tip. ⓘ buttons are there for their tip.
const ACTS = "a[href], button:not(.info), input, select, textarea, label, summary, [role=button], [role=menuitem], [role=tab]";
// A press on one of these adjusts it (a slider, a number field), so it never shows a tip.
const EDITS = "input:not([type=checkbox], [type=radio]), textarea, [contenteditable]";

export function initTips() {
  const tip = document.getElementById("tip");
  let current = null;
  let timer = null;
  let press = null; // a touch press on an element with a tip
  let swallowUntil = 0; // until then, the click that ends a long press does not reach the control

  const hide = () => {
    clearTimeout(timer);
    tip.classList.add("hidden");
    tip.classList.remove("touch");
  };

  // A touch tip goes above the element when there is room, because the finger covers what is below it.
  // It can be tapped away (.tip.touch takes taps).
  const show = (el, touch = false) => {
    const text = el.dataset.tip;
    if (!text || el.closest(".tour-layer")) return false;
    tip.textContent = text;
    tip.classList.toggle("touch", touch);
    tip.classList.remove("hidden");
    const r = el.getBoundingClientRect();
    const t = tip.getBoundingClientRect();
    let top = r.bottom + 10;
    if (touch && r.top - t.height - 12 >= 8) top = r.top - t.height - 12;
    else if (top + t.height > window.innerHeight - 8) top = r.top - t.height - 10;
    let left = r.left + r.width / 2 - t.width / 2;
    left = Math.max(8, Math.min(left, window.innerWidth - t.width - 8));
    tip.style.top = `${Math.max(8, top)}px`;
    tip.style.left = `${left}px`;
    return true;
  };

  document.addEventListener("pointerover", (e) => {
    if (e.pointerType === "touch") return; // touch has the press gestures below
    const el = e.target.closest?.("[data-tip]");
    if (el === current) return;
    // Live panels re-render often; keep an open tooltip if the new element says the same thing.
    if (el && current && !tip.classList.contains("hidden") && el.dataset.tip === tip.textContent) {
      current = el;
      return;
    }
    current = el;
    hide();
    if (el) timer = setTimeout(() => show(el), 380);
  });

  // Live panels re-render often, so the element under the finger may have been swapped for a new copy.
  const under = (p) => (p.el.isConnected ? p.el : document.elementFromPoint(p.x, p.y)?.closest("[data-tip]"));
  const endPress = () => {
    if (press) clearTimeout(press.timer);
    press = null;
  };
  const longPress = () => {
    const el = press && under(press);
    if (el && show(el, true)) press.long = true;
    else endPress();
  };
  // A touch tip is tapped away on its click: hidden any sooner, the tap would land on what is under it.
  tip.addEventListener("click", hide);
  document.addEventListener("pointerdown", (e) => {
    swallowUntil = 0;
    if (e.target === tip) return;
    const shown = tip.classList.contains("hidden") ? null : tip.textContent;
    hide();
    endPress();
    if (e.pointerType === "mouse" || !e.isPrimary) return;
    const el = e.target.closest?.("[data-tip]");
    if (!el || el.closest(".tour-layer") || e.target.closest(EDITS)) return;
    const acts = !!e.target.closest(ACTS) || (!e.target.closest(".info") && getComputedStyle(e.target).cursor === "pointer");
    press = { el, x: e.clientX, y: e.clientY, id: e.pointerId, acts, wasShown: shown === el.dataset.tip, long: false,
      timer: setTimeout(longPress, LONG_PRESS) };
  });
  document.addEventListener("pointermove", (e) => {
    if (press && !press.long && e.pointerId === press.id && Math.hypot(e.clientX - press.x, e.clientY - press.y) > SLOP) endPress();
  });
  document.addEventListener("pointerup", (e) => {
    if (!press || e.pointerId !== press.id) return;
    const p = press;
    endPress();
    if (p.long) swallowUntil = performance.now() + 800;
    else if (!p.acts && !p.wasShown) {
      const el = under(p);
      if (el) show(el, true);
    }
  });
  document.addEventListener("pointercancel", (e) => press && e.pointerId === press.id && endPress());
  window.addEventListener("click", (e) => {
    if (performance.now() > swallowUntil) return;
    swallowUntil = 0;
    e.preventDefault();
    e.stopImmediatePropagation();
  }, true);
  // The browser's own long press (on Android) can come first: show the tip instead of a menu or a text selection.
  document.addEventListener("contextmenu", (e) => {
    if (!press) return;
    e.preventDefault();
    if (!press.long) {
      clearTimeout(press.timer);
      longPress();
    }
  });

  document.addEventListener("keydown", (e) => e.key === "Escape" && hide());
  document.addEventListener("focusin", (e) => {
    const el = e.target.closest?.("[data-tip]");
    if (el && e.target.matches(":focus-visible")) show(el);
  });
  // A tap moves the focus after the tip is shown, so a touch tip stays until the next tap.
  document.addEventListener("focusout", () => tip.classList.contains("touch") || hide());
  window.addEventListener("scroll", () => {
    hide();
    endPress();
  }, true);
  window.addEventListener("resize", hide);
}
