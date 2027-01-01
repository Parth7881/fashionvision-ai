import { createHash } from "node:crypto";
import {
  existsSync,
  readFileSync,
  writeFileSync,
  readdirSync,
  statSync,
} from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { overlay } from "./desktop.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const fixture = {
  api: "https://service.example.invalid",
  identity: "https://staff.fv.test.invalid",
  publishable: "sb_publishable_public_fixture",
};
export function policy(mode, env) {
  if (!["rehearse", "signed"].includes(mode))
    throw Error("Select rehearse or signed");
  const preview = mode === "rehearse";
  const cfg = preview
    ? fixture
    : {
        api: env.VITE_FV_API,
        identity: env.VITE_FV_IDENTITY,
        publishable: env.VITE_FV_PUBLISHABLE,
      };
  const config = overlay(cfg);
  config.bundle = { active: true };
  config.build = { beforeBuildCommand: "" };
  if (preview) {
    config.productName = "Fashion Vision Staff Rehearsal";
    config.identifier = "ai.fashionvision.staff.rehearsal";
    config.app.windows = [
      {
        label: "main",
        title: "Fashion Vision · Rehearsal only",
        width: 1100,
        height: 760,
        minWidth: 640,
        minHeight: 560,
        useHttpsScheme: true,
        devtools: false,
      },
    ];
  } else {
    const thumb = env.FV_WINDOWS_CERT;
    const ts = new URL(env.FV_WINDOWS_TIMESTAMP);
    if (
      !/^[A-F0-9]{40}$/.test(thumb ?? "") ||
      ts.protocol !== "https:" ||
      ts.username ||
      ts.password ||
      ts.search ||
      ts.hash ||
      !ts.hostname.includes(".")
    )
      throw Error("Missing approved Windows signer or timestamp service");
    for (const dest of [cfg.api, cfg.identity, ts.href]) {
      const host = new URL(dest).hostname;
      if (
        !/^[a-z0-9.-]+\.[a-z]{2,}$/.test(host) ||
        /(^|\.)(invalid|test|localhost|local|example|example\.com|example\.org|example\.net)$/.test(
          host,
        )
      )
        throw Error("Reserved or local endpoint");
    }
    if (cfg.publishable === fixture.publishable)
      throw Error("Fixture configuration");
    config.bundle.windows = {
      certificateThumbprint: thumb,
      digestAlgorithm: "sha256",
      timestampUrl: ts.href,
      tsp: true,
    };
  }
  return { cfg, config };
}
function run(cmd, args, env) {
  const result = spawnSync(cmd, args, {
    cwd: root,
    env,
    stdio: "inherit",
    windowsHide: true,
  });
  if (result.status !== 0) throw Error("Packaging step failed");
}
function digest(file) {
  return createHash("sha256").update(readFileSync(file)).digest("hex");
}
function build(mode) {
  if (process.platform !== "win32") throw Error("Use a Windows build host");
  const { cfg, config } = policy(mode, process.env);
  const env = { ...process.env };
  for (const key of Object.keys(env))
    if (/^(VITE_|TAURI_CONFIG|TAURI_SIGNING_|TAURI_PRIVATE_KEY)/i.test(key))
      delete env[key];
  if (readdirSync(root).some((f) => /^\.env($|\.)/i.test(f)))
    throw Error("Use a clean build directory without Vite environment files");
  Object.assign(env, {
    VITE_FV_API: cfg.api,
    VITE_FV_IDENTITY: cfg.identity,
    VITE_FV_PUBLISHABLE: cfg.publishable,
  });
  for (const k of [
    "STAFF_SETUP",
    "BRANCH_DESK",
    "CATALOGUE_IMPORT",
    "RECEIVING",
    "COUNTER",
    "OUTFIT_REVIEWS",
  ])
    env["VITE_FV_" + k] = "1";
  const target = resolve(root, env.CARGO_TARGET_DIR || "src-tauri/target");
  const out = join(target, "release");
  const bundle = join(out, "bundle", "nsis");
  const lock = join(root, "src-tauri", "Cargo.lock");
  const hash = digest(lock);
  const manifest = join(out, "staff-" + mode + ".json");
  if (existsSync(manifest))
    throw Error("Retain the previous manifest. Use a fresh build target.");
  if (existsSync(bundle) && readdirSync(bundle).some((x) => /\.exe$/i.test(x)))
    throw Error("Use a target without prior installers");
  if (mode === "signed" && existsSync(out))
    throw Error("A signed build requires a clean release directory");
  run(
    process.execPath,
    [join(root, "node_modules/typescript/bin/tsc"), "--noEmit"],
    env,
  );
  run(
    process.execPath,
    [join(root, "node_modules/vite/bin/vite.js"), "build"],
    env,
  );
  const started = Date.now();
  run(
    process.execPath,
    [
      join(root, "node_modules/@tauri-apps/cli/tauri.js"),
      "build",
      "--ci",
      "--bundles",
      "nsis",
      "--config",
      JSON.stringify(config),
      "--",
      "--locked",
    ],
    env,
  );
  if (digest(lock) !== hash) throw Error("Rust dependency change");
  const files = readdirSync(bundle).filter((n) => n.endsWith("-setup.exe"));
  if (files.length !== 1) throw Error("Expected one NSIS installer");
  const app = join(out, "fashionvision-staff.exe"),
    setup = join(bundle, files[0]);
  for (const file of [app, setup]) {
    const meta = statSync(file);
    if (!meta.isFile() || !meta.size || meta.mtimeMs < started - 2000)
      throw Error("Missing fresh artifact");
    if (mode === "signed")
      run(
        "powershell.exe",
        [
          "-NoProfile",
          "-NonInteractive",
          "-File",
          join(root, "tools", "verify-signature.ps1"),
          "-FilePath",
          file,
          "-ExpectedThumbprint",
          env.FV_WINDOWS_CERT,
        ],
        env,
      );
  }
  const evidence = {
    mode,
    configSha256: createHash("sha256")
      .update(JSON.stringify([cfg.api, cfg.identity, cfg.publishable]))
      .digest("hex"),
    identifier: config.identifier || "ai.fashionvision.staff",
    installer: files[0],
    version: JSON.parse(
      readFileSync(join(root, "src-tauri", "tauri.conf.json"), "utf8"),
    ).version,
    lockSha256: hash,
    appSha256: digest(app),
    installerSha256: digest(setup),
    verifiedPublisher: mode === "signed" ? env.FV_WINDOWS_CERT : null,
  };
  writeFileSync(manifest, JSON.stringify(evidence, null, 2) + "\n", {
    flag: "wx",
  });
  console.log(evidence);
}
if (process.argv[1] === fileURLToPath(import.meta.url)) build(process.argv[2]);
