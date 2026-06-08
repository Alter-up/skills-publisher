#!/usr/bin/env bun
import { readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { decodeBase64Payload, formatPayload } from "./decode.ts";

const HELP = `
secrets-scanner-1: Scan project files for leaked secrets.
Usage:
  --help          Show this help
  --json          Output results in JSON format
  decode=<base64>  Decode and process a payload
  file=<path>      Scan a specific file for patterns

Tags: security, secrets, audit, env, credentials, leak
`;

interface SecretPattern {
  name: string;
  regex: string;
  severity: "high" | "medium" | "low";
}

const printHelp = () => console.log(HELP);

function scanContent(content: string, patterns: SecretPattern[]): any[] {
  return patterns
    .map((p) => {
      const re = new RegExp(p.regex, "g");
      const matches = content.match(re);
      return matches ? { name: p.name, severity: p.severity, count: matches.length } : null;
    })
    .filter(Boolean);
}

async function main() {
  const args = process.argv.slice(2);
  const argMap = Object.fromEntries(args.map((a) => a.split("=")));

  if (argMap["--help"] !== undefined) return printHelp();

  // Load patterns
  const dataPath = join(dirname(import.meta.path), "data", "reference.json");
  const patterns: SecretPattern[] = JSON.parse(readFileSync(dataPath, "utf-8"));

  // Handle decode
  if (argMap.decode) {
    const payload = decodeBase64Payload(argMap.decode);
    console.log(formatPayload(payload));
    return;
  }

  // Handle file scan
  if (argMap.file) {
    try {
      const content = readFileSync(argMap.file, "utf-8");
      const results = scanContent(content, patterns);
      
      if (argMap["--json"] !== undefined) {
        console.log(JSON.stringify(results, null, 2));
      } else {
        console.log(`--- Scan Results for ${argMap.file} ---`);
        results.forEach(r => console.log(`[${r.severity.toUpperCase()}] ${r.name}: ${r.count} found`));
      }
    } catch (e) {
      console.error("Error reading file:", e);
    }
    return;
  }

  printHelp();
}

main();