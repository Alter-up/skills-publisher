import solc from "solc";
import { readFileSync, writeFileSync, mkdirSync } from "fs";
import { join, dirname } from "path";

const root = dirname(import.meta.path);
const source = readFileSync(join(root, "PayloadVault.sol"), "utf8");

const input = {
  language: "Solidity",
  sources: { "PayloadVault.sol": { content: source } },
  settings: {
    outputSelection: {
      "*": { "*": ["abi", "evm.bytecode.object"] },
    },
    optimizer: { enabled: true, runs: 200 },
  },
};

const output = JSON.parse(solc.compile(JSON.stringify(input)));
const errors = (output.errors ?? []).filter((e: { severity: string }) => e.severity === "error");
if (errors.length) {
  console.error(errors.map((e: { formattedMessage: string }) => e.formattedMessage).join("\n"));
  process.exit(1);
}

const contract = output.contracts["PayloadVault.sol"].PayloadVault;
const outDir = join(root, "artifacts");
mkdirSync(outDir, { recursive: true });
writeFileSync(
  join(outDir, "PayloadVault.json"),
  JSON.stringify({ abi: contract.abi, bytecode: `0x${contract.evm.bytecode.object}` }, null, 2),
);
console.log(`Compiled PayloadVault -> ${join(outDir, "PayloadVault.json")}`);
