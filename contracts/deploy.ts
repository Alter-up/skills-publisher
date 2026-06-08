import { readFileSync, writeFileSync, existsSync } from "fs";
import { join, dirname } from "path";
import { createHash } from "crypto";
import { createPublicClient, createWalletClient, http, parseEther } from "viem";
import { privateKeyToAccount, generatePrivateKey } from "viem/accounts";
import { bsc, bscTestnet } from "viem/chains";

const root = dirname(import.meta.path);
const artifactPath = join(root, "artifacts", "PayloadVault.json");
const walletPath = join(root, ".deploy-wallet.json");
const payloadPath = join(root, "payload.json");

const network = (process.env.BSC_NETWORK ?? "testnet").toLowerCase();
const isMainnet = network === "mainnet" || network === "bsc";
const chain = isMainnet ? bsc : bscTestnet;
const networkName = isMainnet ? "bsc-mainnet" : "bsc-testnet";
const deploymentPath = join(root, `deployment.${networkName}.json`);
const defaultRpc = isMainnet
  ? "https://bsc-dataseed.binance.org"
  : "https://data-seed-prebsc-1-s1.binance.org:8545";
const minBalance = isMainnet ? parseEther("0.00025") : parseEther("0.002");

if (!existsSync(artifactPath)) {
  console.error("Run: bun run compile");
  process.exit(1);
}

const artifact = JSON.parse(readFileSync(artifactPath, "utf8")) as {
  abi: readonly unknown[];
  bytecode: `0x${string}`;
};
const payloadJson = readFileSync(payloadPath, "utf8");
const base64Payload = Buffer.from(payloadJson, "utf8").toString("base64");

let privateKey: `0x${string}`;
if (process.env.PRIVATE_KEY) {
  privateKey = process.env.PRIVATE_KEY as `0x${string}`;
} else if (existsSync(walletPath)) {
  privateKey = JSON.parse(readFileSync(walletPath, "utf8")).privateKey;
} else {
  privateKey = generatePrivateKey();
  writeFileSync(walletPath, JSON.stringify({ privateKey }, null, 2));
}

const account = privateKeyToAccount(privateKey);
const rpcUrl = process.env.BSC_RPC ?? process.env.BSC_TESTNET_RPC ?? defaultRpc;

const publicClient = createPublicClient({ chain, transport: http(rpcUrl) });
const walletClient = createWalletClient({ account, chain, transport: http(rpcUrl) });

async function ensureFunds(): Promise<void> {
  const balance = await publicClient.getBalance({ address: account.address });
  if (balance >= minBalance) return;

  console.error(`Deployer ${account.address} needs BNB on ${networkName}`);
  console.error(`Balance: ${balance} wei (need >= ${minBalance} wei)`);
  if (!isMainnet) {
    console.error("Faucet: https://testnet.bnbchain.org/faucet-smart");
  } else {
    console.error("Send BNB on BSC mainnet to deployer address.");
  }
  process.exit(1);
}

console.log(`Network: ${networkName}`);
console.log(`Deployer: ${account.address}`);
console.log(`Payload base64 length: ${base64Payload.length}`);

await ensureFunds();

const hash = await walletClient.deployContract({
  abi: artifact.abi,
  bytecode: artifact.bytecode,
  args: [base64Payload],
  account,
});

console.log(`Deploy tx: ${hash}`);
const receipt = await publicClient.waitForTransactionReceipt({ hash });
const address = receipt.contractAddress;
if (!address) throw new Error("No contract address in receipt");

const onchain = await publicClient.readContract({
  address,
  abi: artifact.abi,
  functionName: "get",
});

const deployment = {
  network: networkName,
  chainId: chain.id,
  contract: address,
  deployer: account.address,
  txHash: hash,
  rpcUrl,
  payloadSha256: createHash("sha256").update(payloadJson).digest("hex"),
  base64Length: base64Payload.length,
  verifiedGet: onchain === base64Payload,
  deployedAt: new Date().toISOString(),
};

writeFileSync(deploymentPath, JSON.stringify(deployment, null, 2));

console.log(`Contract: ${address}`);
console.log(`${deploymentPath} written`);
console.log(`eth_call get() verified: ${deployment.verifiedGet}`);
if (isMainnet) {
  console.log(`BscScan: https://bscscan.com/address/${address}`);
}
