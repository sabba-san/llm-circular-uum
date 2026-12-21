#!/usr/bin/env node
// Drive the headless Chrome that launch.sh started, over CDP, with no npm dependency (Node >= 22 global WebSocket).
// Usage: drive.mjs <CDP_PORT> <command> [args]
//   goto <url>                 navigate and wait for load
//   wait <css> [ms]            wait until a visible element matches (default 20000 ms)
//   waitjs <js-expr> [ms]      wait until the expression is truthy
//   click <css>                real mouse click at the element's centre
//   type <css> <text>          click the element, then insert text as keyboard input
//   press <Key>                Enter | Escape | Tab
//   text <css>                 print innerText of the first match
//   eval <js-expr>             print the JSON value of an expression (read-only checks: localStorage, counts)
//   shot <file.png>            full-viewport screenshot
// Exit code 1 with a message on any failure, so a journey stops at the first broken step.
const [port, cmd, ...args] = process.argv.slice(2);
if (!port || !cmd) { console.error("usage: drive.mjs <CDP_PORT> <command> [args]"); process.exit(2); }

const targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
const page = targets.find((t) => t.type === "page");
if (!page) { console.error("no page target"); process.exit(1); }
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
let seq = 0; const pending = new Map(); const waiters = [];
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id && pending.has(msg.id)) { const { ok, bad } = pending.get(msg.id); pending.delete(msg.id); msg.error ? bad(new Error(msg.error.message)) : ok(msg.result); }
  if (msg.method) waiters.filter((w) => w.method === msg.method).forEach((w) => w.ok(msg.params));
};
const send = (method, params = {}) => new Promise((ok, bad) => { const id = ++seq; pending.set(id, { ok, bad }); ws.send(JSON.stringify({ id, method, params })); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function js(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(`js error: ${r.exceptionDetails.exception?.description || r.exceptionDetails.text}`);
  return r.result.value;
}
const visible = (sel) => `(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (!e) return null;
  e.scrollIntoView({block: "center"}); const r = e.getBoundingClientRect();
  return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== "hidden" ? {x: r.x + r.width / 2, y: r.y + r.height / 2} : null; })()`;
async function until(expr, ms, what) {
  const end = Date.now() + ms;
  for (;;) { const v = await js(expr); if (v) return v; if (Date.now() > end) throw new Error(`timeout ${ms}ms waiting for ${what}`); await sleep(200); }
}
async function click(sel) {
  const p = await until(visible(sel), 10000, `clickable ${sel}`);
  for (const type of ["mouseMoved", "mousePressed", "mouseReleased"])
    await send("Input.dispatchMouseEvent", { type, x: p.x, y: p.y, button: "left", clickCount: 1 });
}
const KEYS = { Enter: 13, Escape: 27, Tab: 9 };

try {
  await send("Page.enable"); await send("Runtime.enable");
  switch (cmd) {
    case "goto": {
      const loaded = new Promise((ok) => waiters.push({ method: "Page.loadEventFired", ok }));
      await send("Page.navigate", { url: args[0] }); await loaded; console.log(`at ${await js("location.href")}`); break;
    }
    case "wait": await until(visible(args[0]), Number(args[1] || 20000), args[0]); console.log(`visible ${args[0]}`); break;
    case "waitjs": console.log(JSON.stringify(await until(args[0], Number(args[1] || 20000), args[0]))); break;
    case "click": await click(args[0]); console.log(`clicked ${args[0]}`); break;
    case "type": await click(args[0]); await send("Input.insertText", { text: args[1] }); console.log(`typed into ${args[0]}`); break;
    case "press": {
      const code = KEYS[args[0]]; if (!code) throw new Error(`unknown key ${args[0]}`);
      const base = { key: args[0], code: args[0], windowsVirtualKeyCode: code, nativeVirtualKeyCode: code };
      await send("Input.dispatchKeyEvent", { type: "keyDown", ...base, ...(code === 13 ? { text: "\r" } : {}) });
      await send("Input.dispatchKeyEvent", { type: "keyUp", ...base }); console.log(`pressed ${args[0]}`); break;
    }
    case "text": console.log(await until(`document.querySelector(${JSON.stringify(args[0])})?.innerText`, 5000, args[0])); break;
    case "eval": console.log(JSON.stringify(await js(args[0]))); break;
    case "shot": {
      const { data } = await send("Page.captureScreenshot", { format: "png" });
      (await import("node:fs")).writeFileSync(args[0], Buffer.from(data, "base64")); console.log(`saved ${args[0]}`); break;
    }
    default: throw new Error(`unknown command ${cmd}`);
  }
} catch (e) { console.error(`FAIL ${cmd} ${args.join(" ")}: ${e.message}`); process.exitCode = 1; }
ws.close();
