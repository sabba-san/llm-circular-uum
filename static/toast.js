/**
 * UUM Guide & Forms — shared toast + Copy with Undo (redesign brief §2.3).
 *
 *   UUMToast.show({ message, onUndo, duration, undoneMessage })
 *   UUMToast.info(message)                     // plain notice, no undo
 *   UUMToast.copyWithUndo({ text, message, undoneMessage, button })
 *
 * One undoable action at a time: a new show() replaces the current undo toast
 * and restarts its timer. Info notices use a separate lane so they never cancel
 * a pending undo. Ctrl/Cmd+Z triggers Undo only when focus is not in a text field.
 */
(function () {
  "use strict";

  const DEFAULT_MS = 6000;
  const UNDONE_MS = 2500;
  const INFO_MS = 2400;
  const CLIPBOARD_READ_BUDGET_MS = 80;
  const IS_MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");

  const t = (key) => (window.UUMi18n ? window.UUMi18n.t(key) : key);

  let container = null;
  let undoLane = null;
  let infoLane = null;
  let active = null; // { el, onUndo, timerId, remaining, startedAt, onClose }

  function ensureContainer() {
    if (container && container.isConnected) return;
    container = document.getElementById("toastContainer");
    if (!container) {
      container = document.createElement("div");
      container.id = "toastContainer";
      document.body.appendChild(container);
    }
    container.className = "toast-container";
    container.setAttribute("role", "status");
    container.setAttribute("aria-live", "polite");
    container.replaceChildren();
    undoLane = document.createElement("div");
    undoLane.className = "toast-lane toast-lane-undo";
    infoLane = document.createElement("div");
    infoLane.className = "toast-lane toast-lane-info";
    container.append(infoLane, undoLane);
  }

  function svg(paths) {
    const ns = "http://www.w3.org/2000/svg";
    const el = document.createElementNS(ns, "svg");
    el.setAttribute("viewBox", "0 0 24 24");
    el.setAttribute("aria-hidden", "true");
    el.setAttribute("class", "icon-svg-sm");
    paths.forEach(([x1, y1, x2, y2]) => {
      const line = document.createElementNS(ns, "line");
      line.setAttribute("x1", x1);
      line.setAttribute("y1", y1);
      line.setAttribute("x2", x2);
      line.setAttribute("y2", y2);
      el.appendChild(line);
    });
    return el;
  }

  // Play the exit (toastOut, 0ms under reduced motion), then remove. Out of flow while leaving,
  // so a replacement toast takes its place without a jump.
  function leave(el) {
    el.classList.add("is-leaving");
    const remove = () => el.remove();
    Promise.all(el.getAnimations().map((a) => a.finished)).then(remove, remove);
  }

  function clearActive(runOnClose = true) {
    if (!active) return;
    const prev = active;
    active = null;
    clearTimeout(prev.timerId);
    leave(prev.el);
    if (runOnClose && prev.onClose) prev.onClose();
  }

  function startTimer(entry, ms) {
    entry.remaining = ms;
    entry.startedAt = performance.now();
    entry.timerId = setTimeout(() => {
      if (active === entry) clearActive();
    }, ms);
  }

  function pauseTimer(entry) {
    if (active !== entry || entry.paused) return;
    entry.paused = true;
    clearTimeout(entry.timerId);
    entry.remaining = Math.max(0, entry.remaining - (performance.now() - entry.startedAt));
    entry.el.classList.add("is-paused");
  }

  function resumeTimer(entry) {
    if (active !== entry || !entry.paused) return;
    entry.paused = false;
    entry.el.classList.remove("is-paused");
    const ms = Math.max(entry.remaining, 1200);
    // Stretch the countdown bar so it empties when the toast actually closes.
    const bar = entry.el.querySelector(".toast-timer")?.getAnimations()[0];
    if (bar) bar.effect.updateTiming({ duration: bar.currentTime + ms });
    startTimer(entry, ms);
  }

  function runUndo() {
    if (!active || !active.onUndo) return false;
    const entry = active;
    const undoneMessage = entry.undoneMessage || t("toast.undone");
    clearActive();
    Promise.resolve()
      .then(() => entry.onUndo())
      .then(
        () => show({ message: undoneMessage, duration: UNDONE_MS }),
        () => show({ message: undoneMessage, duration: UNDONE_MS }),
      );
    return true;
  }

  function show(opts) {
    const { message, onUndo, onClose, undoneMessage } = opts || {};
    const duration = opts && opts.duration ? opts.duration : DEFAULT_MS;
    if (!message) return null;
    ensureContainer();
    clearActive();

    const el = document.createElement("div");
    el.className = `toast${onUndo ? " toast-undoable" : ""}`;
    el.style.setProperty("--toast-duration", `${duration}ms`);

    if (opts.icon !== false) {
      const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      icon.setAttribute("viewBox", "0 0 24 24");
      icon.setAttribute("aria-hidden", "true");
      icon.setAttribute("class", "toast-icon");
      const tick = document.createElementNS("http://www.w3.org/2000/svg", "path");
      tick.setAttribute("d", "M5 12l5 5L20 7");
      icon.appendChild(tick);
      el.appendChild(icon);
    }

    const text = document.createElement("span");
    text.className = "toast-text";
    text.textContent = message;
    el.appendChild(text);

    if (onUndo) {
      const undoBtn = document.createElement("button");
      undoBtn.type = "button";
      undoBtn.className = "toast-undo";
      undoBtn.textContent = t("toast.undo");
      undoBtn.addEventListener("click", runUndo);
      el.appendChild(undoBtn);
      const kbd = document.createElement("span");
      kbd.className = "toast-kbd";
      kbd.setAttribute("aria-hidden", "true");
      kbd.textContent = IS_MAC ? "⌘Z" : "Ctrl Z";
      el.appendChild(kbd);
    }

    const close = document.createElement("button");
    close.type = "button";
    close.className = "toast-close";
    close.setAttribute("aria-label", t("toast.dismiss"));
    close.appendChild(svg([[18, 6, 6, 18], [6, 6, 18, 18]]));
    close.addEventListener("click", () => clearActive());
    el.appendChild(close);

    const bar = document.createElement("span");
    bar.className = "toast-timer";
    bar.setAttribute("aria-hidden", "true");
    el.appendChild(bar);

    const entry = { el, onUndo, onClose, undoneMessage, timerId: 0, remaining: duration, startedAt: 0, paused: false };
    el.addEventListener("mouseenter", () => pauseTimer(entry));
    el.addEventListener("mouseleave", () => resumeTimer(entry));
    el.addEventListener("focusin", () => pauseTimer(entry));
    el.addEventListener("focusout", (e) => {
      if (!el.contains(e.relatedTarget)) resumeTimer(entry);
    });

    undoLane.appendChild(el);
    active = entry;
    startTimer(entry, duration);
    return entry;
  }

  function info(message) {
    if (!message) return;
    ensureContainer();
    const el = document.createElement("div");
    el.className = "toast toast-info";
    el.textContent = message;
    infoLane.appendChild(el);
    while (infoLane.childElementCount > 3) infoLane.firstElementChild.remove();
    setTimeout(() => leave(el), INFO_MS);
  }

  // ---------------- Clipboard ----------------

  function legacyCopy(text) {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.className = "clipboard-shim";
    document.body.appendChild(area);
    area.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (_) {
      ok = false;
    }
    area.remove();
    return ok;
  }

  function writeClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).then(
        () => true,
        () => legacyCopy(text),
      );
    }
    return Promise.resolve(legacyCopy(text));
  }

  // Reading may be refused or prompt for permission: give it a short budget so
  // the toast still appears within ~100ms, and treat anything else as null.
  function readClipboardSafely() {
    if (!navigator.clipboard || !navigator.clipboard.readText || !window.isSecureContext) {
      return Promise.resolve(null);
    }
    const timeout = new Promise((resolve) => setTimeout(() => resolve(null), CLIPBOARD_READ_BUDGET_MS));
    const read = navigator.clipboard.readText().then(
      (value) => value,
      () => null,
    );
    return Promise.race([read, timeout]);
  }

  function markCopied(button) {
    if (!button) return () => {};
    button.classList.add("is-copied");
    return () => button.classList.remove("is-copied");
  }

  function copyWithUndo({ text, message, undoneMessage, button }) {
    return readClipboardSafely().then((previousClipboard) =>
      writeClipboard(text).then((ok) => {
        if (!ok) {
          info(t("copy.failed"));
          return false;
        }
        const unmark = markCopied(button);
        show({
          message,
          undoneMessage: undoneMessage || t("copy.undone"),
          onClose: unmark,
          onUndo: () => writeClipboard(previousClipboard === null ? "" : previousClipboard),
        });
        return true;
      }),
    );
  }

  // Manual Ctrl/Cmd+C of a selection inside an answer: the browser writes the
  // clipboard itself, so the previous content is unknown and Undo clears it.
  function registerManualCopy(rootSelector, buildText) {
    document.addEventListener("copy", (e) => {
      const sel = window.getSelection();
      if (!sel || sel.isCollapsed) return;
      const anchor = sel.anchorNode && (sel.anchorNode.nodeType === 1 ? sel.anchorNode : sel.anchorNode.parentElement);
      const root = anchor && anchor.closest(rootSelector);
      if (!root) return;
      const text = buildText ? buildText(sel) : sel.toString();
      if (e.clipboardData) {
        e.clipboardData.setData("text/plain", text);
        e.preventDefault();
      }
      show({
        message: t("copy.answer"),
        undoneMessage: t("copy.undone"),
        onUndo: () => writeClipboard(""),
      });
    });
  }

  function isTextField(el) {
    if (!el) return false;
    if (el.isContentEditable) return true;
    const tag = el.tagName;
    if (tag === "TEXTAREA" || tag === "SELECT") return true;
    if (tag !== "INPUT") return false;
    const nonText = ["button", "checkbox", "radio", "submit", "reset", "range", "color", "file"];
    return !nonText.includes((el.getAttribute("type") || "text").toLowerCase());
  }

  document.addEventListener("keydown", (e) => {
    if (!active || !active.onUndo) return;
    if (e.key !== "z" && e.key !== "Z") return;
    if (!(e.ctrlKey || e.metaKey) || e.shiftKey || e.altKey) return;
    if (isTextField(document.activeElement)) return;
    e.preventDefault();
    runUndo();
  });

  window.UUMToast = { show, info, copyWithUndo, writeClipboard, registerManualCopy, dismiss: () => clearActive() };
})();
