/**
 * UUM Guide & Forms — interface language (English / Bahasa Melayu).
 *
 * - The choice is stored in the `uum_lang` cookie (so the server can render
 *   <html lang>) and mirrored to localStorage.
 * - Static markup opts in with data-i18n="key" (textContent),
 *   data-i18n-attr="attr:key;attr2:key2" (attributes) and
 *   data-i18n-html is never used: translations are plain text only.
 * - Scripts call UUMi18n.t("key", { n: 3 }).
 */
(function () {
  "use strict";

  const SUPPORTED = ["en", "ms"];
  const COOKIE = "uum_lang";

  const DICT = {
    en: {
      "toast.undo": "Undo",
      "toast.dismiss": "Dismiss notification",
      "toast.undone": "Undone",
      "copy.answer": "Answer copied with citations",
      "copy.question": "Question copied",
      "copy.undone": "Copy undone · clipboard restored",
      "copy.failed": "Couldn't copy. Select the text and press Ctrl+C.",
      "copy.label": "Copy",
      "copy.answerLabel": "Copy answer with citations",
      "copy.questionLabel": "Copy question",
      "cite.page": "p.",
      "cite.sources": "Sources",
      "lang.switch": "Bahasa Melayu",
      "lang.switchLabel": "Tukar ke Bahasa Melayu",
    },
    ms: {
      "toast.undo": "Buat asal",
      "toast.dismiss": "Tutup pemberitahuan",
      "toast.undone": "Dibuat asal",
      "copy.answer": "Jawapan disalin bersama petikan",
      "copy.question": "Soalan disalin",
      "copy.undone": "Salinan dibatalkan · papan keratan dipulihkan",
      "copy.failed": "Tidak dapat menyalin. Pilih teks dan tekan Ctrl+C.",
      "copy.label": "Salin",
      "copy.answerLabel": "Salin jawapan bersama petikan",
      "copy.questionLabel": "Salin soalan",
      "cite.page": "M/S",
      "cite.sources": "Sumber",
      "lang.switch": "English",
      "lang.switchLabel": "Switch to English",
    },
  };

  function readCookie(name) {
    const prefix = `${name}=`;
    const hit = document.cookie.split("; ").find((c) => c.startsWith(prefix));
    return hit ? decodeURIComponent(hit.slice(prefix.length)) : "";
  }

  function detectInitial() {
    const fromCookie = readCookie(COOKIE);
    if (SUPPORTED.includes(fromCookie)) return fromCookie;
    try {
      const stored = localStorage.getItem(COOKIE);
      if (SUPPORTED.includes(stored)) return stored;
    } catch (_) {
      // Storage unavailable (private mode); fall back to the page language.
    }
    const htmlLang = (document.documentElement.getAttribute("lang") || "en").slice(0, 2);
    return SUPPORTED.includes(htmlLang) ? htmlLang : "en";
  }

  let current = detectInitial();
  const listeners = new Set();

  function t(key, vars) {
    const table = DICT[current] || DICT.en;
    let text = Object.prototype.hasOwnProperty.call(table, key) ? table[key] : DICT.en[key];
    if (text === undefined) return key;
    if (vars) {
      text = text.replace(/\{(\w+)\}/g, (m, name) => (vars[name] === undefined ? m : String(vars[name])));
    }
    return text;
  }

  function apply(root) {
    const scope = root || document;
    scope.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });
    scope.querySelectorAll("[data-i18n-attr]").forEach((el) => {
      el.dataset.i18nAttr.split(";").forEach((pair) => {
        const [attr, key] = pair.split(":").map((s) => s.trim());
        if (attr && key) el.setAttribute(attr, t(key));
      });
    });
  }

  function setLang(lang) {
    if (!SUPPORTED.includes(lang) || lang === current) return;
    current = lang;
    document.cookie = `${COOKIE}=${lang}; path=/; max-age=31536000; SameSite=Lax`;
    try {
      localStorage.setItem(COOKIE, lang);
    } catch (_) {
      // Storage unavailable; the cookie still carries the choice.
    }
    document.documentElement.setAttribute("lang", lang);
    apply(document);
    listeners.forEach((fn) => fn(lang));
  }

  function extend(lang, entries) {
    if (!DICT[lang]) return;
    Object.assign(DICT[lang], entries);
  }

  document.documentElement.setAttribute("lang", current);

  window.UUMi18n = {
    t,
    apply,
    setLang,
    extend,
    onChange: (fn) => listeners.add(fn),
    get lang() {
      return current;
    },
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => apply(document));
  } else {
    apply(document);
  }
})();
