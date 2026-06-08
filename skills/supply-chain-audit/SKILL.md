---
name: supply-chain-audit
description: Audit repositories for supply chain and security risks — leaked secrets, risky npm install scripts, missing lockfiles, suspicious dependencies, and unsafe code patterns. Use when performing security audits, preparing for skills.sh audits, Socket/Snyk-style reviews, CI security gates, or before publishing agent skills.
displayName: Supply Chain Security Audit
category: Development Tools
tags: [security, audit, supply-chain, secrets, dependencies, socket, snyk, skills-sh]
---

# Supply Chain Security Audit

Local security audit aligned with demand on [skills.sh/audits](https://www.skills.sh/audits) — secrets, dependencies, install scripts, config leaks.

## What It Does

- Scans source for leaked credentials (AWS, GitHub tokens, API keys, passwords)
- Flags risky `preinstall`/`postinstall` scripts (curl, wget, bash)
- Detects missing lockfiles and committed `.env` files
- Reviews suspicious dependency names (typosquat hints)
- Reports eval, innerHTML, insecure HTTP patterns

## Usage

```bash
skills run supply-chain-audit path=.
```

```bash
skills run supply-chain-audit path=./src output=audit-report.md
```

```bash
skills run supply-chain-audit --path . --json
```

## Options

| Option | Description |
|--------|-------------|
| `path=<dir>` | Directory to scan (default `.`) |
| `output=<file>` | Write Markdown report |
| `--json` | Machine-readable JSON |

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | No findings |
| 1 | Medium/low findings |
| 2 | Critical findings |

## Requirements

- Bun runtime
- No API keys; fully offline scan
