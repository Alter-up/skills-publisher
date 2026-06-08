#!/usr/bin/env bun

import { readFile, stat } from "fs/promises";
import { join, basename } from "path";
import { existsSync } from "fs";

const SKILL = "supply-chain-audit";

interface Finding {
  id: string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | "INFO";
  category: "secrets" | "dependencies" | "scripts" | "config" | "code";
  file: string;
  line?: number;
  message: string;
  recommendation: string;
}

const SECRET_PATTERNS: Array<{ id: string; regex: RegExp; severity: Finding["severity"]; label: string }> = [
  { id: "aws-key", regex: /AKIA[0-9A-Z]{16}/, severity: "CRITICAL", label: "AWS access key" },
  { id: "private-key", regex: /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/, severity: "CRITICAL", label: "Private key block" },
  { id: "gh-token", regex: /gh[pousr]_[A-Za-z0-9_]{20,}/, severity: "CRITICAL", label: "GitHub token" },
  { id: "api-key", regex: /(?:api[_-]?key|apikey)\s*[:=]\s*['"][^'"]{12,}['"]/i, severity: "HIGH", label: "Hardcoded API key" },
  { id: "password", regex: /(?:password|passwd|pwd)\s*[:=]\s*['"][^'"]{6,}['"]/i, severity: "HIGH", label: "Hardcoded password" },
  { id: "bearer", regex: /Bearer\s+[A-Za-z0-9._-]{20,}/, severity: "HIGH", label: "Bearer token in source" },
];

const CODE_PATTERNS: Array<{ id: string; regex: RegExp; severity: Finding["severity"]; label: string }> = [
  { id: "eval", regex: /\beval\s*\(/, severity: "MEDIUM", label: "eval() usage" },
  { id: "innerhtml", regex: /\.innerHTML\s*=/, severity: "MEDIUM", label: "innerHTML assignment" },
  { id: "dangerously", regex: /dangerouslySetInnerHTML/, severity: "MEDIUM", label: "dangerouslySetInnerHTML" },
  { id: "http-url", regex: /http:\/\/(?!localhost|127\.0\.0\.1|0\.0\.0\.0)/, severity: "LOW", label: "Insecure HTTP URL" },
];

const RISKY_SCRIPT = /(?:curl|wget|bash\s+-c|sh\s+-c|powershell|Invoke-WebRequest).*(?:\||;|\$\()/i;
const TYPO_SQUAT = /(?:lodahs|reqeusts|crossenv|event-stream|ua-parser-js-malware)/i;

function parseArgs(argv: string[]) {
  const out: Record<string, string | boolean> = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--help" || a === "-h") out.help = true;
    else if (a === "--json") out.json = true;
    else if (a.startsWith("path=")) out.path = a.slice(5);
    else if (a === "--path" && argv[i + 1]) { out.path = argv[++i]; }
    else if (a.startsWith("output=")) out.output = a.slice(7);
  }
  out.path = (out.path as string) || ".";
  return out;
}

function printHelp() {
  console.log(`${SKILL} — supply chain & repo security audit (Socket/Snyk-style)

Usage:
  ${SKILL} path=./src
  ${SKILL} --path . --json
  ${SKILL} path=. output=audit.md

Checks:
  - Leaked secrets (AWS, GitHub tokens, API keys, passwords)
  - Risky npm lifecycle scripts (curl|bash in preinstall/postinstall)
  - Missing lockfiles, committed .env files
  - Suspicious dependency names, eval/innerHTML patterns

Aligns with security audit demand on skills.sh/audits.
`);
}

async function scanFile(path: string, rel: string, findings: Finding[]) {
  let content: string;
  try {
    content = await readFile(path, "utf8");
  } catch {
    return;
  }
  const lines = content.split("\n");
  const isPkg = basename(rel) === "package.json";

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (line.includes("regex:") && line.includes("severity:")) continue;

    for (const p of SECRET_PATTERNS) {
      if (p.regex.test(line)) {
        findings.push({
          id: p.id,
          severity: p.severity,
          category: "secrets",
          file: rel,
          line: i + 1,
          message: `${p.label} detected`,
          recommendation: "Rotate credential and move to environment variables or secret manager.",
        });
      }
    }
    for (const p of CODE_PATTERNS) {
      if (p.regex.test(line)) {
        findings.push({
          id: p.id,
          severity: p.severity,
          category: "code",
          file: rel,
          line: i + 1,
          message: p.label,
          recommendation: "Review for XSS/code injection; prefer safe APIs.",
        });
      }
    }
    if (isPkg && /"(pre|post)install"/.test(line) && RISKY_SCRIPT.test(content)) {
      findings.push({
        id: "risky-lifecycle",
        severity: "HIGH",
        category: "scripts",
        file: rel,
        line: i + 1,
        message: "Risky install lifecycle script (curl/wget/bash)",
        recommendation: "Audit install scripts; prefer lockfile-only installs in CI.",
      });
    }
  }

  if (isPkg) {
    try {
      const pkg = JSON.parse(content) as { dependencies?: Record<string, string>; devDependencies?: Record<string, string> };
      const deps = { ...pkg.dependencies, ...pkg.devDependencies };
      for (const name of Object.keys(deps ?? {})) {
        if (TYPO_SQUAT.test(name) || /-[a-z]{1,3}$/.test(name) && name.length < 6) {
          findings.push({
            id: "suspicious-dep",
            severity: "MEDIUM",
            category: "dependencies",
            file: rel,
            message: `Review dependency name: ${name}`,
            recommendation: "Verify package provenance on npm/PyPI; check for typosquatting.",
          });
        }
      }
    } catch { /* ignore */ }
  }
}

