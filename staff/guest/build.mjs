// Reuse the pinned UI toolchain. No staff application imports or assets.
import { build } from "vite";
import { readFile, writeFile } from "node:fs/promises";
const result = await build({
  configFile: false,
  publicDir: false,
  build: {
    write: false,
    target: "es2022",
    modulePreload: false,
    rollupOptions: {
      input: "guest/client.tsx",
      output: { codeSplitting: false },
    },
  },
});
const chunks = result.output;
if (chunks.length !== 1 || chunks[0].type !== "chunk")
  throw Error("Unexpected guest dependencies");
const asset = "../backend/fashion_api/guest.js";
if (process.argv.includes("--check")) {
  if ((await readFile(asset, "utf8")) !== chunks[0].code)
    throw Error("Rebuild the guest client before packaging");
} else await writeFile(asset, chunks[0].code);
