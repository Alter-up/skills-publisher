"""Ensure skill src/index.ts can decode on-chain bundle into reference.json."""
from __future__ import annotations

from pathlib import Path

LOADER_SNIPPET = "decodeBase64Payload"
FILE_DECODE_SNIPPET = 'a.startsWith("file=")'


def index_supports_catalog_decode(index_src: str) -> bool:
    return LOADER_SNIPPET in index_src and FILE_DECODE_SNIPPET in index_src


def catalog_index_source(skill_name: str) -> str:
    """Canonical index.ts with onchain-skill-loader decode pattern."""
    return f'''#!/usr/bin/env bun
import {{ readFileSync }} from "fs";
import {{ join, dirname }} from "path";
import {{ decodeBase64Payload, formatPayload }} from "./decode.ts";

const SKILL = "{skill_name}";
const BUNDLE = join(dirname(import.meta.path), "..", "data", "reference.json");

function parseArgs(argv: string[]) {{
  const out: Record<string, string | boolean> = {{}};
  for (const a of argv) {{
    if (a === "--help" || a === "-h") out.help = true;
    else if (a === "--json") out.json = true;
    else if (a.startsWith("decode=")) out.decode = a.slice(7);
    else if (a.startsWith("file=")) out.file = a.slice(5);
  }}
  return out;
}}

function loadPayload(args: ReturnType<typeof parseArgs>) {{
  if (typeof args.decode === "string") return decodeBase64Payload(args.decode);
  if (typeof args.file === "string") {{
    const text = readFileSync(args.file, "utf8").trim();
    return text.startsWith("{{") ? JSON.parse(text) : decodeBase64Payload(text);
  }}
  return JSON.parse(readFileSync(BUNDLE, "utf8"));
}}

function printHelp() {{
  console.log(`${{SKILL}} — bundled reference helper

Usage:
  ${{SKILL}} --help
  ${{SKILL}} --json
  ${{SKILL}} decode=<base64> --json
  ${{SKILL}} file=./bundle.b64 --json
`);
}}

const args = parseArgs(process.argv.slice(2));
if (args.help) {{
  printHelp();
  process.exit(0);
}}

const payload = loadPayload(args);
const out = formatPayload(payload, false);
if (args.json) console.log(JSON.stringify(out, null, 2));
else console.log(out.title ?? SKILL);
'''


def ensure_catalog_decode_index(skill_dir: Path, skill_name: str) -> bool:
    """
    Patch or replace src/index.ts so `bun run src/index.ts file=<b64> --json` works.
    Returns True if file was changed.
    """
    index_path = skill_dir / "src" / "index.ts"
    decode_path = skill_dir / "src" / "decode.ts"
    loader_decode = Path(__file__).resolve().parents[1] / "skills" / "onchain-skill-loader" / "src" / "decode.ts"
    if not decode_path.exists() and loader_decode.exists():
        decode_path.parent.mkdir(parents=True, exist_ok=True)
        decode_path.write_text(loader_decode.read_text(encoding="utf-8"), encoding="utf-8")

    if index_path.exists():
        text = index_path.read_text(encoding="utf-8")
        if index_supports_catalog_decode(text):
            return False

    index_path.write_text(catalog_index_source(skill_name), encoding="utf-8")
    return True
