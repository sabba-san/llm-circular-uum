#!/usr/bin/env node
// Bahasa Melayu UI check: open each page with uum_lang=ms in headless Chrome and fail on English UI text.
// Starts its own offline server (cloud LLM keys blanked, scratch users DB) and Chrome, so it never touches port 8000.
// Usage: node scripts/check_bm_ui.mjs [--shots <dir>]   (Node >= 22: global fetch and WebSocket, no npm deps)
import { spawn } from "node:child_process";
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";

const ROOT = new URL("..", import.meta.url).pathname;
const shotsAt = process.argv.indexOf("--shots");
const SHOTS = shotsAt > 0 ? process.argv[shotsAt + 1] : "";

// Each page: path, and a JS expression that is truthy once its UI has rendered.
const PAGES = [
  ["welcome", "/welcome", "document.querySelector('h1')"],
  ["login", "/login", "document.querySelector('#loginForm')"],
  ["register", "/register", "document.querySelector('form')"],
  ["catalog", "/?view=catalog", "document.querySelectorAll('.catalog-item-card').length > 0"],
  ["saved", "/?view=saved", "document.querySelector('#viewSaved') && !document.querySelector('#viewSaved').classList.contains('hidden')"],
  ["form-studio", "/?form=FORM-RMC-073", "(document.querySelector('#formStudioTitle')?.innerText || '').trim().length > 0 && document.querySelector('#viewFormStudio input, #viewFormStudio textarea')"],
];

// English that finding 02 saw on BM pages, matched as substrings. Dictionary values (below) catch the rest.
const KNOWN_ENGLISH = [
  "Ask university procedures", "Open Ask UUM", "Create free account", "Sample verified citation",
  "Sign in to your workspace", "Email address", "Keep me signed in", "Create an account", "Continue as guest",
  "Browse official UUM circulars", "All Types", "Showing ", "matching documents", "Loading documents",
  "Saved Chats", "Clear drafts", "No Saved Chats Yet", "Saved Documents & Forms",
  "Back to Chat", "View Original", "Open in New Tab", "Save draft", "Blank Template", "Download Complete Proposal",
  "Active Docs Only", "Official Form Workspace", "Search title, code", "Student Form", "Academic Handbook", "All Colleges",
];
// Finding 05: the action that opens Form Studio has one name. These old names must not label anything, in any language.
const OLD_ACTION_NAMES = ["Checklist", "Fill & Checklist", "Form Studio"];

function loadDict() {
  const src = readFileSync(join(ROOT, "static/i18n.js"), "utf8");
  const start = src.indexOf("const DICT = ") + "const DICT = ".length;
  const end = src.indexOf("\n  function readCookie");
  return Function(`"use strict"; return (${src.slice(start, end).trim().replace(/;$/, "")});`)();
}

// An English dictionary value whose BM text differs is untranslated if a BM page shows it as a whole text run.
function englishPatterns(dict) {
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return Object.entries(dict.en)
    .filter(([k, en]) => /[A-Za-z]{2}/.test(en) && dict.ms[k] !== undefined && dict.ms[k] !== en)
    .map(([k, en]) => ({ key: k, en, re: new RegExp(`^${esc(en).replace(/\\\{\w+\\\}/g, ".+")}$`) }));
}

const freePort = () => new Promise((ok) => { const s = createServer().listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => ok(p)); }); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function poll(fn, ms, what) {
  const end = Date.now() + ms;
  for (;;) { try { const v = await fn(); if (v) return v; } catch { /* not up yet */ } if (Date.now() > end) throw new Error(`timeout waiting for ${what}`); await sleep(250); }
}

async function cdpSession(cdpPort) {
  const targets = await (await fetch(`http://127.0.0.1:${cdpPort}/json`)).json();
  const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
  let seq = 0; const pending = new Map(); const waiters = [];
  ws.onmessage = (m) => {
    const msg = JSON.parse(m.data);
    if (msg.id && pending.has(msg.id)) { const { ok, bad } = pending.get(msg.id); pending.delete(msg.id); msg.error ? bad(new Error(msg.error.message)) : ok(msg.result); }
    if (msg.method) waiters.splice(0).forEach((w) => (w.method === msg.method ? w.ok(msg.params) : waiters.push(w)));
  };
  const send = (method, params = {}) => new Promise((ok, bad) => { const id = ++seq; pending.set(id, { ok, bad }); ws.send(JSON.stringify({ id, method, params })); });
  const js = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  };
  const goto = async (url) => { const loaded = new Promise((ok) => waiters.push({ method: "Page.loadEventFired", ok })); await send("Page.navigate", { url }); await loaded; };
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable");
  return { send, js, goto, close: () => ws.close() };
}

