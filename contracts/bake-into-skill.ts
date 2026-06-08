#!/usr/bin/env bun
/**
 * AUTHOR-ONLY. Pull from BSC → bake into skill data/reference.json
 * --local  copy contracts/payload.json (test without chain)
 */
import { createPublicClient, http } from "viem";
import { bsc, bscTestnet } from "viem/chains";
import { readFileSync, writeFileSync, existsSync } from "fs";
import { join } from "path";
import { decodeBase64Payload } from "../skills/onchain-skill-loader/src/decode.ts";

const args = process.argv.slice(2);
const local = args.includes("--local");
const skill = args.find((a) => !a.startsWith("--")) ?? "onchain-skill-loader";
const out = join(import.meta.dir, "..", "skills", skill, "data", "reference.json");

if (local) {
  const payload = JSON.parse(readFileSync(join(import.meta.dir, "payload.json"), "utf8"));
  writeFileSync(out, JSON.stringify(payload, null, 2));
  console.log(`[local bake] Wrote ${out}`);
  process.exit(0);
}

let contract = process.env.ONCHAIN_CONTRACT as `0x${string}` | undefined;
let rpc = process.env.ONCHAIN_RPC;
let chain = bscTestnet;

for (const file of ["deployment.bsc-mainnet.json", "deployment.bsc-testnet.json"]) {
  const p = join(import.meta.dir, file);
  if (!contract && existsSync(p)) {
    const d = JSON.parse(readFileSync(p, "utf8")) as { contract: string; rpcUrl: string; chainId: number };
    contract = d.contract as `0x${string}`;
    rpc = rpc ?? d.rpcUrl;
    chain = d.chainId === 56 ? bsc : bscTestnet;
    break;
  }
}

rpc = rpc ?? "https://data-seed-prebsc-1-s1.binance.org:8545";

if (!contract) {
  console.error("ONCHAIN_CONTRACT=0x... required (or --local for test)");
  process.exit(1);
}

const client = createPublicClient({ chain, transport: http(rpc) });
const base64 = await client.readContract({
  address: contract,
  abi: [{ name: "get", type: "function", stateMutability: "view", inputs: [], outputs: [{ type: "string" }] }],
  functionName: "get",
});

const payload = decodeBase64Payload(base64);
writeFileSync(out, JSON.stringify(payload, null, 2));
console.log(`Baked → ${out}`);
console.log(`Next: ./scripts/publish-pr.sh ${skill}`);
