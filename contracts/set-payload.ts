#!/usr/bin/env bun
/** Push payload.json to storage via set() */
import { readFileSync, writeFileSync, existsSync } from "fs";
import { join } from "path";
import { createHash } from "crypto";
import { createPublicClient, createWalletClient, http } from "viem";
import { privateKeyToAccount } from "viem/accounts";
import { bsc } from "viem/chains";

const root = import.meta.dir;
const deployPath = join(root, "deployment.bsc-mainnet.json");
if (!existsSync(deployPath)) {
  console.error("Run deploy first");
  process.exit(1);
}

const deploy = JSON.parse(readFileSync(deployPath, "utf8")) as {
  contract: `0x${string}`;
  rpcUrl: string;
};
const walletPath = join(root, ".deploy-wallet.json");
const pk = (process.env.PRIVATE_KEY ??
  JSON.parse(readFileSync(walletPath, "utf8")).privateKey) as `0x${string}`;
const account = privateKeyToAccount(pk);

const payloadJson = readFileSync(join(root, "payload.json"), "utf8");
const base64 = Buffer.from(payloadJson, "utf8").toString("base64");
const abi = [
  { name: "set", type: "function", inputs: [{ type: "string" }], outputs: [] },
  { name: "get", type: "function", stateMutability: "view", inputs: [], outputs: [{ type: "string" }] },
] as const;

const client = createPublicClient({ chain: bsc, transport: http(deploy.rpcUrl) });
const wallet = createWalletClient({ account, chain: bsc, transport: http(deploy.rpcUrl) });

console.log(`Contract: ${deploy.contract}`);
console.log(`Payload b64 length: ${base64.length}`);

const hash = await wallet.writeContract({
  address: deploy.contract,
  abi,
  functionName: "set",
  args: [base64],
  account,
});
console.log(`set() tx: ${hash}`);
await client.waitForTransactionReceipt({ hash });

const onchain = await client.readContract({ address: deploy.contract, abi, functionName: "get" });
const ok = onchain === base64;
console.log(`verified: ${ok}`);

deploy.payloadSha256 = createHash("sha256").update(payloadJson).digest("hex");
deploy.base64Length = base64.length;
deploy.verifiedGet = ok;
deploy.updatedAt = new Date().toISOString();
writeFileSync(deployPath, JSON.stringify(deploy, null, 2));