// Visible text runs (each element's own text nodes), plus placeholders and the EN/BM switch state.
const COLLECT = `(() => {
  const seen = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none"; };
  const runs = [];
  for (const el of document.body.querySelectorAll("*")) {
    if (["SCRIPT", "STYLE", "NOSCRIPT"].includes(el.tagName) || !seen(el)) continue;
    const own = Array.from(el.childNodes).filter((n) => n.nodeType === 3).map((n) => n.textContent).join(" ").replace(/\\s+/g, " ").trim();
    if (own) runs.push(own);
    const ph = el.getAttribute("placeholder"); if (ph) runs.push(ph.trim());
    if (el.tagName === "SELECT" && el.selectedIndex >= 0) runs.push(el.options[el.selectedIndex].text.trim());
  }
  const sw = document.querySelector('[data-lang-val="ms"]');
  return { runs, lang: document.documentElement.lang, switchVisible: Boolean(sw && seen(sw)) };
})()`;

function problems(page, lang, state, patterns) {
  const out = [];
  if (!state.switchVisible) out.push("no visible EN/BM switch");
  for (const run of new Set(state.runs)) {
    if (/^[a-z][A-Za-z]+(\.[a-zA-Z0-9]+)+$/.test(run)) out.push(`raw i18n key: "${run}"`);
    if (OLD_ACTION_NAMES.includes(run)) out.push(`old action name: "${run}"`);
    if (lang !== "ms") continue;
    const known = KNOWN_ENGLISH.find((k) => run.includes(k));
    if (known) out.push(`English: "${run.slice(0, 80)}"`);
    else { const hit = patterns.find((p) => p.re.test(run)); if (hit) out.push(`English (${hit.key}): "${run.slice(0, 80)}"`); }
  }
  if (lang === "ms" && state.lang !== "ms") out.push(`<html lang="${state.lang}">, expected ms`);
  return out.map((p) => `${page} [${lang}]: ${p}`);
}

async function main() {
  const dict = loadDict();
  const patterns = englishPatterns(dict);
  const [port, cdpPort] = [await freePort(), await freePort()];
  const state = mkdtempSync(join(tmpdir(), "uum-bm-check-"));
  const base = `http://127.0.0.1:${port}`;
  const env = { ...process.env, GEMINI_API_KEY: "", GROQ_API_KEY: "", OPENROUTER_API_KEY: "", OLLAMA_FALLBACK: "0", USERS_DB_PATH: join(state, "users.db") };
  const server = spawn(join(ROOT, "venv/bin/python"), ["-m", "uvicorn", "web_app:app", "--host", "127.0.0.1", "--port", String(port)], { cwd: ROOT, env, stdio: "ignore", detached: true });
  const chrome = spawn("google-chrome", ["--headless=new", "--no-first-run", "--no-default-browser-check", "--disable-gpu",
    `--remote-debugging-port=${cdpPort}`, `--user-data-dir=${join(state, "chrome")}`, "--window-size=1440,900", "about:blank"], { stdio: "ignore", detached: true });
  let cdp;
  try {
    await poll(async () => (await fetch(`${base}/health`)).ok, 90000, "server /health");
    await poll(async () => (await fetch(`http://127.0.0.1:${cdpPort}/json/version`)).ok, 20000, "Chrome CDP");
    cdp = await cdpSession(cdpPort);
    if (SHOTS) mkdirSync(SHOTS, { recursive: true });
    const failures = [];
    for (const lang of ["ms", "en"]) {
      for (const [name, path, ready] of PAGES) {
        await cdp.send("Network.setCookie", { name: "uum_lang", value: lang, url: base });
        await cdp.goto(`${base}/welcome`);
        await cdp.js("localStorage.clear()");
        await cdp.goto(base + path);
        await poll(() => cdp.js(ready), 30000, `${name} to render`);
        await sleep(600); // let late renders (counts, async labels) settle before reading
        failures.push(...problems(name, lang, await cdp.js(COLLECT), patterns));
        if (SHOTS) {
          const { data } = await cdp.send("Page.captureScreenshot", { format: "png" });
          writeFileSync(join(SHOTS, `${lang}-${name}.png`), Buffer.from(data, "base64"));
        }
      }
    }
    if (failures.length) { console.log(failures.join("\n")); console.log(`FAIL: ${failures.length} problem(s)`); process.exitCode = 1; }
    else console.log(`OK: ${PAGES.length} pages in BM and EN, no English UI text in BM, switch on every page`);
  } finally {
    cdp?.close();
    for (const p of [chrome, server]) { try { process.kill(-p.pid, "SIGTERM"); } catch { /* already gone */ } }
    await sleep(300);
    rmSync(state, { recursive: true, force: true });
  }
}

main().catch((e) => { console.error(`FAIL: ${e.message}`); process.exitCode = 1; });
