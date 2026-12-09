// Pulls named top-level function declarations out of static/app.js so the
// browser IIFE can be unit-tested in Node without a DOM or a bundler.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const APP_JS = fileURLToPath(new URL("../../static/app.js", import.meta.url));

function sliceFunction(source, name) {
  const start = source.indexOf(`function ${name}(`);
  if (start < 0) throw new Error(`function ${name} not found in static/app.js`);
  const bodyStart = source.indexOf("{", source.indexOf(")", start));
  let depth = 0;
  for (let i = bodyStart; i < source.length; i += 1) {
    if (source[i] === "{") depth += 1;
    if (source[i] === "}") {
      depth -= 1;
      if (depth === 0) return source.slice(start, i + 1);
    }
  }
  throw new Error(`unbalanced braces in function ${name}`);
}

// Returns an object of the requested functions, compiled with `deps` as free variables.
export function loadAppFunctions(names, deps) {
  const source = readFileSync(APP_JS, "utf8");
  const bodies = names.map((name) => sliceFunction(source, name)).join("\n");
  const depNames = Object.keys(deps);
  const factory = new Function(...depNames, `${bodies}\nreturn { ${names.join(", ")} };`);
  return factory(...depNames.map((key) => deps[key]));
}