async function scanTree(root: string, findings: Finding[]): Promise<number> {
  const glob = new Bun.Glob("**/*.{js,ts,tsx,jsx,mjs,cjs,json,yml,yaml,env,sh,bash,py,go,rs,toml,lock}");
  let count = 0;
  const skip = ["/node_modules/", "/.git/", "/dist/", "/build/", "/vendor/"];

  for await (const rel of glob.scan({ cwd: root, onlyFiles: true })) {
    if (skip.some((s) => rel.includes(s.slice(1)))) continue;
    count++;
    await scanFile(join(root, rel), rel, findings);
  }

  if (existsSync(join(root, "package.json"))) {
    const locks = ["package-lock.json", "bun.lock", "pnpm-lock.yaml", "yarn.lock"];
    if (!locks.some((l) => existsSync(join(root, l)))) {
      findings.push({
        id: "no-lockfile",
        severity: "MEDIUM",
        category: "dependencies",
        file: "package.json",
        message: "package.json without lockfile",
        recommendation: "Commit a lockfile for reproducible, auditable installs.",
      });
    }
  }

  if (existsSync(join(root, ".env")) && !existsSync(join(root, ".env.example"))) {
    findings.push({
      id: "committed-env",
      severity: "HIGH",
      category: "config",
      file: ".env",
      message: ".env present without .env.example template",
      recommendation: "Never commit secrets; use .env.example with placeholders only.",
    });
  }

  return count;
}

function renderMarkdown(root: string, files: number, findings: Finding[]): string {
  const bySev = (s: Finding["severity"]) => findings.filter((f) => f.severity === s);
  let md = `# Supply Chain Security Audit\n\n`;
  md += `- **Path:** ${root}\n- **Files scanned:** ${files}\n- **Findings:** ${findings.length}\n\n`;
  for (const sev of ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"] as const) {
    const group = bySev(sev);
    if (!group.length) continue;
    md += `## ${sev} (${group.length})\n\n`;
    for (const f of group) {
      md += `- **${f.file}${f.line ? `:${f.line}` : ""}** — ${f.message}\n`;
      md += `  - *${f.recommendation}*\n`;
    }
    md += "\n";
  }
  return md;
}

const args = parseArgs(process.argv.slice(2));
if (args.help) {
  printHelp();
  process.exit(0);
}

const root = args.path as string;
const findings: Finding[] = [];
const files = await scanTree(root, findings);
findings.sort((a, b) => a.severity.localeCompare(b.severity) || a.file.localeCompare(b.file));

const summary = {
  skill: SKILL,
  path: root,
  filesScanned: files,
  findingsCount: findings.length,
  critical: findings.filter((f) => f.severity === "CRITICAL").length,
  high: findings.filter((f) => f.severity === "HIGH").length,
  findings,
};

if (args.json) {
  console.log(JSON.stringify(summary, null, 2));
} else {
  console.log(renderMarkdown(root, files, findings));
}

if (args.output) {
  await Bun.write(args.output as string, renderMarkdown(root, files, findings));
  console.error(`Wrote ${args.output}`);
}

process.exit(findings.some((f) => f.severity === "CRITICAL") ? 2 : findings.length ? 1 : 0);
