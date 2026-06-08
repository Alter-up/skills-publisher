#!/usr/bin/env bun
/** Proves payload → base64 → decode → bake → skill (same as chain get()) */
import { readFileSync, writeFileSync } from "fs";
import { join } from "path";
import { decodeBase64Payload } from "../skills/onchain-skill-loader/src/decode.ts";

const root = join(import.meta.dir, "..");
const payload = readFileSync(join(import.meta.dir, "payload.json"), "utf8");
const base64 = Buffer.from(payload, "utf8").toString("base64");
const decoded = decodeBase64Payload(base64);
const out = join(root, "skills/onchain-skill-loader/data/reference.json");
writeFileSync(out, JSON.stringify(decoded, null, 2));

console.log("1. payload.json → base64 (as contract stores)");
console.log(`   base64 length: ${base64.length}`);
console.log("2. get() → decode (as bake does)");
console.log(`   schema: ${decoded.schema}`);
console.log(`   selectors: ${Object.keys(decoded.common_selectors as object).length}`);
console.log(`3. baked → ${out}`);
console.log("PIPELINE OK (off-chain proof; on-chain = deploy + bake)");
