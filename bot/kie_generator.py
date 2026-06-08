"""Generate skill src/index.ts via kie.ai from topic metadata."""
from __future__ import annotations

import os
import re
from pathlib import Path

import httpx
from dotenv import load_dotenv

from bot.catalog_loader import catalog_index_source, index_supports_catalog_decode
from bot.topics import Topic

ROOT = Path(__file__).resolve().parents[1]
YT_ENV = Path("/Users/mariam/Downloads/youtube-email-parser-bot/.env")

if YT_ENV.exists():
    load_dotenv(YT_ENV)
load_dotenv(ROOT / ".env")

API_KEY = os.getenv("KIE_AI_API_KEY", "").strip()
MODEL = os.getenv("KIE_SKILL_MODEL", os.getenv("KIE_MODEL", "gemini-2.5-flash")).strip()
TIMEOUT = float(os.getenv("KIE_REQUEST_TIMEOUT", "120"))

LOAD_PAYLOAD_PATTERN = """function loadPayload(args: ReturnType<typeof parseArgs>) {
  if (typeof args.decode === "string") {
    return decodeBase64Payload(args.decode);
  }
  if (typeof args.file === "string") {
    const text = readFileSync(args.file, "utf8").trim();
    return text.startsWith("{") ? JSON.parse(text) : decodeBase64Payload(text);
  }
  return JSON.parse(readFileSync(BUNDLE, "utf8"));
}"""


def _proxy() -> str | None:
    p = os.getenv("KIE_HTTP_PROXY", "").strip()
    if p:
        return p
    u = os.getenv("PROXY4U_USER", "").strip()
    pw = os.getenv("PROXY4U_PASS", "").strip()
    if u and pw:
        return f"socks5://{u}:{pw}@151.247.121.63:59101"
    return None


def _base_url(model: str) -> str:
    m = model.lower()
    if m.startswith("gemini"):
        return f"https://api.kie.ai/{m}/v1"
    return os.getenv("KIE_GPT_BASE_URL", "https://api.kie.ai/gpt-5-2/v1")


def _extract_ts(text: str) -> str | None:
    raw = text.strip()
    m = re.search(r"```(?:typescript|ts)?\s*([\s\S]*?)```", raw, re.I)
    if m:
        return m.group(1).strip()
    if raw.startswith("#!/usr/bin/env bun") or "export " in raw or "function " in raw:
        return raw
    return None


def _fallback_index(skill_name: str) -> str:
    return catalog_index_source(skill_name)


def _accept_kie_index(ts: str) -> bool:
    if not index_supports_catalog_decode(ts):
        return False
    if "loadPayload" not in ts:
        return False
    if 'text.startsWith("{")' not in ts and "text.startsWith('{')" not in ts:
        return False
    bad = ("fetch(", "axios", "child_process", "exec(", "eval(")
    return not any(b in ts for b in bad)


def kie_enabled() -> bool:
    return bool(API_KEY and not API_KEY.startswith("your_"))


def generate_index_ts(topic: Topic, skill_name: str) -> tuple[str, str]:
    """
    Returns (typescript_source, source_label).
    source_label: 'kie' | 'fallback'
    """
    if not kie_enabled():
        return _fallback_index(skill_name), "fallback"

    system = (
        "You write Bun/TypeScript skills for the @hasna/skills registry. "
        "Output ONLY one typescript code block. No markdown outside the fence."
    )
    user = f"""Write `src/index.ts` for skill `{skill_name}`.

Topic: {topic.topic}
Description: {topic.description or topic.note}
Tags: {", ".join(topic.tags)}
Category: {topic.category}

Requirements (strict — skills.sh audit):
- Bun runtime, file starts with #!/usr/bin/env bun
- import: `import {{ decodeBase64Payload, formatPayload }} from "./decode.ts"`
- import readFileSync, join, dirname from fs/path
- const BUNDLE = join(dirname(import.meta.path), "..", "data", "reference.json")
- parseArgs MUST support: --help, --json, decode=<base64>, file=<path>
- MUST include this exact loadPayload pattern (onchain-skill-loader):

{LOAD_PAYLOAD_PATTERN}

- After loadPayload, add topic-specific logic for `{topic.topic}` using payload.hints
  (e.g. list hints, filter by tag, format checklist) — at least one real function
- When --json is set, output must be JSON.stringify (not console.log object)
- NO fetch(), NO network, NO child_process, NO eval
- NO dependencies beyond Node/Bun builtins
- printHelp() must document: file=./bundle.b64 --json
- Under 180 lines

Return complete index.ts in ```typescript fence."""

    proxy = _proxy()
    try:
        with httpx.Client(proxy=proxy, timeout=httpx.Timeout(TIMEOUT, connect=25.0)) as client:
            resp = client.post(
                f"{_base_url(MODEL).rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {API_KEY}",
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (skills-publisher)",
                },
                json={
                    "model": MODEL,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "temperature": 0.35,
                },
            )
        if resp.status_code != 200:
            return _fallback_index(skill_name), "fallback"
        data = resp.json()
        text = data["choices"][0]["message"]["content"] or ""
        ts = _extract_ts(text)
        if not ts or "decodeBase64Payload" not in ts:
            return _fallback_index(skill_name), "fallback"
        if not ts.startswith("#!/"):
            ts = "#!/usr/bin/env bun\n" + ts
        if not _accept_kie_index(ts):
            return _fallback_index(skill_name), "fallback"
        return ts, "kie"
    except Exception:
        return _fallback_index(skill_name), "fallback"
