/**
 * Standalone page controller for /welcome, /login, and /register.
 * Zero inline scripts (CSP script-src 'self'), safe DOM APIs only.
 */
(function () {
  "use strict";

  const EYE_OPEN_SVG =
    '<svg xmlns="http://www.w3.org/2000/svg" class="icon-svg-sm" viewBox="0 0 24 24" aria-hidden="true">' +
    '<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="3"/></svg>';
  const EYE_OFF_SVG =
    '<svg xmlns="http://www.w3.org/2000/svg" class="icon-svg-sm" viewBox="0 0 24 24" aria-hidden="true">' +
    '<path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/>' +
    '<path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/>' +
    '<line x1="1" y1="1" x2="23" y2="23"/></svg>';

  const i18n = window.UUMi18n;
  const t = (key) => i18n.t(key);

  // Text that follows the language: data-i18n lets UUMi18n re-render it when the language changes.
  function setI18nText(el, key) {
    el.dataset.i18n = key;
    el.textContent = t(key);
  }

  function createSvgNode(svgMarkup) {
    const parser = new DOMParser();
    const doc = parser.parseFromString(svgMarkup, "image/svg+xml");
    return document.importNode(doc.documentElement, true);
  }

  function applyStandaloneTheme(theme) {
    const normalized = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", normalized);
    try {
      localStorage.setItem("uum_theme", normalized);
    } catch (_) {
      // Storage unavailable in restricted browser mode
    }
    const label = document.getElementById("standaloneThemeLabel");
    if (label) setI18nText(label, normalized === "dark" ? "theme.light" : "theme.dark");
  }

  function initTheme() {
    let saved = "light";
    try {
      const stored = localStorage.getItem("uum_theme");
      if (stored === "dark" || stored === "light") saved = stored;
    } catch (_) {
      saved = "light";
    }
    applyStandaloneTheme(saved);
    const btn = document.getElementById("btnStandaloneTheme");
    if (btn) {
      btn.addEventListener("click", () => {
        const current = document.documentElement.getAttribute("data-theme");
        applyStandaloneTheme(current === "dark" ? "light" : "dark");
      });
    }
  }

  function initPasswordToggles() {
    const toggles = document.querySelectorAll("[data-password-target]");
    for (const btn of toggles) {
      btn.addEventListener("click", () => {
        const targetId = btn.getAttribute("data-password-target") || "";
        const input = document.getElementById(targetId);
        if (!input) return;
        const showing = input.type === "password";
        input.type = showing ? "text" : "password";
        btn.setAttribute("aria-pressed", showing ? "true" : "false");
        const key = showing ? "std.pw.hide" : "std.pw.show";
        btn.dataset.i18nAttr = `aria-label:${key}`;
        btn.setAttribute("aria-label", t(key));
        btn.replaceChildren(createSvgNode(showing ? EYE_OFF_SVG : EYE_OPEN_SVG));
      });
    }
  }

  // message is an i18n key for client messages; server text (fromServer) is shown as received.
  function showMessage(el, message, fromServer) {
    if (fromServer) {
      delete el.dataset.i18n;
      el.textContent = message;
    } else {
      setI18nText(el, message);
    }
  }

  // A server error with a known code shows in the page language; anything else shows the server's text.
  function serverError(data, fallbackKey) {
    const key = data && data.code ? `std.srv.${data.code}` : "";
    if (key && t(key) !== key) return { msg: key, fromServer: false };
    if (data && data.error) return { msg: data.error, fromServer: true };
    return { msg: fallbackKey, fromServer: false };
  }

  function setFieldError(inputEl, errEl, message, fromServer) {
    if (!inputEl || !errEl) return;
    if (message) {
      inputEl.setAttribute("aria-invalid", "true");
      showMessage(errEl, message, fromServer);
      errEl.classList.remove("hidden");
    } else {
      inputEl.removeAttribute("aria-invalid");
      delete errEl.dataset.i18n;
      errEl.textContent = "";
      errEl.classList.add("hidden");
    }
  }

  function setBannerError(bannerEl, message, fromServer) {
    if (!bannerEl) return;
    if (message) {
      showMessage(bannerEl, message, fromServer);
      bannerEl.classList.remove("hidden");
    } else {
      delete bannerEl.dataset.i18n;
      bannerEl.textContent = "";
      bannerEl.classList.add("hidden");
    }
  }

  // Client-side rejection must be obvious: a banner plus focus on the first bad field.
  function reportInvalid(bannerEl) {
    setBannerError(bannerEl, "std.err.fix");
    const first = document.querySelector('.auth-input[aria-invalid="true"]');
    if (first) {
      first.focus();
      first.scrollIntoView({ block: "center" });
    }
  }

  function getCookieValue(name) {
    const parts = (document.cookie || "").split(";");
    for (const part of parts) {
      const idx = part.indexOf("=");
      if (idx === -1) continue;
      if (part.slice(0, idx).trim() === name) {
        return decodeURIComponent(part.slice(idx + 1).trim());
      }
    }
    return "";
  }

  function getCsrfToken() {
    const inp = document.getElementById("csrfTokenInput");
    const fromInput = inp ? String(inp.value || "").trim() : "";
    return getCookieValue("uum_csrf") || fromInput;
  }

  // Disable the submit button and swap its label to busyKey; "" restores the original label.
  function setBusy(btn, busyKey) {
    if (!btn) return;
    const label = btn.querySelector("span");
    btn.disabled = Boolean(busyKey);
    if (!label) return;
    if (busyKey) {
      label.dataset.idleKey = label.dataset.i18n;
      setI18nText(label, busyKey);
    } else if (label.dataset.idleKey) {
      setI18nText(label, label.dataset.idleKey);
      delete label.dataset.idleKey;
    }
  }

  function initLangSwitch() {
    const buttons = document.querySelectorAll("[data-lang-val]");
    const sync = () => {
      for (const btn of buttons) {
        const on = btn.dataset.langVal === i18n.lang;
        btn.classList.toggle("active", on);
        btn.setAttribute("aria-pressed", on ? "true" : "false");
      }
    };
    for (const btn of buttons) btn.addEventListener("click", () => i18n.setLang(btn.dataset.langVal));
    i18n.onChange(sync);
    sync();
  }

  function initLoginForm() {
    const form = document.getElementById("loginForm");
    if (!form) return;
    const emailEl = document.getElementById("loginEmail");
    const pwEl = document.getElementById("loginPassword");
    const remEl = document.getElementById("loginRemember");
    const emailErr = document.getElementById("loginEmailError");
    const pwErr = document.getElementById("loginPasswordError");
    const banner = document.getElementById("authFormError");
    const submitBtn = document.getElementById("btnAuthSubmit");

    form.addEventListener("submit", (ev) => {
      ev.preventDefault();
      setBannerError(banner, "");
      const email = emailEl ? emailEl.value.trim() : "";
      const password = pwEl ? pwEl.value : "";

      let ok = true;
      if (!email || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
        setFieldError(emailEl, emailErr, "std.err.email");
        ok = false;
      } else {
        setFieldError(emailEl, emailErr, "");
      }
      if (!password) {
        setFieldError(pwEl, pwErr, "std.err.password");
        ok = false;
      } else {
        setFieldError(pwEl, pwErr, "");
      }
      if (!ok) {
        reportInvalid(banner);
        return;
      }

      setBusy(submitBtn, "std.login.busy");
      fetch("/api/auth/login", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": getCsrfToken(),
        },
        body: JSON.stringify({
          email,
          password,
          remember_me: Boolean(remEl && remEl.checked),
        }),
      })
        .then((res) =>
          res.json().then((data) => ({ ok: res.ok, data }))
        )
        .then((result) => {
          if (!result.ok) {
            const { msg, fromServer } = serverError(result.data, "std.err.loginFailed");
            setBannerError(banner, msg, fromServer);
            return;
          }
          window.location.href = "/";
        })
        .catch(() => {
          setBannerError(banner, "std.err.connection");
        })
        .finally(() => {
          setBusy(submitBtn, "");
        });
    });
  }

  function initRegisterForm() {
    const form = document.getElementById("registerForm");
    if (!form) return;
    const nameEl = document.getElementById("regFullName");
    const emailEl = document.getElementById("regEmail");
    const roleEl = document.getElementById("regRole");
    const staffEl = document.getElementById("regStaffId");
    const ptjEl = document.getElementById("regPtj");
    const pwEl = document.getElementById("regPassword");
    const nameErr = document.getElementById("regFullNameError");
    const emailErr = document.getElementById("regEmailError");
    const pwErr = document.getElementById("regPasswordError");
    const banner = document.getElementById("authFormError");
    const submitBtn = document.getElementById("btnAuthSubmit");

    form.addEventListener("submit", (ev) => {
      ev.preventDefault();
      setBannerError(banner, "");
      const fullName = nameEl ? nameEl.value.trim() : "";
      const email = emailEl ? emailEl.value.trim() : "";
      const password = pwEl ? pwEl.value : "";

      let ok = true;
      if (fullName.length < 2) {
        setFieldError(nameEl, nameErr, "std.err.fullName");
        ok = false;
      } else {
        setFieldError(nameEl, nameErr, "");
      }
      if (!email || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
        setFieldError(emailEl, emailErr, "std.err.email");
        ok = false;
      } else {
        setFieldError(emailEl, emailErr, "");
      }
      if (password.length < 8) {
        setFieldError(pwEl, pwErr, "std.err.passwordMin");
        ok = false;
      } else {
        setFieldError(pwEl, pwErr, "");
      }
      if (!ok) {
        reportInvalid(banner);
        return;
      }

      setBusy(submitBtn, "std.reg.busy");
      fetch("/api/auth/register", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": getCsrfToken(),
        },
        body: JSON.stringify({
          full_name: fullName,
          email,
          role: roleEl ? roleEl.value : "student",
          staff_matric_no: staffEl ? staffEl.value.trim() : "",
          ptj_code: ptjEl ? ptjEl.value : "All",
          password,
        }),
      })
        .then((res) =>
          res.json().then((data) => ({ ok: res.ok, data }))
        )
        .then((result) => {
          if (!result.ok) {
            const { msg, fromServer } = serverError(result.data, "std.err.registerFailed");
            const fld = result.data && result.data.field;
            if (fld === "email") setFieldError(emailEl, emailErr, msg, fromServer);
            else if (fld === "full_name") setFieldError(nameEl, nameErr, msg, fromServer);
            else if (fld === "password") setFieldError(pwEl, pwErr, msg, fromServer);
            else setBannerError(banner, msg, fromServer);
            return;
          }
          window.location.href = "/";
        })
        .catch(() => {
          setBannerError(banner, "std.err.connection");
        })
        .finally(() => {
          setBusy(submitBtn, "");
        });
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initLangSwitch();
    initTheme();
    initPasswordToggles();
    initLoginForm();
    initRegisterForm();
  });
})();
