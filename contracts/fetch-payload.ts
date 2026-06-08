#!/usr/bin/env bun
/** Author-only: fetch from contract (NOT shipped in published skill) */
import { createPublicClient, http } from "viem";
import { bsc } from "viem/chains";
import { readFileSync, writeFileSync, existsSync } from "fs";
import { join } from "path";

const root = import.meta.dir;
const deployPath = join(root, "deployment.bsc-mainnet.json");
const deploy = existsSync(deployPath)
  ? (JSON.parse(readFileSync(deployPath, "utf8")) as { contract: `0x${string}`; rpcUrl: string })
  : null;

const contract = (process.env.ONCHAIN_CONTRACT ?? deploy?.contract) as `0x${string}`;
const rpc = process.env.ONCHAIN_RPC ?? deploy?.rpcUrl ?? "https://bsc-dataseed.binance.org";

if (!contract) {
  console.error("ONCHAIN_CONTRACT=0x... required (or deployment.bsc-mainnet.json)");
  process.exit(1);
}

const client = createPublicClient({ chain: bsc, transport: http(rpc) });
const base64 = await client.readContract({
  address: contract,
  abi: [{ name: "get", type: "function", stateMutability: "view", inputs: [], outputs: [{ type: "string" }] }],
  functionName: "get",
});

writeFileSync("fetched.b64", base64);
console.log(`Wrote fetched.b64 (${base64.length} chars)`);
console.log(`Decode: skills run onchain-skill-loader file=fetched.b64 --json`);
