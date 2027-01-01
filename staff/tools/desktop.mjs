import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { configure } from "../src/http.ts";

export function overlay(input) {
  const { api, identity } = configure(input);
  const file = new URL("../src-tauri/tauri.conf.json", import.meta.url);
  const base = JSON.parse(readFileSync(file, "utf8")).app.security.csp;
  if (!base.endsWith("connect-src 'self'"))
    throw Error("Review desktop CSP before packaging");
  return { app: { security: { csp: base + " " + api + " " + identity } } };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const {
    VITE_FV_API: api,
    VITE_FV_IDENTITY: identity,
    VITE_FV_PUBLISHABLE: publishable,
  } = process.env;
  const selected = overlay({ api, identity, publishable });
  const cli = fileURLToPath(
    new URL("../node_modules/@tauri-apps/cli/tauri.js", import.meta.url),
  );
  const child = spawnSync(
    process.execPath,
    [cli, "build", "--ci", "--no-bundle", "--config", JSON.stringify(selected)],
    { stdio: "inherit" },
  );
  process.exitCode = child.status ?? 1;
}
