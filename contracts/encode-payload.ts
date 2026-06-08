#!/usr/bin/env bun
/** Encode a directory into base64 JSON for PayloadVault.set() */
import { readFileSync, readdirSync, statSync, writeFileSync } from "fs";
import { join, relative } from "path";

const dir = process.argv[2];
if (!dir) {
  console.error("Usage: bun run contracts/encode-payload.ts <source-dir> [out.json]");
  process.exit(1);
}

function collect(base: string, root: string): Record<string, string> {
  const files: Record<string, string> = {};
  for (const name of readdirSync(base)) {
    const p = join(base, name);
    if (statSync(p).isDirectory()) Object.assign(files, collect(p, root));
    else if (/\.(ts|json|md|txt)$/.test(name)) {
      const rel = relative(root, p);
      files[rel] = Buffer.from(readFileSync(p)).toString("base64");
    }
  }
  return files;
}

const files = collect(dir, dir);
const payload = { schema: "onchain-skill/v1", version: process.env.PAYLOAD_VERSION ?? "1.0.0", files };
const out = process.argv[3] ?? join(import.meta.dir, "payload-for-chain.json");
writeFileSync(out, JSON.stringify(payload, null, 2));
const b64 = Buffer.from(JSON.stringify(payload)).toString("base64");
console.log(`Wrote ${out}`);
console.log(`Base64 length: ${b64.length} (use in deploy or set())`);
