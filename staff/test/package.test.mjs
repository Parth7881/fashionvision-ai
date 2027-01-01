import { test } from "node:test";
import assert from "node:assert/strict";
import { policy } from "../tools/package.mjs";
const env = {
  VITE_FV_API: "https://api.retailfixture.dev",
  VITE_FV_IDENTITY: "https://identity.retailfixture.dev",
  VITE_FV_PUBLISHABLE: "sb_publishable_testonly_123",
  FV_WINDOWS_CERT: "A".repeat(40),
  FV_WINDOWS_TIMESTAMP: "https://timestamp.retailfixture.dev",
};
test("rehearsal has separate identity and excludes external configuration", () => {
  const { cfg, config } = policy("rehearse", env);
  assert.ok(cfg.api.endsWith(".invalid") && cfg.identity.endsWith(".invalid"));
  assert.equal(config.identifier, "ai.fashionvision.staff.rehearsal");
  assert.equal(config.app.windows[0].devtools, false);
  assert.ok(!JSON.stringify(config).includes("retailfixture"));
});
test("production overlay refuses fallback and invalid signing inputs", () => {
  assert.throws(() => policy(undefined, env));
  for (const bad of [
    { FV_WINDOWS_CERT: "" },
    { FV_WINDOWS_TIMESTAMP: "http://unsafe.invalid" },
    { VITE_FV_API: "https://service.example.invalid" },
    { VITE_FV_IDENTITY: "https://localhost" },
    { VITE_FV_API: env.VITE_FV_IDENTITY },
    { VITE_FV_PUBLISHABLE: "sb_publishable_public_fixture" },
  ])
    assert.throws(() => policy("signed", { ...env, ...bad }));
  const { config } = policy("signed", env);
  assert.equal(config.bundle.windows.digestAlgorithm, "sha256");
  assert.equal(config.bundle.windows.tsp, true);
  assert.equal(
    config.bundle.windows.certificateThumbprint,
    env.FV_WINDOWS_CERT,
  );
});
